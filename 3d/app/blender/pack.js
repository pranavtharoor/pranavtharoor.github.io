// Groups Blender's exports by when they are needed, thins them, and compresses with meshopt.
// Each group is written twice: full, and a lighter one for phones.
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, meshopt, mergeDocuments, prune, simplifyPrimitive, unpartition, weld } from "@gltf-transform/functions";
import { MeshoptEncoder, MeshoptSimplifier } from "meshoptimizer";
import { statSync } from "node:fs";

await Promise.all([MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const here = new URL(".", import.meta.url).pathname;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.encoder": MeshoptEncoder });

const groups = {
  dawn: ["ruin", "letters", "heron", "hills", "shore"],
  tower: ["tower", "frangipani"],
  gates: ["gate"],
  dusk: ["lantern", "coracle", "pavilion"],
};
// Share of triangles kept: [full, light], and how far the surface may move, if not the usual. Anything not listed is left whole.
const keep = { ruin: [0.6, 0.2], tower: [0.24, 0.07], carving: [0.6, 0.35, 0.0004], gate: [0.7, 0.3], pavilion: [0.42, 0.13], hills: [0.4, 0.13], wood: [0.7, 0.35], leaves: [1, 0.55], lantern: [1, 0.5], coracle: [1, 0.5] };

for (const [name, parts] of Object.entries(groups)) {
  for (const light of [0, 1]) {
    const doc = await io.read(`${here}out/${parts[0]}.glb`);
    const tag = (part, d) => d.getRoot().listNodes().forEach((n) => ["wood", "leaves"].includes(n.getName()) && n.setName(`${part}-${n.getName()}`));
    tag(parts[0], doc);
    for (const p of parts.slice(1)) {
      const d = await io.read(`${here}out/${p}.glb`);
      tag(p, d);
      mergeDocuments(doc, d);
    }
    const root = doc.getRoot();
    const scene = root.listScenes()[0];
    for (const s of root.listScenes().slice(1)) {
      s.listChildren().forEach((n) => scene.addChild(n));
      s.dispose();
    }
    await doc.transform(weld());
    let tris = 0;
    for (const node of root.listNodes()) {
      const mesh = node.getMesh();
      if (!mesh) continue;
      const rule = keep[node.getName()] ?? keep[node.getName().split("-")[1]] ?? [1, 1];
      const ratio = rule[light], error = rule[2] ?? [0.0012, 0.004][light];
      for (const prim of mesh.listPrimitives()) {
        if (ratio < 1) simplifyPrimitive(prim, { simplifier: MeshoptSimplifier, ratio, error });
        tris += prim.getIndices().getCount() / 3;
      }
    }
    await doc.transform(prune({ keepAttributes: true }), dedup(), unpartition(), meshopt({ encoder: MeshoptEncoder, level: "medium", quantizePosition: 14, quantizeNormal: 8, quantizeColor: 8 }));
    const file = `${here}../src/assets/${name}${light ? "-light" : ""}.glb`;
    await io.write(file, doc);
    console.log(name, light ? "light" : "full", Math.round(tris / 1000) + "k tris", Math.round(statSync(file).size / 1024) + " KB");
  }
}
