// Where the camera goes and what the light does. One unit of `at` is one section of the page.
import * as THREE from "three";
import { U } from "./materials.js";

export const TOWER = new THREE.Vector3(62, 0, -130);
export const TIERS = [4.7, 7.1, 9.5, 11.9, 14.3];
// x, z, heading, scale
export const GATES = [
  [22, -192, 0.1, 1],
  [19.5, -207, 0.2, 1],
  [15, -222, 0.36, 1],
  [7, -239, 0.6, 1.3],
];
export const COVE = new THREE.Vector3(-32, 0, -262);
export const PAVILION = new THREE.Vector3(-92, 0, -272);

const stops = []; // { at, p: camera, l: looks at, s: [x, y] where the subject sits on wide screens, and tall ones }
const stop = (at, p, l, wide = [0, 0], tall = [0, 0.14]) => stops.push({ at, v: [...p, ...l], wide, tall });

stop(0, [0, 1.35, 3], [0, 4.2, -40], [0, 0.02], [0, 0.03]);
stop(1, [3.4, 1.7, -9], [-9, 3.4, -60], [0.12, 0], [0, 0.12]);
stop(1.5, [4, 3.2, -78], [40, 6.5, -120], [0.1, 0]);
// Round the tower once, rising a tier at a time.
for (let i = 0; i <= 8; i++) {
  const a = Math.PI / 2 - (i * Math.PI) / 4;
  const y = TIERS[0] - 1.3 + (i / 2) * 2.4;
  const r = 10.2 - i * 0.12;
  const eye = [TOWER.x + Math.cos(a) * r, y - 0.35 + (i % 2) * 0.1, TOWER.z + Math.sin(a) * r];
  stop(2 + i / 2, eye, [TOWER.x, y + 0.55, TOWER.z], [0.2, 0], [0, 0.17]);
}
stop(7, [TOWER.x + 4.6, 19.2, TOWER.z + 12], [TOWER.x - 9, 12.2, TOWER.z - 30], [0.2, 0.05], [0.02, 0.22]);
stop(7.5, [44, 11, -150], [24, 4, -196]);
const [g0] = GATES;
stop(8, [g0[0] + 3.4, 2.3, g0[1] + 21], [g0[0] - 3.2, 3.6, g0[1] - 14], [0.17, 0.01], [0, 0.16]);
// Straight on through all four, each one framing the next.
GATES.forEach(([x, z], i) => {
  const [nx, nz] = GATES[i + 1] ?? [-12, -254];
  stop(8.26 + i * 0.15, [x, 1.8, z], [nx, 2.9, nz], [i === 3 ? 0.16 : 0, 0]);
});
stop(8.84, [0.5, 1.9, -249.5], [-22, 2.2, -259], [0.16, 0]);
stop(9, [COVE.x + 19.5, 2.1, COVE.z + 4.5], [COVE.x - 6, 1.7, COVE.z - 1.5], [0.12, 0], [0, 0.1]);
stop(9.5, [COVE.x - 2, 2.2, COVE.z + 6.5], [COVE.x - 40, 3.4, COVE.z - 4], [0.1, 0]);
stop(10, [PAVILION.x + 14.5, 2.5, PAVILION.z + 7.5], [PAVILION.x, 3.9, PAVILION.z], [0.17, 0], [0, 0.17]);

export const LAST = 10;

// Cubic Hermite through unevenly spaced stops. Eye and aim are each held to half again the pace of the slower
// neighbouring leg, so a fast approach cannot overshoot into a slow stop.
const tangents = stops.map((s, i) => {
  if (i === 0 || i === stops.length - 1) return s.v.map(() => 0);
  const a = stops[i - 1], b = stops[i + 1];
  return [0, 3].flatMap((k) => {
    const [from, at, to] = [a, s, b].map((o) => new THREE.Vector3().fromArray(o.v, k));
    const most = 1.5 * Math.min(from.distanceTo(at) / (s.at - a.at), at.distanceTo(to) / (b.at - s.at));
    return to.sub(from).divideScalar(b.at - a.at).clampLength(0, most).toArray();
  });
});

export function pose(p, tall, out) {
  let i = 0;
  while (i < stops.length - 2 && p > stops[i + 1].at) i++;
  const a = stops[i], b = stops[i + 1], h = b.at - a.at;
  const t = THREE.MathUtils.clamp((p - a.at) / h, 0, 1), t2 = t * t, t3 = t2 * t;
  const v = a.v.map((x, k) => (2 * t3 - 3 * t2 + 1) * x + (t3 - 2 * t2 + t) * h * tangents[i][k] + (3 * t2 - 2 * t3) * b.v[k] + (t3 - t2) * h * tangents[i + 1][k]);
  const e = 3 * t2 - 2 * t3, A = tall ? a.tall : a.wide, B = tall ? b.tall : b.wide;
  out.eye.set(v[0], v[1], v[2]);
  out.look.set(v[3], v[4], v[5]);
  // From higher up, a narrow screen gets the ruin below the horizon and the whole name above it.
  if (tall) out.eye.y += 2.3 * (1 - THREE.MathUtils.smoothstep(p, 0, 0.9));
  out.shift.set(A[0] + (B[0] - A[0]) * e, A[1] + (B[1] - A[1]) * e);
}

// --- one day -----------------------------------------------------------------
// sun: compass bearing and height in degrees. Colours are sRGB, before exposure and the film curve.
const light = {
  dawn: { sun: [-37, 6], zenith: "#4d84b3", horizon: "#a3b4bd", glow: "#bb7f50", key: ["#ffc48a", 3.4], sky: ["#a9c3d6", 1.9], ground: "#5a605e", deep: "#1c2c33", air: 0.0013, mist: 0.0038, top: 2.6, cloud: 0.5, stars: 0 },
  gold: { sun: [-118, 19], zenith: "#5f97c2", horizon: "#c6cdc8", glow: "#d9a25f", key: ["#ffcb8c", 4.4], sky: ["#a8c4da", 1.35], ground: "#776a58", deep: "#1f3a40", air: 0.0011, mist: 0.0034, top: 3.4, cloud: 0.8, stars: 0 },
  high: { sun: [-128, 32], zenith: "#6ea2c6", horizon: "#c9d2d0", glow: "#8a7a5c", key: ["#ffe0b8", 4.0], sky: ["#b9ccda", 1.4], ground: "#7d7566", deep: "#234044", air: 0.0011, mist: 0.0028, top: 4, cloud: 0.9, stars: 0 },
  mist: { sun: [-120, 44], zenith: "#a9bbc1", horizon: "#c2cbc9", glow: "#4a4236", key: ["#ffecd2", 2.9], sky: ["#c9d5d8", 1.6], ground: "#6d7568", deep: "#1f3230", air: 0.0036, mist: 0.016, top: 3.4, cloud: 0.3, stars: 0 },
  veil: { sun: [-84, 14], zenith: "#8d97a8", horizon: "#c5b7b0", glow: "#7d5136", key: ["#ffcaa0", 1.2], sky: ["#b4b4bf", 1.5], ground: "#645a56", deep: "#262d36", air: 0.0052, mist: 0.026, top: 5, cloud: 0.4, stars: 0 },
  dusk: { sun: [-66, 2.4], zenith: "#22355c", horizon: "#665664", glow: "#e6823c", key: ["#ff9348", 1.5], sky: ["#5a6488", 0.95], ground: "#3a2f36", deep: "#0e1524", air: 0.0015, mist: 0.0032, top: 2.2, cloud: 1, stars: 0.12 },
  night: { sun: [-74, 16], zenith: "#081022", horizon: "#263a55", glow: "#31465f", key: ["#b9cff0", 1.0], sky: ["#3a5078", 0.85], ground: "#141a26", deep: "#04080f", air: 0.0028, mist: 0.0075, top: 2.4, cloud: 0.5, stars: 1 },
};
const day = [[0, "dawn"], [1, "dawn"], [2, "gold"], [5.6, "gold"], [7, "high"], [8, "mist"], [8.32, "mist"], [8.52, "veil"], [8.74, "dusk"], [9.25, "dusk"], [9.8, "night"], [10, "night"]];

const colors = ["zenith", "horizon", "glow", "ground", "deep"];
const numbers = ["air", "mist", "top", "cloud", "stars"];
for (const m of Object.values(light)) {
  for (const k of colors) m[k] = new THREE.Color(m[k]);
  for (const k of ["key", "sky"]) m[k] = new THREE.Color(m[k][0]).multiplyScalar(m[k][1]);
  const [az, el] = m.sun.map(THREE.MathUtils.degToRad);
  m.dir = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));
}
const now = { dir: new THREE.Vector3(), key: new THREE.Color(), sky: new THREE.Color() };
for (const k of colors) now[k] = new THREE.Color();

/** Sets the light for a point in the journey; returns 0 by day, 1 by night. */
export function setLight(p, sun, ambient) {
  let i = 0;
  while (i < day.length - 2 && p > day[i + 1][0]) i++;
  const a = light[day[i][1]], b = light[day[i + 1][1]];
  const t = THREE.MathUtils.smoothstep(p, day[i][0], day[i + 1][0]);
  for (const k of [...colors, "key", "sky"]) now[k].copy(a[k]).lerp(b[k], t);
  for (const k of numbers) now[k] = a[k] + (b[k] - a[k]) * t;
  now.dir.copy(a.dir).lerp(b.dir, t).normalize();
  if (a === light.dusk && b === light.night) {
    // The sun goes down and the moon takes over; neither sweeps across the sky.
    now.dir.copy(t < 0.5 ? a.dir : b.dir);
    if (t < 0.5) now.dir.y -= t * 0.25;
    now.dir.normalize();
    now.key.multiplyScalar(Math.abs(t * 2 - 1));
  }
  U.uSun.value.copy(now.dir);
  U.uSunLight.value.copy(now.key);
  U.uZenith.value.copy(now.zenith);
  U.uHorizon.value.copy(now.horizon);
  U.uGlow.value.copy(now.glow);
  U.uDeep.value.copy(now.deep);
  U.uAir.value = now.air;
  U.uMist.value = now.mist;
  U.uMistTop.value = now.top;
  U.uCloud.value = now.cloud;
  U.uStars.value = now.stars;
  U.uSkyLight.value.copy(now.sky);
  U.uGround.value.copy(now.ground).multiplyScalar(0.8);
  sun.color.copy(now.key);
  ambient.color.copy(now.sky);
  ambient.groundColor.copy(U.uGround.value);
  return THREE.MathUtils.smoothstep(p, 8.44, 8.76);
}
