// Takes the picture: solid things, then water and fire over them, then mist with the light
// caught in it, bloom, and a film print. Everything up to the print is linear and unclamped.
import * as THREE from "three";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { FIRE, lite, SOLID, U, UNMIRRORED, WATER } from "./materials.js";

const VERTEX = "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
const pass = (uniforms, fragmentShader, more = {}) =>
  new FullScreenQuad(new THREE.ShaderMaterial({ uniforms, vertexShader: VERTEX, fragmentShader: "varying vec2 vUv;\n" + fragmentShader, depthTest: false, depthWrite: false, ...more }));
// Averages the texels round a point that lie at its own depth, so mist never smears over an edge.
const NEAR = /* glsl */ `
vec4 near(sampler2D map, sampler2D depth, vec2 px, int reach) {
  float here = 1.0 / (1.000001 - texture2D(depth, vUv).r), all = 1e-4;
  vec2 base = (floor(vUv / px - float(2 - reach) * 0.5) + 0.5) * px;
  vec4 sum = texture2D(map, vUv) * all;
  for (int y = 1 - reach; y < 2; y++) for (int x = 1 - reach; x < 2; x++) {
    vec2 at = base + vec2(x, y) * px, off = (at - vUv) / px;
    float w = exp(-dot(off, off) * 0.9) / (0.02 + abs(1.0 - 1.0 / (1.000001 - texture2D(depth, at).r) / here));
    sum += texture2D(map, at) * w; all += w;
  }
  return sum / all;
}`;
const buffer = () => new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, depthBuffer: false });
const slot = (value = null) => ({ value });

export class Lens {
  constructor(renderer) {
    this.renderer = renderer;
    renderer.autoClear = false;
    renderer.shadowMap.autoUpdate = false;
    // WebGL resolves this into its textures after each render, so the water can read the picture it is being added to.
    this.film = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: lite ? 2 : 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType) });
    const film = slot(this.film.texture), depth = slot(this.film.depthTexture);

    this.haze = buffer();
    this.shafts = pass(
      { ...U, uDepth: depth, uUndo: slot(new THREE.Matrix4()), uEye: slot(new THREE.Vector3()), uShadow: slot(), uShadowMatrix: slot(new THREE.Matrix4()) },
      /* glsl */ `
      uniform sampler2D uDepth, uNoise; uniform highp sampler2D uShadow; uniform mat4 uUndo, uShadowMatrix;
      uniform vec3 uEye, uSun, uSunLight; uniform float uTime, uMist, uAir, uMistTop;
      const int STEPS = ${lite ? 9 : 22};
      void main() {
        vec4 far4 = uUndo * vec4(vec3(vUv, texture2D(uDepth, vUv).r) * 2.0 - 1.0, 1.0);
        vec3 ray = far4.xyz / far4.w - uEye;
        float reach = min(length(ray), 62.0);
        ray = normalize(ray);
        float at = fract(52.9829189 * fract(dot(gl_FragCoord.xy + 5.588238 * floor(fract(uTime * 0.7) * 24.0), vec2(0.06711056, 0.00583715))));
        float stride = reach / float(STEPS), light = 0.0, left = 1.0;
        for (int i = 0; i < STEPS; i++) {
          vec3 p = uEye + ray * stride * (float(i) + at);
          // Mist with a body: two sheets of noise sliding past each other, thinning with height.
          float drift = texture2D(uNoise, p.xz * 0.021 + p.y * vec2(0.05, 0.027) + uTime * vec2(0.0045, 0.0017)).r + texture2D(uNoise, p.xz * 0.057 - p.y * vec2(0.03, 0.06) - uTime * vec2(0.0032, 0.006)).g;
          float thick = uAir * 0.8 + uMist * exp(-max(p.y, 0.0) / uMistTop) * smoothstep(0.75, 1.35, drift) * 1.5;
          vec4 s = uShadowMatrix * vec4(p, 1.0);
          float lit = all(greaterThan(s.xyz, vec3(0.0))) && all(lessThan(s.xyz, vec3(1.0))) ? step(s.z - 0.002, texture2D(uShadow, s.xy).r) : 1.0;
          float gone = exp(-thick * stride);
          light += left * (1.0 - gone) * lit;
          left *= gone;
        }
        float c = dot(ray, uSun);
        float scatter = 0.03 + 0.085 * (1.0 - 0.52) / pow(1.52 - 1.44 * c, 1.5);
        gl_FragColor = vec4(uSunLight * light * scatter, mix(1.0, left, 0.25));
      }`,
    );

    this.calm = buffer();
    this.settle = pass({ uFrom: slot(this.haze.texture), uDepth: depth, uPx: slot(new THREE.Vector2()) }, `uniform sampler2D uFrom, uDepth; uniform vec2 uPx; ${NEAR} void main() { gl_FragColor = near(uFrom, uDepth, uPx, 2); }`);

    // Bloom: halve the picture a few times, then add the halves back up through a soft filter.
    this.halves = Array.from({ length: lite ? 5 : 6 }, buffer);
    const px = slot(new THREE.Vector2());
    this.down = pass(
      { uFrom: slot(), uPx: px, uFirst: slot(0) },
      /* glsl */ `
      uniform sampler2D uFrom; uniform vec2 uPx; uniform float uFirst;
      vec3 s(float x, float y) { vec3 c = texture2D(uFrom, vUv + vec2(x, y) * uPx).rgb; return uFirst > 0.5 ? min(c, 12.0) / (1.0 + 0.12 * max(c.r, max(c.g, c.b))) : c; }
      void main() {
        vec3 c = s(0.0, 0.0) * 0.125 + (s(-1.0, -1.0) + s(1.0, -1.0) + s(-1.0, 1.0) + s(1.0, 1.0)) * 0.125;
        c += (s(-2.0, 0.0) + s(2.0, 0.0) + s(0.0, -2.0) + s(0.0, 2.0)) * 0.0625 + (s(-2.0, -2.0) + s(2.0, -2.0) + s(-2.0, 2.0) + s(2.0, 2.0)) * 0.03125;
        gl_FragColor = vec4(c, 1.0);
      }`,
    );
    this.up = pass(
      { uFrom: slot(), uPx: px },
      /* glsl */ `
      uniform sampler2D uFrom; uniform vec2 uPx;
      vec3 s(float x, float y) { return texture2D(uFrom, vUv + vec2(x, y) * uPx).rgb; }
      void main() { gl_FragColor = vec4((s(0.0, 0.0) * 4.0 + (s(-1.0, 0.0) + s(1.0, 0.0) + s(0.0, -1.0) + s(0.0, 1.0)) * 2.0 + s(-1.0, -1.0) + s(1.0, -1.0) + s(-1.0, 1.0) + s(1.0, 1.0)) / 16.0, 0.62); }`,
      { transparent: true },
    );

    this.print = pass(
      { uFilm: film, uHaze: slot(this.calm.texture), uBloom: slot(this.halves[0].texture), uHazePx: slot(new THREE.Vector2()), uTime: U.uTime, uBank: slot(new THREE.Vector4()), uBankColor: slot(new THREE.Color()), uExposure: slot(1.5), uDepth: depth },
      /* glsl */ `
      uniform sampler2D uFilm, uHaze, uBloom, uDepth; uniform float uTime, uExposure; uniform vec4 uBank; uniform vec3 uBankColor; uniform vec2 uHazePx;
      ${NEAR}
      // ACES, in Stephen Hill's fit: bright colours burn towards white instead of clipping.
      vec3 aces(vec3 c) {
        c = mat3(0.59719, 0.076, 0.0284, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777) * c;
        c = (c * (c + 0.0245786) - 0.000090537) / (c * (0.983729 * c + 0.432951) + 0.238081);
        return clamp(mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602) * c, 0.0, 1.0);
      }
      void main() {
        vec3 c = texture2D(uFilm, vUv).rgb;
        vec4 haze = near(uHaze, uDepth, uHazePx, 1);
        c = c * haze.a + haze.rgb;
        c = mix(c, texture2D(uBloom, vUv).rgb, 0.075);
        // A bank of mist gathers behind the words.
        float bank = uBank.x * smoothstep(0.56, 0.02, vUv.x) + uBank.y * smoothstep(0.66, 0.2, vUv.y) + uBank.z * smoothstep(0.8, 0.95, vUv.y) * smoothstep(uBank.w, uBank.w + 0.3, vUv.x);
        c = mix(c, uBankColor, min(bank, 0.88));
        vec2 q = vUv - 0.5;
        c *= 1.0 - dot(q, q) * 0.42;
        c = aces(c * uExposure);
        c = mix(12.92 * c, 1.055 * pow(max(c, 1e-5), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float l = dot(c, vec3(0.3, 0.59, 0.11));
        c = mix(vec3(l), c, 1.08) + (1.0 - l) * (1.0 - l) * vec3(-0.004, 0.004, 0.012) + l * l * vec3(0.012, 0.004, -0.01);
        float g = fract(sin(dot(gl_FragCoord.xy + fract(uTime) * 61.0, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
        gl_FragColor = vec4(c + g * 0.022, 1.0);
      }`,
    );
  }

  resize(w, h) {
    this.film.setSize(w, h);
    const hw = Math.ceil(w / 3), hh = Math.ceil(h / 3);
    for (const b of [this.haze, this.calm]) b.setSize(hw, hh);
    for (const u of [this.settle.material.uniforms.uPx, this.print.material.uniforms.uHazePx]) u.value.set(1 / hw, 1 / hh);
    this.halves.forEach((b, i) => b.setSize(Math.max(2, w >> (i + 1)), Math.max(2, h >> (i + 1))));
  }

  draw(quad, to, clear = true) {
    this.renderer.setRenderTarget(to);
    if (clear) this.renderer.clear();
    quad.render(this.renderer);
  }

  take(scene, camera, water, sun) {
    const { renderer, film, shafts, down, up, halves } = this;
    renderer.shadowMap.needsUpdate = true; // once a frame, by whichever render comes first
    water.reflect(renderer, scene, camera);
    water.own.uScene.value = film.texture;
    water.own.uSceneDepth.value = film.depthTexture;
    water.own.uSize.value.set(film.width, film.height);
    water.own.uPixel.value = (2 * Math.tan((camera.fov * Math.PI) / 360)) / film.height;
    renderer.setRenderTarget(film);
    renderer.clear();
    camera.layers.set(SOLID);
    camera.layers.enable(UNMIRRORED);
    renderer.render(scene, camera);
    camera.layers.set(WATER);
    camera.layers.enable(FIRE);
    renderer.render(scene, camera);

    const s = shafts.material.uniforms;
    s.uUndo.value.copy(water.own.uSceneUndo.value);
    s.uEye.value.copy(camera.position);
    s.uShadow.value = sun.shadow.map.depthTexture;
    s.uShadowMatrix.value.copy(sun.shadow.matrix);
    this.draw(shafts, this.haze);
    this.draw(this.settle, this.calm);

    halves.forEach((to, i) => {
      const from = i ? halves[i - 1] : film, u = down.material.uniforms;
      u.uFrom.value = from.texture;
      u.uFirst.value = i ? 0 : 1;
      u.uPx.value.set(1 / from.width, 1 / from.height);
      this.draw(down, to);
    });
    for (let i = halves.length - 1; i > 0; i--) {
      const u = up.material.uniforms;
      u.uFrom.value = halves[i].texture;
      u.uPx.value.set(1 / halves[i].width, 1 / halves[i].height);
      this.draw(up, halves[i - 1], false);
    }
    this.draw(this.print, null);
  }
}
