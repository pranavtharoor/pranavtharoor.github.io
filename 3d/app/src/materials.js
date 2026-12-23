import * as THREE from "three";
import canopyUrl from "./assets/canopy.webp";
import causticsUrl from "./assets/caustics.webp";
import cloudsUrl from "./assets/clouds.webp";
import noiseUrl from "./assets/noise.webp";
import stoneUrl from "./assets/stone-color.webp";
import stoneNormalUrl from "./assets/stone-normal.webp";

// Phones get the same scene through simpler shaders, smaller buffers and lighter models.
export const lite = matchMedia("(pointer: coarse)").matches || innerWidth < 700;

// Layers. The mirror sees SOLID and FIRE. Water and fire are drawn second, over a finished picture of the rest.
export const SOLID = 0, UNMIRRORED = 1, TOUCH = 2, WATER = 3, FIRE = 4;

export const textures = new THREE.TextureLoader();
export function tile(url, srgb) {
  const t = textures.load(url);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = lite ? 4 : 8;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// One set of uniforms, shared by every material, is what keeps the air and light consistent.
export const RIPPLES = 10;
// The sun's shadow map: metres across, metres deep.
export const SPAN = 34, REACH = 130;
const col = () => ({ value: new THREE.Color() });
export const U = {
  uTime: { value: 0 },
  uNoise: { value: tile(noiseUrl) },
  uSun: { value: new THREE.Vector3(0, 1, 0) },
  uSunLight: col(),
  uZenith: col(),
  uHorizon: col(),
  uGlow: col(),
  uSkyLight: col(), // light arriving from the whole sky, and back up from the ground
  uGround: col(),
  uDeep: col(),
  uAir: { value: 0 },
  uMist: { value: 0 },
  uMistTop: { value: 2 },
  uStars: { value: 0 },
  uCloud: { value: 0 },
  uSway: { value: 1 },
  uRipples: { value: Array.from({ length: RIPPLES }, () => new THREE.Vector4(0, 0, -99, 0)) },
};

export const AIR = /* glsl */ `
uniform vec3 uSun, uSunLight, uZenith, uHorizon, uGlow;
uniform float uTime, uAir, uMist, uMistTop;
uniform sampler2D uNoise;
// \`soft\` blurs the sun's glow, for surfaces too rough to mirror it.
vec3 skyColor(vec3 d, float soft) {
  float h = max(d.y, 0.0);
  vec3 c = mix(uHorizon, uZenith, 1.0 - exp(-h * 3.4));
  float s = max(dot(d, uSun), 0.0);
  float flat_ = max(dot(normalize(d.xz + 1e-4), normalize(uSun.xz + 1e-4)), 0.0);
  float tight = 1.0 - soft;
  return c + uGlow * (pow(flat_, 5.0) * exp(-h * 6.5) * 0.55 + pow(s, mix(24.0, 6.0, soft)) * mix(0.55, 0.3, soft) + pow(s, 260.0) * 1.4 * tight * tight);
}
vec3 skyColor(vec3 d) { return skyColor(d, 0.0); }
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

// Every built-in three.js material picks this up through its fog chunks...
THREE.ShaderChunk.fog_pars_vertex = "varying vec3 vAirPos;";
THREE.ShaderChunk.fog_vertex = "vAirPos = cameraPosition + mvPosition.xyz * mat3(viewMatrix);";
THREE.ShaderChunk.fog_pars_fragment = "varying vec3 vAirPos;" + AIR;
THREE.ShaderChunk.fog_fragment = "gl_FragColor.rgb = throughAir(max(gl_FragColor.rgb, 0.0), vAirPos);";
// ...is lit by the same sky it stands under (below the horizon, by the sky's reflection in dark water)...
THREE.ShaderChunk.lights_fragment_maps += /* glsl */ `
{
  vec3 n_ = inverseTransformDirection(geometryNormal, viewMatrix), r_ = reflect(normalize(vAirPos - cameraPosition), n_);
  float a_ = material.roughness;
  r_ = normalize(mix(r_, n_, a_ * a_));
  radiance += skyColor(vec3(r_.x, abs(r_.y), r_.z), sqrt(a_)) * mix(0.35, 1.0, smoothstep(-0.25, 0.2, r_.y));
  float side_ = dot(n_, normalize(vec3(uSun.x, 0.25, uSun.z))) * 0.5 + 0.5;
  irradiance += uGlow * side_ * side_ * 0.8;
}`;
// ...and takes shadows that are sharp where things touch and soften with distance.
const shadows = THREE.ShaderChunk.shadowmap_pars_fragment;
const start = shadows.lastIndexOf("float getShadow( sampler2D shadowMap"), end = shadows.indexOf("}", shadows.indexOf("return mix( 1.0, shadow, shadowIntensity );", start)) + 1;
if (start < 0 || end < start) throw new Error("three.js moved its shadow code");
THREE.ShaderChunk.shadowmap_pars_fragment =
  shadows.slice(0, start) +
  /* glsl */ `float getShadow(sampler2D map, vec2 size, float intensity, float bias, float radius, vec4 at) {
    vec3 p = at.xyz / at.w;
    vec2 edge = smoothstep(vec2(0.0), vec2(0.06), p.xy) * smoothstep(vec2(1.0), vec2(0.94), p.xy);
    if (edge.x * edge.y == 0.0 || p.z > 1.0) return 1.0;
    float z = p.z + bias, turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 6.2832;
    const int LOOK = ${lite ? 5 : 10}, TAPS = ${lite ? 8 : 18};
    float gap = 0.0, found = 0.0;
    for (int i = 0; i < LOOK; i++) {
      float r = float(i) / float(LOOK), a = float(i) * 2.39996 + turn; // densest at the centre, so thin contacts are found
      float b = textureLod(map, p.xy + vec2(cos(a), sin(a)) * r * 0.017, 0.0).r;
      if (b < z) { gap += z - b; found += 1.0; }
    }
    if (found == 0.0) return 1.0;
    // The map is ${SPAN} m across and ${REACH} m deep; the sun, seen through haze, is about 4 degrees wide.
    float wide = clamp(gap / found * ${(REACH / SPAN).toFixed(2)} * 0.07, 1.1 / size.x, 0.017), lit = 0.0;
    for (int i = 0; i < TAPS; i++) {
      float r = sqrt((float(i) + 0.5) / float(TAPS)), a = float(i) * 2.39996 + turn;
      lit += step(z, textureLod(map, p.xy + vec2(cos(a), sin(a)) * r * wide, 0.0).r);
    }
    return mix(1.0, mix(1.0, smoothstep(0.08, 0.94, lit / float(TAPS)), edge.x * edge.y), intensity);
  }` +
  shadows.slice(end);

function patch(material, edit = () => {}) {
  material.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, U);
    edit(s);
  };
  material.customProgramCacheKey = () => edit.toString();
  return material;
}
const WORLD_VERTEX = (s) =>
  (s.vertexShader = s.vertexShader
    .replace("#include <common>", "#include <common>\nvarying vec3 vWp, vWn;")
    .replace("#include <project_vertex>", `#include <project_vertex>
      #ifdef USE_INSTANCING
        vWp = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz; vWn = mat3(modelMatrix) * mat3(instanceMatrix) * objectNormal;
      #else
        vWp = (modelMatrix * vec4(transformed, 1.0)).xyz; vWn = mat3(modelMatrix) * objectNormal;
      #endif`));
const caustics = { value: tile(causticsUrl) };

const stoneMaps = { uStone: { value: tile(stoneUrl, true) }, uStoneN: { value: tile(stoneNormalUrl) } };

/** Granite. `lit` is the height up to which baked lamplight is burning; `lamp` how strong it looks against the day. */
export function stone(lamp = 1) {
  const own = { uLit: { value: -10 }, uLamp: { value: lamp } };
  const m = patch(new THREE.MeshStandardMaterial({ vertexColors: true }), (s) => {
    Object.assign(s.uniforms, stoneMaps, own, { uCaustics: caustics });
    WORLD_VERTEX(s);
    s.fragmentShader = s.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vWp, vWn; uniform sampler2D uStone, uStoneN, uCaustics; uniform float uLit, uLamp; uniform vec3 uSkyLight;")
      .replace(
        "#include <color_fragment>",
        /* glsl */ `
        vec3 tone = clamp(vColor.rgb, 0.0, 1.0); // colours run past their ends on triangles smaller than a pixel
        vec3 wn = normalize(vWn);
        // Texture from three sides. The face's own direction has a say too, or thinned triangles with borrowed normals smear.
        vec3 tw = pow(abs(wn), vec3(6.0)) * (abs(normalize(cross(dFdx(vWp), dFdy(vWp)))) + 0.001); tw /= tw.x + tw.y + tw.z;
        float which = tone.b, letter = step(0.96, which), eye = length(vViewPosition);
        vec3 q = vWp * 0.4 + floor(which * 40.0) * 0.37;
        vec3 alb = texture2D(uStone, q.zy).rgb * tw.x + texture2D(uStone, q.xz).rgb * tw.y + texture2D(uStone, q.xy).rgb * tw.z;
        vec3 nx = texture2D(uStoneN, q.zy).xyz, ny = texture2D(uStoneN, q.xz).xyz, nz = texture2D(uStoneN, q.xy).xyz;
        float cavity = nx.z * tw.x + ny.z * tw.y + nz.z * tw.z;
        vec3 bump = vec3(0.0, nx.y - 0.5, nx.x - 0.5) * tw.x + vec3(ny.x - 0.5, 0.0, ny.y - 0.5) * tw.y + vec3(nz.xy - 0.5, 0.0) * tw.z;
        ${lite ? "" : /* glsl */ `
        if (eye < 22.0) {
          // Up close, the same stone again at a finer scale.
          vec3 f = q * 3.7 + 0.31;
          vec3 fx = texture2D(uStoneN, f.zy).xyz, fy = texture2D(uStoneN, f.xz).xyz, fz = texture2D(uStoneN, f.xy).xyz;
          float k = 1.0 - smoothstep(9.0, 22.0, eye);
          bump += (vec3(0.0, fx.y - 0.5, fx.x - 0.5) * tw.x + vec3(fy.x - 0.5, 0.0, fy.y - 0.5) * tw.y + vec3(fz.xy - 0.5, 0.0) * tw.z) * 0.55 * k;
          cavity *= 1.0 + (fx.z * tw.x + fy.z * tw.y + fz.z * tw.z - 0.62) * 0.7 * k;
        }`}
        // Blocks came from different beds of the quarry.
        alb *= mix(vec3(0.74, 0.72, 0.7), vec3(1.16, 1.1, 1.03), fract(which * 17.3));
        float patchy = texture2D(uNoise, (vWp.xz + vWp.yy * 0.7) * 0.09).g, broad = texture2D(uNoise, (vWp.xz + vWp.yx) * 0.021).r;
        alb *= mix(vec3(0.8, 0.78, 0.74), vec3(1.12, 1.08, 1.0), broad);
        // Rain runs dark down the walls; moss keeps to ledges, joints and damp.
        float streak = texture2D(uNoise, vec2((vWp.x + vWp.z) * 0.5, vWp.y * 0.045)).b;
        alb *= 1.0 - 0.6 * smoothstep(0.46, 0.8, streak) * (1.0 - tw.y);
        float moss = smoothstep(0.46, 0.74, patchy + (1.0 - tone.r) * 0.35 + (0.6 - cavity) * 0.5 - vWp.y * 0.012) * smoothstep(-0.25, 0.7, wn.y + bump.y);
        alb = mix(alb, mix(vec3(0.045, 0.06, 0.016), vec3(0.13, 0.15, 0.045), cavity) * (0.6 + patchy), moss * 0.85 * (1.0 - letter));
        // The tide line: soaked at the bottom, a dark skin of algae, then a pale rim where it dries.
        float tide = vWp.y - 0.16 * patchy + 0.05 * sin(uTime * 0.5 + (vWp.x + vWp.z) * 1.7) * step(vWp.y, 0.5);
        float wet = 1.0 - smoothstep(0.05, 0.3, tide), rim = smoothstep(0.24, 0.34, tide) * (1.0 - smoothstep(0.36, 0.62, tide));
        alb = mix(alb, alb * vec3(0.26, 0.3, 0.24), wet) * (1.0 + 0.28 * rim * (1.0 - moss));
        alb = mix(alb, vec3(1.0, 0.68, 0.27) * (0.55 + 0.45 * cavity) * (0.8 + 0.4 * patchy), letter * smoothstep(0.02, 0.22, cavity + patchy * 0.4)); // worn gold leaf
        diffuseColor.rgb = alb;`,
      )
      .replace("#include <roughnessmap_fragment>", "float roughnessFactor = mix(mix(mix(1.0, 0.7, cavity * (1.0 - moss)), 0.13, wet * 0.9), 0.36, letter);")
      .replace("#include <metalnessmap_fragment>", "float metalnessFactor = letter * 0.45;")
      .replace(
        "#include <normal_fragment_maps>",
        "normal = normalize((viewMatrix * vec4(normalize(wn + bump * 1.25 * (1.0 - 0.45 * wet) * (1.0 - 0.6 * letter) / (1.0 + eye * 0.03)), 0.0)).xyz);",
      )
      .replace(
        "#include <emissivemap_fragment>",
        /* glsl */ `
        float burning = smoothstep(uLit + 0.9, uLit - 0.9, vWp.y);
        float flick = 0.86 + 0.28 * texture2D(uNoise, vec2(uTime * 0.21, vWp.y * 0.05)).r;
        totalEmissiveRadiance += alb * (0.6 + 0.6 * cavity) * vec3(1.0, 0.44, 0.13) * pow(tone.g, 1.35) * 3.4 * burning * flick * uLamp / (1.0 + 3.5 * uSkyLight.g);
        // Sunlight thrown back up off the ripples.
        vec3 up = vec3(uSun.x, -uSun.y, uSun.z);
        float face = max(dot(wn, up) + 0.15, 0.0) * exp(-max(vWp.y, 0.0) * 0.42) * tone.r * tone.r;
        if (face > 0.01) {
          vec2 c = vWp.xz * 0.34 + uSun.xz / max(uSun.y, 0.22) * vWp.y * 0.34;
          float net = min(texture2D(uCaustics, c + uTime * vec2(0.021, 0.013)).r, texture2D(uCaustics, c * 1.27 - uTime * vec2(0.017, 0.022)).r);
          totalEmissiveRadiance += alb * uSunLight * net * net * face * 1.1;
        }`,
      )
      .replace("#include <aomap_fragment>", "float shade = tone.r * tone.r * smoothstep(-0.5, 0.7, cavity); reflectedLight.indirectDiffuse *= shade; reflectedLight.indirectSpecular *= shade; reflectedLight.directDiffuse *= mix(0.5, 1.0, tone.r);");
  });
  return Object.assign(m, own);
}

const canopy = { value: tile(canopyUrl) };

/** Hills and islands. Vertex colour: R bare rock, G occlusion, B tint. */
export const land = () =>
  patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1 }), (s) => {
    Object.assign(s.uniforms, stoneMaps, { uCanopy: canopy });
    WORLD_VERTEX(s);
    s.fragmentShader = s.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vWp, vWn; uniform sampler2D uStone, uStoneN, uCanopy;")
      .replace(
        "#include <color_fragment>",
        /* glsl */ `
        vec3 wn = normalize(vWn);
        float wall = abs(wn.x) > abs(wn.z) ? 1.0 : 0.0;
        vec2 face = mix(vWp.xy, vWp.zy, wall);
        vec3 crown = texture2D(uCanopy, vWp.xz * 0.0093).xyz * 0.6 + texture2D(uCanopy, vWp.zx * 0.021 + 0.4).xyz * 0.4;
        vec3 crag = texture2D(uStoneN, face * vec2(0.021, 0.0105)).xyz * 0.65 + texture2D(uStoneN, face * 0.07).xyz * 0.35;
        float grove = texture2D(uNoise, vWp.xz * 0.0031).g, seep = texture2D(uNoise, vec2((vWp.x + vWp.z) * 0.012, vWp.y * 0.0016)).b;
        float bare = smoothstep(0.32, 0.6, vColor.r + (grove - 0.5) * 0.5 - crown.z * 0.18);
        vec3 forest = mix(vec3(0.022, 0.038, 0.014), vec3(0.1, 0.125, 0.04), crown.z) * mix(vec3(0.8, 0.95, 0.9), vec3(1.25, 1.05, 0.8), grove);
        vec3 rock = texture2D(uStone, face * 0.028).rgb * vec3(0.72, 0.67, 0.62) * (1.0 - 0.62 * smoothstep(0.45, 0.78, seep));
        vec3 alb = mix(forest, rock, bare);
        float mud = 1.0 - smoothstep(0.02, 0.5, vWp.y + (crown.z - 0.5) * 0.4);
        alb = mix(alb, vec3(0.05, 0.04, 0.028), mud);
        diffuseColor.rgb = alb;`,
      )
      .replace("#include <roughnessmap_fragment>", "float roughnessFactor = mix(1.0, 0.45, mud);")
      .replace(
        "#include <normal_fragment_maps>",
        /* glsl */ `
        vec3 lean = mix(vec3(crown.x - 0.5, 0.0, crown.y - 0.5) * 2.6, mix(vec3(crag.x - 0.5, crag.y - 0.5, 0.0), vec3(0.0, crag.y - 0.5, crag.x - 0.5), wall) * 2.0, bare);
        normal = normalize((viewMatrix * vec4(normalize(wn + lean * (1.0 - mud)), 0.0)).xyz);`,
      )
      .replace("#include <aomap_fragment>", "float shade = vColor.g * mix(0.45 + 0.75 * crown.z, 0.5 + 0.7 * crag.z, bare); reflectedLight.indirectDiffuse *= shade; reflectedLight.indirectSpecular *= shade * 0.4; reflectedLight.directDiffuse *= 0.35 + 0.65 * shade;");
  });

/** Painted vertex colours: wood and feathers. */
export const plain = (o = {}) => patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, side: THREE.DoubleSide, ...o }));

/** Bark: lichen-pale in blotches, darker where rain runs. */
export const bark = () =>
  patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95 }), (s) => {
    WORLD_VERTEX(s);
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vWp, vWn;").replace(
      "#include <color_fragment>",
      /* glsl */ `#include <color_fragment>
      vec2 g = vec2((vWp.x + vWp.z) * 0.7, vWp.y * 0.55);
      float crust = texture2D(uNoise, g * 1.1).g, ring = texture2D(uNoise, vec2(g.x * 0.3, g.y * 5.0)).b, pit = texture2D(uNoise, g * 6.0).r;
      diffuseColor.rgb *= (0.55 + 0.75 * pit) * (0.75 + 0.5 * ring);
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.36, 0.38, 0.32) * (0.6 + 0.7 * pit), smoothstep(0.52, 0.66, crust) * 0.75);`,
    );
  });

/** The name. Mist parts for it: it is veiled as if it stood at under half its distance. */
export const lettering = () =>
  patch(new THREE.MeshStandardMaterial({ color: "#18242b", roughness: 0.5 }), (s) => {
    s.fragmentShader = s.fragmentShader.replace("#include <fog_fragment>", "gl_FragColor.rgb = throughAir(max(gl_FragColor.rgb, 0.0), mix(cameraPosition, vAirPos, 0.4));");
  });

/** A few egrets a long way off, flying in a ring round `at`. */
export function egrets(at, radius, count) {
  const g = new THREE.InstancedBufferGeometry();
  // Two bent wings and a sliver of body, seen from too far away to need more.
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([0.16, 0, 0, -0.12, 0, 0, 0.06, 0, 0.42, 0.06, 0, 0.42, -0.12, 0, 0, -0.1, 0, 0.95, 0.16, 0, 0, 0.06, 0, -0.42, -0.12, 0, 0, 0.06, 0, -0.42, -0.1, 0, -0.95, -0.12, 0, 0, 0.42, 0, 0, -0.5, 0, 0.05, -0.5, 0, -0.05]), 3));
  g.setAttribute("aBird", new THREE.InstancedBufferAttribute(new Float32Array(Array.from({ length: count }, (_, i) => [i * 1.9 + Math.sin(i * 7) * 0.8, Math.abs(i - count * 0.4) * 1.4 + Math.sin(i * 3) * 0.7, Math.sin(i * 5) * 0.9, i * 2.4]).flat()), 4));
  g.instanceCount = count;
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, uAt: { value: at }, uRadius: { value: radius } },
    side: THREE.DoubleSide,
    vertexShader: /* glsl */ `
      attribute vec4 aBird; uniform float uTime, uRadius; uniform vec3 uAt; varying vec3 vP;
      void main() {
        float a = -0.45 - (uTime * 8.5 + aBird.x * 1.6) / uRadius, r = uRadius + aBird.y * 1.6;
        vec3 out_ = vec3(cos(a), 0.0, sin(a)), ahead = vec3(sin(a), 0.0, -cos(a));
        float beat = sin(uTime * 7.0 + aBird.w - abs(position.z) * 1.5) * smoothstep(-0.7, 0.2, sin(uTime * 0.5 + aBird.w * 0.3));
        vP = uAt + out_ * (r + position.z) + ahead * position.x + vec3(0.0, aBird.z + 2.0 * sin(a * 3.0) + abs(position.z) * (0.12 + beat * 0.6), 0.0);
        gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0);
      }`,
    fragmentShader: `varying vec3 vP; uniform vec3 uSkyLight; ${AIR} void main() { gl_FragColor = vec4(throughAir((uSkyLight * 0.8 + uSunLight * 0.5) * 0.24, vP), 1.0); }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  return mesh;
}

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
      /* glsl */ `
      // Sun through the blade: warmer and yellower than sun off it.
      float through = pow(max(dot(normalize(vAirPos - cameraPosition), uSun), 0.0), 3.0) * 0.5 + 0.1;
      totalEmissiveRadiance += diffuseColor.rgb * vec3(1.25, 1.1, 0.5) * uSunLight * through * 0.5;`,
    ).replace("#include <aomap_fragment>", "reflectedLight.indirectSpecular *= 0.4;");
  });

/**
 * Far trees: cards photographed in Blender, turned to face the camera and lit here from their normals.
 * placed: [x, y, z, height in metres, cell, mirrored]. cells: [u, v, w, h, aspect] in the sheet.
 */
export function cards(placed, cells, sheet, normals) {
  const g = new THREE.InstancedBufferGeometry();
  g.index = new THREE.BufferAttribute(new Uint16Array([0, 1, 2, 0, 2, 3]), 1);
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0]), 3));
  g.setAttribute("aAt", new THREE.InstancedBufferAttribute(new Float32Array(placed.flatMap(([x, y, z, h]) => [x, y, z, h])), 4));
  g.setAttribute("aCell", new THREE.InstancedBufferAttribute(new Float32Array(placed.flatMap(([, , , , c]) => cells[c].slice(0, 4))), 4));
  g.setAttribute("aWide", new THREE.InstancedBufferAttribute(new Float32Array(placed.flatMap(([, , , h, c, flip]) => [h * cells[c][4] * (flip ? -1 : 1), ((c * 7 + h * 13) % 1) + 0.5])), 2));
  g.instanceCount = placed.length;
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, uSheet: { value: sheet }, uSheetN: { value: normals } },
    side: THREE.DoubleSide,
    alphaToCoverage: true,
    vertexShader: /* glsl */ `
      attribute vec4 aAt, aCell; attribute vec2 aWide; uniform float uTime, uSway;
      varying vec2 vUv; varying vec3 vP, vRight; varying float vTone;
      void main() {
        vec2 to = normalize(cameraPosition.xz - aAt.xz);
        vRight = vec3(to.y, 0.0, -to.x);
        vP = aAt.xyz + vRight * position.x * aWide.x + vec3(0.0, position.y * aAt.w, 0.0);
        float up = position.y * position.y * uSway * aAt.w * 0.011;
        vP += vRight * up * (sin(uTime * 0.62 + aAt.x * 0.21 + aAt.z * 0.13) + 0.45 * sin(uTime * 1.7 + aAt.x));
        vRight *= sign(aWide.x);
        vUv = aCell.xy + vec2(position.x + 0.5, position.y) * aCell.zw;
        vTone = aWide.y;
        gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      varying vec2 vUv; varying vec3 vP, vRight; varying float vTone; uniform sampler2D uSheet, uSheetN; uniform vec3 uSkyLight, uGround;
      ${AIR}
      void main() {
        vec4 leaf = texture2D(uSheet, vUv);
        // Keep thin fronds from dissolving as they shrink, and keep their edges one pixel wide.
        vec2 px = fwidth(vUv) * 2048.0;
        float a = leaf.a * (1.0 + max(0.0, log2(max(px.x, px.y))) * 0.28);
        a = clamp((a - 0.42) / max(fwidth(a), 0.08) + 0.5, 0.0, 1.0);
        if (a < 0.3) discard;
        vec3 n = texture2D(uSheetN, vUv).xyz;
        n.xy = n.xy * 2.0 - 1.0;
        vec3 to = normalize(vec3(cameraPosition.x - vP.x, 0.0, cameraPosition.z - vP.z));
        vec3 N = normalize(vRight * n.x + vec3(0.0, n.y, 0.0) + to * sqrt(max(0.05, 1.0 - dot(n.xy, n.xy))));
        float open = n.z, sun = dot(N, uSun);
        vec3 alb = leaf.rgb * 0.5 * mix(0.78, 1.18, vTone - 0.5);
        vec3 v = normalize(vP - cameraPosition);
        float back = pow(max(dot(v, uSun), 0.0), 4.0) * 0.8 + 0.12;
        vec3 c = alb * uSunLight * (clamp(sun * 0.8 + 0.2, 0.0, 1.0) * smoothstep(0.1, 0.75, open) + vec3(1.35, 1.15, 0.45) * back * open);
        float side = dot(N, normalize(vec3(uSun.x, 0.25, uSun.z))) * 0.5 + 0.5;
        c += alb * (mix(uGround, uSkyLight, N.y * 0.5 + 0.5) + uGlow * side * side * 0.8) * (0.25 + 0.75 * open);
        gl_FragColor = vec4(throughAir(c * 0.3183 * 1.3, vP), a);
      }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  return mesh;
}

export function sky() {
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, uClouds: { value: tile(cloudsUrl) } },
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: "varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position.z = gl_Position.w * 0.99999; }",
    fragmentShader: /* glsl */ `
      varying vec3 vDir; uniform float uStars, uCloud; uniform sampler2D uClouds;
      ${AIR}
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float heap(vec2 q) { return texture2D(uClouds, q * 0.085 + uTime * vec2(0.00022, 0.0001)).r * 0.7 + texture2D(uClouds, q * 0.31 - uTime * 0.0002).r * 0.3; }
      void main() {
        vec3 d = normalize(vDir);
        vec3 c = skyColor(d);
        float s = max(dot(d, uSun), 0.0), low = smoothstep(0.0, 0.14, d.y);
        vec2 q = d.xz / (max(d.y, 0.0) + 0.11);
        // Ice, high up: long combed strands.
        float strand = texture2D(uClouds, vec2(q.y * 0.075 + q.x * 0.02, q.x * 0.045) + uTime * 0.00015).g;
        strand = smoothstep(0.42, 0.95, strand) * low * uCloud;
        c = mix(c, uHorizon * 0.95 + uSunLight * 0.07 + uGlow * (0.15 + 0.9 * pow(s, 4.0)), strand * 0.5);
        // Heaped cloud below it. Density towards the sun decides how much light is left.
        float bankOf = texture2D(uNoise, q * 0.017 + 0.2).r;
        float thin = mix(0.86, 0.45, smoothstep(0.35, 0.75, bankOf) * min(uCloud, 1.0)), den = heap(q);
        float puff = smoothstep(thin, thin + 0.26, den) * low;
        if (puff > 0.002) {
          vec2 lee = normalize(uSun.xz + 1e-4) * 0.42;
          float lost = max(0.0, heap(q + lee) - thin) * 1.7 + max(0.0, den - thin) * 1.3;
          float lit = exp(-lost * 3.2);
          vec3 shade = mix(uHorizon * 0.78, uZenith, 0.3);
          vec3 sunny = uHorizon * 0.62 + uSunLight * 0.13 + uGlow * (0.35 + 1.5 * pow(s, 5.0));
          c = mix(c, mix(shade, sunny, lit), puff * 0.86);
        }
        // The sun itself, far brighter than anything it lights; or the moon, with its seas.
        float disc = smoothstep(0.0, 0.00006, dot(d, uSun) - (uStars > 0.5 ? 0.99975 : 0.9999)), night = step(0.5, uStars);
        if (disc > 0.0) {
          vec3 r = normalize(cross(uSun, vec3(0.0, 1.0, 0.0)));
          vec2 at = vec2(dot(d, r), dot(d, cross(r, uSun))) * 44.0;
          float seas = texture2D(uNoise, at * 0.11 + 0.37).g * 0.7 + texture2D(uNoise, at * 0.3 + 0.1).r * 0.3;
          float face = mix(0.62, 1.0, smoothstep(0.4, 0.62, seas)) * (1.0 - 0.35 * dot(at, at));
          c += uSunLight * disc * mix(9.0, 1.5 * face, night) * (1.0 - 0.75 * puff);
        }
        if (uStars > 0.01) {
          vec2 g = vec2(atan(d.z, d.x) * 90.0, asin(d.y) * 110.0), id = floor(g);
          float r = hash(id);
          float star = smoothstep(0.075, 0.0, length(fract(g) - 0.3 - 0.4 * vec2(hash(id + 7.0), hash(id + 3.0)))) * step(0.86, r);
          c += star * uStars * smoothstep(0.03, 0.35, d.y) * (0.6 + 0.4 * sin(uTime * (1.0 + 3.0 * r) + r * 90.0)) * vec3(0.9, 0.93, 1.0) * pow(hash(id + 1.0), 3.0) * 3.0 * (1.0 - puff) * (1.0 - disc);
        }
        // Alpha marks open sky, for the water's glitter and the shafts of light.
        gl_FragColor = vec4(c, 0.0);
      }`,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(2000, 32, 20), m);
  mesh.frustumCulled = false;
  mesh.renderOrder = 10; // after everything solid, so hidden sky is never shaded
  return mesh;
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
        float halo = exp(-dot(vUv, vUv) * 9.0) * 0.2 + exp(-dot(vUv, vUv) * 3.0) * 0.04;
        float core = smoothstep(w, 0.0, abs(p.x)), blue = smoothstep(0.25, -0.2, p.y);
        vec3 c = mix(vec3(1.0, 0.26, 0.04), vec3(1.0, 0.66, 0.27), core) * body * (1.4 + 5.0 * core) * (1.0 - 0.7 * blue) + vec3(0.1, 0.2, 0.7) * blue * body * 0.5 + vec3(1.0, 0.42, 0.12) * halo;
        c *= vOn * (0.92 + lick * 0.3) * smoothstep(1.0, 0.75, length(vUv));
        float haze = exp(-length(vP - cameraPosition) * uAir * 1.4);
        gl_FragColor = vec4(c * haze, 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  mesh.layers.set(FIRE);
  mesh.renderOrder = 2;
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
        float fibre = 0.8 + 0.4 * texture2D(uNoise, vUv * vec2(2.7, 1.3) + uSeed).b;
        float rib = 1.0 - 0.22 * (smoothstep(0.012, 0.0, abs(fract(vUv.y * 4.0) - 0.5) / 4.0) + smoothstep(0.012, 0.0, abs(fract(vUv.x * 3.0) - 0.5) / 3.0));
        // Pale photographs pass more light; hold them back so every picture reads.
        float pale = dot(photo, vec3(0.3, 0.6, 0.1));
        vec3 lit = (photo * 1.25 + 0.05) / (0.55 + 1.5 * pale) * vec3(1.0, 0.71, 0.42) * glow * fibre * rib * 1.25;
        vec3 shown = mix(lit, photo * (0.94 + 0.1 * exp(-dot(c, c) * 3.0)), uOpen);
        gl_FragColor = vec4(mix(throughAir(shown, vP), shown, uOpen), 1.0);
      }`,
  });
  return Object.assign(m, own);
}
