"""Builds every model of the lake. Run: python3 build.py [name ...]   (needs `pip install bpy`)"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
NAME, CARVED = os.path.join(HERE, "anek-name.ttf"), os.path.join(HERE, "anek-carved.ttf")
UPRIGHT = rot(rx=math.pi / 2)  # xy artwork turned to face -y


# --- the ruin the heron stands on, after the hero footage -----------------------
def ruin():
    rng = np.random.default_rng(4)
    p = Part(4)
    # A crescent of rubble: tall at the right, broken down to the left.
    height = lambda t: np.interp(t, [0, 0.12, 0.3, 0.5, 0.66, 0.8, 0.93, 1], [0.35, 0.75, 0.62, 0.72, 1.02, 1.62, 1.8, 1.25])
    arc = lambda t: np.array([-1.75 + 3.5 * t, 0.75 * math.sin(math.pi * t) ** 1.2, 0])
    z = -0.35
    while z < 1.9:
        dz = rng.uniform(0.15, 0.23)
        t = rng.uniform(0, 0.04)
        while t < 1:
            L = rng.uniform(0.24, 0.52)
            if z + dz * 0.6 < height(t) * rng.uniform(0.94, 1.03):
                tan = arc(min(t + 0.01, 1)) - arc(max(t - 0.01, 0))
                ang = math.atan2(tan[1], tan[0])
                for row in (-1, 0, 1):
                    if abs(row) and rng.random() < 0.06:
                        continue
                    q = arc(t) + np.array([-math.sin(ang), math.cos(ang), 0]) * (row * 0.27 + rng.normal(0, 0.025))
                    p.add(box((L * rng.uniform(0.9, 1.05), rng.uniform(0.26, 0.38), dz * rng.uniform(0.86, 1.2)), 0.075, 0.05, 0.05, 3.6, rng.integers(1e9)),
                          q + [0, 0, z + dz / 2], rot(rng.normal(0, 0.09), rng.normal(0, 0.09), ang + rng.normal(0, 0.16)))
            t += L * 0.98 / 3.7
        z += dz * 0.97
    for x, y, r in [(-2.35, -0.25, 0.34), (-2.75, 0.1, 0.22), (-2.1, -0.75, 0.2), (2.15, 0.2, 0.28), (1.3, -0.8, 0.24), (-3.4, -0.5, 0.15), (0.3, -0.95, 0.16)]:
        p.add(boulder(r, rng.integers(1e9), 4), (x, y, r * 0.12), rot(rz=rng.uniform(0, 6)))
    o = p.object("ruin", 40)
    finish_stone(o, 0.9)


def letters():
    for i, word in enumerate(["Pranav", "Tharoor"]):
        v, f = text(word, 10, 0.16, NAME, 10)
        v[:, 0] -= v[:, 0].min()
        Part().add((v, f), r=UPRIGHT).object(word.lower(), 30)


# --- lamp tower ------------------------------------------------------------------
TIERS = [4.7, 7.1, 9.5, 11.9, 14.3]
DATES = ["May 2018", "May 2019", "Jan 2020", "Feb 2022", "Mar 2022"]


def shaft(z):
    return 1.22 - 0.045 * (z - 3)


def ghat(p, rng, half, top, levels, rise=0.4, tread=0.85, skip=0.03):
    """Square flight of steps running down into the water on every side."""
    for k in range(levels):
        z, w = top - k * rise, half + k * tread
        for side in range(4):
            x = -w
            while x < w - 0.2:
                L = min(rng.uniform(1.1, 2.1), w - x)
                if rng.random() > skip or k == 0:
                    q = np.array([x + L / 2, -w + 0.5, z - rise / 2 - 0.02])
                    R = rot(rz=side * math.pi / 2)
                    sink = 0.0 if rng.random() > 0.12 else rng.uniform(0.02, 0.07)
                    p.add(box((L - 0.012, 1.06, rise + 0.05), 0.24, 0.035, 0.012, 1.8, rng.integers(1e9)), R @ (q - [0, 0, sink]),
                          R @ rot(rng.normal(0, 0.006), rng.normal(0, 0.006), rng.normal(0, 0.006)))
                x += L


def paving(p, rng, half, z):
    y = -half
    while y < half - 0.1:
        d = min(rng.uniform(0.7, 1.2), half - y)
        x = -half
        while x < half - 0.1:
            L = min(rng.uniform(0.9, 1.9), half - x)
            p.add(box((L - 0.02, d - 0.02, 0.3), 0.3, 0.025, 0.008, 1.8, rng.integers(1e9)), (x + L / 2, y + d / 2, z - 0.15 + rng.normal(0, 0.008)))
            x += L
        y += d


def lamp_bowl(scale=1.0):
    prof = [(0.03, -0.1), (0.07, -0.08), (0.13, -0.03), (0.19, 0.05), (0.2, 0.08), (0.17, 0.08), (0.12, 0.03), (0.02, 0.015)]
    v, f = lathe(prof, 36)
    flute = 1 + 0.09 * (np.abs(np.cos(np.arctan2(v[:, 1], v[:, 0]) * 4.5)) - 0.6)
    v[:, :2] *= np.where(np.arange(len(v)) < 36 * 4, flute, 1)[:, None]
    return v * scale, f


def outline(u):
    """Points on an octagon of unit inradius. u counts faces: 0 is the middle of one, 0.5 the corner after it."""
    k = np.round(u)
    a, t = k * TAU / 8, (u - k) * 2 * math.tan(TAU / 16)
    return np.stack([np.cos(a) - np.sin(a) * t, np.sin(a) + np.cos(a) * t], -1)


def blocks(p, rng, z0, z1, cuts, joint=0.02):
    """One octagonal course laid as separate blocks, each with softened edges and its own piece of granite."""
    n = max(3, int((z1 - z0) / 0.12))
    off = rng.uniform(-50, 50, 3)
    for a, b in zip(cuts, [*cuts[1:], cuts[0] + 8]):
        u = np.unique(np.concatenate([np.linspace(a + 0.012, b - 0.012, 20), [a + 0.045, b - 0.045], np.arange(math.ceil(a - 0.5), b - 0.5) + 0.5]))
        ends = np.array([-0.2, *([-joint] + [0] * (len(u) - 2) + [-joint]), -0.2])
        ring = outline(np.array([u[0], *u, u[-1]]))
        z = np.array([z0, *np.linspace(z0 + joint, z1 - joint, n), z1])
        soft = np.array([-joint * 1.3, *([0] * n), -joint * 1.3])
        r = np.interp(z, [z0, z1], [shaft(z0), shaft(z1)]) * (1 + rng.normal(0, 0.004))
        v = np.concatenate([(r[:, None, None] + soft[:, None, None] + ends[None, :, None]) * ring[None], np.broadcast_to(z[:, None, None], (len(z), len(ring), 1))], -1).reshape(-1, 3)
        d = v * [1, 1, 0] / np.linalg.norm(v[:, :2], axis=1, keepdims=True)
        v = v + d * (0.012 * fbm(v * 2.4 + off, 4, 3))[:, None]
        m = len(ring)
        p.add((v, [[k * m + i, k * m + i + 1, (k + 1) * m + i + 1, (k + 1) * m + i] for k in range(len(z) - 1) for i in range(m - 1)]))


def petal(path, width, cup, thick=0.03):
    """A carved petal: closed, pointed, hollowed across. path runs (radius, z) from foot to tip."""
    path, n, m = np.asarray(path), len(path), 7
    x, t = np.linspace(-1, 1, m), np.linspace(0, 1, n)
    half = width * np.sin(math.pi * (0.22 + 0.78 * t)) ** 0.75 + 0.003  # never quite a point: that has no normal
    skins = []
    for deep in (0, thick):
        r = path[:, 0][:, None] - cup * x**2 * np.sin(math.pi * np.minimum(1, t + 0.25))[:, None] - deep * (1 - 0.7 * x**2)
        ridge = 0.018 * np.exp(-((x / 0.18) ** 2)) * (deep == 0)
        a = half[:, None] * x / path[:, 0][:, None]
        skins.append(np.stack([(r + ridge) * np.cos(a), (r + ridge) * np.sin(a), np.broadcast_to(path[:, 1][:, None], r.shape)], -1))
    v = np.concatenate(skins).reshape(-1, 3)
    at = lambda s, i, j: s * n * m + i * m + j
    f = [[at(0, i, j), at(0, i, j + 1), at(0, i + 1, j + 1), at(0, i + 1, j)] for i in range(n - 1) for j in range(m - 1)]
    f += [[at(1, i, j), at(1, i + 1, j), at(1, i + 1, j + 1), at(1, i, j + 1)] for i in range(n - 1) for j in range(m - 1)]
    for j, s in ((0, 1), (m - 1, 0)):
        f += [[at(s, i, j), at(1 - s, i, j), at(1 - s, i + 1, j), at(s, i + 1, j)] for i in range(n - 1)]
    return v, f


def tower():
    rng = np.random.default_rng(11)
    p, fine = Part(11), Part(12)  # fine: small carving, thinned less when packed
    ghat(p, rng, 5.2, 1.5, 6)
    paving(p, rng, 4.2, 1.5)
    # Plinth: square, then octagonal mouldings.
    for w, z, h in [(4.6, 1.5, 0.45), (4.0, 1.95, 0.4)]:
        n = 3
        for i in range(n):
            for j in range(n):
                if i in (0, n - 1) or j in (0, n - 1):
                    s = w / n
                    p.add(box((s - 0.015, s - 0.015, h), 0.2, 0.03, 0.01, 2, rng.integers(1e9)), (-w / 2 + s * (i + 0.5), -w / 2 + s * (j + 0.5), z + h / 2))
    ring = lambda r, z, h, bulge=0.12: [(r, z), (r + bulge * 0.6, z + h * 0.15), (r + bulge, z + h * 0.4), (r + bulge, z + h * 0.6), (r + bulge * 0.6, z + h * 0.85), (r, z + h)]
    p.add(lathe(ring(1.7, 2.35, 0.34, 0.12), 8, 8, rough=0.012, seed=1))
    p.add(lathe([(1.62, 2.69), (1.42, 2.78), (1.36, 2.9), (1.36, 3.0)], 8, 8, rough=0.01, seed=2))
    # Shaft, course by course, with a lamp tier every four or five.
    p.add(lathe([(shaft(2.9) - 0.05, 2.9), (shaft(15.3) - 0.05, 15.3)], 8))  # a solid core, so no light comes through the joints
    z, k = 3.0, 0
    while z < 15.2:
        h = rng.uniform(0.44, 0.6)
        # Joints stagger from course to course, and keep off the faces that carry dates.
        blocks(p, rng, z, z + h, [f + (0.27 if (f // 2 + k) % 2 else -0.27) + rng.normal(0, 0.03) for f in (1, 3, 5, 7)])
        z += h
        k += 1
    lamps = []
    for t, tz in enumerate(TIERS):
        r = shaft(tz)
        p.add(lathe(ring(r - 0.02, tz - 0.62, 0.2, 0.09), 8, 6, rough=0.008, seed=30 + t))
        p.add(lathe([(r, tz - 0.4), (r + 0.1, tz - 0.36), (r + 0.17, tz - 0.27), (r + 0.17, tz - 0.21), (r, tz - 0.16)], 8, 6, rough=0.008, seed=40 + t))
        reach = 0.86 - 0.06 * t
        for i in range(8):
            a = (i + 0.5) * TAU / 8
            R = rot(rz=a)
            # An eight-sided arm with collars, and under it a square stem that ends in a scroll.
            arm = spline([(r - 0.1, 0, tz - 0.46), (r + reach * 0.35, 0, tz - 0.44), (r + reach * 0.75, 0, tz - 0.26), (r + reach, 0, tz - 0.06)], 61)
            p.add(sweep(arm[::6], np.linspace(0.125, 0.07, 11), 8, tilt=TAU / 16), r=R)
            for i0, wide in ((22, 0.142), (28, 0.128), (54, 0.108)):
                p.add(sweep(arm[i0 : i0 + 4], [wide * 0.86, wide, wide, wide * 0.86], 8, tilt=TAU / 16), r=R)
            drop = spline([(r + 0.06, 0, tz - 0.98), (r + 0.17, 0, tz - 0.86), (r + 0.24, 0, tz - 0.7), (r + 0.4, 0, tz - 0.5)], 9)
            p.add(sweep(drop, np.linspace(0.07, 0.1, 9), 4, 0.9, tilt=math.pi / 4), r=R)
            roll = [(0.02, -0.1), (0.045, -0.1), (0.05, -0.075), (0.09, -0.075), (0.105, -0.06), (0.105, 0.06), (0.09, 0.075), (0.05, 0.075), (0.045, 0.1), (0.02, 0.1)]
            fine.add(lathe(roll, 14), R @ np.array([r * 1.06 + 0.04, 0, tz - 1.0]), R @ rot(rx=math.pi / 2))
            at = R @ np.array([r + reach, 0, tz])
            p.add(lamp_bowl(1.05 - 0.05 * t), at)
            lamps.append(at + [0, 0, 0.17])
        # A ledge hung with lotus petals, a string of beads above it, and a medallion on every face without a date.
        for i in range(40):
            u = (i + 0.5) / 5
            v, f = petal([(r + 0.05 + 0.03 * math.sin(q * 3) - 0.08 * q**4, tz - 0.6 - 0.24 * q) for q in np.linspace(0, 1, 6)], 0.098, 0.022, 0.02)
            c = np.linalg.norm(outline(np.array(u)))
            fine.add((v + [(c - 1) * r, 0, 0], [q[::-1] for q in f[: 5 * 6]]), r=rot(rz=u * TAU / 8))
            x, y = outline(np.array(u)) * (r + 0.075)
            fine.add(lathe([(0.012, -0.03), (0.035, -0.014), (0.038, 0.008), (0.02, 0.032), (0.004, 0.038)], 8), (x, y, tz - 0.15))
        for i in range(8):
            if i % 8 != (2 * t - 2) % 8:
                a, rr = i * TAU / 8, shaft(tz - 1.5)
                fine.add(rosette(0.29 - 0.015 * t, 0.05, 8, 7), (rr * math.cos(a), rr * math.sin(a), tz - 1.5), rot(rz=a + math.pi / 2) @ UPRIGHT)
        # The date each role began, cut on the face the climb looks at.
        th = -math.pi / 2 + t * math.pi / 2
        R = rot(rz=th + math.pi / 2) @ UPRIGHT
        rr = shaft(tz - 1.4) + 0.004
        for word, size, drop in zip(DATES[t].split(), (0.2 - 0.012 * t, 0.37 - 0.03 * t), (1.27, 1.66)):
            fine.add(text(word, size, 0.02, CARVED, 4), (rr * math.cos(th), rr * math.sin(th), tz - drop), R, color=(1, 0, 1))
    top = 15.25
    p.add(lathe([(0.6, top - 0.1), (0.86, top + 0.02), (0.95, top + 0.12), (0.95, top + 0.22), (0.6, top + 0.3), (0.36, top + 0.44), (0.34, top + 0.6), (0.62, top + 0.8), (0.86, top + 1.0),
                 (0.9, top + 1.12), (0.8, top + 1.12), (0.55, top + 0.96), (0.05, top + 0.9)], 16, 2, rough=0.006, seed=77))
    lamps.append(np.array([0, 0, top + 1.45]))
    for i in range(24):  # the crown: two rings of petals round the bowl
        out = 0.07 if i % 2 else 0
        fine.add(petal(spline([(0.4 + out, top + 0.5), (0.72 + out, top + 0.64), (0.93 + out, top + 0.86), (1.0 + 1.5 * out, top + 1.08 - out)], 9), 0.17, 0.07, 0.05), r=rot(rz=i * TAU / 24))
    for i in range(22):
        a, d = rng.uniform(0, TAU), rng.uniform(10.3, 12.5)
        r = rng.uniform(0.3, 1.25)
        p.add(boulder(r, rng.integers(1e9), 4), (d * math.cos(a), d * math.sin(a), rng.uniform(-0.25, 0.1) * r), rot(rz=rng.uniform(0, 6)))
    for o in [p.object("tower", 38), fine.object("tower-carving", 38)]:
        finish_stone(o, 2.6, lamps, 9)
    np.savetxt(os.path.join(OUT, "tower-lamps.txt"), np.array(lamps), fmt="%.3f")


# --- gate, after the stone balance frames at Hampi ----------------------------------
def pillar(p, rng, x, H=5.6, w=0.62):
    def block(z0, h, s):
        p.add(box((s, s, h), 0.13, 0.022, 0.007, 2.4, rng.integers(1e9)), (x, 0, z0 + h / 2))
        for side in range(4):
            R = rot(rz=side * math.pi / 2)
            p.add(rosette(min(s, h) * 0.38, 0.035), np.array([x, 0, z0 + h / 2]) + R @ [0, -s / 2 - 0.002, 0], R @ UPRIGHT)

    for i, (s, h) in enumerate([(2.1, 0.42), (1.55, 0.36), (1.12, 0.3)]):
        z = -0.32 + [0, 0.42, 0.78][i]
        for a in (-1, 1):
            for b in (-1, 1):
                p.add(box((s / 2 - 0.01, s / 2 - 0.01, h), 0.16, 0.03, 0.012, 2, rng.integers(1e9)), (x + a * s / 4, b * s / 4, z + h / 2))
    z = 0.74
    block(z, 1.15, w + 0.06)
    z += 1.15
    neck = lambda z0, h: p.add(lathe([(w * 0.47, z0), (w * 0.47, z0 + h * 0.22), (w * 0.53, z0 + h * 0.27), (w * 0.53, z0 + h * 0.33), (w * 0.42, z0 + h * 0.38), (w * 0.42, z0 + h * 0.62),
                                      (w * 0.53, z0 + h * 0.67), (w * 0.53, z0 + h * 0.73), (w * 0.47, z0 + h * 0.78), (w * 0.47, z0 + h)], 16, 2, rough=0.004, seed=int(z0 * 9)), (x, 0, 0))
    neck(z, 0.95)
    z += 0.95
    block(z, 0.66, w)
    z += 0.66
    neck(z, 0.85)
    z += 0.85
    block(z, 0.6, w)
    z += 0.6
    p.add(lathe([(w * 0.4, z), (w * 0.55, z + 0.1), (w * 0.72, z + 0.2), (w * 0.76, z + 0.28), (w * 0.6, z + 0.32)], 16, 2, rough=0.004), (x, 0, 0))
    z += 0.3
    # Corbels carrying the lintel.
    for d in (-1, 1):
        arm = spline([(x, 0, z + 0.14), (x + d * 0.5, 0, z + 0.13), (x + d * 0.8, 0, z + 0.2), (x + d * 0.95, 0, z + 0.31), (x + d * 0.84, 0, z + 0.36)], 14)
        p.add(sweep(arm, np.interp(np.linspace(0, 1, 14), [0, 0.6, 1], [0.24, 0.19, 0.07]), 4, 1.3, tilt=math.pi / 4))
    return z + 0.33


def gate():
    rng = np.random.default_rng(21)
    p = Part(21)
    half = 2.0
    for x in (-half, half):
        z = pillar(p, rng, x)
    p.add(box((5.7, 0.66, 0.62), 0.16, 0.03, 0.01, 1.6, 5), (0, 0, z + 0.31))
    p.add(box((6.0, 0.86, 0.16), 0.16, 0.03, 0.008, 1.6, 6), (0, 0, z + 0.7))
    p.add(box((5.5, 0.6, 0.22), 0.16, 0.03, 0.008, 1.6, 7), (0, 0, z + 0.88))
    for x in np.linspace(-2.5, 2.5, 21):
        p.add(lathe([(0.085, 0), (0.1, 0.05), (0.07, 0.12), (0.02, 0.17)], 8), (x, -0.24, z + 0.98))
        p.add(lathe([(0.085, 0), (0.1, 0.05), (0.07, 0.12), (0.02, 0.17)], 8), (x, 0.24, z + 0.98))
    fin = [(0.2, 0), (0.24, 0.06), (0.15, 0.12), (0.12, 0.17), (0.25, 0.3), (0.29, 0.42), (0.24, 0.54), (0.1, 0.62), (0.09, 0.67), (0.13, 0.72), (0.06, 0.82), (0.01, 1.0)]
    for x, s in [(-2.2, 0.9), (0, 1.35), (2.2, 0.9)]:
        p.add(lathe([(r * s, h * s) for r, h in fin], 18), (x, 0, z + 0.97))
    # Rings under the lintel, where the scales once hung.
    for x in (-0.75, 0, 0.75):
        a = np.linspace(-0.15 * math.pi, 1.15 * math.pi, 14)
        p.add(sweep(np.stack([x + 0.13 * np.cos(a), 0 * a, z - 0.12 - 0.13 * np.sin(a)], -1), 0.04, 6))
    finish_stone(p.object("gate", 38), 1.6)


# --- bell pavilion ------------------------------------------------------------------
def pavilion():
    rng = np.random.default_rng(31)
    p = Part(31)
    ghat(p, rng, 3.7, 1.15, 5, rise=0.38, tread=0.7)
    paving(p, rng, 2.7, 1.15)
    H, half, w = 1.15, 2.05, 0.46
    for x in (-half, half):
        for y in (-half, half):
            p.add(box((0.86, 0.86, 0.3), 0.14, 0.03, 0.01, 2, rng.integers(1e9)), (x, y, H + 0.15))
            z = H + 0.3
            for h, kind in [(0.8, "sq"), (0.5, "oct"), (0.5, "sq"), (0.5, "oct"), (0.42, "sq")]:
                if kind == "sq":
                    p.add(box((w, w, h), 0.12, 0.02, 0.006, 2.4, rng.integers(1e9)), (x, y, z + h / 2))
                    for side in range(4):
                        R = rot(rz=side * math.pi / 2)
                        p.add(rosette(0.17, 0.028), np.array([x, y, z + h / 2]) + R @ [0, -w / 2 - 0.002, 0], R @ UPRIGHT)
                else:
                    p.add(lathe([(w * 0.46, z), (w * 0.46, z + h * 0.3), (w * 0.53, z + h * 0.38), (w * 0.53, z + h * 0.62), (w * 0.46, z + h * 0.7), (w * 0.46, z + h)], 16, 2, rough=0.004), (x, y, 0))
                z += h
            p.add(lathe([(w * 0.42, z), (w * 0.6, z + 0.09), (w * 0.85, z + 0.2), (w * 0.85, z + 0.27)], 16, 2), (x, y, 0))
            for d in range(4):
                R = rot(rz=d * math.pi / 2)
                arm = spline([(0, 0, z + 0.36), (0.42, 0, z + 0.35), (0.66, 0, z + 0.42), (0.74, 0, z + 0.52)], 9)
                p.add(sweep(arm, np.linspace(0.15, 0.07, 9), 4, 1.1, tilt=math.pi / 4), (x, y, 0), R)
    z += 0.5
    for s in (-half, half):
        p.add(box((5.0, 0.42, 0.36), 0.16, 0.025, 0.008, 1.6, rng.integers(1e9)), (0, s, z + 0.18))
        p.add(box((0.42, 3.7, 0.36), 0.16, 0.025, 0.008, 1.6, rng.integers(1e9)), (s, 0, z + 0.18))
    p.add(box((0.3, 4.1, 0.28), 0.16, 0.025, 0.008, 1.6, 9), (0, 0, z + 0.2))
    p.add(box((4.4, 4.4, 0.12), 0.3, 0.02, 0.006, 1.6, 10), (0, 0, z + 0.42))
    # Sloping stone eave, then a stepped roof.
    e = z + 0.46
    p.add(lathe([(2.2, e - 0.02), (3.1, e - 0.34), (3.22, e - 0.34), (3.2, e - 0.24), (2.95, e - 0.04), (2.6, e + 0.14), (2.35, e + 0.24)], 4, 22, rough=0.016, seed=3))
    for r, y0, h in [(2.2, 0.2, 0.34), (1.85, 0.54, 0.32), (1.5, 0.86, 0.3), (1.15, 1.16, 0.28)]:
        y = e + y0
        p.add(lathe([(r, y), (r + 0.09, y + 0.05), (r + 0.09, y + 0.12), (r - 0.05, y + 0.16), (r - 0.07, y + h), (r - 0.12, y + h + 0.02)], 4, 16, rough=0.01, seed=int(r * 100)))
        n = int(r * 3.2)
        for side in range(4):
            R = rot(rz=side * math.pi / 2)
            for i in range(n):
                p.add(lathe([(0.1, 0), (0.13, 0.05), (0.1, 0.13), (0.03, 0.2)], 8), R @ np.array([(i - (n - 1) / 2) * 2 * r / n, -r + 0.02, y + h * 0.5]))
    y = e + 1.44
    p.add(lathe([(0.8, y), (0.95, y + 0.1), (0.98, y + 0.3), (0.86, y + 0.55), (0.6, y + 0.78), (0.3, y + 0.9), (0.2, y + 0.95)], 8, 5, rough=0.008))
    p.add(lathe([(0.2, y + 0.92), (0.3, y + 1.0), (0.16, y + 1.08), (0.14, y + 1.13), (0.3, y + 1.26), (0.32, y + 1.38), (0.22, y + 1.5), (0.09, y + 1.56), (0.12, y + 1.62), (0.05, y + 1.74), (0.01, y + 1.95)], 18))
    for i in range(12):
        a, d = rng.uniform(0, TAU), rng.uniform(7.2, 8.6)
        r = rng.uniform(0.25, 0.8)
        p.add(boulder(r, rng.integers(1e9), 4), (d * math.cos(a), d * math.sin(a), -0.1 * r), rot(rz=rng.uniform(0, 6)))
    corners = [(sx * 2.75, sy * 2.75, H + 0.25) for sx in (-1, 1) for sy in (-1, 1)]
    for c in corners:
        p.add(lamp_bowl(1.1), np.array(c) - [0, 0, 0.13])
    o = p.object("pavilion", 38)
    finish_stone(o, 2.2, corners + [(0, -0.9, H + 1.7)], 11)
    # The bell swings from its own pivot.
    b = Part(3)
    bronze = (0.42, 0.27, 0.12)
    drop = 1.0
    prof = [(0.0, 0.0), (0.1, -0.005), (0.2, -0.04), (0.27, -0.12), (0.3, -0.24), (0.315, -0.26), (0.315, -0.29), (0.305, -0.31), (0.33, -0.5), (0.38, -0.68), (0.4, -0.7), (0.4, -0.74), (0.41, -0.76), (0.49, -0.86), (0.52, -0.92), (0.5, -0.94), (0.44, -0.86), (0.3, -0.5), (0.26, -0.2), (0.02, -0.08)]
    b.add(lathe(prof, 48, cap=False), (0, 0, -drop), color=bronze)
    for i in range(9):
        a = np.linspace(0, TAU, 13)
        link = np.stack([0.045 * np.cos(a), 0 * a, 0.075 * np.sin(a)], -1)
        b.add(sweep(link, 0.014, 6, cap=False), (0, 0, -0.06 - i * 0.107), rot(rz=(i % 2) * math.pi / 2), color=(0.2, 0.17, 0.14))
    b.add(sweep([(0, 0, -drop - 0.1), (0, 0, -drop - 0.5), (0, 0, -drop - 0.88)], 0.018, 6), color=(0.2, 0.17, 0.14))
    b.add(lathe([(0.02, -0.1), (0.07, -0.06), (0.08, 0), (0.05, 0.07), (0.02, 0.1)], 12), (0, 0, -drop - 0.92), color=(0.2, 0.17, 0.14))
    bell = b.object("bell", 40)
    finish_plain(bell, 0.4, 0.5)


# --- growing things --------------------------------------------------------------------
def leaf(L, w, bend=0.3, fold=0.25, n=5):
    v, f = [], []
    for i in range(n + 1):
        t = i / n
        x = L * t
        half = w * math.sin(math.pi * min(1, t * 0.92 + 0.06)) ** 0.8
        z = -bend * L * t * t
        v += [[x, -half, z + half * fold], [x, 0, z], [x, half, z + half * fold]]
    for i in range(n):
        a = i * 3
        f += [[a, a + 3, a + 4, a + 1], [a + 1, a + 4, a + 5, a + 2]]
    return np.array(v), f


def aim(d, spin=0.0):
    """Rotation taking +x to direction d."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    u = np.array([0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
    y = np.cross(u, d)
    y /= np.linalg.norm(y)
    return np.stack([d, y, np.cross(d, y)], 1) @ rot(rx=spin)


def frangipani():
    rng = np.random.default_rng(6)
    wood, leaves = Part(1), Part(2)
    # Rounded petals, each tucked under the next like a pinwheel; yellow at the throat.
    k, half = np.linspace(0, 1, 5), 0.036 * np.array([0.12, 0.62, 1, 0.92, 0.35])
    petal = np.stack([np.stack([0.074 * k, e * half, 0.026 * k**1.5 + 0.011 * e * k], -1) for e in (-1, 1)], 1).reshape(-1, 3), [[i, i + 2, i + 3, i + 1] for i in range(0, 8, 2)]
    blush = np.repeat(np.array([0.95, 0.5, 0.06]) + (np.array([0.9, 0.87, 0.78]) - [0.95, 0.5, 0.06]) * np.clip(k * 2.2 - 0.2, 0, 1)[:, None], 2, 0)

    def grow(at, d, L, r, depth):
        bend = rng.normal(0, 0.12, 3)
        end = at + d * L + bend * L * 0.4
        path = spline([at, at + d * L * 0.5 + bend * L, end], 7)
        wood.add(sweep(path, np.linspace(r, r * 0.8, 7), 9 if depth < 3 else 6), color=np.array([0.3, 0.27, 0.23]) * rng.uniform(0.85, 1.1))
        if depth == 6:
            for i in range(11):  # a whorl at the tip, older leaves lower and yellower, midrib pale
                a = i * 2.4 + rng.uniform(-0.3, 0.3)
                out = np.array([math.cos(a), math.sin(a), 0.95 - 0.11 * i + rng.uniform(-0.15, 0.15)])
                g = np.array([0.085, 0.175, 0.045]) * rng.uniform(0.75, 1.35) + np.array([0.09, 0.05, 0]) * (rng.random() < 0.08)
                leaves.add(leaf(rng.uniform(0.32, 0.5) * (0.7 + 0.03 * i), 0.068, rng.uniform(0.25, 0.6), 0.3, 4), end - d * 0.012 * i, aim(out))
                leaves.c[-1] = np.tile([g, g * 1.7 + 0.03, g], (5, 1))
            if rng.random() < 0.6:
                for _ in range(5):
                    c = end + rng.normal(0, 0.06, 3) + d * 0.15
                    R = aim(d + rng.normal(0, 0.4, 3)) @ rot(ry=math.pi / 2)
                    for i in range(5):
                        a = i * TAU / 5
                        leaves.add(petal, c, R @ rot(rz=a))
                        leaves.c[-1] = blush
            return
        n = 3 if depth in (0, 1, 3) else 2
        spin = rng.uniform(0, TAU)
        for i in range(n):
            a = spin + i * TAU / n + rng.normal(0, 0.2)
            side = np.cross(d, [0.3, 0.2, 0.9])
            side /= np.linalg.norm(side)
            other = np.cross(d, side)
            nd = d * 0.74 + (side * math.cos(a) + other * math.sin(a)) * rng.uniform(0.5, 0.72) + np.array([0, 0, 0.12])
            grow(end, nd / np.linalg.norm(nd), L * rng.uniform(0.68, 0.86), r * 0.72, depth + 1)

    grow(np.array([0, 0, -0.1]), np.array([0.16, 0.05, 1]) / 1.014, 1.25, 0.21, 0)
    finish_plain(wood.object("wood", 60), 0.8)
    finish_plain(leaves.object("leaves", 0), 0.8, 0.45)


def shore():
    """Small instanced plants: lily pad, lotus, reeds, and the ground for the far islands."""
    rng = np.random.default_rng(9)
    n, v, f = 26, [[0, 0, 0.012]], []
    for r in (0.55, 0.93, 1.0):
        for i in range(n):
            a = 0.13 + (TAU - 0.26) * i / (n - 1)
            rr = r * (1 + 0.025 * math.sin(a * 7))
            v.append([rr * math.cos(a), rr * math.sin(a), 0.012 + 0.045 * max(0, r - 0.8) / 0.2 * (0.6 + 0.4 * math.sin(a * 5)) + 0.004 * math.cos(a * 17) * r])
    f = [[0, 1 + i, 2 + i] for i in range(n - 1)]
    for k in range(2):
        f += [[1 + k * n + i, 1 + (k + 1) * n + i, 2 + (k + 1) * n + i, 2 + k * n + i] for i in range(n - 1)]
    pad = Part().add((np.array(v), f), color=(0.115, 0.19, 0.075)).object("pad", 0)
    c = read(pad)
    P = np.array(v)
    a, r = np.arctan2(P[:, 1], P[:, 0]), np.hypot(P[:, 0], P[:, 1])
    paint(pad, c * (0.85 + 0.3 * (np.cos(a * 9) > 0.55) * (r > 0.1) + 0.25 * r)[:, None] + np.array([0.05, 0.0, 0]) * (r > 0.95)[:, None])
    lot = Part()
    for ringi, (count, tilt, L, w) in enumerate([(9, 0.35, 0.3, 0.075), (8, 0.8, 0.29, 0.075), (6, 1.2, 0.25, 0.065)]):
        for i in range(count):
            a = i * TAU / count + ringi * 0.35
            pv, pf = leaf(L, w, -0.55, 0.75, 6)
            t = pv[:, :1] / L
            col = (1 - t) * np.array([0.9, 0.78, 0.74]) + t * np.array([0.78, 0.23, 0.36])
            R = rot(rz=a) @ rot(ry=-tilt)
            lot.v.append(pv @ R.T + [0, 0, 0.09])
            lot.f += [[j + lot.n for j in q] for q in pf]
            lot.c.append(col)
            lot.n += len(pv)
    lot.add(lathe([(0.03, 0.08), (0.05, 0.13), (0.06, 0.17), (0.01, 0.175)], 12), color=(0.72, 0.5, 0.12))
    lot.object("lotus", 0)
    reeds = Part()
    for _ in range(46):
        x, y = rng.normal(0, 0.24, 2)
        h, a = rng.uniform(0.6, 1.7), rng.uniform(0, TAU)
        lean = np.array([math.cos(a), math.sin(a), 0]) * rng.uniform(0.1, 0.6) * h
        t = np.linspace(0, 1, 6)[:, None]
        c = np.array([x, y, -0.2]) + np.array([0, 0, 1]) * h * t * (1 - 0.12 * t) + lean * t**2.2
        s = np.array([-math.sin(a), math.cos(a), 0]) * 0.014 * (1 - t**2 * 0.95)
        reeds.add((np.concatenate([c - s, c + s]), [[i, i + 6, i + 7, i + 1] for i in range(5)]), color=np.array([0.17, 0.18, 0.08]) * rng.uniform(0.6, 1.3))
    reeds.object("reeds", 0)
    # The ground an island stands on: one metre across, stretched to fit.
    k, m = np.meshgrid(np.linspace(0, 1, 9), np.arange(44), indexing="ij")
    a = m * TAU / 44
    q = np.stack([np.cos(a), np.sin(a), 0 * a], -1)
    rr = k * (1 + 0.16 * fbm(q * 1.4, 3, 5))
    v = np.stack([rr * np.cos(a), rr * np.sin(a), np.clip(1 - k**2.6, 0, 1) * (1 + 0.3 * fbm(q * k[..., None] * 3, 2, 8)) - 0.32], -1)
    f = [[i * 44 + j, (i + 1) * 44 + j, (i + 1) * 44 + (j + 1) % 44, i * 44 + (j + 1) % 44] for i in range(8) for j in range(44)]
    Part().add((v.reshape(-1, 3), f), color=(0, 0.7, 0)).object("mound", 0)


# --- grey heron: one topology, two poses ---------------------------------------------------
def heron():
    N = 44
    # x forward, z up, half-width; origin at the hip
    stand = [(-0.44, -0.2, 0.012), (-0.34, -0.15, 0.04), (-0.2, -0.06, 0.088), (-0.03, 0.03, 0.12), (0.1, 0.12, 0.108), (0.18, 0.22, 0.07), (0.19, 0.31, 0.045), (0.13, 0.39, 0.035), (0.075, 0.47, 0.031),
             (0.08, 0.555, 0.029), (0.14, 0.61, 0.036), (0.205, 0.615, 0.041), (0.265, 0.6, 0.028), (0.31, 0.585, 0.017), (0.4, 0.565, 0.011), (0.51, 0.545, 0.002)]
    fly = [(-0.47, 0.0, 0.012), (-0.36, 0.0, 0.045), (-0.2, 0.0, 0.085), (-0.03, 0.0, 0.112), (0.12, 0.0, 0.1), (0.23, -0.015, 0.07), (0.31, -0.05, 0.052), (0.36, -0.03, 0.043), (0.34, 0.03, 0.038),
           (0.32, 0.075, 0.036), (0.37, 0.115, 0.04), (0.44, 0.115, 0.041), (0.5, 0.1, 0.028), (0.545, 0.09, 0.017), (0.635, 0.075, 0.011), (0.745, 0.06, 0.002)]

    def build(pose, leg, folded):
        p = Part(2)
        s = spline(pose, N)
        path = np.stack([s[:, 0], 0 * s[:, 0], s[:, 1]], -1)
        v, f = sweep(path, np.maximum(s[:, 2], 0.002), 14, 0.82)
        t = np.repeat(np.linspace(0, 1, N), 14)
        low = np.tile(np.sin(np.arange(14) * TAU / 14), N)  # +1 back, -1 belly
        grey, pale, ink, bill = np.array([0.23, 0.26, 0.29]), np.array([0.62, 0.61, 0.58]), np.array([0.025, 0.028, 0.035]), np.array([0.5, 0.3, 0.09])
        w = np.clip((t - 0.3) / 0.12, 0, 1)[:, None]
        c = grey * (1 - w) + pale * w
        c = np.where((low < -0.3)[:, None] & (t < 0.42)[:, None], pale * 0.85, c)
        c = np.where((low < -0.93)[:, None] & (t > 0.36)[:, None] & (t < 0.62)[:, None], ink, c)
        c = np.where((low > 0.35)[:, None] & (t > 0.655)[:, None] & (t < 0.8)[:, None], ink, c)
        c = np.where((t > 0.815)[:, None], bill, c)
        p.add((v, f), color=None)
        p.c[-1] = c
        for side in (-1, 1):  # eye and crest
            e = spline(pose, N)[int(N * 0.755)]
            p.add(lathe([(0.0, -0.008), (0.007, -0.004), (0.008, 0), (0.007, 0.004), (0, 0.008)], 8), (e[0], side * 0.031, e[1] + 0.012), color=(0.75, 0.55, 0.1))
            h = spline(pose, N)[int(N * 0.69)]
            p.add(sweep(spline([(h[0], side * 0.012, h[1] + 0.02), (h[0] - 0.08, side * 0.02, h[1] - 0.005), (h[0] - 0.19, side * 0.03, h[1] - 0.06)], 6), np.linspace(0.008, 0.001, 6), 4), color=ink)
            L = np.array([(x, y * side, z) for x, y, z in leg])
            p.add(sweep(spline(L, 14), np.interp(np.linspace(0, 1, 14), [0, 0.2, 0.5, 0.56, 1], [0.034, 0.014, 0.0095, 0.012, 0.008]), 6), color=(0.2, 0.16, 0.09))
            foot = L[-1]
            for a in (-0.45, 0, 0.45, math.pi):
                toe = np.array([math.cos(a), math.sin(a), 0]) * (0.1 if a < 3 else 0.055)
                if not folded:
                    toe = np.array([-0.09, math.sin(a) * 0.012, 0])
                p.add(sweep([foot, foot + toe * 0.5 + [0, 0, 0.006], foot + toe], [0.007, 0.006, 0.002], 5), color=(0.2, 0.16, 0.09))
            # Feathers lie along the bird's own surface, each row tucked under the one in front of it.
            def skin(t, a, lift):
                x = np.clip(t, 0.012, 1) * (N - 1)
                c, r = [np.stack([np.interp(x, np.arange(N), q) for q in m.T], -1) for m in (path, np.maximum(s[:, 2:], 0.002))]
                along = np.stack([np.interp(x + 0.5, np.arange(N), q) - np.interp(x - 0.5, np.arange(N), q) for q in path.T], -1)
                along /= np.linalg.norm(along, axis=1, keepdims=True)
                up = np.cross(along, [0, 1, 0])
                out = side * 0.82 * np.cos(a) * np.array([0, 1.0, 0]) + math.sin(a) * up
                return c + out * (r + lift[:, None]), side * -math.sin(a) * np.array([0, 1.0, 0]) + math.cos(a) * up

            def feather(t0, a, L, wd, lift, col, tip):
                n = 5
                k = np.linspace(0, 1, n)
                mid, across = skin(t0 - k * L / 2.06, a, lift + 0.007 * k)
                half = (wd * np.sin(math.pi * np.minimum(1, 0.16 + 0.78 * k)) ** 0.7)[:, None]
                edge = skin(t0 - k * L / 2.06, a, lift + 0.007 * k - 0.003)[0]
                lv = np.stack([edge - across * half, mid, edge + across * half], 1).reshape(-1, 3)
                lf = [q for i in range(0, 3 * n - 3, 3) for q in ([i, i + 3, i + 4, i + 1], [i + 1, i + 4, i + 5, i + 2])]
                p.add((lv, lf))
                p.c[-1] = np.repeat(np.asarray(col) * (1 - k[:, None]) + np.asarray(tip) * k[:, None], 3, 0) * np.tile([[1.12], [0.8], [1.12]], (n, 1))

            jig = lambda i: 0.9 + 0.2 * ((i * 7) % 5) / 4
            for i in range(6):  # flight feathers, black
                feather(0.125 - 0.004 * i, -0.42 + 0.12 * i, 0.25 - 0.012 * i, 0.017, 0.002 + 0.002 * i, ink * 1.4, ink)
            for i in range(8):
                feather(0.18 - 0.003 * i, -0.4 + 0.12 * i, 0.2 - 0.01 * i, 0.02, 0.008 + 0.001 * i, grey * 0.5 * jig(i), grey * 0.4)
            rows = 9
            for row in range(rows):  # coverts, smaller and paler towards the shoulder
                k = row / (rows - 1)
                for i in range(8):
                    feather(0.165 + 0.012 * row, -0.5 + 0.145 * (i + 0.5 * (row % 2)), 0.085 - 0.035 * k, 0.018 - 0.004 * k, 0.013 + 0.0006 * row, grey * (0.95 + 0.25 * k) * jig(i + row), grey * (1.25 + 0.4 * k))
            for i in range(7):  # the dark patch at the bend of the wing
                feather(0.288 - 0.006 * (i % 3), -0.45 + 0.11 * i, 0.055, 0.014, 0.019, ink * 1.3, ink)
            for row in range(13):  # back
                for i in range(5):
                    feather(0.07 + 0.0185 * row, 0.62 + 0.21 * (i + 0.5 * (row % 2)), 0.09 - 0.0025 * row, 0.02, 0.004 + 0.0012 * row, grey * jig(i + 2 * row), grey * 1.3)
            for i in range(9):  # long loose plumes over the back, and at the breast
                feather(0.27 - 0.007 * i, 0.45 + 0.1 * i, 0.22 + 0.02 * (i % 3), 0.0045, 0.022, pale * 0.7, pale)
                top = skin(np.array([0.36 + 0.012 * i]), -1.25 + 0.05 * (i % 4), np.array([-0.004]))[0][0]
                hang = np.array([0.03, side * 0.012, -1]) if folded else np.array([-1, side * 0.03, -0.12])
                q = top + hang * (0.11 + 0.02 * (i % 4)) * np.linspace(0, 1, 5)[:, None] + np.array([0.016, 0, 0]) * np.sin(np.linspace(0, 3, 5))[:, None] * folded
                p.add(sweep(q, [0.0035, 0.0045, 0.0035, 0.002, 0.0006], 4, 1), color=pale)
        return p

    a = build(stand, [(-0.02, 0.05, -0.03), (0.02, 0.05, -0.16), (0.0, 0.05, -0.27), (-0.015, 0.05, -0.42), (0.0, 0.05, -0.555)], True)
    b = build(fly, [(-0.1, 0.035, -0.04), (-0.25, 0.035, -0.045), (-0.4, 0.03, -0.035), (-0.55, 0.028, -0.03), (-0.72, 0.026, -0.03)], False)
    o = a.object("heron", 0)
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name="fly")
    k.value = 0
    k.data.foreach_set("co", np.concatenate(b.v).astype("f").ravel())
    # Flight wings: arm and hand hinge separately. Built for the left (+y) side; the site mirrors them.
    grey, ink = np.array([0.25, 0.28, 0.31]), np.array([0.035, 0.038, 0.045])
    arm, hand = Part(3), Part(4)
    edge = lambda y: 0.05 + 0.05 * math.sin(y / 0.42 * math.pi)
    arm.add(sweep(spline([(0.03, 0, 0), (0.09, 0.2, 0.008), (0.05, 0.42, 0)], 9), np.linspace(0.026, 0.015, 9), 6, 1), color=grey * 1.15)
    for row, (L0, tone, dz, n) in enumerate([(0.34, 0.28, 0, 13), (0.2, 0.95, 0.006, 13), (0.11, 1.2, 0.012, 13)]):
        for i in range(n):
            y = 0.42 * i / (n - 1)
            arm.add(leaf(L0 * (1 - 0.1 * y), 0.03, 0.12, -0.12, 4), (edge(y), y, dz), aim((-1, 0.04 + 0.25 * y, 0)), color=(ink + (grey - ink) * min(1, tone)) * max(1, tone))
    hand.add(sweep(spline([(0.05, 0, 0), (0.05, 0.14, 0.004), (-0.02, 0.27, 0)], 7), np.linspace(0.016, 0.006, 7), 6), color=grey * 1.1)
    for i in range(11):
        t = i / 10
        d = np.array([-math.cos(t * 1.33), math.sin(t * 1.33), 0])
        hand.add(leaf(0.31 + 0.17 * math.sin(t * 2.3), 0.027 - 0.006 * t, 0.1, -0.1, 5), (0.045 - 0.075 * t * t, 0.27 * t, 0), aim(d), color=ink)
        if i < 9:
            hand.add(leaf(0.16, 0.028, 0.1, -0.1, 3), (0.045 - 0.06 * t * t, 0.26 * t, 0.008), aim(d), color=grey)
    arm.object("arm", 0)
    hand.object("hand", 0)


# --- things that float ------------------------------------------------------------------------
def coracle():
    p = Part(5)
    n, m = 56, 12
    v, f = [], []
    for k in range(m + 1):
        t = k / m
        r = 0.95 * math.sin(t * 1.75) / math.sin(1.75) * (1 if t < 1 else 1)
        z = -0.17 + 0.52 * t**2.4
        for i in range(n):
            a = i * TAU / n
            weave = 0.012 * math.sin(a * 28 + k * math.pi) if k else 0
            v.append([(r + weave) * math.cos(a), (r + weave) * math.sin(a), z])
    for k in range(m):
        f += [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for i in range(n)]
    f.append(list(range(n))[::-1])
    p.add((np.array(v), f), color=(0.05, 0.043, 0.036))
    inner = np.array(v) * [0.965, 0.965, 1] + [0, 0, 0.022]
    p.add((inner, [q[::-1] for q in f]), color=(0.27, 0.19, 0.1))
    a = np.linspace(0, TAU, 57)
    for dz, r in [(0.0, 0.032), (0.045, 0.026)]:
        p.add(sweep(np.stack([0.95 * np.cos(a), 0.95 * np.sin(a), 0.35 + dz + 0 * a], -1), r, 8, cap=False), color=(0.3, 0.2, 0.1))
    for i in range(6):
        x = (i - 2.5) * 0.24
        w = math.sqrt(max(0, 0.8 - x * x))
        t = np.linspace(-1, 1, 11)
        for R in (np.eye(3), rot(rz=math.pi / 2)):
            p.add(sweep(np.stack([x + 0 * t, w * t, -0.12 + 0.4 * np.abs(t) ** 3 * (0.6 + abs(x)) + 0.02], -1), 0.013, 5), r=R, color=(0.34, 0.24, 0.12))
    p.add(box((1.75, 0.24, 0.03), 0.2, 0.008, 0.002), (0, 0.1, 0.24), color=(0.33, 0.24, 0.14))
    oar = [(-0.5, -0.6, 0.42), (0.35, 0.35, 0.36), (1.0, 1.05, 0.31)]
    p.add(sweep(oar, 0.018, 8), color=(0.36, 0.26, 0.15))
    p.add(box((0.34, 0.13, 0.016), 0.1, 0.006, 0.001), (1.13, 1.19, 0.3), rot(rz=math.atan2(0.7, 0.65)) @ rot(rx=0.5), color=(0.36, 0.26, 0.15))
    finish_plain(p.object("coracle", 40), 0.6)


def lantern():
    """Paper box lantern: only the timber; the site hangs the photographs in it."""
    p = Part(5)
    W, H, d = 0.75, 1.0, 0.035
    wood = np.array([0.16, 0.085, 0.045])
    for x in (-1, 1):
        for y in (-1, 1):
            p.add(box((d, d, H + 0.1), 0.5, 0.005, 0.001), (x * W / 2, y * W / 2, H / 2 + 0.1), color=wood)
    for z in (0.1, H + 0.1):
        for s in (-1, 1):
            p.add(box((W + 0.09, d, d), 0.5, 0.005, 0.001), (0, s * W / 2, z), color=wood)
            p.add(box((d, W + 0.09, d), 0.5, 0.005, 0.001), (s * W / 2, 0, z), color=wood)
    for s in (-1, 1):
        p.add(box((W * 1.02, 0.02, 0.02), 0.5, 0.004, 0.0), (0, s * W * 0.25, H + 0.1), color=wood)
    for i in range(5):
        p.add(box((1.12, 0.19, 0.045), 0.3, 0.01, 0.003), (0, (i - 2) * 0.215, 0.035), color=wood * (1.2 + 0.12 * (i % 2)))
    for s in (-1, 1):
        p.add(box((0.08, 1.12, 0.05), 0.3, 0.01, 0.002), (s * 0.4, 0, -0.012), color=wood)
    p.add(lathe([(0.05, 0), (0.05, 0.13), (0.045, 0.135), (0.004, 0.13)], 14), (0, 0, 0.06), color=(0.8, 0.72, 0.55))
    finish_plain(p.object("lantern", 40), 0.5, 0.5)


# --- granite hills around the water, after Ramanagara and the hero frame ---------------------------
def hills():
    rng = np.random.default_rng(15)
    na, nr = 1440, 72
    a = np.linspace(0, TAU, na, endpoint=False)
    r = 330 + (np.linspace(0, 1, nr) ** 1.35) * 1500
    A, Rr = np.meshgrid(a, r)
    P = np.stack([Rr * np.cos(A), Rr * np.sin(A), 0 * A], -1)
    d = (Rr - 330) / 1500
    h = 26 * np.clip(d * 7, 0, 1) * (0.55 + 0.5 * fbm(P / 160, 3, 2))
    for _ in range(120):
        ca, cd = rng.uniform(0, TAU), rng.uniform(0.1, 0.92) ** 0.8
        cr = 330 + cd * 1500
        c = np.array([cr * math.cos(ca), cr * math.sin(ca)])
        w = rng.uniform(55, 190) * (0.6 + cd)
        H = w * rng.uniform(0.5, 0.95)
        q = (P[..., :2] - c) @ rot(rz=rng.uniform(0, 3))[:2, :2] / [w * rng.uniform(1, 1.9), w]
        dist = np.sqrt((q**2).sum(-1)) * (1 + 0.24 * noise(P / 70 + ca, 5))
        dome = H * np.clip(1 - dist**2.3, 0, 1) ** 0.72
        h = np.maximum(h, 0.0) + dome * np.clip(1 - h / (H * 1.9), 0, 1)
    # Water has been at the granite: ribs and gullies that deepen down the slope.
    warp = P + 26 * vnoise(P / 90, 2, 21)
    rib = 1 - np.abs(fbm(warp / 46, 4, 9))
    steep = np.clip(h / 60, 0, 1)
    h += steep * (9 * (rib - 0.75) + 4.5 * fbm(P / 17, 3, 11)) + 7 * np.clip(d * 6, 0, 1) * fbm(P / 38, 4, 12)
    h = np.where(np.arange(nr)[:, None] < 2, -2 + np.arange(nr)[:, None], np.maximum(h, 0.6))
    P[..., 2] = h
    f = [[k * na + i, (k + 1) * na + i, (k + 1) * na + (i + 1) % na, k * na + (i + 1) % na] for k in range(nr - 1) for i in range(na)]
    gy, gx = np.gradient(h, axis=0) / np.gradient(Rr, axis=0), (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * Rr * TAU / na)
    slope = np.hypot(gx, gy)
    # Read by the site's land shader: R bare rock where steep or high, G how open to the sky.
    rock = np.clip((slope - 0.5) * 1.5 + 0.3 * fbm(P / 40, 3, 3) + (h - 90) / 300, 0, 1)
    soft = h
    for _ in range(3):
        soft = sum(np.roll(soft, k, 1) for k in range(-5, 6)) / 11
        soft = (np.vstack([soft[:1], soft[:-1]]) + soft + np.vstack([soft[1:], soft[-1:]])) / 3
    p = Part()
    p.add((P.reshape(-1, 3), f), color=np.stack([rock, np.clip(0.78 + (h - soft) / 26, 0.25, 1), 0 * h], -1).reshape(-1, 3))
    p.object("hills", 0)


ALL = [ruin, letters, tower, gate, pavilion, frangipani, shore, heron, coracle, lantern, hills]

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) != 2:  # one process per model, so a rebuild takes as long as the slowest one
        import subprocess
        from concurrent.futures import ThreadPoolExecutor
        names = sys.argv[1:] or [f.__name__ for f in ALL]
        with ThreadPoolExecutor(4) as pool:
            sys.exit(max(pool.map(lambda n: subprocess.run([sys.executable, __file__, n]).returncode, names)))
    fn = {f.__name__: f for f in ALL}[sys.argv[1]]
    reset()
    fn()
    import bpy
    print(fn.__name__, {o.name: len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"}, flush=True)
    export(os.path.join(OUT, fn.__name__ + ".glb"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, fn.__name__ + ".blend"))
