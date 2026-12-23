"""Grows the far vegetation leaf by leaf, then photographs it into two sheets:
foliage.webp (albedo, alpha) and foliage-normal.webp (normal xy, occlusion).
The site stands these up as cards and lights them, so they are never closer than about 45 m."""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, SRC = os.path.join(HERE, "out"), os.path.join(HERE, "../src/assets")
UP = np.array([0, 0, 1.0])
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Plant:
    """Quads with an albedo and a lighting normal at every corner."""

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.q, self.c, self.n = [], [], []

    def quads(self, corners, color, normal):
        """corners Nx4x3; color and normal broadcast to it."""
        self.q.append(corners)
        self.c.append(np.broadcast_to(color, corners.shape))
        self.n.append(np.broadcast_to(normal, corners.shape))

    def ribbon(self, path, side, width, color, normal):
        """Strips along paths: path NxKx3, side Nx3 or NxKx3, width NxK."""
        side = side[:, None] if side.ndim == 2 else side
        a, b = path - side * width[..., None], path + side * width[..., None]
        quads = np.stack([a[:, :-1], b[:, :-1], b[:, 1:], a[:, 1:]], 2)
        n = quads.shape[1]
        rep = lambda x: np.repeat(np.asarray(x)[:, None], n, 1).reshape(-1, 1, 3)
        self.quads(quads.reshape(-1, 4, 3), rep(color), rep(normal))

    def tube(self, path, radii, color, sides=7):
        v, f = sweep(path, radii, sides, cap=False)
        q = v[np.array(f)]
        mid = np.repeat(np.asarray(path), sides, 0)
        n = unit(v - mid)[np.array(f)]
        shade = np.asarray(color)
        self.quads(q, shade[np.array(f)] if shade.ndim == 2 else shade, n)

    def leaves(self, at, out, L, W, color, puff, droop=0.35, blend=0.65):
        """Pointed leaves (two quads folded on the rib). puff: the normal of the canopy they sit on."""
        n = len(at)
        r = self.rng
        d = unit(out + r.normal(0, 0.55, (n, 3)))
        s = unit(np.cross(d, r.normal(0, 1, (n, 3)) * 0.5 + UP))
        up = np.cross(s, d)
        L, W = np.broadcast_to(L, n)[:, None], np.broadcast_to(W, n)[:, None]
        mid, tip = at + d * L * 0.5 + up * L * 0.05, at + d * L - UP * L * droop
        corners = np.stack([at, mid - s * W, tip, mid + s * W], 1)
        nn = unit(np.where((up @ np.array([0, -1, 0.6]))[:, None] < 0, -up, up) * (1 - blend) + puff * blend)
        self.quads(corners, np.broadcast_to(color, (n, 3))[:, None], nn[:, None])

    def shift(self, other, by, s=1.0, tone=1.0):
        for q, c, n in zip(other.q, other.c, other.n):
            self.quads(q * s + np.asarray(by), c * tone, n)
        return self


def coconut(seed, H, lean, fronds=30, L0=4.0):
    p = Plant(seed)
    r = p.rng
    t = np.linspace(0, 1, 34)
    path = np.stack([lean * (0.9 * t**1.7 + 0.1 * np.sin(t * 5) - 0.6), 0.25 * np.sin(t * 3), H * t - 0.3], -1)
    rings = 0.8 + 0.25 * (np.arange(34) % 2) + r.normal(0, 0.06, 34)
    bark = np.array([0.23, 0.2, 0.165]) * rings[:, None]
    p.tube(path, np.interp(t, [0, 0.06, 0.2, 1], [0.34, 0.2, 0.15, 0.105]), np.repeat(bark, 8, 0), 8)
    top = path[-1]
    k = 15
    for i in range(fronds):
        age = i / fronds
        a = i * 2.39996 + r.normal(0, 0.12)
        el = 1.3 - 2.0 * age**1.1 + r.normal(0, 0.09)
        L = L0 * r.uniform(0.86, 1.08) * (0.72 + 0.28 * min(1, age * 5))
        sag = 0.75 + 0.95 * age
        s = np.linspace(0, 1, 60)
        ang = el - sag * s**1.35 * 1.25
        out = np.array([math.cos(a), math.sin(a), 0])
        twist = r.normal(0, 0.25)
        seg = (out * np.cos(ang)[:, None] + UP * np.sin(ang)[:, None]) * (L / 60)
        rib = top + UP * 0.12 + np.cumsum(seg, 0)
        dead = age > 0.93
        g = np.array([0.1, 0.145, 0.034]) * r.uniform(0.78, 1.2) * (1 - 0.18 * age) + np.array([0.035, 0.018, 0]) * age
        if dead:
            g = np.array([0.2, 0.135, 0.07]) * r.uniform(0.8, 1.1)
        p.tube(rib[::6], np.linspace(0.045, 0.008, len(rib[::6])), g * 1.35, 4)
        flat = np.cross(out, UP)
        flat = flat * math.cos(twist) + UP * math.sin(twist)
        # A hundred-odd leaflets a side, folded down from the rib and trailing at the ends.
        for sd in (-1, 1):
            m = 86
            u = np.linspace(0.13, 0.995, m) + r.normal(0, 0.003, m)
            j = np.clip((u * 59).astype(int), 0, 58)
            base, tan = rib[j], unit(seg[j])
            ln = 0.95 * np.sin(np.pi * (0.16 + 0.8 * u)) ** 0.75 * L / 4 * r.uniform(0.82, 1.08, m)
            w = np.linspace(0, 1, 5)[None, :, None]
            dirn = unit(flat * sd * 0.86 + tan * 0.5 + r.normal(0, 0.07, (m, 3)) - UP * (0.18 + 0.5 * age))
            hang = (0.25 + 0.5 * r.random(m) * (0.6 + age)) * ln
            pth = base[:, None] + dirn[:, None] * ln[:, None, None] * w - UP * hang[:, None, None] * w**2
            wd = 0.027 * np.array([0.7, 1, 0.9, 0.55, 0.05])[None] * np.ones((m, 1))
            nn = unit(np.cross(tan, flat)[:, :] * np.sign(np.cross(tan, flat)[:, 2:]) * 0.8 + out * 0.35 + UP * 0.25 + r.normal(0, 0.18, (m, 3)))
            tone = r.uniform(0.75, 1.3, m)[:, None]
            p.ribbon(pth, unit(np.cross(dirn, UP)) * 0.55 + tan * 0.6, wd, g * tone, nn)
    # Nuts tucked under the crown.
    for i in range(9):
        a = r.uniform(0, TAU)
        v, f = boulder(0.15, int(r.integers(1e9)), 2, 1.15, 0.03)
        c = top + [math.cos(a) * 0.3, math.sin(a) * 0.3, r.uniform(-0.35, 0.02)]
        q = np.array([list(x) + [x[-1]] for x in f])
        p.quads(v[q] + c, np.array([0.17, 0.15, 0.04]) * r.uniform(0.7, 1.2), unit(v)[q])
    return p


def broadleaf(seed, H, W, green, leaf_len=0.15, n=120000):
    """A round tropical crown: jackfruit, mango, rain tree."""
    p = Plant(seed)
    r = p.rng
    k = 46
    c = unit(r.normal(0, 1, (k, 3))) * r.uniform(0.35, 1, (k, 1)) ** 0.5 * [0.36 * W, 0.34 * W, 0.34 * H] + [0, 0, 0.52 * H]
    R = r.uniform(0.09, 0.17, k) * W * (1.15 - 0.5 * np.abs(c[:, 0]) / (0.36 * W))
    for i in range(k):
        path = spline([(r.normal(0, 0.1), 0, -0.3), (c[i, 0] * 0.18, c[i, 1] * 0.2, H * 0.22), (c[i, 0] * 0.65, c[i, 1] * 0.65, c[i, 2] - R[i] * 0.7), c[i]], 9)
        p.tube(path, np.linspace(0.013 * H, 0.015, 9), np.array([0.085, 0.072, 0.058]), 6)
    pick = r.choice(k, n, p=R**2 / (R**2).sum())
    d = unit(r.normal(0, 1, (n, 3)))
    d[:, 2] = np.where(d[:, 2] < -0.35, -d[:, 2], d[:, 2])
    lump = 1 + 0.28 * fbm(d * 2.2 + pick[:, None] * 3.7, 3, seed)
    at = c[pick] + d * (R[pick] * lump * r.random(n) ** 0.16)[:, None] * [1.15, 1.15, 0.8]
    keep = fbm(at * 0.8, 2, seed + 5) > -0.62
    at, d, pick = at[keep], d[keep], pick[keep]
    tone = r.uniform(0.62, 1.35, len(at)) * r.uniform(0.75, 1.2, k)[pick]
    young = (r.random(len(at)) < 0.05)[:, None]
    col = np.asarray(green) * tone[:, None] * np.where(young, [1.7, 1.35, 1.1], 1)
    p.leaves(at, d + [0, 0, -0.15], leaf_len * r.uniform(0.7, 1.25, len(at)), leaf_len * 0.26, col, unit(d + [0, 0, 0.35]))
    return p


def banana(seed, n=7):
    p = Plant(seed)
    r = p.rng
    for _ in range(n):
        x, y, h = r.normal(0, 1.15), r.normal(0, 0.9), r.uniform(1.6, 3.4)
        p.tube(spline([(x, y, -0.2), (x + r.normal(0, 0.15), y, h * 0.6), (x + r.normal(0, 0.2), y, h)], 7), np.linspace(0.15, 0.07, 7), np.array([0.17, 0.17, 0.08]), 8)
        for i in range(8):
            a, el, L = i * 2.4 + r.uniform(0, 0.6), r.uniform(0.35, 1.35), r.uniform(1.5, 2.5)
            s = np.linspace(0, 1, 26)
            ang = el - 1.7 * s**1.5
            out = np.array([math.cos(a), math.sin(a), 0])
            rib = np.array([x, y, h - 0.1]) + np.cumsum((out * np.cos(ang)[:, None] + UP * np.sin(ang)[:, None]) * L / 26, 0)
            side = np.cross(out, UP)
            g = np.array([0.13, 0.21, 0.05]) * r.uniform(0.7, 1.3)
            for sd in (-1, 1):
                j = np.arange(3, 25)
                w = 0.34 * np.sin(np.pi * np.clip((j - 2) / 24, 0, 1)) ** 0.55 * r.uniform(0.7, 1.05, len(j))
                q = unit(side * sd + UP * 0.25 + r.normal(0, 0.1, (len(j), 3)))
                a0, a1 = rib[j], rib[j + 1] if j[-1] + 1 < 26 else rib[np.minimum(j + 1, 25)]
                gap = r.uniform(0.55, 1.0, len(j))[:, None]
                drop = UP * (w * r.uniform(0.1, 0.7, len(j)))[:, None]
                corners = np.stack([a0, a0 + q * w[:, None] - drop, a0 + (a1 - a0) * gap + q * w[:, None] - drop, a1], 1)
                nn = unit(UP * 0.8 + out * 0.4 + side * sd * 0.35)
                p.quads(corners, g * r.uniform(0.82, 1.15, (len(j), 1, 1)), nn)
    return p


def areca(seed):
    p = Plant(seed)
    for i in range(5):
        one = coconut(seed * 10 + i, p.rng.uniform(6.2, 9.2), p.rng.normal(0, 0.5), 11, 1.9)
        p.shift(one, (p.rng.uniform(-1.7, 1.7), p.rng.uniform(-1, 1), 0))
    return p


def bank(seed, W=14.0):
    """The tangle at the water's edge: shrubs, ferns, arching grass, roots in the mud."""
    p = Plant(seed)
    r = p.rng
    for i in range(17):
        x = (i / 16 - 0.5) * W * 0.86 + r.normal(0, 0.2)
        edge = 1 - abs(2 * x / W) ** 2.2
        s = r.uniform(0.55, 1.0) * (0.45 + 0.7 * edge)
        g = np.array([[0.075, 0.115, 0.03], [0.1, 0.14, 0.04], [0.055, 0.09, 0.03], [0.12, 0.13, 0.045]][r.integers(4)])
        p.shift(broadleaf(seed * 100 + i, 3.0 * s, 3.6 * s, g, 0.15, 11000), (x, r.uniform(-0.8, 1.2), -0.35))
    n = 2600
    x = r.uniform(-0.5, 0.5, n) * W * 0.95
    h = r.uniform(0.35, 1.25, n) * (1.1 - np.abs(2 * x / W) ** 3 * 0.7)
    base = np.stack([x, r.uniform(-1.8, -0.5, n), np.full(n, -0.12)], -1)
    a = r.uniform(0, TAU, n)
    lean = np.stack([np.cos(a), np.sin(a) * 0.7 - 0.4, 0 * a], -1) * (h * r.uniform(0.2, 0.75, n))[:, None]
    t = np.linspace(0, 1, 6)[None, :, None]
    path = base[:, None] + UP * h[:, None, None] * (t - 0.32 * t**2) + lean[:, None] * t**2
    col = np.array([0.13, 0.155, 0.05]) * r.uniform(0.55, 1.35, (n, 1)) + np.array([0.05, 0.03, 0]) * (r.random((n, 1)) < 0.25)
    p.ribbon(path, np.stack([np.sin(a), 0 * a, 0 * a + 0.2], -1), 0.017 * np.array([1, 1, 0.9, 0.7, 0.45, 0.05])[None] * np.ones((n, 1)), col, unit(np.stack([r.normal(0, 0.4, n), np.full(n, -0.55), np.full(n, 0.75)], -1)))
    return p


def grove(seed, W=34.0):
    """A stretch of far bank: coconuts standing over a wall of green."""
    p = Plant(seed)
    r = p.rng
    for i in range(3):
        p.shift(bank(seed * 7 + i, 13), ((i - 1) * 10.5, -3, 0), 1.25, 0.9)
    for i in range(9):
        x = (i / 8 - 0.5) * W * 0.8 + r.normal(0, 0.7)
        s = r.uniform(0.75, 1.25)
        p.shift(broadleaf(seed * 50 + i, 6.2 * s, 6.5 * s, np.array([0.065, 0.1, 0.032]) * r.uniform(0.8, 1.3), 0.28, 26000), (x, r.uniform(-1, 1), -1.2), 1, 0.9)
    for i in range(12):
        x = (i / 11 - 0.5) * W * 0.8 + r.normal(0, 0.6)
        p.shift(coconut(seed * 90 + i, r.uniform(8.5, 14.5), r.normal(0, 1.4), 24, 3.6), (x, r.uniform(3, 6), 0))
    return p


# name: (maker, x, y, w, h of the cell in pixels of a 2048 sheet, metres shown across, metres below water)
CELLS = {
    "palm-a": (lambda: coconut(1, 12.0, 2.3), 0, 0, 682, 1024, 10.0, 0.4),
    "palm-b": (lambda: coconut(2, 11.4, -0.7, 34, 4.1), 682, 0, 682, 1024, 10.0, 0.4),
    "palm-c": (lambda: coconut(3, 9.0, 3.2, 28, 4.1), 1364, 0, 684, 1024, 10.0, 0.4),
    "tree-a": (lambda: broadleaf(4, 8.6, 9.0, [0.068, 0.105, 0.032]), 0, 1024, 512, 512, 10.0, 0.4),
    "tree-b": (lambda: broadleaf(5, 7.4, 9.6, [0.095, 0.125, 0.036], 0.17), 512, 1024, 512, 512, 10.0, 0.4),
    "banana": (lambda: banana(6), 1024, 1024, 512, 512, 7.0, 0.3),
    "areca": (lambda: areca(7), 1536, 1024, 512, 512, 11.5, 0.4),
    "bank": (lambda: bank(8), 0, 1536, 1024, 512, 14.6, 0.5),
    "grove": (lambda: grove(9), 1024, 1536, 1024, 512, 35.0, 0.6),
}


def photograph(name):
    make, _, _, w, h, across, below = CELLS[name]
    p = make()
    q, c, n = (np.concatenate(x).reshape(-1, 3) for x in (p.q, p.c, p.n))
    reset()
    s = bpy.context.scene
    me = bpy.data.meshes.new(name)
    faces = np.arange(len(q)).reshape(-1, 4)
    me.vertices.add(len(q))
    me.vertices.foreach_set("co", q.astype("f").ravel())
    me.loops.add(len(q))
    me.loops.foreach_set("vertex_index", faces.ravel().astype("i"))
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, len(q), 4, dtype="i"))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    for key, val in (("albedo", c), ("face", n)):
        a = me.color_attributes.new(key, "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.concatenate([val, np.ones((len(val), 1))], 1).astype("f").ravel())
    cam = bpy.data.cameras.new("c")
    cam.type, cam.ortho_scale, cam.clip_end = "ORTHO", across * max(1, h / w), 200
    co = bpy.data.objects.new("c", cam)
    co.location, co.rotation_euler = (0, -60, across * h / w / 2 - below), (math.pi / 2, 0, 0)
    bpy.context.collection.objects.link(co)
    s.camera, s.render.film_transparent = co, True
    s.render.resolution_x, s.render.resolution_y = w, h
    s.view_settings.view_transform = "Raw"
    s.render.image_settings.file_format, s.render.image_settings.color_depth = "OPEN_EXR", "32"
    s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.pixel_filter_type, s.cycles.filter_width = False, 0, "BLACKMAN_HARRIS", 1.3
    s.render.threads_mode, s.render.threads = "FIXED", 2
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    end, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], end.inputs[0])
    me.materials.append(mat)
    att = nt.nodes.new("ShaderNodeAttribute")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples, ao.inputs["Distance"].default_value = 6, 2.4
    got = {}
    for key, spp in (("albedo", 24), ("face", 24), ("ao", 40)):
        att.attribute_name = key
        nt.links.new((ao.outputs["AO"] if key == "ao" else att.outputs["Color"]), em.inputs[0])
        s.cycles.samples = spp
        path = os.path.join(OUT, f"card-{name}-{key}.exr")
        s.render.filepath = path
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = "Non-Color"
        a = np.empty(w * h * 4, "f")
        im.pixels.foreach_get(a)
        got[key] = a.reshape(h, w, 4)[::-1]
    alpha = np.clip(got["albedo"][..., 3], 0, 1)
    rgb = np.concatenate([got["albedo"][..., :3], got["face"][..., :1], got["face"][..., 2:3], got["ao"][..., :1]], -1)
    rgb = rgb / np.maximum(alpha, 1e-3)[..., None]
    np.save(os.path.join(OUT, f"card-{name}.npy"), np.concatenate([rgb, alpha[..., None]], -1).astype("f"))
    print(name, len(faces), "quads", round(float(alpha.mean()), 3), flush=True)


def bleed(img, alpha, rounds=7):
    """Push leaf colour out under the transparent parts, so mipmaps do not pick up a fringe."""
    num, den, out = img * alpha[..., None], alpha.copy(), img.copy()
    filled = alpha > 0.35
    for k in range(rounds):
        for ax in (0, 1):
            for sh in (1 << k, -(1 << k)):
                num, den = num + 0.5 * np.roll(num, sh, ax), den + 0.5 * np.roll(den, sh, ax)
        fresh = ~filled & (den > 0.02)
        out[fresh] = (num / np.maximum(den, 1e-6)[..., None])[fresh]
        filled |= fresh
    return out


def sheet():
    a = np.zeros((2048, 2048, 7), "f")
    for name, (_, x, y, w, h, _, _) in CELLS.items():
        c = np.load(os.path.join(OUT, f"card-{name}.npy"))
        c[..., :6] = bleed(c[..., :6], c[..., 6])
        c[[0, 1, -1, -2], :, 6] = 0
        c[:, [0, 1, -1, -2], 6] = 0
        a[y:y + h, x:x + w] = c
    srgb = lambda v: np.where(v < 0.0031308, 12.92 * v, 1.055 * np.maximum(v, 1e-6) ** (1 / 2.4) - 0.055)
    # Foliage is dark; store it brighter for precision (the site divides by two).
    col = Image.fromarray((np.clip(np.concatenate([srgb(np.clip(a[..., :3] * 2, 0, 1)), a[..., 6:]], -1), 0, 1) * 255 + 0.5).astype("u1"), "RGBA")
    nrm = Image.fromarray((np.clip(np.concatenate([a[..., 3:5] * 0.5 + 0.5, a[..., 5:6]], -1), 0, 1) * 255 + 0.5).astype("u1"))
    for tag, n, q in (("", 2048, 74), ("-light", 1024, 74)):
        col.resize((n, n), Image.LANCZOS).save(os.path.join(SRC, f"foliage{tag}.webp"), quality=q, alpha_quality=60, method=6)
        nrm.resize((n // 2, n // 2), Image.LANCZOS).save(os.path.join(SRC, f"foliage-normal{tag}.webp"), quality=78, method=6)
        print(tag or "full", *(os.path.getsize(os.path.join(SRC, f"foliage{s}{tag}.webp")) // 1024 for s in ("", "-normal")), "KB")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) == 2:
        photograph(sys.argv[1])
    else:
        import subprocess
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            if max(pool.map(lambda n: subprocess.run([sys.executable, __file__, n]).returncode, CELLS)):
                sys.exit(1)
        sheet()
