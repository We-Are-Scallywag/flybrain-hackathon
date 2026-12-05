// Read a completed local capture; never persist or transmit raw lines.
function validId(value) {
  return typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
}

function parseCapture(raw, target, decoy) {
  if (!validId(target) || !validId(decoy) || target === decoy) throw Error('Enter two different, canonical lowercase enrollment UUIDs.');
  const lines = raw.replace(/\r?\n$/, '').split(/\r?\n/);
  const windows = [];
  let end = 500, samples = [[], []], lastTick = 0, prior = 0, finalTick = false;
  for (let i=0; i<lines.length; ++i) {
    const fail = msg => {throw Error('Line ' + (i+1) + ' · ' + msg);};
    let row;
    try { row = JSON.parse(lines[i]); } catch { fail('Invalid JSON.'); }
    if (!row || typeof row !== 'object' || Array.isArray(row)) fail('Expected a capture row.');
    const t = row.timestamp_ms, keys = Object.keys(row).sort().join(',');
    if (!Number.isSafeInteger(t) || t < prior || t-lastTick > 1500) fail('Invalid capture clock or missing heartbeat.');
    if (i===0 && (keys!=='timestamp_ms,type' || row.type!=='tick' || t!==0)) fail('Expected initial tick at zero.');
    prior = t;
    finalTick = row.type === 'tick';
    if (finalTick) {
      if (keys !== 'timestamp_ms,type' || (i>0 && t <= lastTick)) fail('Invalid heartbeat.');
      lastTick = t;
    } else if (row.type === 'packet') {
      if (keys !== 'rssi_dbm,session_id,timestamp_ms,type') fail('Unexpected packet fields.');
      if (row.session_id!==target && row.session_id!==decoy) fail('Packet outside the two enrollments.');
      if (!Number.isInteger(row.rssi_dbm) || row.rssi_dbm < -127 || row.rssi_dbm > 20) fail('Invalid RSSI.');
    } else fail('Unknown row type.');
    while (t>=end) {
      windows.push({end_ms:end, samples});
      end += 500;
      samples = [[],[]];
    }
    if (!finalTick) samples[row.session_id===target ? 0 : 1].push(row.rssi_dbm);
  }
  if (!finalTick) throw Error('Capture must end with a heartbeat.');
  return windows;
}

function median(samples) {
  if (!samples.length) return null;
  const s = [...samples].sort((a,b)=>a-b);
  return (s[Math.floor((s.length-1)/2)] + s[Math.floor(s.length/2)])/2;
}

async function sha256(bytes) {
  if (!globalThis.crypto?.subtle) throw Error('This browser requires a secure context for SHA-256. Use a team-controlled HTTPS origin or a browser that permits local-file cryptography.');
  return new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
}

async function glomeruli(uuid, n) {
  const hash = await sha256(new TextEncoder().encode('uuid:' + uuid));
  const picks=[];
  for (let i=0; i<hash.length; i+=2) {
    const g=(hash[i]*256+hash[i+1])%n;
    if (!picks.includes(g)) picks.push(g);
    if (picks.length===3) return picks;
  }
  throw Error('Unable to derive the three input channels.');
}

function choose(values, threshold) {
  const pass = values.map(v => v !== null && v >= threshold);
  if (pass[0] && pass[1] && values[0]===values[1]) return 'tie';
  if (pass[0] && (!pass[1] || values[0]>values[1])) return 'target';
  return pass[1] ? 'decoy' : 'abstain';
}

async function replayCapture(pack, raw, target, decoy, onProgress=()=>{}) {
  const slots = ['target','decoy'];
  const rows = parseCapture(raw, target, decoy);
  const encoded = atob(pack.ornGlom);
  const bytes = Uint8Array.from(encoded, c=>c.charCodeAt(0));
  const n = 1 + Math.max(...new Int16Array(bytes.buffer));
  const channels = {
    target: await glomeruli(target,n), decoy: await glomeruli(decoy,n)
  };
  const engine = buildEngine({...pack,channels});
  let taught=null, teachingEnd=null, emptyTeachingAttempts=0;
  const output=[];
  for (let i=0; i<rows.length; ++i) {
    if ((i%16)===0) await onProgress(i,rows.length);
    const {end_ms,samples}=rows[i];
    const active=samples.map((rssi,k) => rssi.length ? engine.infer({session:slots[k],rssi}) : null);
    const active_kcs=active.map(mask=>mask ? mask.reduce((a,b)=>a+b,0) : null);
    if (!taught && active[0]) {
      if (active_kcs[0]) { taught=active[0]; teachingEnd=end_ms; }
      else ++emptyTeachingAttempts;
    }
    const median_rssi_dbm=samples.map(median);
    const fly_similarity=active.map(mask=>mask && taught ? engine.score(mask,taught) : null);
    const fly=choose(fly_similarity,0.5);
    const state=!taught?'unknown':teachingEnd===end_ms?'teaching':'active';
    const selected={fly, strongest:choose(median_rssi_dbm,-127), exact:active[0]?'target':'abstain'};
    output.push({end_ms,state,counts:samples.map(a=>a.length),median_rssi_dbm,active_kcs,fly_similarity,
      scored:teachingEnd!==null && end_ms>teachingEnd,selected});
  }
  return {roles:slots,window_ms:500,teaching_end_ms:teachingEnd,
    weak_teaching_windows:emptyTeachingAttempts,threshold:0.5,windows:output};
}
