// Loads the models and sets them on the water.
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { bark, cards, egrets, flames, land, leafy, lettering, paper, plain, stone, textures, UNMIRRORED } from "./materials.js";
import { COVE, GATES, PAVILION, TIERS, TOWER } from "./journey.js";
import dawn from "./assets/dawn.glb?url";
import dawnLight from "./assets/dawn-light.glb?url";
import tower from "./assets/tower.glb?url";
import towerLight from "./assets/tower-light.glb?url";
import gates from "./assets/gates.glb?url";
import gatesLight from "./assets/gates-light.glb?url";
import dusk from "./assets/dusk.glb?url";
import duskLight from "./assets/dusk-light.glb?url";
import photosUrl from "./assets/photos.webp";
import foliage from "./assets/foliage.webp";
import foliageLight from "./assets/foliage-light.webp";
import foliageN from "./assets/foliage-normal.webp";
import foliageNLight from "./assets/foliage-normal-light.webp";

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const fetchParts = async (full, light, lite) => {
  const { scene } = await loader.loadAsync(lite ? light : full);
  scene.updateMatrixWorld(true);
  const parts = {};
  scene.traverse((o) => o.isMesh && (parts[o.name] ??= o));
  return parts;
};

const rand = (() => {
  let s = 7;
  return () => ((s = (s * 16807) % 2147483647) / 2147483647);
})();
const between = (a, b) => a + (b - a) * rand();

function mesh(part, material, shadows = true) {
  const m = part.clone();
  m.material = material;
  m.castShadow = m.receiveShadow = shadows;
  return m;
}

// Models arrive quantised; instancing needs their real coordinates.
function scatter(part, material, placed, shadows = false) {
  const g = part.geometry.clone();
  for (const k of ["position", "normal"]) {
    const a = g.attributes[k], out = new Float32Array(a.count * 3);
    for (let i = 0; i < a.count; i++) out.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3);
    g.setAttribute(k, new THREE.BufferAttribute(out, 3));
  }
  g.applyMatrix4(part.matrixWorld);
  const m = new THREE.InstancedMesh(g, material, placed.length);
  const o = new THREE.Object3D();
  placed.forEach(([x, y, z, s, turn = 0, sy = s, sz = s], i) => {
    o.position.set(x, y, z);
    o.rotation.y = turn;
    o.scale.set(s, sy, sz);
    o.updateMatrix();
    m.setMatrixAt(i, o.matrix);
  });
  m.computeBoundingSphere();
  m.castShadow = m.receiveShadow = shadows;
  return m;
}

// Cells of the foliage sheet: x, y, w, h in pixels of 2048, metres tall, metres of it below the water.
const SHEET = [
  [0, 0, 682, 1024, 15, 0.4], [682, 0, 682, 1024, 15, 0.4], [1364, 0, 684, 1024, 15, 0.4], [0, 1024, 512, 512, 10, 0.4], [512, 1024, 512, 512, 10, 0.4],
  [1024, 1024, 512, 512, 7, 0.3], [1536, 1024, 512, 512, 11.5, 0.4], [0, 1536, 1024, 512, 7.3, 0.5], [1024, 1536, 1024, 512, 17.5, 0.6],
];
const [PALM_A, PALM_B, PALM_C, TREE_A, TREE_B, BANANA, ARECA, BANK, GROVE] = SHEET.keys();

export async function loadDawn(lite) {
  const parts = await fetchParts(dawn, dawnLight, lite);
  const g = new THREE.Group();
  const rock = stone(), leaf = leafy(), wood = plain();

  const ruin = new THREE.Group();
  ruin.position.set(1.05, 0, -9.6);
  ruin.rotation.y = Math.PI - 0.1;
  ruin.add(mesh(parts.ruin, rock));

  // The name stands in the lake; the way onward runs between its two words.
  const name = new THREE.Group();
  const ink = lettering();
  const words = ["pranav", "tharoor"].map((w) => {
    const m = mesh(parts[w], ink, false);
    m.geometry.computeBoundingBox();
    const holder = new THREE.Group();
    holder.add(m);
    holder.width = m.geometry.boundingBox.clone().applyMatrix4(m.matrix).max.x;
    name.add(holder);
    return holder;
  });
  const layName = (tall) => {
    const [a, b] = words;
    const s = tall ? 0.62 : 0.78;
    name.scale.setScalar(s);
    if (tall) {
      a.position.set(-a.width / 2, 8.6, 0);
      b.position.set(-b.width / 2, -0.12, 0);
    } else {
      const gap = 5.2;
      a.position.set(-(a.width + b.width + gap) / 2, -0.12, 0);
      b.position.set(a.position.x + a.width + gap, -0.12, 0);
    }
    name.position.set(0, 0, tall ? -72 : -70);
  };

  const hills = new THREE.Group();
  const earth = land();
  hills.add(mesh(parts.hills, earth, false));
  hills.position.set(-10, -1, -170);

  // Low wooded islands with coconut palms, thinning into the mist.
  const isles = [
    [-62, -150, 15], [-30, -205, 9], [118, -88, 13], [128, -196, 17], [70, -262, 16], [22, -318, 19], [-52, -330, 15],
    [-118, -330, 17], [-150, -262, 14], [-128, -214, 9], [-96, -178, 13], [-84, -88, 15], [58, -58, 8], [-196, -226, 18],
  ];
  const mounds = [], plants = [], reeds = [];
  const plant = (kind, x, z, s, y = 0) => plants.push([x, y - SHEET[kind][5] * s, z, SHEET[kind][4] * s, kind, rand() < 0.5]);
  const pick = (...kinds) => kinds[Math.floor(rand() * kinds.length)];
  for (const [x, z, r] of isles) {
    mounds.push([x, 0, z, r * 1.5, rand() < 0.5 ? Math.PI : 0, 1.1, r * 0.75]);
    // Trees inside, coconuts leaning out all round, and a tangle along the waterline.
    const ring = (n, from, to, each) => {
      for (let i = 0; i < n; i++) {
        const a = ((i + rand() * 0.8) / n) * 6.283, d = between(from, to) * r;
        each(x + Math.cos(a) * d * 1.45, z + Math.sin(a) * d * 0.72);
      }
    };
    ring(r * 0.8, 0, 0.7, (x, z) => plant(pick(TREE_A, TREE_B, TREE_A, ARECA), x, z, between(0.6, 0.95), 0.6));
    ring(r * 1.5, 0.35, 0.95, (x, z) => plant(pick(PALM_A, PALM_B, PALM_C), x, z, between(0.72, 1.12), 0.2));
    ring(r * 0.3, 0.6, 0.85, (x, z) => plant(BANANA, x, z, between(0.6, 0.9), 0.3));
    ring(r * 0.95, 0.82, 0.97, (x, z) => plant(BANK, x, z, between(0.62, 0.95)));
  }
  // The far bank, all the way round, rising a little with the ground behind it, and overgrown where it meets the water.
  for (let i = 0; i < 110; i++) {
    const a = ((i + rand() * 0.7) / 110) * 6.283, d = 322 + between(-5, 5);
    plant(BANK, -10 + Math.cos(a) * d, -170 + Math.sin(a) * d, between(1, 1.5));
  }
  for (let row = 0; row < 3; row++)
    for (let i = 0; i < 96; i++) {
      const a = ((i + row * 0.37 + rand() * 0.6) / 96) * 6.283, d = 334 + row * 30 + between(-7, 7);
      plant(GROVE, -10 + Math.cos(a) * d, -170 + Math.sin(a) * d, between(0.85, 1.25) + row * 0.12, row * 2.6);
    }
  for (const [x, z, n, spread] of [[6.5, -13, 7, 2.6], [-9.5, -17, 9, 3], [70, -118, 10, 3], [29, -184, 12, 3], [12, -203, 12, 2.4], [26, -217, 12, 3], [-1, -232, 9, 2.6], [-30, -274, 14, 5], [-52, -254, 12, 4], [-84, -262, 8, 2], [-99, -263, 8, 2]])
    for (let i = 0; i < n; i++) reeds.push([x + between(-1, 1) * spread, 0, z + between(-1, 1) * spread * 0.6, between(0.7, 1.25), between(0, 6.28)]);
  const [sheet, normals] = await Promise.all([lite ? foliageLight : foliage, lite ? foliageNLight : foliageN].map((url) => textures.loadAsync(url)));
  sheet.colorSpace = THREE.SRGBColorSpace;
  sheet.anisotropy = 4;
  plants.sort((a, b) => b[2] - a[2]);
  const cells = SHEET.map(([x, y, w, h]) => [x / 2048, 1 - (y + h) / 2048, w / 2048, h / 2048, w / h]);
  const islands = [scatter(parts.mound, earth, mounds), cards(plants, cells, sheet, normals), scatter(parts.reeds, leaf, reeds)];

  // Lily pads open a channel through the gates.
  const pads = [], lotus = [];
  const pad = (x, z) => {
    pads.push([x, between(-0.004, 0.006), z, between(0.22, 0.52), between(0, 6.28)]);
    if (rand() < 0.085) lotus.push([x + 0.15, 0.03, z + 0.1, between(0.75, 1.15), between(0, 6.28)]);
  };
  for (let i = 0; i < (lite ? 420 : 900); i++) {
    const t = between(-0.55, 1.12) * (GATES.length - 1), k = Math.min(Math.max(Math.floor(t), 0), GATES.length - 2), f = t - k;
    const cx = GATES[k][0] + (GATES[k + 1][0] - GATES[k][0]) * f, cz = GATES[k][1] + (GATES[k + 1][1] - GATES[k][1]) * f;
    const side = rand() < 0.5 ? -1 : 1, off = 2.6 + Math.pow(rand(), 1.6) * 11;
    pad(cx + side * off, cz + between(-3, 3) + side * off * 0.25);
  }
  for (let i = 0; i < 26; i++) pad(-6.2 + between(-2.2, 2.2), -14 + between(-1.4, 1.4));
  for (let i = 0; i < 60; i++) pad(COVE.x - 12 + between(-9, 9), COVE.z + 10 + between(-2, 2));
  const flat = [scatter(parts.pad, plain({ roughness: 0.45 }), pads), scatter(parts.lotus, plain(), lotus)];
  flat[0].layers.set(UNMIRRORED); // too flat to show in the water
  flat[0].receiveShadow = true;

  const birds = egrets(new THREE.Vector3(10, 19, -175), 120, 9);
  g.add(ruin, name, hills, birds, ...islands, ...flat);
  return { group: g, parts, ruin, name, birds, words, layName };
}

export async function loadTower(lite) {
  const parts = await fetchParts(tower, towerLight, lite);
  const g = new THREE.Group();
  g.position.copy(TOWER);
  const rock = stone();
  const list = [];
  TIERS.forEach((y, t) => {
    const r = 1.22 - 0.045 * (y - 3) + 0.86 - 0.06 * t;
    for (let i = 0; i < 8; i++) {
      const a = ((i + 0.5) * Math.PI) / 4;
      list.push([Math.cos(a) * r, y + 0.2, Math.sin(a) * r, 0.5]);
    }
  });
  list.push([0, 16.85, 0, 1.5]);
  const fire = flames(list);
  const tree = new THREE.Group();
  tree.position.set(3.1, 1.45, -3);
  tree.scale.setScalar(0.92);
  tree.add(mesh(parts["frangipani-wood"], bark()), mesh(parts["frangipani-leaves"], leafy()));
  g.add(mesh(parts.tower, rock), mesh(parts["tower-carving"], rock), fire, tree);
  return {
    group: g,
    parts,
    light: (y) => {
      rock.uLit.value = y;
      fire.lit.value = y;
    },
  };
}

export async function loadGates(lite) {
  const parts = await fetchParts(gates, gatesLight, lite);
  const g = new THREE.Group();
  const rock = stone();
  GATES.forEach(([x, z, r, s]) => {
    const one = new THREE.Group();
    one.position.set(x, 0, z);
    one.rotation.y = r;
    one.scale.setScalar(s);
    one.add(mesh(parts.gate, rock));
    g.add(one);
  });
  return { group: g };
}

// Offsets from the cove, turn, size. Order follows the photographs in the atlas.
const LANTERNS = [
  [5.2, 1.6, 0.35, 1.25], [1.6, -2.6, -0.2, 1.15], [-1.4, 3.2, 0.5, 1.2], [-6, -4.6, 0.1, 1.1], [-5.2, 0.9, -0.35, 1.2],
  [-11.5, -2, 0.3, 1.15], [-10.5, 5.2, 0.7, 1.1], [-17, 1.6, -0.1, 1.2], [-15.5, -7, 0.15, 1.15],
];

export async function loadDusk(lite, tree) {
  const parts = await fetchParts(dusk, duskLight, lite);
  const g = new THREE.Group();
  const wood = plain({ roughness: 0.7 });
  const atlas = textures.load(photosUrl);
  atlas.colorSpace = THREE.SRGBColorSpace;
  atlas.anisotropy = 8;

  const W = 0.74, H = 0.97;
  const panel = new THREE.PlaneGeometry(W, H);
  const lanterns = LANTERNS.map(([x, z, turn, s], i) => {
    const l = new THREE.Group();
    l.home = new THREE.Vector3(COVE.x + x, 0.05, COVE.z + z);
    l.turn = Math.PI / 2 + turn;
    l.position.copy(l.home);
    l.scale.setScalar(s);
    const mat = paper();
    mat.uPhoto.value = atlas;
    mat.uCell.value.set((i % 3) / 3, 1 - (Math.floor(i / 3) + 1) / 3, 1 / 3, 1 / 3);
    mat.uSeed.value = i * 0.137;
    for (let k = 0; k < 4; k++) {
      const p = new THREE.Mesh(panel, mat);
      p.rotation.y = (k * Math.PI) / 2;
      p.position.set(Math.sin(p.rotation.y) * 0.36, 0.6, Math.cos(p.rotation.y) * 0.36);
      l.add(p);
    }
    l.add(mesh(parts.lantern, wood, false));
    l.paper = mat;
    l.atlas = [atlas, mat.uCell.value.clone()];
    g.add(l);
    return l;
  });

  const pav = new THREE.Group();
  pav.position.copy(PAVILION);
  pav.rotation.y = 1.05;
  const rock = stone();
  rock.uLit.value = 50;
  const bell = new THREE.Group();
  bell.position.y = 4.73;
  bell.add(mesh(parts.bell, plain({ roughness: 0.34, metalness: 0.75 })));
  const lamps = [[-2.75, 1.6, -2.75, 0.55], [2.75, 1.6, -2.75, 0.55], [-2.75, 1.6, 2.75, 0.55], [2.75, 1.6, 2.75, 0.55]];
  const fire = flames(lamps);
  fire.lit.value = 50;
  const boat = new THREE.Group();
  boat.position.set(3.4, 0.02, 7.7);
  boat.rotation.y = 0.8;
  boat.add(mesh(parts.coracle, wood));
  pav.add(mesh(parts.pavilion, rock), bell, fire, boat);
  if (tree) {
    const t = new THREE.Group();
    t.add(mesh(tree["frangipani-wood"], bark()), mesh(tree["frangipani-leaves"], leafy()));
    t.position.set(-5.6, 0.1, -2.5);
    t.scale.setScalar(1.25);
    pav.add(t);
  }
  g.add(pav);
  return { group: g, lanterns, bell, boat, pavilion: pav, rock };
}
