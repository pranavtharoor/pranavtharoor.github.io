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
    return -gx / l, -gy / l


unit = lambda x: np.clip((x - np.percentile(x, 0.5)) / (np.percentile(x, 99.5) - np.percentile(x, 0.5)), 0, 1)


def save(name, *ch, q=90):
    a = np.stack(ch, -1)
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype("u1")).save(os.path.join(SRC, name), quality=q, method=6)


# Granite. RG normal, B height.
N = 1024
big, mid, fine, grain = spectral(N, 1.7, 2), spectral(N, 1.2, 8), spectral(N, 0.7, 40), spectral(N, 0.1, 150)
crack = 1 - np.clip(np.abs(spectral(N, 1.9, 2) + 0.12 * mid) / 0.045, 0, 1)
crack *= unit(spectral(N, 1.6, 2)) > 0.55
pits = np.clip(spectral(N, 0.6, 30, 160) - 1.7, 0, 2)
h = 0.9 * big + 0.55 * mid + 0.2 * fine + 0.06 * grain - 0.8 * crack - 0.45 * pits
nx, ny = normals(h, 1.5)
save("stone-normal.webp", nx * 0.5 + 0.5, ny * 0.5 + 0.5, unit(h), q=88)
# Colour: warm grey, iron stain, pale mica, black lichen.
base = np.array([0.56, 0.535, 0.505])[None, None] * (1 + 0.1 * unit(mid)[..., None] + 0.1 * (unit(fine) - 0.5)[..., None] + 0.13 * (unit(grain) - 0.5)[..., None])
stain = np.clip(unit(spectral(N, 1.8, 2)) * 1.8 - 0.85, 0, 1)[..., None]
lichen = np.clip((unit(spectral(N, 1.35, 4)) - 0.63) * 6, 0, 1)[..., None]
pale = np.clip((unit(spectral(N, 1.2, 6)) - 0.72) * 8, 0, 1)[..., None]
c = base * (1 - 0.5 * stain) + np.array([0.6, 0.47, 0.34]) * 0.5 * stain
c = c * (1 - 0.42 * lichen) + 0.05 * lichen
c = c * (1 - 0.3 * pale) + np.array([0.74, 0.75, 0.7]) * 0.3 * pale
c = c * (1 - 0.5 * np.clip(crack + pits, 0, 1))[..., None]
save("stone-color.webp", c[..., 0], c[..., 1], c[..., 2], q=86)
# Water: long and short ripples, lightly combed by the wind.
w = spectral(512, 1.5, 3, 22, (1, 0.55)) + 0.4 * spectral(512, 1.0, 14, 60, (1, 0.7))
nx, ny = normals(w, 1.1)
save("water-normal.webp", nx * 0.5 + 0.5, ny * 0.5 + 0.5, unit(spectral(512, 1.8, 2)), q=92)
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
