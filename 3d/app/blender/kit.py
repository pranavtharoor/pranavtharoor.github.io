"""Small modelling kit: numpy builds vertices, Blender shades, bakes and exports them.

Blender axes throughout: x right, y away, z up. Water is z = 0.
Stone meshes carry a vertex colour read by the site's stone shader:
  R ambient occlusion, G baked lamplight, B a random value per stone.
Everything else carries plain albedo multiplied by occlusion.
"""
import math
import numpy as np
import bpy

TAU = math.tau


# --- noise ----------------------------------------------------------------
def _hash(i, seed):
    n = i[..., 0] * 374761393 + i[..., 1] * 668265263 + i[..., 2] * 2147483647 + seed * 974711
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise(p, seed=0):
    """Value noise in [-1, 1]."""
    p = np.asarray(p, float)
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * _hash(i + np.array([dx, dy, dz]), seed)
    return out * 2 - 1


def fbm(p, octaves=4, seed=0, gain=0.5):
    p = np.asarray(p, float)
    out, amp = 0, 1.0
    for o in range(octaves):
        out = out + amp * noise(p * 2.03**o + o * 17.3, seed + o)
        amp *= gain
    return out


def vnoise(p, octaves=3, seed=0):
    return np.stack([fbm(p, octaves, seed + 31 * k) for k in range(3)], -1)


def rot(rx=0, ry=0, rz=0):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
            @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


# --- primitives: each returns (verts Nx3, faces) ----------------------------
def box(size, res=0.25, r=0.03, rough=0.012, scale=2.2, seed=0):
    """A hewn block: worn rounded edges, uneven faces."""
    h = np.array(size) / 2
    r = min(r, h.min() * 0.6)
    lines = []
    for a in range(3):
        n = max(1, int(round(2 * (h[a] - r) / res)))
        lines.append(np.concatenate([[-h[a], -h[a] + r * 0.45], np.linspace(-h[a] + r, h[a] - r, n + 1), [h[a] - r * 0.45, h[a]]]))
    vs, fs, base = [], [], 0
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        gb, gc = np.meshgrid(lines[b], lines[c], indexing="ij")
        nb, nc = gb.shape
        idx = np.arange(nb * nc).reshape(nb, nc)
        quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
        for s in (-1, 1):
            v = np.zeros((nb * nc, 3))
            v[:, a], v[:, b], v[:, c] = s * h[a], gb.ravel(), gc.ravel()
            vs.append(v)
            fs.append((quads if s > 0 else quads[:, ::-1]) + base)
            base += nb * nc
    v, f = np.concatenate(vs), np.concatenate(fs)
    _, first, inv = np.unique(np.round(v, 6), axis=0, return_index=True, return_inverse=True)
    v, f = v[first], inv.reshape(-1)[f]
    off = np.random.default_rng(seed).uniform(-50, 50, 3)
    wear = r * np.clip(0.75 + 0.9 * noise(v * 3 + off, 7), 0.25, 1.6)[:, None]
    wear = np.minimum(wear, h.min() * 0.9)
    inner = np.clip(v, -(h - wear), h - wear)
    d = v - inner
    ln = np.linalg.norm(d, axis=1, keepdims=True)
    n = d / np.maximum(ln, 1e-9)
    v = inner + n * wear
    v = v + n * (fbm(v * scale + off, 4, 3) * rough)[:, None] + vnoise(v * scale * 0.5 + off, 1, 5) * rough * 0.8
    return v, f.tolist()


def lathe(profile, sides=8, sub=1, phase=None, rough=0.0, seed=0, cap=True):
    """Polygonal turning: profile is [(radius to the flat, z)]. Many sides makes it round."""
    phase = math.pi / sides if phase is None else phase
    a = np.arange(sides) * TAU / sides + phase
    corner = np.stack([np.cos(a), np.sin(a)], -1) / math.cos(math.pi / sides)
    ring = np.concatenate([corner[i] + (corner[(i + 1) % sides] - corner[i]) * np.linspace(0, 1, sub, endpoint=False)[:, None] for i in range(sides)])
    m = len(ring)
    v = np.concatenate([np.concatenate([ring * r, np.full((m, 1), z)], 1) for r, z in profile])
    f = []
    for k in range(len(profile) - 1):
        for i in range(m):
            j = (i + 1) % m
            f.append([k * m + i, k * m + j, (k + 1) * m + j, (k + 1) * m + i])
    if cap:
        f.append(list(range(m))[::-1])
        f.append([(len(profile) - 1) * m + i for i in range(m)])
    if rough:
        off = np.random.default_rng(seed).uniform(-50, 50, 3)
        d = v * [1, 1, 0]
        d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        v = v + d * (fbm(v * 2.4 + off, 4, 3) * rough)[:, None]
    return v, f


def course(r0, r1, z0, z1, sides=8, sub=4, rough=0.012, seed=0, joint=0.02, rows=None):
    """One masonry course with softened top and bottom edges, so joints read as shadow."""
    n = rows or max(2, int((z1 - z0) / 0.2))
    zs = np.linspace(z0 + joint, z1 - joint, n)
    prof = [(r0 - joint * 1.3, z0)] + [(r0 + (r1 - r0) * (z - z0) / (z1 - z0), z) for z in zs] + [(r1 - joint * 1.3, z1)]
    return lathe(prof, sides, sub, rough=rough, seed=seed)


def sweep(path, radii, sides=8, flat=1.0, up=(0, 0, 1), cap=True, tilt=0.0):
    """Tube along a path. flat squashes it across `up`."""
    P = np.asarray(path, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    u = np.asarray(up, float)
    if abs(T[0] @ u) > 0.95:
        u = np.array([1.0, 0, 0])
    v = []
    a = np.arange(sides) * TAU / sides + tilt
    for p, t, r in zip(P, T, np.broadcast_to(radii, len(P))):
        s = np.cross(t, u)
        s /= np.linalg.norm(s)
        u = np.cross(s, t)
        v.append(p + (np.cos(a)[:, None] * s * flat + np.sin(a)[:, None] * u) * r)
    f = []
    for k in range(len(P) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            f.append([k * sides + i, (k + 1) * sides + i, (k + 1) * sides + j, k * sides + j])
    if cap:
        f.append(list(range(sides)))
        f.append([(len(P) - 1) * sides + i for i in range(sides)][::-1])
    return np.concatenate(v), f


def spline(pts, n):
    """Catmull-Rom through control rows (any width)."""
    P = np.asarray(pts, float)
    P = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for t in np.linspace(0, len(P) - 3 - 1e-9, n):
        i = int(t)
        f = t - i
        a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f**3))
    return np.array(out)


def boulder(r, seed, sub=4, squash=0.7, rough=0.22):
    me = bpy.data.meshes.new("b")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    bm.to_mesh(me)
    v = np.array([x.co[:] for x in me.vertices])
    f = [list(p.vertices) for p in me.polygons]
    bm.free()
    rng = np.random.default_rng(seed)
    off = rng.uniform(-50, 50, 3)
    # A few planar cuts give granite its slabbed faces.
    for _ in range(7):
        n = rng.normal(size=3)
        n /= np.linalg.norm(n)
        d = rng.uniform(0.62, 0.9)
        over = np.maximum(v @ n - d, 0)
        v = v - n * (over * 0.86)[:, None]
    v = v * (1 + rough * fbm(v * 1.1 + off, 2, 1) + 0.045 * fbm(v * 4 + off, 3, 2))[:, None]
    return v * [r, r * rng.uniform(0.75, 1.1), r * squash], f


def rosette(R, relief, petals=8, rings=9):
    """Carved lotus medallion lying in the xy plane."""
    n = petals * 8
    v, f = [[0, 0, relief * 0.9]], []
    for k in range(1, rings + 1):
        t = k / rings
        for i in range(n):
            a = i * TAU / n
            petal = abs(math.cos(a * petals / 2)) ** 0.6
            if t < 0.26:
                z = relief * (0.95 - 0.5 * (t / 0.26) ** 3)
            elif t < 0.8:
                z = relief * (0.12 + 0.75 * petal * math.sin(math.pi * (t - 0.26) / 0.54) ** 0.7)
            else:
                z = relief * 0.55 * math.sin(math.pi * (t - 0.8) / 0.2)
            v.append([R * t * math.cos(a), R * t * math.sin(a), z])
    for i in range(n):
        f.append([0, 1 + i, 1 + (i + 1) % n])
    for k in range(rings - 1):
        for i in range(n):
            j = (i + 1) % n
            f.append([1 + k * n + i, 1 + (k + 1) * n + i, 1 + (k + 1) * n + j, 1 + k * n + j])
    return np.array(v), f


_fonts = {}


def text(s, size, depth, font, res=6, bevel=0.0):
    if font not in _fonts:
        _fonts[font] = bpy.data.fonts.load(font)
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.font, c.size, c.extrude, c.resolution_u = s, _fonts[font], size, depth, res
    c.bevel_depth, c.bevel_resolution = bevel, 1
    c.align_x = "CENTER"
    o = bpy.data.objects.new("t", c)
    bpy.context.collection.objects.link(o)
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v = np.array([x.co[:] for x in me.vertices])
    f = [list(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(o)
    return v, f


# --- assembly ----------------------------------------------------------------
class Part:
    """Accumulates primitives into one mesh."""

    def __init__(self, seed=0):
        self.v, self.f, self.c, self.n = [], [], [], 0
        self.rng = np.random.default_rng(seed)

    def add(self, vf, at=(0, 0, 0), r=None, s=1.0, color=None):
        v, f = vf
        v = np.asarray(v) * s
        if r is not None:
            v = v @ np.asarray(r).T
        self.v.append(v + np.asarray(at, float))
        self.f += [[i + self.n for i in q] for q in f]
        c = np.asarray(color if color is not None else (1, 0, 0.9 * self.rng.random()), float)
        self.c.append(np.broadcast_to(c, (len(v), 3)))
        self.n += len(v)
        return self

    def object(self, name, sharp=34):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.concatenate(self.v).tolist(), [], self.f)
        me.validate()
        me.shade_smooth()
        if sharp:
            me.set_sharp_from_angle(angle=math.radians(sharp))
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        paint(o, np.concatenate(self.c))
        return o


def paint(o, rgb):
    me = o.data
    a = me.color_attributes.get("Color") or me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([rgb, np.ones((len(rgb), 1))], 1).astype("f").ravel())
    me.color_attributes.active_color = a


def read(o, name="Color"):
    a = o.data.color_attributes[name]
    out = np.empty(len(a.data) * 4, "f")
    a.data.foreach_get("color", out)
    return out.reshape(-1, 4)[:, :3].astype(float)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.world = bpy.data.worlds.new("w")
    _fonts.clear()


def _bake(o, kind, samples, distance=None):
    s = bpy.context.scene
    s.cycles.samples = samples
    me = o.data
    t = me.color_attributes.new("bake", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = t
    if not me.materials:
        m = bpy.data.materials.new("white")
        me.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    s.render.bake.target = "VERTEX_COLORS"
    if kind == "AO":
        s.world.light_settings.distance = distance
        bpy.ops.object.bake(type="AO")
    else:
        s.render.bake.use_pass_direct = s.render.bake.use_pass_indirect = True
        s.render.bake.use_pass_color = False
        bpy.ops.object.bake(type="DIFFUSE")
    out = read(o, "bake")
    me.color_attributes.remove(me.color_attributes["bake"])
    me.color_attributes.active_color = me.color_attributes["Color"]
    return out


def bake_ao(o, distance=3.0, samples=48):
    return np.clip(_bake(o, "AO", samples, distance)[:, 0], 0, 1)


def bake_lamps(o, lamps, power=14, samples=48):
    """Light from every flame, stored so the site can light tiers one by one."""
    made = []
    for p in lamps:
        d = bpy.data.lights.new("l", "POINT")
        d.energy, d.shadow_soft_size = power, 0.05
        l = bpy.data.objects.new("l", d)
        l.location = p
        bpy.context.collection.objects.link(l)
        made.append(l)
    out = _bake(o, "DIFFUSE", samples).mean(1)
    for l in made:
        bpy.data.objects.remove(l)
    return np.clip(out, 0, None)


def finish_stone(o, distance=3.0, lamps=(), power=14):
    c = read(o)
    c[:, 0] = bake_ao(o, distance)
    c[:, 1] = np.clip(bake_lamps(o, lamps, power), 0, 1) if len(lamps) else 0
    paint(o, c)


def finish_plain(o, distance=1.0, floor=0.35):
    paint(o, read(o) * (floor + (1 - floor) * bake_ao(o, distance))[:, None])


def empty(name, at, parent=None):
    e = bpy.data.objects.new(name, None)
    e.location = at
    e.parent = parent
    bpy.context.collection.objects.link(e)
    return e


def export(path):
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.data.materials.clear()
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_vertex_color="ACTIVE",
                              export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True,
                              export_materials="NONE", export_animations=False, export_morph=True,
                              export_morph_normal=True, export_texcoords=True)
