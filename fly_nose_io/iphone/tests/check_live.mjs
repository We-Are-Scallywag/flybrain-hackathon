// Cross-platform check of the assumptions the Swift scanner relies on, using the unmodified
// shared engine.js and payload. Swift itself is checked by tests/CircuitCheck.swift on macOS or Linux.
//   node fly_nose_io/iphone/tests/check_live.mjs
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const phone = join(here, "../../../docs/research/fly-nose-phone");
const html = readFileSync(join(phone, "fly-nose-phone.html"), "utf8");
const data = JSON.parse(html.match(/id="pack">([\s\S]*?)<\/script>/)[1]);
const engineSource = readFileSync(join(phone, "engine.js"), "utf8");
if (!html.includes(engineSource.trim().slice(0, 200))) throw Error("page and engine.js differ");
const exposed = engineSource.replace("return {evaluate};", "return {evaluate, infer, score};");
if (exposed === engineSource) throw Error("engine.js no longer ends with return {evaluate}");
globalThis.atob ??= s => Buffer.from(s, "base64").toString("binary");
globalThis.performance ??= { now: () => Date.now() };
const vectors = JSON.parse(readFileSync(join(here, "live_vectors.json"), "utf8"));

let failures = 0;
const check = (ok, what) => { if (!ok) { failures++; console.log("FAIL", what); } };

// Glomerulus count as Circuit.swift derives it: distinct non-negative ORN glomerulus indices.
const ornGlom = new Int16Array(Uint8Array.from(Buffer.from(data.ornGlom, "base64")).buffer);
const reached = [...new Set(ornGlom)].filter(g => g >= 0).sort((a, b) => a - b);
const glomeruli = reached.length;
check(reached.every((g, i) => g === i), "glomerulus indices are dense");
check(glomeruli === vectors.glomeruli, `glomerulus count ${glomeruli} vs Python ${vectors.glomeruli}`);
check(data.pack_sha256 === vectors.pack_sha256, "vectors were made from the same pack");

// Circuit.glomeruli(forToken:), line for line.
function tokenGlomeruli(token) {
  const d = createHash("sha256").update(token, "utf8").digest();
  const picked = [];
  for (let i = 0; i + 1 < d.length; i += 2) {
    const g = ((d[i] << 8) | d[i + 1]) % glomeruli;
    if (!picked.includes(g)) picked.push(g);
    if (picked.length === 3) return picked;
  }
  throw Error("digest exhausted");
}
// Enrollment.parse: trims, needs 36 characters, rejects nil, lowercases for the token.
function parse(text) {
  const t = text.trim();
  if (t.length !== 36 || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(t)) return null;
  return /^[0-]+$/.test(t) ? null : t.toLowerCase();
}
check(JSON.stringify(tokenGlomeruli("uuid:00000000-0000-4000-8000-000000000001")) === JSON.stringify(data.channels.target), "synthetic target map");
check(JSON.stringify(tokenGlomeruli("uuid:00000000-0000-4000-8000-000000000002")) === JSON.stringify(data.channels.decoy), "synthetic decoy map");
check(parse("  " + vectors.pairs[0].target.toUpperCase() + "\n") === vectors.pairs[0].target, "parse normalizes case and space");
check(parse("00000000-0000-0000-0000-000000000000") === null, "parse rejects nil UUID");
check(parse(vectors.pairs[0].target.replaceAll("-", "")) === null, "parse rejects unhyphenated text");

// Responder.respond, mirrored: each enrolled slot is presented separately, target first.
function responder(engine, channels) {
  let taught = null;
  return samples => {
    const out = {};
    for (const slot of ["target", "decoy"]) {
      if (!channels[slot]) continue;
      const rssi = samples[slot] ?? [];
      const active = engine.infer({ session: "live-" + slot, rssi });
      if (slot === "target" && !taught && rssi.length && active.some(bit => bit)) { taught = active; out[slot] = { kind: "teaching", active }; }
      else if (taught) out[slot] = rssi.length ? { kind: "response", active, score: engine.score(active, taught) } : { kind: "empty", score: engine.score(active, taught) };
      else out[slot] = { kind: "unknown" };
    }
    return out;
  };
}

let windowsChecked = 0;
for (const [p, pair] of vectors.pairs.entries()) {
  const channels = { target: tokenGlomeruli("uuid:" + parse(pair.target)), decoy: tokenGlomeruli("uuid:" + parse(pair.decoy)) };
  check(JSON.stringify(channels) === JSON.stringify(pair.channels), `pair ${p} token map vs Python`);
  const engine = buildEngine(p);
  const step = responder(engine, channels);
  // Before any target report, a decoy-only window yields unknown for both slots.
  const pre = responder(engine, channels)({ decoy: [-60] });
  check(pre.target.kind === "unknown" && pre.decoy.kind === "unknown", `pair ${p} unknown before teaching`);
  const weak = step({ target: [-112, -106], decoy: [-60] });
  check(weak.target.kind === "unknown" && weak.decoy.kind === "unknown", `pair ${p} silent KC pattern cannot teach`);
  for (const [i, w] of pair.windows.entries()) {
    const result = step(w.slot ? { [w.slot]: w.rssi } : {});
    const expected = Uint8Array.from(Buffer.from(w.kcBits, "base64"));
    const slot = w.slot ?? "target";
    const r = result[slot];
    const bits = r.active ?? engine.infer({ session: "live-" + slot, rssi: [] });
    let mismatches = 0;
    for (let k = 0; k < bits.length; k++) mismatches += bits[k] !== ((expected[k >> 3] >> (k % 8)) & 1);
    const score = i === 0 ? 1 : r.score;
    check(mismatches === 0, `pair ${p} ${w.name}: ${mismatches} KC mismatches`);
    check(Math.abs(score - w.score) <= 1e-5, `pair ${p} ${w.name}: score ${score} vs ${w.score}`);
    check(i === 0 ? r.kind === "teaching" : w.slot ? r.kind === "response" : r.kind === "empty", `pair ${p} ${w.name}: kind ${r.kind}`);
    if (w.slot !== "target" && i > 0) check(result.target.kind === "empty", `pair ${p} ${w.name}: absent target reads empty`);
    windowsChecked++;
  }
  console.log(`pair ${p}: held-out ${pair.windows[1].score.toFixed(3)} decoy ${pair.windows[2].score.toFixed(3)} shared ${pair.channels.target.filter(g => pair.channels.decoy.includes(g)).length}`);

  function buildEngine() {
    const d = { ...data, channels: { ...data.channels, "live-target": channels.target, "live-decoy": channels.decoy } };
    return new Function("data", exposed + "\nreturn buildEngine(data);")(d);
  }
}
console.log(`${vectors.pairs.length} real-format UUID pairs, ${windowsChecked} windows checked against Python; failures: ${failures}`);
if (failures) process.exit(1);
