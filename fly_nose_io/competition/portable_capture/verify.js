// Verify the distributed HTML using the team's virtual-HCI Python scoring reference.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname,'fly-nose-capture.html'),'utf8');
const script = id => html.match(new RegExp('<script id="'+id+'"[^>]*>([\\s\\S]*?)</script>'))[1];
const pack = JSON.parse(script('pack'));
const raw = JSON.parse(script('fixture-data'));
const api = new Function(script('engine')+'\n'+script('replay')+'\nreturn {replayCapture,parseCapture,choose};')();
const target='97d2829f-b139-4319-a070-533b7772a921',decoy='d2acc310-b4fd-488a-b536-ee361e1daab4';
const tick = t=>({type:'tick',timestamp_ms:t});
const packet=(t,s,v)=>({type:'packet',timestamp_ms:t,session_id:s,rssi_dbm:v});
const lines=rows=>rows.map(r=>JSON.stringify(r)).join('\n')+'\n';
async function main(){
  const ref=JSON.parse(fs.readFileSync(process.argv[2] || path.join(__dirname,'../linux_ble/evidence/vhci-discrimination.json'),'utf8'));
  const scored=await api.replayCapture(pack,raw,target,decoy);
  assert.equal(scored.teaching_end_ms,ref.teaching_end_ms);
  assert.equal(scored.windows.length,ref.windows.length);
  let worst=0;
  for(let i=0;i<ref.windows.length;i++){
    const got=scored.windows[i], wanted=ref.windows[i];
    for(const field of ['end_ms','counts','median_rssi_dbm','selected','scored']) assert.deepEqual(got[field],wanted[field],field+' '+i);
    got.fly_similarity.forEach((s,k)=>{
      const expected=wanted.fly_similarity[k];
      if(expected===null){assert.equal(s,null);return;}
      assert.equal(typeof s,'number');
      worst=Math.max(worst,Math.abs(s-expected));
      assert.ok(Math.abs(s-expected)<1e-5);
    });
  }
  const weakRows=[tick(0),packet(2,decoy,-50),tick(500),packet(501,target,-127),tick(1000),
                  packet(1001,target,-52),tick(1500),packet(1500,target,-68),tick(2000),tick(2500)];
  const weak=await api.replayCapture(pack,lines(weakRows),target,decoy);
  assert.deepEqual(weak.windows.map(w=>w.scored),[false,false,false,true,true]);
  assert.equal(weak.teaching_end_ms,1500);
  assert.equal(weak.weak_teaching_windows,1);
  assert.deepEqual(weak.windows[0].fly_similarity,[null,null]);
  assert.equal(weak.windows[0].state,'unknown');
  assert.equal(weak.windows[0].selected.fly,'abstain');
  assert.equal(weak.windows[1].active_kcs[0],0);
  assert.deepEqual(weak.windows[3].counts,[1,0]); // Packet on boundary belongs to the later window.
  assert.deepEqual(weak.windows[4].fly_similarity,[null,null]);
  const absent=await api.replayCapture(pack,lines([tick(0),packet(30,decoy,-55),tick(1000)]),target,decoy);
  assert.equal(absent.teaching_end_ms,null);
  assert.deepEqual(absent.windows.map(w=>w.state),['unknown','unknown']);
  if(process.argv[3]){
    const cases=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
    for(const c of cases){
      const actual=await api.replayCapture(pack,c.raw,c.target,c.decoy);
      assert.equal(actual.teaching_end_ms,c.reference.teaching_end_ms);
      assert.equal(actual.windows.length,c.reference.windows.length);
      for(const [i,w] of actual.windows.entries()){
        const ref=c.reference.windows[i];
        for(const k of ['end_ms','counts','median_rssi_dbm','selected','scored']) assert.deepEqual(w[k],ref[k]);
        w.fly_similarity.forEach((value,k)=>{
          if(ref.fly_similarity[k]===null)assert.equal(value,null);
          else {assert.equal(typeof value,'number'); assert.ok(Math.abs(value-ref.fly_similarity[k])<1e-5);}
        });
      }
    }
  }
  for(const rows of [
    [tick(0),packet(20,'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa',-70),tick(500)],
    [tick(0),{...packet(20,target,-40),name:'extraneous'},tick(500)],
    [tick(0),packet(10,target,127),tick(500)], [tick(0),tick(1501)],
    [tick(0),tick(100),tick(99)], [tick(0),packet(2,target,-50)], [tick(0),tick(0)]
  ]) assert.throws(()=>api.parseCapture(lines(rows),target,decoy));
  assert.throws(()=>api.parseCapture('{\n',target,decoy));
  assert.throws(()=>api.parseCapture(raw,target,target));
  assert.equal(api.choose([0.8,0.8],0.5),'tie');
  console.log(JSON.stringify({windows:ref.windows.length,max_abs_score_error:worst,
    teaching_end_ms:scored.teaching_end_ms,weak_retry_ms:weak.teaching_end_ms,negative_inputs_rejected:9}));
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
