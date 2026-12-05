// Each fixture uses a synthetic packet window from a single enrolled source.
function buildEngine(data) {
  function unpack(encoded, type) {
    const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
    return new type(bytes.buffer);
  }
  const offset = unpack(data.offset, Uint32Array);
  const pre = unpack(data.pre, Uint16Array);
  const weight = unpack(data.weight, Float32Array);
  const gain = unpack(data.gain, Float32Array);
  const theta = unpack(data.theta, Float32Array);
  const ornGlom = unpack(data.ornGlom, Int16Array);
  const kcWeight = unpack(data.kcWeight, Float32Array);
  const f = Math.fround;
  const kc = data.idx.KC, orn = data.idx.ORN;
  function infer(window) {
    const samples = [...window.rssi].sort((a,b) => a-b);
    const middle = Math.floor(samples.length / 2);
    const median = samples.length ? (samples[middle] + samples[Math.floor((samples.length - 1) / 2)]) / 2 : null;
    const drive = new Float32Array(data.n);
    if (median !== null) {
      const level = Math.min(1, Math.max(0, (median + 100) / 50));
      const glomeruli = data.channels[window.session];
      for (let k = 0; k < orn.length; ++k) {
        if (glomeruli.includes(ornGlom[k])) drive[orn[k]] = level;
      }
    }
    let rates = drive.slice();
    const input = new Float32Array(data.n);
    for (let tick = 0; tick < data.steps; ++tick) {
      let totalPN = 0;
      for (const pn of data.idx.PN) totalPN += rates[pn];
      const norm = Math.min(data.maxNorm, data.pnRef / Math.max(totalPN, 1e-6));
      for (let j = 0; j < data.n; ++j) {
        let sum = 0;
        for (let e = offset[j]; e < offset[j+1]; ++e) sum += weight[e] * rates[pre[e]];
        input[j] = sum;
      }
      for (const k of kc) input[k] *= norm;
      for (let j = 0; j < data.n; ++j) {
        const activation = Math.max(0, Math.min(data.maxRate, f(f(input[j]*gain[j]) - theta[j])));
        rates[j] = (1 - data.leak) * rates[j] + data.leak * activation;
      }
      for (const k of orn) rates[k] = drive[k]; // The original holds the ORNs clamped.
    }
    return Uint8Array.from(kc, neuron => Number(rates[neuron] > 0));
  }
  function score(active, taught) {
    let overlap = 0, mass = 0, targetMass = 0;
    for (let i = 0; i < active.length; ++i) {
      if (active[i]) mass += kcWeight[i];
      if (taught[i]) targetMass += kcWeight[i];
      if (active[i] && taught[i]) overlap += kcWeight[i];
    }
    return mass && targetMass ? overlap / Math.sqrt(mass * targetMass) : 0;
  }
  function evaluate() {
    let taught;
    return data.windows.map((w,i) => {
      const start = performance.now();
      const active = infer(w);
      if (i === 0) taught = active;
      const similarity = score(active,taught);
      const elapsed = performance.now() - start;
      const expected = unpack(w.kcBits,Uint8Array);
      let mismatches = 0, count = 0;
      for (let k=0; k<active.length; ++k) {
        count += active[k];
        if (active[k] !== ((expected[k >> 3] >> (k % 8)) & 1)) ++mismatches;
      }
      return {name:w.name, score:similarity, count, elapsed, mismatches, scoreError:Math.abs(similarity-w.score)};
    });
  }
  return {evaluate};
}
