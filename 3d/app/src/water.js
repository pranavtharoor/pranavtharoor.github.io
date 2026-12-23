// The lake: what is above it, mirrored; what is below it, refracted and lost in the murk.
import * as THREE from "three";
import causticsUrl from "./assets/caustics.webp";
import waterNormalUrl from "./assets/water-normal.webp";
import { AIR, FIRE, lite, RIPPLES, SOLID, tile, U, WATER } from "./materials.js";

export class Water extends THREE.Mesh {
  constructor() {
    const own = {
      uMirror: { value: null }, uMirrorDepth: { value: null }, uMirrorMatrix: { value: new THREE.Matrix4() }, uMirrorUndo: { value: new THREE.Matrix4() }, uMirrorEye: { value: new THREE.Vector3() }, uMirrorSize: { value: 1 },
      uScene: { value: null }, uSceneDepth: { value: null }, uSceneUndo: { value: new THREE.Matrix4() }, uSize: { value: new THREE.Vector2(1, 1) }, uPixel: { value: 0.001 },
      uWaves: { value: tile(waterNormalUrl) }, uCaustics: { value: tile(causticsUrl) },
    };
    super(
      new THREE.PlaneGeometry(3600, 3600).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        uniforms: { ...U, ...own },
        vertexShader: "varying vec3 vP; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }",
        fragmentShader: /* glsl */ `
          varying vec3 vP;
          uniform sampler2D uMirror, uMirrorDepth, uScene, uSceneDepth, uWaves, uCaustics;
          uniform mat4 uMirrorMatrix, uMirrorUndo, uSceneUndo;
          uniform vec3 uDeep, uSkyLight, uMirrorEye; uniform float uStars; uniform vec4 uRipples[${RIPPLES}]; uniform vec2 uSize; uniform float uPixel, uMirrorSize;
          ${AIR}
          vec3 unproject(mat4 undo, vec2 uv, float depth) { vec4 p = undo * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0); return p.xyz / p.w; }
          vec2 wave(vec2 uv) { return texture2D(uWaves, uv).xy - 0.5; }
          void main() {
            vec3 v = cameraPosition - vP; float d = length(v); v /= d;
            // --- the surface, as slopes. Waves too small for a pixel stop bending the mirror and start blurring it.
            float px = d * uPixel / max(v.y, 0.02), blur = 0.0;
            float wind = smoothstep(0.38, 0.8, texture2D(uNoise, vP.xz * 0.006 + uTime * vec2(0.002, 0.001)).g);
            vec2 warp = vec2(texture2D(uNoise, vP.xz * 0.013).r, texture2D(uNoise, vP.zx * 0.013).g) * 0.35;
            vec2 n = vec2(0.0);
            float amp, keep;
            amp = 0.028; keep = 1.0 / (1.0 + px * px * 0.1); n += wave(vP.xz * 0.021 + warp + uTime * vec2(0.0033, 0.0024)) * amp * keep; blur += amp * amp * (1.0 - keep);
            amp = 0.034 + 0.03 * wind; keep = 1.0 / (1.0 + px * px * 0.7); n += wave(vP.xz * 0.062 + warp - uTime * vec2(0.005, -0.0065)) * amp * keep; blur += amp * amp * (1.0 - keep);
            amp = 0.02 + 0.07 * wind; keep = 1.0 / (1.0 + px * px * 5.0); n += wave(vP.zx * 0.19 + uTime * vec2(-0.011, 0.009)) * amp * keep; blur += amp * amp * (1.0 - keep);
            amp = 0.012 + 0.09 * wind; keep = 1.0 / (1.0 + px * px * 45.0); n += wave(vP.xz * 0.61 + uTime * vec2(0.022, -0.017)) * amp * keep; blur += amp * amp * (1.0 - keep);
            if (d < 70.0) for (int i = 0; i < ${RIPPLES}; i++) {
              vec4 r = uRipples[i]; float age = uTime - r.z;
              if (age > 9.0) continue;
              vec2 o = vP.xz - r.xy; float l = length(o) + 1e-3, e = l - age * 0.95, w = 0.16 + age * 0.13;
              n += o / l * sin(e * 11.0 / (1.0 + age * 0.35)) * exp(-e * e / (w * w)) * r.w * exp(-age * 0.55) / (0.6 + l * 0.3);
            }
            blur = blur * 0.05 + 0.000004; // variance of the slopes left out above
            vec3 N = normalize(vec3(n.x, 1.0, n.y));

            // --- below
            vec2 here = gl_FragCoord.xy / uSize;
            vec3 floor_ = unproject(uSceneUndo, here, texture2D(uSceneDepth, here).r);
            // A pixel shared with something standing in front has no bed of its own; call it deep.
            if (floor_.y > 0.0) floor_ = vP - v * 9.0;
            float straight = -floor_.y;
            vec2 bent = here + n * vec2(0.5, 0.9) * min(straight, 0.5) * min(1.0, 6.0 / d);
            vec3 bed = unproject(uSceneUndo, bent, texture2D(uSceneDepth, bent).r);
            if (bed.y > 0.0) { bent = here; bed = floor_; }
            float under = max(0.0, -bed.y);
            vec3 lost = exp(-vec3(2.3, 1.35, 1.75) * min(under * 2.3, distance(bed, vP)));
            vec2 c = bed.xz * 0.4;
            float net = min(texture2D(uCaustics, c + uTime * vec2(0.017, 0.012)).r, texture2D(uCaustics, c * 1.31 - uTime * vec2(0.014, 0.019)).r);
            vec3 body = uDeep * (0.5 + 0.35 * uSkyLight + 0.12 * uSunLight * max(uSun.y + 0.15, 0.0));
            vec3 below = mix(throughAir(body, vP), texture2D(uScene, bent).rgb * (0.7 + 2.6 * net * net * min(uSun.y * 3.0, 1.0)), lost);

            // --- above
            vec3 R = reflect(-v, N);
            R.y = abs(R.y) + 0.004;
            vec4 m = uMirrorMatrix * vec4(vP, 1.0);
            vec2 flat_ = m.xy / m.w;
            // How far off the reflected thing is decides how far a ripple can throw it.
            float far_ = clamp(distance(unproject(uMirrorUndo, flat_, texture2D(uMirrorDepth, flat_).r), uMirrorEye) - d, 0.12, 160.0);
            m = uMirrorMatrix * vec4(vP + R * far_, 1.0);
            vec2 uv = mix(flat_, m.xy / m.w, step(0.0, m.w));
            float spread = min(sqrt(blur) * 2.6 * far_ / (far_ + d), 0.12), lod = max(0.0, log2(spread * uMirrorSize * ${lite ? "0.45" : "0.28"} + 0.6));
            vec3 above = textureLod(uMirror, uv, lod).rgb * ${lite ? "0.4" : "0.28"};
            above += (textureLod(uMirror, uv + vec2(0.0, spread * 0.6), lod).rgb + textureLod(uMirror, uv - vec2(0.0, spread * 0.6), lod).rgb) * ${lite ? "0.3" : "0.22"};
            ${lite ? "" : "above += (textureLod(uMirror, uv + vec2(spread * 0.12, spread * 1.35), lod).rgb + textureLod(uMirror, uv - vec2(spread * 0.12, spread * 1.35), lod).rgb) * 0.14;"}

            float facing = max(dot(N, v), 0.0);
            facing = sqrt(facing * facing + blur * 1.6);
            float mirror = 0.02 + 0.98 * pow(1.0 - min(facing, 1.0), 5.0);
            mirror *= smoothstep(0.0, 0.035, straight); // a soft edge where stone goes in
            vec3 color = mix(below, above * vec3(0.96, 0.98, 0.97), mirror);

            // --- the sun's path: each glint is a facet that happens to face it, where the sky behind it is clear
            vec3 h = normalize(v + uSun); h.y = max(h.y, 0.02); // the sun may be below the horizon
            vec2 miss = h.xz / h.y - N.xz / N.y;
            float rough = min(blur, 0.0004) + 0.00022 + 0.0003 * wind;
            float facets = exp(-dot(miss, miss) / (2.0 * rough)) / (6.2832 * rough * pow(h.y, 4.0));
            vec4 sunAt = uMirrorMatrix * vec4(vP + uSun * 900.0, 1.0);
            vec2 su = sunAt.xy / sunAt.w;
            float clear = sunAt.w > 0.0 && su.x > 0.0 && su.x < 1.0 && su.y > 0.0 && su.y < 1.0 ? 1.0 - textureLod(uMirror, su, 1.5).a : 0.6;
            float fresnel = 0.02 + 0.98 * pow(1.0 - max(dot(h, v), 0.0), 5.0);
            color += uSunLight * mix(0.3, 1.0, clear) * min(facets * fresnel / (4.0 * max(facing, 0.06)), mix(7.0, 1.6, uStars)) * exp(-d * (uAir + uMist * 0.5));
            gl_FragColor = vec4(max(color, 0.0), 1.0);
          }`,
      }),
    );
    this.own = own;
    this.frustumCulled = false;
    this.layers.set(WATER);
    this.eye = new THREE.PerspectiveCamera();
    this.eye.layers.set(SOLID);
    this.eye.layers.enable(FIRE);
    this.target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType) });
    own.uMirror.value = this.target.texture;
    own.uMirrorDepth.value = this.target.depthTexture;
    this.next = 0;
  }

  resize(w, h) {
    this.target.setSize(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)));
    this.own.uMirrorSize.value = h;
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
    const own = this.own, all = new THREE.Matrix4().multiplyMatrices(eye.projectionMatrix, eye.matrixWorldInverse);
    own.uMirrorUndo.value.copy(all).invert();
    own.uMirrorEye.value.copy(eye.position);
    own.uMirrorMatrix.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(all);
    own.uSceneUndo.value.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).invert();
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(scene, eye);
  }
}
