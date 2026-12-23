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
    v, f = lathe(prof, 14)
    return v * scale, f


def tower():
    rng = np.random.default_rng(11)
    p = Part(11)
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
    z, k = 3.0, 0
    while z < 15.2:
        h = rng.uniform(0.44, 0.6)
        p.add(course(shaft(z), shaft(z + h), z, z + h, 8, 6, 0.012, rng.integers(1e9), 0.018), r=rot(rz=rng.normal(0, 0.008)))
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
            arm = spline([(r - 0.1, 0, tz - 0.46), (r + reach * 0.35, 0, tz - 0.44), (r + reach * 0.75, 0, tz - 0.26), (r + reach, 0, tz - 0.06)], 12)
            p.add(sweep(arm, np.linspace(0.155, 0.085, 12), 4, 0.8, tilt=math.pi / 4), r=R)
            drop = spline([(r - 0.05, 0, tz - 0.98), (r + 0.1, 0, tz - 0.8), (r + 0.3, 0, tz - 0.52)], 7)
            p.add(sweep(drop, np.linspace(0.07, 0.09, 7), 4, 0.9, tilt=math.pi / 4), r=R)
            at = R @ np.array([r + reach, 0, tz])
            p.add(lamp_bowl(1.05 - 0.05 * t), at)
            lamps.append(at + [0, 0, 0.17])
        # The date each role began, cut on the face the climb looks at.
        th = -math.pi / 2 + t * math.pi / 2
        R = rot(rz=th + math.pi / 2) @ UPRIGHT
        rr = shaft(tz - 1.4) + 0.004
        for word, size, drop in zip(DATES[t].split(), (0.2 - 0.012 * t, 0.37 - 0.03 * t), (1.27, 1.66)):
            p.add(text(word, size, 0.02, CARVED, 4), (rr * math.cos(th), rr * math.sin(th), tz - drop), R, color=(1, 0, 1))
    top = 15.25
    p.add(lathe([(0.6, top - 0.1), (0.86, top + 0.02), (0.95, top + 0.12), (0.95, top + 0.22), (0.6, top + 0.3), (0.36, top + 0.44), (0.34, top + 0.6), (0.62, top + 0.8), (0.86, top + 1.0),
                 (0.9, top + 1.12), (0.8, top + 1.12), (0.55, top + 0.96), (0.05, top + 0.9)], 16, 2, rough=0.006, seed=77))
    lamps.append(np.array([0, 0, top + 1.45]))
    for i in range(16):
        a = i * TAU / 16
        R = rot(rz=a)
        petal = spline([(0.42, 0, top + 0.55), (0.7, 0, top + 0.66), (0.92, 0, top + 0.86), (1.0, 0, top + 1.06)], 7)
        p.add(sweep(petal, [0.1, 0.14, 0.13, 0.03], 5, 0.35) if False else sweep(petal, np.interp(np.linspace(0, 1, 7), [0, 0.5, 1], [0.08, 0.15, 0.02]), 6, 1.0), r=R)
    for i in range(22):
        a, d = rng.uniform(0, TAU), rng.uniform(10.3, 12.5)
        r = rng.uniform(0.3, 1.25)
        p.add(boulder(r, rng.integers(1e9), 4), (d * math.cos(a), d * math.sin(a), rng.uniform(-0.25, 0.1) * r), rot(rz=rng.uniform(0, 6)))
    o = p.object("tower", 38)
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
    for name in ["MCP", "ACP", "AHP", "A2A"]:
        q = Part(1)
        for s in (0, 1):
            q.add(text(name, 0.56, 0.03, CARVED, 6, 0.006), rot(rz=s * math.pi) @ np.array([0, -0.33, z + 0.12]), rot(rz=s * math.pi) @ UPRIGHT, color=(1, 0, 1))
        q.object(name, 30)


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

    def grow(at, d, L, r, depth):
        bend = rng.normal(0, 0.12, 3)
        end = at + d * L + bend * L * 0.4
        path = spline([at, at + d * L * 0.5 + bend * L, end], 7)
        wood.add(sweep(path, np.linspace(r, r * 0.8, 7), 9 if depth < 3 else 6), color=np.array([0.3, 0.27, 0.23]) * rng.uniform(0.85, 1.1))
        if depth == 6:
            for i in range(8):
                a = i * 2.4 + rng.uniform(-0.3, 0.3)
                out = np.array([math.cos(a), math.sin(a), rng.uniform(0.05, 0.75)])
                g = np.array([0.1, 0.19, 0.055]) * rng.uniform(0.75, 1.45)
                leaves.add(leaf(rng.uniform(0.3, 0.46), 0.062, rng.uniform(0.15, 0.5)), end, aim(out), color=g)
            if rng.random() < 0.6:
                for _ in range(4):
                    c = end + rng.normal(0, 0.06, 3) + d * 0.13
                    R = aim(d + rng.normal(0, 0.4, 3)) @ rot(ry=math.pi / 2)
                    for i in range(5):
                        a = i * TAU / 5
                        leaves.add(leaf(0.075, 0.026, -0.25, 0.1, 2), c, R @ rot(rz=a), color=(0.92, 0.86, 0.68))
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


def palm():
    rng = np.random.default_rng(8)
    wood, leaves = Part(1), Part(2)
    path = spline([(0, 0, -0.3), (0.35, 0, 2.5), (0.95, 0, 5.5), (1.25, 0, 8.4)], 10)
    wood.add(sweep(path, np.interp(np.linspace(0, 1, 10), [0, 0.12, 1], [0.24, 0.155, 0.1]), 6), color=(0.2, 0.17, 0.14))
    top = path[-1]
    for i in range(19):
        a = i * 2.4
        lift = 1.25 - i / 19 * 1.75
        d = np.array([math.cos(a), math.sin(a), 0])
        L = rng.uniform(2.7, 3.4)
        n = 20
        t = np.linspace(0, 1, n)
        rib = top + d * (L * np.sin(t * 1.25) / 1.0)[:, None] * 0.9 + np.array([0, 0, 1]) * (lift * L * 0.42 * t - 1.7 * t**2.2)[:, None]
        wood.add(sweep(rib[::4], np.linspace(0.035, 0.008, len(rib[::4])), 3), color=(0.2, 0.2, 0.08))
        g = np.array([0.075, 0.12, 0.04]) * rng.uniform(0.75, 1.3)
        side = np.cross(d, [0, 0, 1])
        for k in range(2, n):
            tan = rib[min(k + 1, n - 1)] - rib[k - 1]
            tan /= np.linalg.norm(tan)
            ln = 0.72 * math.sin(math.pi * (0.12 + 0.83 * t[k])) + 0.1
            for s in (-1, 1):
                out = side * s * 0.8 + tan * 0.55 + np.array([0, 0, -0.42 + rng.normal(0, 0.08)])
                out /= np.linalg.norm(out)
                q, w = rib[k], tan * 0.042
                leaves.add((np.array([q - w, q + w, q + out * ln + [0, 0, -0.14 * ln]]), [[0, 1, 2]]), color=g)
    finish_plain(wood.object("wood", 60), 1.0)
    finish_plain(leaves.object("leaves", 0), 1.0, 0.45)


def shore():
    """Small instanced plants: lily pad, lotus, reeds, and a clump of canopy for far islands."""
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
    clump = Part()
    for _ in range(9):
        q = rng.normal(0, 1, 3) * [1.3, 1.3, 0.5]
        cv, cf = boulder(rng.uniform(0.9, 1.5), rng.integers(1e9), 3, 0.85, 0.2)
        cv = cv * (1 + 0.16 * fbm(cv * 3.1 + q, 3, 4))[:, None]
        clump.add((cv, cf), q + [0, 0, 1.6], color=np.array([0.07, 0.1, 0.04]) * rng.uniform(0.7, 1.3))
    finish_plain(clump.object("clump", 0), 1.6, 0.3)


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
            # Folded wing: three overlapping rows of feathers that vanish into the shoulder in flight.
            for row, (count, L0, wd, z0, tone) in enumerate([(9, 0.4, 0.034, -0.02, 0.35), (9, 0.27, 0.036, 0.03, 0.8), (7, 0.17, 0.036, 0.075, 1.15)]):
                for i in range(count):
                    k = i / (count - 1)
                    at = np.array([0.12 - 0.13 * k - row * 0.004, side * (0.098 + 0.01 * row - 0.02 * abs(k - 0.4)), z0 + 0.075 - 0.13 * k * (1 - row * 0.1) + (1 - k) * 0.02])
                    d = np.array([-1, side * (-0.06 - 0.06 * k), -0.36 - 0.1 * k + 0.1 * row])
                    lv, lf = leaf(L0 * (1 - 0.18 * k), wd, 0.05, -0.35, 5)
                    R = aim(d) @ rot(rx=side * -1.35)
                    lv = lv @ R.T + at
                    if not folded:
                        lv = np.zeros_like(lv) + [0.05, 0, 0]
                    p.add((lv, lf), color=grey * tone * (0.9 + 0.2 * ((i * 7) % 3) / 2))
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
    na, nr = 720, 46
    a = np.linspace(0, TAU, na, endpoint=False)
    r = 330 + (np.linspace(0, 1, nr) ** 1.25) * 1500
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
    h += 0.05 * h * fbm(P / 24, 4, 9) + 7 * np.clip(d * 6, 0, 1) * fbm(P / 38, 4, 12)
    h = np.where(np.arange(nr)[:, None] < 2, -2 + np.arange(nr)[:, None], np.maximum(h, 0.6))
    P[..., 2] = h
    f = [[k * na + i, (k + 1) * na + i, (k + 1) * na + (i + 1) % na, k * na + (i + 1) % na] for k in range(nr - 1) for i in range(na)]
    # Bare rock where steep or high, scrub below.
    gy, gx = np.gradient(h, axis=0) / np.gradient(Rr, axis=0), np.gradient(h, axis=1) / (Rr * TAU / na)
    slope = np.hypot(gx, gy)
    rock = np.clip((slope - 0.45) * 2.2 + 0.35 * fbm(P / 40, 3, 3) + (h - 90) / 260, 0, 1)[..., None]
    c = rock * np.array([0.3, 0.27, 0.25]) + (1 - rock) * np.array([0.07, 0.095, 0.045]) * (1 + 0.4 * fbm(P / 14, 3, 6)[..., None])
    p = Part()
    p.add((P.reshape(-1, 3), f), color=c.reshape(-1, 3))
    p.object("hills", 0)


ALL = [ruin, letters, tower, gate, pavilion, frangipani, palm, shore, heron, coracle, lantern, hills]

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
