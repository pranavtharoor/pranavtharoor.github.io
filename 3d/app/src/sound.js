// All sound is made here; there are no audio files.
let ctx, out, bed;

function start() {
  if (ctx) return;
  ctx = new AudioContext();
  out = ctx.createGain();
  out.connect(ctx.destination);
  bed = ctx.createGain();
  bed.gain.value = 0;
  bed.connect(out);
  // Brown noise, filtered twice: low water under a thin wind.
  const n = ctx.sampleRate * 8, buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
  for (let i = 0, v = 0; i < n; i++) d[i] = (v = (v + (Math.random() * 2 - 1) * 0.02) / 1.02) * 3.2 * Math.min(1, i / 8000, (n - i) / 8000);
  for (const [type, f, gain, rate, depth] of [["lowpass", 420, 0.5, 0.13, 0.22], ["bandpass", 1500, 0.35, 0.07, 0.2]]) {
    const src = ctx.createBufferSource(), filter = ctx.createBiquadFilter(), g = ctx.createGain(), lfo = ctx.createOscillator(), amt = ctx.createGain();
    src.buffer = buf;
    src.loop = true;
    filter.type = type;
    filter.frequency.value = f;
    g.gain.value = gain;
    lfo.frequency.value = rate;
    amt.gain.value = depth;
    lfo.connect(amt).connect(g.gain);
    src.connect(filter).connect(g).connect(bed);
    src.start(0, type === "lowpass" ? 0 : 3);
    lfo.start();
  }
}

export function ambience(on) {
  start();
  ctx.resume();
  bed.gain.setTargetAtTime(on ? 0.5 : 0, ctx.currentTime, 0.6);
}

/** A bronze bell: inharmonic partials, the high ones dying first, each doubled for beating. */
export function ring(strength = 1) {
  start();
  ctx.resume();
  const t = ctx.currentTime, f0 = 294;
  for (const [ratio, level, life] of [[0.5, 0.28, 9], [1, 0.34, 7], [1.19, 0.2, 5], [1.5, 0.12, 4], [2, 0.24, 3.4], [2.74, 0.12, 1.9], [3.76, 0.08, 1.1], [5.4, 0.05, 0.5]])
    for (const detune of [0, 1.1]) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = f0 * ratio + detune;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(level * 0.22 * strength, t + 0.004);
      g.gain.exponentialRampToValueAtTime(1e-4, t + life);
      o.connect(g).connect(out);
      o.start(t);
      o.stop(t + life);
    }
}
