#!/usr/bin/env python3
"""Generate eight 4K atmospheric plates for the film.

Deterministic, no external assets. The plates are deliberately dark and
low-contrast: they carry motion and grain, while the graphic overlays carry
the information. Every plate is written as a high-quality JPEG.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Users/danielkliewer/Projects/hermes-recursive-improvement/media/film/backgrounds"
W, H = 3840, 2160
os.makedirs(ROOT, exist_ok=True)


def base_gradient(top, bottom):
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top = np.array(top, dtype=np.float32)
    bottom = np.array(bottom, dtype=np.float32)
    arr = top[None, None, :] * (1 - y) + bottom[None, None, :] * y
    arr = np.repeat(arr, W, axis=1)
    return arr


def glow(arr, cx, cy, radius, color, strength=0.5):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / radius) ** 2 + ((yy - cy) / (radius * 0.62)) ** 2)
    g = np.clip(1 - d, 0, 1) ** 2 * strength
    arr += g[..., None] * np.array(color, dtype=np.float32)
    return arr


def vignette(arr, strength=0.55):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2)
    ny = (yy - H / 2) / (H / 2)
    r = np.sqrt(nx ** 2 + ny ** 2) / 1.414
    v = 1 - strength * np.clip(r, 0, 1) ** 1.6
    return arr * v[..., None]


def grain(arr, amount=5.0, seed=7):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amount, (H, W, 1)).astype(np.float32)
    return np.clip(arr + n, 0, 255)


def save(arr, name):
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    im.save(f"{ROOT}/{name}.jpg", quality=92, optimize=True, progressive=True)
    print(name, im.size, os.path.getsize(f"{ROOT}/{name}.jpg") // 1024, "KB")


def ring(draw, cx, cy, r, width, color, alpha=255):
    col = color if len(color) == 4 else color + (alpha,)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=width)


def main():
    # 01 — title: orbital arc and cold teal glow
    arr = base_gradient((4, 7, 12), (2, 4, 8))
    arr = glow(arr, 2920, 980, 1250, (18, 78, 78), 0.55)
    arr = glow(arr, 900, 1750, 900, (8, 34, 48), 0.45)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for r in range(900, 1500, 90):
        ring(d, 2920, 980, r, 2, (111, 211, 196, 26))
    for a in range(0, 360, 12):
        x = 2920 + 1240 * np.cos(np.deg2rad(a))
        y = 980 + 760 * np.sin(np.deg2rad(a))
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(111, 211, 196, 70))
    img = img.filter(ImageFilter.GaussianBlur(0.4))
    save(grain(np.asarray(img).astype(np.float32), 3.2, 1), "scene_01_title")

    # 02 — problem: rubric grid and warm bronze glow
    arr = base_gradient((11, 11, 13), (5, 6, 8))
    arr = glow(arr, 1050, 1500, 1200, (74, 48, 26), 0.45)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(420, 1900, 120):
        for x in range(260, 2200, 120):
            d.rectangle([x, y, x + 62, y + 62], outline=(210, 169, 111, 18))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    save(grain(np.asarray(img).astype(np.float32), 3.6, 2), "scene_02_problem")

    # 03 — architecture: nodes and threads
    arr = base_gradient((3, 12, 15), (2, 6, 10))
    arr = glow(arr, 2100, 1000, 1400, (12, 74, 78), 0.5)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(4)
    pts = [(int(x), int(y)) for x, y in rng.uniform([180, 220], [3660, 1940], size=(46, 2))]
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            if rng.random() < 0.16:
                d.line([p, q], fill=(111, 211, 196, 16), width=2)
    for p in pts:
        r = int(rng.integers(3, 8))
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(140, 235, 220, 70))
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    save(grain(np.asarray(img).astype(np.float32), 3.4, 3), "scene_03_architecture")

    # 04 — experiment: cache grid and amber signal
    arr = base_gradient((5, 8, 18), (2, 4, 10))
    arr = glow(arr, 2850, 1500, 1300, (82, 56, 24), 0.45)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(300, 2000, 140):
        for x in range(240, 3600, 140):
            d.rectangle([x, y, x + 84, y + 84], outline=(226, 169, 111, 14))
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    save(grain(np.asarray(img).astype(np.float32), 3.8, 4), "scene_04_experiment")

    # 05 — proposal: shield/lock and a boundary line
    arr = base_gradient((8, 10, 13), (4, 6, 9))
    arr = glow(arr, 1900, 1050, 1500, (20, 62, 72), 0.45)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.line([1920, 180, 1920, 1980], fill=(111, 211, 196, 40), width=3)
    # lock outline, low opacity
    d.rounded_rectangle([1760, 820, 2080, 1180], radius=36, outline=(140, 220, 205, 44), width=5)
    d.arc([1810, 720, 2030, 960], 180, 360, fill=(140, 220, 205, 50), width=7)
    img = img.filter(ImageFilter.GaussianBlur(0.9))
    save(grain(np.asarray(img).astype(np.float32), 3.6, 5), "scene_05_proposal")

    # 06 — evaluation: ascending bars and teal glow
    arr = base_gradient((3, 12, 14), (2, 6, 10))
    arr = glow(arr, 2750, 1550, 1200, (12, 82, 84), 0.5)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for i, h in enumerate([180, 320, 460, 620, 780]):
        x = 1350 + i * 210
        d.rounded_rectangle([x, 1500 - h, x + 110, 1500], radius=12,
                            fill=(111, 211, 196, 26))
    img = img.filter(ImageFilter.GaussianBlur(1.0))
    save(grain(np.asarray(img).astype(np.float32), 3.4, 6), "scene_06_evaluation")

    # 07 — result: split line, amber/stamp, charcoal
    arr = base_gradient((12, 10, 9), (5, 5, 6))
    arr = glow(arr, 2800, 900, 1200, (92, 58, 28), 0.45)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.line([1920, 160, 1920, 2000], fill=(226, 169, 111, 48), width=4)
    d.ellipse([1600, 500, 2240, 1140], outline=(226, 169, 111, 34), width=3)
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    save(grain(np.asarray(img).astype(np.float32), 3.8, 7), "scene_07_result")

    # 08 — implications: boundary, particles, deep navy
    arr = base_gradient((4, 7, 13), (2, 4, 9))
    arr = glow(arr, 1200, 1500, 1400, (12, 54, 78), 0.5)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.line([1920, 140, 1920, 2020], fill=(111, 211, 196, 46), width=3)
    rng = np.random.default_rng(9)
    for _ in range(160):
        x, y = int(rng.uniform(0, W)), int(rng.uniform(0, H))
        r = int(rng.integers(1, 4))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(140, 220, 210, 40))
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    save(grain(np.asarray(img).astype(np.float32), 3.6, 8), "scene_08_implications")


if __name__ == "__main__":
    main()
