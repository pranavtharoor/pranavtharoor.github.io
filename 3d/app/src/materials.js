import * as THREE from "three";
import noiseUrl from "./assets/noise.webp";
import stoneUrl from "./assets/stone-color.webp";
import stoneNormalUrl from "./assets/stone-normal.webp";
import waterNormalUrl from "./assets/water-normal.webp";

export const textures = new THREE.TextureLoader();
function tile(url, srgb) {
  const t = textures.load(url);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// One set of uniforms, shared by every material, is what keeps the air consistent.
export const RIPPLES = 10;
const col = () => ({ value: new THREE.Color() });
export const U = {
  uTime: { value: 0 },
  uNoise: { value: tile(noiseUrl) },
  uSun: { value: new THREE.Vector3(0, 1, 0) },
  uSunLight: col(),
  uZenith: col(),
  uHorizon: col(),
  uGlow: col(),
  uDeep: col(),
  uAir: { value: 0 },
  uMist: { value: 0 },
  uMistTop: { value: 2 },
  uStars: { value: 0 },
  uCloud: { value: 0 },
  uSway: { value: 1 },
  uRipples: { value: Array.from({ length: RIPPLES }, () => new THREE.Vector4(0, 0, -99, 0)) },
};

const AIR = /* glsl */ `
uniform vec3 uSun, uSunLight, uZenith, uHorizon, uGlow;
uniform float uTime, uAir, uMist, uMistTop;
uniform sampler2D uNoise;
vec3 skyColor(vec3 d) {
  float h = max(d.y, 0.0);
  vec3 c = mix(uHorizon, uZenith, 1.0 - exp(-h * 3.4));
  float s = max(dot(d, uSun), 0.0);
  float flat_ = max(dot(normalize(d.xz + 1e-4), normalize(uSun.xz + 1e-4)), 0.0);
  c += uGlow * (pow(flat_, 5.0) * exp(-h * 6.5) * 0.55 + pow(s, 24.0) * 0.5 + pow(s, 260.0) * 0.9);
  return c;
}
// Thin air everywhere, plus a drifting layer that lies on the water.
vec3 throughAir(vec3 color, vec3 p) {
  vec3 v = p - cameraPosition;
  float d = length(v);
  float y0 = abs(cameraPosition.y) / uMistTop, y1 = abs(p.y) / uMistTop;
  float dy = y1 - y0;
  float layer = abs(dy) < 0.02 ? exp(-y0) : (exp(-y0) - exp(-y1)) / dy;
  vec2 q = p.xz * 0.0055;
  float n = texture2D(uNoise, q + uTime * vec2(0.0021, 0.0008)).r * 0.6 + texture2D(uNoise, q * 3.1 - uTime * vec2(0.0016, 0.003)).g * 0.4;
  float thick = d * uAir + d * uMist * layer * smoothstep(0.15, 0.85, n) * 1.9;
  vec3 dir = v / d;
  return mix(color, skyColor(vec3(dir.x, max(dir.y, 0.015), dir.z)), 1.0 - exp(-thick));
}
`;

// Every built-in three.js material picks this up through its fog chunks.
THREE.ShaderChunk.fog_pars_vertex = "varying vec3 vAirPos;";
THREE.ShaderChunk.fog_vertex = "vAirPos = cameraPosition + mvPosition.xyz * mat3(viewMatrix);";
THREE.ShaderChunk.fog_pars_fragment = "varying vec3 vAirPos;" + AIR;
THREE.ShaderChunk.fog_fragment = "gl_FragColor.rgb = throughAir(gl_FragColor.rgb, vAirPos);";

function patch(material, edit = () => {}) {
  material.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, U);
    edit(s);
  };
  material.customProgramCacheKey = () => edit.toString();
  return material;
}

const stoneMaps = { uStone: { value: tile(stoneUrl, true) }, uStoneN: { value: tile(stoneNormalUrl) } };

/** Granite. `lit` is the height up to which baked lamplight is burning. */
export function stone() {
  const own = { uLit: { value: -10 }, uLamp: { value: 1 } };
  const m = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9 }), (s) => {
    Object.assign(s.uniforms, stoneMaps, own);
    s.vertexShader = s.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vWp, vWn;")
      .replace("#include <project_vertex>", "#include <project_vertex>\nvWp = (modelMatrix * vec4(transformed, 1.0)).xyz; vWn = mat3(modelMatrix) * objectNormal;");
    s.fragmentShader = s.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vWp, vWn; uniform sampler2D uStone, uStoneN; uniform float uLit, uLamp;")
      .replace(
        "#include <color_fragment>",
        /* glsl */ `
        vec3 wn = normalize(vWn);
        vec3 tw = pow(abs(wn), vec3(5.0)); tw /= tw.x + tw.y + tw.z;
        float which = vColor.b, letter = step(0.96, which);
        vec3 q = vWp * 0.4 + floor(which * 40.0) * 0.37;
        vec3 alb = texture2D(uStone, q.zy).rgb * tw.x + texture2D(uStone, q.xz).rgb * tw.y + texture2D(uStone, q.xy).rgb * tw.z;
        vec3 far_ = texture2D(uStone, vWp.xz * 0.07 + vWp.y * 0.09).rgb;
        alb *= mix(vec3(1.0), far_ * 1.9, 0.55) * mix(0.72, 1.16, fract(which * 17.3));
        float patchy = texture2D(uNoise, (vWp.xz + vWp.yy * 0.7) * 0.09).g;
        // Rain runs dark down the walls, moss keeps to ledges and damp joints.
        float streak = texture2D(uNoise, vec2((vWp.x + vWp.z) * 0.5, vWp.y * 0.045)).b;
        alb *= 1.0 - 0.5 * smoothstep(0.5, 0.8, streak) * (1.0 - tw.y);
        float moss = smoothstep(0.42, 0.72, patchy + (1.0 - vColor.r) * 0.35 - vWp.y * 0.012) * smoothstep(-0.2, 0.75, wn.y);
        alb = mix(alb, vec3(0.085, 0.105, 0.035) * (0.6 + patchy), moss * 0.75);
        float wet = 1.0 - smoothstep(0.04, 0.24 + 0.34 * patchy, vWp.y);
        alb = mix(alb, alb * vec3(0.3, 0.33, 0.3), wet);
        alb = mix(alb, vec3(0.86, 0.56, 0.19) * (0.75 + 0.5 * patchy), letter * 0.92); // worn gold leaf
        diffuseColor.rgb = alb;`,
      )
      .replace("#include <roughnessmap_fragment>", "float roughnessFactor = mix(mix(0.93, 0.32, wet), 0.42, letter);")
      .replace(
        "#include <normal_fragment_maps>",
        /* glsl */ `
        vec2 nx = texture2D(uStoneN, q.zy).xy - 0.5, ny = texture2D(uStoneN, q.xz).xy - 0.5, nz = texture2D(uStoneN, q.xy).xy - 0.5;
        vec3 bump = vec3(0.0, nx.y, nx.x) * tw.x + vec3(ny.x, 0.0, ny.y) * tw.y + vec3(nz.xy, 0.0) * tw.z;
        float near_ = exp(-length(vViewPosition) * 0.035);
        normal = normalize((viewMatrix * vec4(normalize(wn + bump * 0.75 * near_ * (1.0 - 0.6 * moss)), 0.0)).xyz);`,
      )
      .replace(
        "#include <emissivemap_fragment>",
        /* glsl */ `
        float burning = smoothstep(uLit + 0.9, uLit - 0.9, vWp.y);
        float flick = 0.9 + 0.1 * sin(uTime * 7.0 + vWp.y * 3.0) * sin(uTime * 4.3 + vWp.x);
        totalEmissiveRadiance += (alb * 0.8 + 0.05) * vec3(1.0, 0.42, 0.12) * vColor.g * 1.35 * burning * flick * uLamp;`,
      )
      .replace("#include <aomap_fragment>", "reflectedLight.indirectDiffuse *= vColor.r * vColor.r; reflectedLight.directDiffuse *= mix(0.55, 1.0, vColor.r);");
  });
  return Object.assign(m, own);
}

/** Painted vertex colours: wood, feathers, hills, letters. */
export const plain = (o = {}) => patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, side: THREE.DoubleSide, ...o }));

/** Leaves: they sway, and glow when the sun is behind them. */
export const leafy = () =>
  patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, side: THREE.DoubleSide }), (s) => {
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform float uTime, uSway;").replace(
      "#include <begin_vertex>",
      /* glsl */ `#include <begin_vertex>
      #ifdef USE_INSTANCING
        vec3 root = instanceMatrix[3].xyz;
      #else
        vec3 root = vec3(0.0);
      #endif
      float bend = uSway * max(position.y, 0.0) * 0.012;
      transformed.x += bend * (sin(uTime * 0.9 + root.x + position.z * 0.8) + 0.5 * sin(uTime * 2.3 + position.x * 2.0));
      transformed.z += bend * sin(uTime * 0.7 + root.z + position.x * 0.9);`,
    );
    s.fragmentShader = s.fragmentShader.replace(
      "#include <emissivemap_fragment>",
      "totalEmissiveRadiance += diffuseColor.rgb * uSunLight * pow(max(dot(normalize(vAirPos - cameraPosition), uSun), 0.0), 3.0) * 0.4;",
    );
  });

export function sky() {
  const m = new THREE.ShaderMaterial({
    uniforms: U,
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: "varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position.z = gl_Position.w * 0.99999; }",
    fragmentShader: /* glsl */ `
      varying vec3 vDir; uniform float uStars, uCloud;
      ${AIR}
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      void main() {
        vec3 d = normalize(vDir);
        vec3 c = skyColor(d);
        float s = max(dot(d, uSun), 0.0);
        // High thin cloud, drawn out along the wind and lit from below.
        vec2 q = d.xz / (max(d.y, 0.0) + 0.16);
        float cl = texture2D(uNoise, q * vec2(0.09, 0.2) + uTime * 0.0004).b * 0.62 + texture2D(uNoise, q * vec2(0.31, 0.6) - uTime * 0.0006).r * 0.38;
        cl = smoothstep(0.47, 0.8, cl) * smoothstep(0.0, 0.16, d.y) * uCloud;
        c = mix(c, uHorizon * 0.9 + uGlow * (0.22 + 0.9 * pow(s, 3.0)), cl * 0.75);
        // The sun or moon itself.
        c += uSunLight * smoothstep(0.99975, 0.99992, dot(d, uSun)) * 1.6 * (1.0 - cl * 0.6);
        if (uStars > 0.01) {
          vec2 g = vec2(atan(d.z, d.x) * 90.0, asin(d.y) * 110.0), id = floor(g);
          float r = hash(id);
          float star = smoothstep(0.09, 0.0, length(fract(g) - 0.3 - 0.4 * vec2(hash(id + 7.0), hash(id + 3.0)))) * step(0.9, r);
          c += star * uStars * smoothstep(0.03, 0.35, d.y) * (0.5 + 0.5 * sin(uTime * (1.0 + 3.0 * r) + r * 90.0)) * vec3(0.9, 0.93, 1.0) * (0.3 + 1.2 * hash(id + 1.0)) * (1.0 - cl);
        }
        gl_FragColor = vec4(c, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(2000, 32, 20), m);
  mesh.frustumCulled = false;
  mesh.renderOrder = -1;
  return mesh;
}

/** The lake: a mirrored render of the scene, broken up by ripples. */
export class Water extends THREE.Mesh {
  constructor() {
    const own = { uMirror: { value: null }, uMirrorMatrix: { value: new THREE.Matrix4() }, uWaves: { value: tile(waterNormalUrl) } };
    super(
      new THREE.PlaneGeometry(3600, 3600).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        uniforms: { ...U, ...own },
        vertexShader: "uniform mat4 uMirrorMatrix; varying vec4 vMirror; varying vec3 vP; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xyz; vMirror = uMirrorMatrix * w; gl_Position = projectionMatrix * viewMatrix * w; }",
        fragmentShader: /* glsl */ `
          varying vec4 vMirror; varying vec3 vP;
          uniform sampler2D uMirror, uWaves; uniform vec3 uDeep; uniform vec4 uRipples[${RIPPLES}];
          ${AIR}
          void main() {
            vec3 v = cameraPosition - vP; float d = length(v); v /= d;
            // Wind arrives in patches; between them the lake is glass.
            float wind = smoothstep(0.35, 0.8, texture2D(uNoise, vP.xz * 0.006 + uTime * vec2(0.002, 0.001)).g);
            vec2 a = texture2D(uWaves, vP.xz * 0.05 + uTime * vec2(0.006, 0.004)).xy - 0.5;
            vec2 b = texture2D(uWaves, vP.zx * 0.17 + uTime * vec2(-0.011, 0.009)).xy - 0.5;
            vec2 c = texture2D(uWaves, vP.xz * 0.55 + uTime * vec2(0.02, -0.016)).xy - 0.5;
            float near_ = exp(-d * 0.03);
            vec2 n = a * 0.05 + b * (0.035 + 0.05 * wind) * (0.35 + 0.65 * near_) + c * (0.03 + 0.1 * wind) * near_;
            if (d < 70.0) for (int i = 0; i < ${RIPPLES}; i++) {
              vec4 r = uRipples[i]; float age = uTime - r.z;
              if (age > 9.0) continue;
              vec2 o = vP.xz - r.xy; float l = length(o) + 1e-3, e = l - age * 0.95, w = 0.16 + age * 0.13;
              n += o / l * sin(e * 11.0 / (1.0 + age * 0.35)) * exp(-e * e / (w * w)) * r.w * exp(-age * 0.55) / (0.6 + l * 0.3);
            }
            vec3 N = normalize(vec3(n.x, 1.0, n.y));
            vec2 uv = vMirror.xy / vMirror.w;
            vec2 off = n * vec2(0.55, 1.0) * (0.35 + 0.65 * min(1.0, 14.0 / d));
            float smear = 0.0035 + 0.012 * wind;
            vec3 m = texture2D(uMirror, uv + off).rgb * 0.4 + texture2D(uMirror, uv + off * 1.5 + vec2(0.0, smear)).rgb * 0.3 + texture2D(uMirror, uv + off * 0.6 - vec2(0.0, smear)).rgb * 0.3;
            float f = 0.03 + 0.97 * pow(1.0 - max(dot(N, v), 0.0), 4.2);
            vec3 body = uDeep * (0.75 + 0.5 * max(dot(N, uSun), 0.0));
            // The mirrored image already travelled through the air; only the water's own colour still has to.
            vec3 color = mix(throughAir(body, vP), m * vec3(0.95, 0.97, 0.97), clamp(f * 1.12, 0.0, 0.97));
            float glint = pow(max(dot(reflect(-v, normalize(vec3(n.x * 2.2, 1.0, n.y * 2.2))), uSun), 0.0), 900.0);
            color += uSunLight * glint * 1.5;
            gl_FragColor = vec4(color, 1.0);
          }`,
      }),
    );
    this.own = own;
    this.frustumCulled = false;
    this.eye = new THREE.PerspectiveCamera();
    this.eye.layers.set(0);
    this.target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 0 });
    own.uMirror.value = this.target.texture;
    this.next = 0;
  }

  resize(w, h) {
    this.target.setSize(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)));
  }

  ripple(x, z, strength = 0.3) {
    U.uRipples.value[this.next++ % RIPPLES].set(x, z, U.uTime.value, strength);
  }

  // Same method as three.js's Reflector, fixed to the plane y = 0.
  reflect(renderer, scene, camera) {
    this.position.set(camera.position.x, 0, camera.position.z);
    const eye = this.eye;
    const flip = (v) => ((v.y *= -1), v);
    const aim = camera.getWorldDirection(new THREE.Vector3()).add(camera.position);
    eye.position.copy(flip(camera.position.clone()));
    eye.up.set(0, 1, 0).applyQuaternion(camera.quaternion);
    flip(eye.up);
    eye.lookAt(flip(aim));
    eye.updateMatrixWorld();
    eye.projectionMatrix.copy(camera.projectionMatrix);
    eye.projectionMatrix.elements[8] *= -1; // the mirrored view is flipped, so its sideways shift is too
    this.own.uMirrorMatrix.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(eye.projectionMatrix).multiply(eye.matrixWorldInverse);
    // Tilt the near plane onto the water so nothing below it leaks into the mirror.
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0.02).applyMatrix4(eye.matrixWorldInverse);
    const c = new THREE.Vector4(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
    const P = eye.projectionMatrix.elements;
    const k = new THREE.Vector4((Math.sign(c.x) + P[8]) / P[0], (Math.sign(c.y) + P[9]) / P[5], -1, (1 + P[10]) / P[14]);
    c.multiplyScalar(2 / c.dot(k));
    P[2] = c.x;
    P[6] = c.y;
    P[10] = c.z + 1;
    P[14] = c.w;
    this.visible = false;
    const auto = renderer.shadowMap.autoUpdate;
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(scene, eye);
    renderer.setRenderTarget(null);
    renderer.shadowMap.autoUpdate = auto;
    this.visible = true;
  }
}

/** Oil-lamp flames. Each entry is [x, y, z, size]; a flame burns while its height is under uLit. */
export function flames(list) {
  const g = new THREE.InstancedBufferGeometry();
  g.index = new THREE.BufferAttribute(new Uint16Array([0, 1, 2, 0, 2, 3]), 1);
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
  g.setAttribute("aAt", new THREE.InstancedBufferAttribute(new Float32Array(list.flat()), 4));
  g.instanceCount = list.length;
  const own = { uLit: { value: -10 } };
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, ...own },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      attribute vec4 aAt; uniform float uLit, uTime; varying vec2 vUv; varying float vOn, vSeed; varying vec3 vP;
      void main() {
        vSeed = fract(aAt.x * 3.17 + aAt.z * 7.31 + aAt.y);
        vOn = smoothstep(aAt.y - 0.5, aAt.y + 0.3, uLit + vSeed * 0.5);
        vUv = position.xy;
        vec3 at = (modelMatrix * vec4(aAt.xyz, 1.0)).xyz;
        vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
        vP = at;
        gl_Position = projectionMatrix * viewMatrix * vec4(at + (right * position.x + vec3(0.0, position.y, 0.0)) * aAt.w, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      varying vec2 vUv; varying float vOn, vSeed; varying vec3 vP;
      ${AIR}
      void main() {
        float t = uTime * 1.7 + vSeed * 40.0;
        vec2 p = vUv * 4.2; p.y += 0.75;
        float lick = texture2D(uNoise, vec2(vSeed, t * 0.11)).r - 0.5;
        p.x += lick * 0.9 * max(p.y, 0.0) * max(p.y, 0.0) * 0.5;
        float w = 0.001 + 0.42 * sqrt(max(0.0, p.y + 0.2)) * (1.0 - smoothstep(0.2, 1.75 + lick * 0.6, p.y));
        float body = smoothstep(w, w * 0.3, abs(p.x)) * step(-0.2, p.y) * step(0.004, w);
        float halo = exp(-dot(vUv, vUv) * 9.0) * 0.14 + exp(-dot(vUv, vUv) * 3.0) * 0.03;
        vec3 c = mix(vec3(1.0, 0.3, 0.05), vec3(1.0, 0.78, 0.42), smoothstep(w, 0.0, abs(p.x))) * body * 2.6 + vec3(1.0, 0.42, 0.12) * halo;
        c *= vOn * (0.92 + lick * 0.3) * smoothstep(1.0, 0.75, length(vUv));
        float haze = exp(-length(vP - cameraPosition) * uAir * 1.4);
        gl_FragColor = vec4(c * haze, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  mesh.lit = own.uLit;
  return mesh;
}

/** Lantern paper with a photograph on it, lit by the candle inside. */
export function paper() {
  const own = { uPhoto: { value: null }, uCell: { value: new THREE.Vector4(0, 0, 1, 1) }, uOpen: { value: 0 }, uHover: { value: 0 }, uSeed: { value: 0 }, uDusk: { value: 1 } };
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, ...own },
    side: THREE.DoubleSide,
    vertexShader: "varying vec2 vUv; varying vec3 vP; void main() { vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }",
    fragmentShader: /* glsl */ `
      varying vec2 vUv; varying vec3 vP; uniform sampler2D uPhoto; uniform vec4 uCell; uniform float uOpen, uHover, uSeed, uDusk;
      ${AIR}
      void main() {
        vec2 u = gl_FrontFacing ? vUv : vec2(1.0 - vUv.x, vUv.y);
        vec3 photo = texture2D(uPhoto, uCell.xy + u * uCell.zw).rgb;
        vec2 c = (vUv - vec2(0.5, 0.2)) * vec2(1.0, 1.15);
        float flick = 0.94 + 0.12 * (texture2D(uNoise, vec2(uSeed, uTime * 0.13)).r - 0.5);
        float glow = (0.35 + 1.9 * exp(-dot(c, c) * 4.5)) * flick * (1.0 + 0.45 * uHover);
        float fibre = 0.9 + 0.2 * texture2D(uNoise, vUv * vec2(1.7, 0.8) + uSeed).b;
        vec3 lit = (photo * 1.1 + 0.075) * vec3(1.0, 0.7, 0.4) * glow * fibre * 1.5;
        vec3 shown = mix(lit, photo * (0.94 + 0.1 * exp(-dot(c, c) * 3.0)), uOpen);
        gl_FragColor = vec4(mix(throughAir(shown, vP), shown, uOpen), 1.0);
      }`,
  });
  return Object.assign(m, own);
}
