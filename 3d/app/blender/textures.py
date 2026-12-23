"""Paints the tileable textures with numpy and gathers the lantern photographs into one atlas."""
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "../src/assets")
IMG = os.path.join(HERE, "../../../img")
os.makedirs(SRC, exist_ok=True)
rng = np.random.default_rng(3)


def spectral(n, beta, lo=1, hi=1e9, stretch=(1, 1)):
    """Tileable noise with a 1/f^beta spectrum, zero mean and unit variance."""
    fy, fx = np.meshgrid(np.fft.fftfreq(n, 1 / n) * stretch[1], np.fft.fftfreq(n, 1 / n) * stretch[0], indexing="ij")
    f = np.hypot(fx, fy)
    amp = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** beta, 0)
    x = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * amp).real
    return (x - x.mean()) / x.std()


def normals(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    l = np.sqrt(gx**2 + gy**2 + 1)
    return -gx / l, gy / l  # images are stored top row first, textures are read bottom row first


unit = lambda x: np.clip((x - np.percentile(x, 0.5)) / (np.percentile(x, 99.5) - np.percentile(x, 0.5)), 0, 1)


def save(name, *ch, q=90):
    a = np.stack(ch, -1)
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype("u1")).save(os.path.join(SRC, name), quality=q, method=6)


def soften(h, sigma):
    """Gaussian blur that wraps."""
    n = len(h)
    f = np.fft.fftfreq(n)
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (f[:, None] ** 2 + f[None] ** 2))
    return np.fft.ifft2(np.fft.fft2(h) * g).real


def stamp(n, count, radius, draw):
    """Calls draw(dx, dy, i) on small wrapped windows; yields (index, value)."""
    for i in range(count):
        x, y = rng.uniform(0, n, 2)
        k = int(np.ceil(radius(i)))
        ix, iy = np.arange(int(x) - k, int(x) + k + 1), np.arange(int(y) - k, int(y) + k + 1)
        dx, dy = np.meshgrid(ix - x, iy - y)
        yield np.ix_(iy % n, ix % n), draw(dx, dy, i)


# Granite, dressed by hand: 2.5 m across. RG normal, B cavity.
N = 1024
big, mid, fine, grain = spectral(N, 1.7, 2), spectral(N, 1.2, 8), spectral(N, 0.7, 40), spectral(N, 0.1, 150)
warp = spectral(N, 1.8, 2, 40)
crack = np.clip(1 - np.abs(spectral(N, 1.9, 2) + 0.12 * mid) / 0.035, 0, 1) * np.clip((unit(spectral(N, 1.6, 2)) - 0.52) * 8, 0, 1)
pits = np.clip(spectral(N, 0.6, 30, 160) - 1.7, 0, 2)
chisel = np.zeros((N, N))
lean = 0.7 + 0.5 * spectral(N, 2.2, 1, 6)
turn, long, deep = rng.normal(0, 0.16, 5200), rng.uniform(9, 21, 5200), rng.uniform(0.4, 1, 5200)


def groove(dx, dy, i):
    a = turn[i] + lean[int(-dy[0, 0]) % N, int(-dx[0, 0]) % N]
    u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
    return deep[i] * np.clip(1 - (u / long[i]) ** 2, 0, 1) * np.exp(-((v / 2.8) ** 2))


for at, g in stamp(N, 5200, lambda i: long[i] + 2, groove):
    chisel[at] = np.maximum(chisel[at], g)
chisel *= np.clip(0.35 + 0.5 * spectral(N, 1.8, 2), 0, 1)  # weathered away in places
h = 1.6 * big + 0.55 * mid + 0.1 * fine + 0.02 * grain - 1.5 * chisel - 1.5 * crack - 0.5 * pits
# Crusts of lichen: rounded, growing outward, paler at the rim.
crust, rim, kind = np.zeros((N, N)), np.zeros((N, N)), np.zeros((N, N))
wob = spectral(N, 1.1, 10, 200)
size = rng.uniform(5, 34, 210) ** 1.0


def patch(dx, dy, i):
    return size[i] - np.hypot(dx, dy)


for i, (at, d) in enumerate(stamp(N, 210, lambda i: size[i] * 1.4, patch)):
    d = d + wob[at] * size[i] * 0.16
    on = np.clip(d / 1.6, 0, 1)
    kind[at] = np.where(on > crust[at], i % 5 < 2, kind[at])
    rim[at] = np.maximum(rim[at], on * np.exp(-((d - 2.4) ** 2) / 5))
    crust[at] = np.maximum(crust[at], on)
crust *= np.clip(0.5 + 0.9 * spectral(N, 1.5, 3), 0, 1)
h = soften(h + crust * (0.3 + 0.12 * fine), 0.75)
nx, ny = normals(h, 2.3)
cavity = np.clip(0.62 + 0.3 * (h - soften(h, 5)) + 0.12 * (h - soften(h, 22)), 0, 1)
save("stone-normal.webp", nx * 0.5 + 0.5, ny * 0.5 + 0.5, cavity, q=86)
# Colour: grey feldspar, pink feldspar, smoky quartz and black mica, a few millimetres each.
speck = lambda t, s: np.clip((soften(rng.normal(size=(N, N)), s) / soften(rng.normal(size=(N, N)), s).std() - t) * 1.6, 0, 1)[..., None]
c = np.array([0.55, 0.53, 0.505])[None, None] * (1 + 0.12 * unit(mid)[..., None] + 0.1 * (unit(fine) - 0.5)[..., None])
c = c + (np.array([0.66, 0.54, 0.47]) - c) * 0.55 * speck(0.7, 1.5)
c = c + (np.array([0.74, 0.735, 0.71]) - c) * 0.6 * speck(1.0, 1.1)
c = c + (np.array([0.15, 0.14, 0.14]) - c) * 0.6 * speck(1.25, 0.95)
stain = np.clip(unit(spectral(N, 1.8, 2)) * 1.8 - 0.85, 0, 1)[..., None]
c = c + (np.array([0.52, 0.42, 0.32]) - c) * 0.35 * stain
black = np.clip((unit(spectral(N, 1.35, 4)) - 0.6) * 5, 0, 1)[..., None]
c = c * (1 - 0.3 * black)
moss = np.where(kind[..., None] > 0.5, np.array([0.62, 0.63, 0.55]), np.array([0.42, 0.44, 0.33]))
c = c + (moss * (0.9 + 0.25 * rim[..., None]) - c) * 0.62 * crust[..., None]
c = 1.08 * c * (0.7 + 0.48 * cavity[..., None])
save("stone-color.webp", c[..., 0], c[..., 1], c[..., 2], q=84)

# Forest from above, 90 m across: RG normal, B depth between the crowns.
F = 512
top = np.full((F, F), 0.0)
crown = rng.uniform(9, 26, 900)


def dome(dx, dy, i):
    return crown[i] * (0.55 + 0.45 * np.sqrt(np.clip(1 - (dx**2 + dy**2) / crown[i] ** 2, 0, 1))) * (np.hypot(dx, dy) < crown[i])


for at, g in stamp(F, 900, lambda i: crown[i], dome):
    top[at] = np.maximum(top[at], g)
top += 1.6 * spectral(F, 0.9, 16, 160)
nx, ny = normals(soften(top, 0.7), 0.42)
save("canopy.webp", nx * 0.5 + 0.5, ny * 0.5 + 0.5, unit(top - soften(top, 12)), q=84)

# Cloud: R heaped, G drawn out by high wind.
C = 1024
fy, fx = np.meshgrid(np.arange(C), np.arange(C), indexing="ij")


def pull(img, dx, dy):
    """Resample a tile through a displacement in pixels."""
    x, y = fx + dx, fy + dy
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - x0, y - y0
    g = lambda a, b: img[b % C, a % C]
    return (g(x0, y0) * (1 - u) + g(x0 + 1, y0) * u) * (1 - v) + (g(x0, y0 + 1) * (1 - u) + g(x0 + 1, y0 + 1) * u) * v


billow = sum(np.abs(spectral(C, 0.0, f, f * 1.9)) * a for f, a in ((5, 1.0), (10, 0.6), (20, 0.36), (40, 0.22), (80, 0.13)))
heap = pull(0.55 * spectral(C, 1.7, 1, 12) + 0.6 * (billow - billow.mean()) / billow.std() + 0.16 * spectral(C, 1.2, 20), 6 * spectral(C, 1.6, 2, 24), 6 * spectral(C, 1.6, 2, 24))
wisps = pull(spectral(C, 1.25, 2, 1e9, (1, 5.5)), 34 * spectral(C, 1.9, 1, 16), 60 * spectral(C, 1.9, 1, 12)) + 0.5 * spectral(C, 1.8, 1, 8)
save("clouds.webp", unit(heap), unit(wisps), 0 * heap, q=84)

# Water: long and short ripples, lightly combed by the wind. RG normal.
w = spectral(512, 1.5, 3, 22, (1, 0.55)) + 0.4 * spectral(512, 1.0, 14, 60, (1, 0.7))
nx, ny = normals(w, 1.1)
save("water-normal.webp", nx * 0.5 + 0.5, ny * 0.5 + 0.5, unit(spectral(512, 1.8, 2)), q=92)
# Caustics: sunlight dropped through that kind of surface and counted where it lands.
K, G = 512, 4
w = spectral(K, 1.55, 3, 16)
gx, gy = (np.roll(w, -1, 1) - np.roll(w, 1, 1)) / 2, (np.roll(w, -1, 0) - np.roll(w, 1, 0)) / 2
sub = (np.arange(G) + 0.5) / G
light = np.zeros(K * K)
ky, kx = np.meshgrid(np.arange(K), np.arange(K), indexing="ij")
for a in sub:
    for b in sub:
        s = lambda g: g * (1 - a) * (1 - b) + np.roll(g, -1, 1) * a * (1 - b) + np.roll(g, -1, 0) * (1 - a) * b + np.roll(np.roll(g, -1, 0), -1, 1) * a * b
        x, y = kx + a - 150 * s(gx), ky + b - 150 * s(gy)
        light += np.bincount(((np.floor(y) % K) * K + np.floor(x) % K).astype(int).ravel(), minlength=K * K)
light = soften(light.reshape(K, K) / G**2, 0.8)
save("caustics.webp", *[np.clip(light / 5, 0, 1) ** 0.5] * 3, q=80)
# Drifting noise for mist, cloud and moss.
save("noise.webp", unit(spectral(512, 1.7, 1)), unit(spectral(512, 1.6, 2)), unit(spectral(512, 1.5, 3, 1e9, (1, 3.2))), q=92)

shots = ["skandagiri-poster", "tennis", "thrissur", "nusapenida", "coldplay", "jatayu-poster", "halloween", "maravanthe", "edsheeran-poster"]
W, H = 330, 440
sheet = Image.new("RGB", (W * 3, H * 3))
for i, s in enumerate(shots):
    im = Image.open(os.path.join(IMG, f"otc-{s}.jpg")).convert("RGB")
    k = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    sheet.paste(im.crop((x, y, x + W, y + H)), (i % 3 * W, i // 3 * H))
sheet.save(os.path.join(SRC, "photos.webp"), quality=80, method=6)
