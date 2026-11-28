#!/usr/bin/env python3
"""Render the xp preset's wallpapers into backgrounds/ (1920x1080).

  0-meadow    rolling green hill under a deep blue sky with soft clouds
  1-luna      Luna-blue gradient with sweeping light ribbons
  2-welcome   the blue/orange banded look of a 2001-era welcome screen

All drawn procedurally (no photos or logos). Deterministic (fixed seeds).
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
OUT = Path(__file__).resolve().parent / "backgrounds-generated"  # retired: xp now uses the real Bliss in backgrounds/
SANS = "/usr/share/fonts/gsfonts/NimbusSans-{}.otf"


def font(size, weight="Regular"):
    return ImageFont.truetype(SANS.format(weight), size)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def vgradient(stops, w=W, h=H):
    """Vertical gradient through [(t, rgb), ...]."""
    col = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / (h - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                col.putpixel((0, y), lerp(c0, c1, (t - t0) / (t1 - t0)))
                break
    return col.resize((w, h))


def fbm(rng, w, h, base, octaves=7, gain=0.5, aspect=1.0):
    """Fractal value noise in [0, 1]: random grids upscaled bicubically and summed.
    `aspect` > 1 stretches features horizontally."""
    acc = np.zeros((h, w), np.float32)
    amp, total, cell = 1.0, 0.0, float(base)
    for _ in range(octaves):
        gw, gh = max(2, int(w / (cell * aspect)) + 2), max(2, int(h / cell) + 2)
        grid = Image.fromarray((rng.random((gh, gw)) * 255).astype(np.uint8))
        layer = np.asarray(grid.resize((w, h), Image.BICUBIC), np.float32) / 255
        acc += amp * layer
        total += amp
        amp *= gain
        cell = max(1.0, cell / 2)
    return acc / total


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def meadow():
    rng = np.random.default_rng(2001)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]

    # sky: saturated blue overhead, paler towards the horizon
    top, mid, hor = np.array((22, 76, 200)), np.array((58, 130, 228)), np.array((170, 210, 245))
    t = np.clip(y / 0.62, 0, 1)[..., None]   # (H, 1, 1)
    sky = np.where(t < 0.55, top + (mid - top) * (t / 0.55),
                   mid + (hor - mid) * np.clip((t - 0.55) / 0.45, 0, 1) ** 1.4)
    sky = np.broadcast_to(sky, (H, W, 3)).astype(np.float32)

    # clouds: stretched fbm, thresholded; lit from above (density below a point
    # shades it) and thinning out towards the horizon
    dens = fbm(rng, W, H, 170, octaves=8, gain=0.55, aspect=1.7)
    band = smoothstep(0.02, 0.18, y) * (1 - smoothstep(0.35, 0.62, y)) + 0.6 * (1 - smoothstep(0.0, 0.12, y))
    d = dens * (0.72 + 0.38 * band)
    cov = smoothstep(0.53, 0.64, d)
    above = np.vstack([np.zeros((10, W), np.float32), d[:-10]])   # density 10 px higher up
    shade = np.clip((above - d) * 6 + 0.5, 0, 1)                   # 1 = lit top, 0 = shadowed belly
    core = smoothstep(0.58, 0.75, d)                                 # thick middles a bit greyer
    light = np.clip(0.80 + 0.22 * shade - 0.12 * core, 0, 1)[..., None]
    cloud = np.array((255, 255, 255), np.float32) * light + np.array((178, 192, 222), np.float32) * (1 - light)
    img = sky * (1 - cov[..., None]) + cloud * cov[..., None]

    # hills: a far hazy ridge, then the main hill with a crisp anti-aliased crest
    def ridge(base, amp, freq, phase, wobble):
        return H * (base - amp * np.sin(np.pi * (x * freq + phase)) - wobble * np.sin(x * 9.0 + phase * 5))
    far = ridge(0.655, 0.045, 1.7, 0.35, 0.008)
    near = ridge(0.70, 0.13, 1.05, 0.02, 0.012)
    py = np.arange(H, dtype=np.float32)[:, None]
    far_m = np.clip(py - far + 0.5, 0, 1)
    near_m = np.clip(py - near + 0.5, 0, 1)

    grain = fbm(rng, W, H, 3, octaves=2, aspect=0.5)          # fine blades, slightly vertical
    tufts = fbm(rng, W, H, 18, octaves=3, aspect=2.0)
    swell = fbm(rng, W, H, 220, octaves=3, aspect=2.5)         # broad light/shadow on the slope
    depth = np.clip((py - near) / (H - near.min()), 0, 1)      # 0 at crest, 1 at the bottom edge
    lit = np.clip(1.15 - 0.55 * depth - 0.35 * x + 0.45 * (swell - 0.5), 0.35, 1.25)
    tex = 0.86 + 0.22 * (grain - 0.5) * 2 + 0.12 * (tufts - 0.5) * 2
    green = np.stack([86 * lit * tex, 170 * lit * tex, 34 * lit * tex], -1)
    # distance haze on the crest, so it meets the sky softly
    haze = (np.exp(-np.clip(py - near, 0, None) / 40) * 0.35)[..., None]
    green = green * (1 - haze) + np.array((150, 200, 120)) * haze

    far_lit = np.clip(1.05 - 0.3 * x + 0.3 * (swell - 0.5), 0.6, 1.2)[..., None]
    far_col = np.array((104, 172, 70), np.float32) * far_lit * (0.92 + 0.16 * tufts[..., None])
    far_col = far_col * 0.7 + np.array((160, 205, 200), np.float32) * 0.3   # aerial haze
    img = img * (1 - far_m[..., None]) + far_col * far_m[..., None]
    img = img * (1 - near_m[..., None]) + green * near_m[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def luna():
    img = vgradient([(0, (8, 40, 140)), (0.5, (30, 95, 215)), (1, (10, 50, 160))])
    glow = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glow)
    for k, (amp, phase, width, light) in enumerate(
            ((180, 0.0, 90, 120), (140, 1.4, 50, 160), (220, 2.6, 130, 70), (110, 4.0, 30, 200))):
        pts = [(x, H * 0.55 + amp * math.sin(x / W * 2.4 + phase) - x * 0.22 + 120 * k)
               for x in range(-40, W + 41, 8)]
        d.line(pts, fill=light, width=width, joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(40))
    img = ImageChops.add(img, Image.merge("RGB", (glow.point(lambda v: v * 6 // 10), glow.point(lambda v: v * 8 // 10), glow)))
    # soft highlight in the upper left, like light on glass
    spot = Image.new("L", (W, H), 0)
    ImageDraw.Draw(spot).ellipse((-500, -600, 1100, 500), fill=40)
    spot = spot.filter(ImageFilter.GaussianBlur(160))
    return ImageChops.add(img, Image.merge("RGB", (spot, spot, spot)))


def welcome():
    img = vgradient([(0, (90, 126, 220)), (0.5, (110, 150, 230)), (1, (90, 126, 220))])
    top, bot = 120, H - 120
    # radial glow, upper left of the centre panel
    spot = Image.new("L", (W, H), 0)
    ImageDraw.Draw(spot).ellipse((-200, -180, 900, 620), fill=70)
    spot = spot.filter(ImageFilter.GaussianBlur(180))
    img = ImageChops.add(img, Image.merge("RGB", (spot, spot, spot)))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, top), fill=(0, 48, 156))
    d.rectangle((0, bot, W, H), fill=(0, 48, 156))
    # thin highlight lines at the band edges: white under the top band, orange over the bottom one, fading at the ends
    for y, c in ((top, (255, 255, 255)), (bot, (230, 140, 50))):
        line = Image.new("L", (W, 3), 0)
        ImageDraw.Draw(line).rectangle((W * 0.1, 0, W * 0.9, 3), fill=255)
        line = line.filter(ImageFilter.GaussianBlur(60)).point(lambda v: min(255, v * 2))
        img.paste(Image.new("RGB", (W, 3), c), (0, y), line)
    d = ImageDraw.Draw(img)
    # divider and greeting
    d.line((W // 2, top + 120, W // 2, bot - 120), fill=(170, 195, 245), width=2)
    d.text((W // 2 - 70, H // 2 - 30), "welcome", font=font(110, "BoldItalic"), fill=(255, 255, 255), anchor="rm")
    d.text((W // 2 + 70, H // 2 - 70), "boela", font=font(44, "Bold"), fill=(255, 255, 255), anchor="lm")
    d.text((W // 2 + 70, H // 2 - 18), "To begin, click your user name", font=font(26), fill=(210, 225, 255), anchor="lm")
    # avatar tile
    ax, ay = W // 2 + 70, H // 2 + 30
    d.rounded_rectangle((ax, ay, ax + 96, ay + 96), 10, fill=(255, 255, 255))
    d.rounded_rectangle((ax + 5, ay + 5, ax + 91, ay + 91), 8, fill=(60, 160, 60))
    d.ellipse((ax + 28, ay + 18, ax + 68, ay + 58), fill=(255, 220, 90))
    d.pieslice((ax + 14, ay + 54, ax + 82, ay + 120), 180, 360, fill=(255, 220, 90))
    d.text((60, bot + 60), "Turn off computer", font=font(28), fill=(255, 255, 255), anchor="lm")
    d.rounded_rectangle((14, bot + 42, 50, bot + 78), 6, fill=(225, 90, 30))
    return img


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, fn in (("0-meadow", meadow), ("1-luna", luna), ("2-welcome", welcome)):
        fn().save(OUT / f"{name}.png", optimize=True)
        print("wrote", OUT / f"{name}.png")
