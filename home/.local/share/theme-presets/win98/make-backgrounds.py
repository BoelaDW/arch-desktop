#!/usr/bin/env python3
"""Render the win98 preset's wallpapers into backgrounds/ (1920x1080).

  0-desktop     teal desktop, a few icons and a beveled error dialog
  1-clouds      dithered blue sky with puffy clouds
  2-starfield   the warp-speed screensaver

Everything is drawn at half resolution without anti-aliasing and scaled up 2x
with nearest-neighbour, for chunky late-90s pixels. Deterministic (fixed seeds).
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
w, h = W // 2, H // 2
OUT = Path(__file__).resolve().parent / "backgrounds"
SANS = "/usr/share/fonts/gsfonts/NimbusSans-{}.otf"

TEAL = (0, 128, 128)
FACE, LIGHT, SHADOW, DARK = (192, 192, 192), (255, 255, 255), (128, 128, 128), (0, 0, 0)
NAVY, TITLE2 = (0, 0, 128), (16, 132, 208)


def font(size, weight="Regular"):
    return ImageFont.truetype(SANS.format(weight), size)


def up(img):
    return img.resize((W, H), Image.NEAREST)


def bevel(d, box, sunken=False):
    """Classic two-pixel 3D border around a FACE-filled box."""
    x0, y0, x1, y1 = box
    tl, br, tl2, br2 = (SHADOW, LIGHT, DARK, FACE) if sunken else (LIGHT, DARK, FACE, SHADOW)
    d.rectangle(box, fill=FACE)
    d.line((x0, y1, x0, y0, x1, y0), fill=tl)
    d.line((x0, y1, x1, y1, x1, y0), fill=br)
    d.line((x0 + 1, y1 - 1, x0 + 1, y0 + 1, x1 - 1, y0 + 1), fill=tl2)
    d.line((x0 + 1, y1 - 1, x1 - 1, y1 - 1, x1 - 1, y0 + 1), fill=br2)


def text(d, xy, s, size=11, weight="Regular", fill=DARK, **kw):
    d.fontmode = "1"   # no anti-aliasing
    d.text(xy, s, font=font(size, weight), fill=fill, **kw)


def icon(d, x, y, kind, label):
    if kind == "computer":
        d.rectangle((x + 4, y, x + 28, y + 18), fill=FACE, outline=DARK)
        d.rectangle((x + 7, y + 3, x + 25, y + 15), fill=TEAL)
        d.rectangle((x, y + 21, x + 32, y + 28), fill=FACE, outline=DARK)
        d.line((x + 20, y + 25, x + 28, y + 25), fill=SHADOW)
    elif kind == "folder":
        d.polygon((x, y + 6, x + 12, y + 6, x + 15, y + 9, x + 32, y + 9, x + 32, y + 28, x, y + 28),
                  fill=(255, 224, 96), outline=DARK)
        d.line((x + 1, y + 12, x + 31, y + 12), fill=(200, 160, 40))
    elif kind == "bin":
        d.polygon((x + 6, y + 6, x + 26, y + 6, x + 23, y + 28, x + 9, y + 28), fill=(220, 220, 220), outline=DARK)
        for i in range(10, 24, 4):
            d.line((x + i, y + 9, x + i - 1, y + 25), fill=SHADOW)
        d.rectangle((x + 4, y + 3, x + 28, y + 6), fill=(220, 220, 220), outline=DARK)
    elif kind == "terminal":
        d.rectangle((x, y + 2, x + 32, y + 26), fill=DARK, outline=FACE)
        text(d, (x + 3, y + 5), "C:\\>", 9, "Bold", fill=LIGHT)
    tw = d.textlength(label, font=font(11))
    d.rectangle((x + 16 - tw / 2 - 2, y + 33, x + 16 + tw / 2 + 1, y + 46), fill=TEAL)
    text(d, (x + 16, y + 34), label, fill=LIGHT, anchor="ma")


def window(d, box, title):
    x0, y0, x1, y1 = box
    bevel(d, box)
    # title bar gradient, navy -> light blue
    for x in range(x0 + 3, x1 - 2):
        t = (x - x0) / (x1 - x0)
        d.line((x, y0 + 3, x, y0 + 20), fill=tuple(round(a + (b - a) * t) for a, b in zip(NAVY, TITLE2)))
    text(d, (x0 + 8, y0 + 5), title, 11, "Bold", fill=LIGHT)
    for i in range(3):   # close, maximise, minimise
        bx = x1 - 22 - i * 16 - (2 if i else 0)
        bevel(d, (bx, y0 + 5, bx + 15, y0 + 18))
        if i == 0:
            d.line((bx + 4, y0 + 8, bx + 10, y0 + 14), fill=DARK, width=2)
            d.line((bx + 10, y0 + 8, bx + 4, y0 + 14), fill=DARK, width=2)
        elif i == 1:
            d.rectangle((bx + 3, y0 + 7, bx + 11, y0 + 15), outline=DARK)
            d.line((bx + 3, y0 + 8, bx + 11, y0 + 8), fill=DARK)
        else:
            d.line((bx + 4, y0 + 14, bx + 9, y0 + 14), fill=DARK, width=2)


def desktop():
    img = Image.new("RGB", (w, h), TEAL)
    d = ImageDraw.Draw(img)
    for i, (kind, label) in enumerate((("computer", "My Computer"), ("folder", "My Documents"),
                                       ("bin", "Recycle Bin"), ("terminal", "Terminal"),
                                       ("folder", "frog_brain"))):
        icon(d, 20, 16 + i * 66, kind, label)

    # error dialog, centred
    bw, bh = 380, 150
    x0, y0 = (w - bw) // 2, (h - bh) // 2 - 20
    window(d, (x0, y0, x0 + bw, y0 + bh), "hyprland.exe")
    # red error icon
    d.ellipse((x0 + 18, y0 + 38, x0 + 50, y0 + 70), fill=(255, 0, 0), outline=(128, 0, 0))
    d.line((x0 + 27, y0 + 47, x0 + 41, y0 + 61), fill=LIGHT, width=3)
    d.line((x0 + 41, y0 + 47, x0 + 27, y0 + 61), fill=LIGHT, width=3)
    lines = ("This program has performed an illegal operation",
             "and will be shut down.",
             "",
             "If the problem persists, try a tiling window manager.")
    for i, s in enumerate(lines):
        text(d, (x0 + 66, y0 + 38 + i * 15), s)
    for i, label in enumerate(("Close", "Details >>")):
        bx = x0 + bw - 180 + i * 88
        bevel(d, (bx, y0 + bh - 34, bx + 78, y0 + bh - 12))
        if i == 0:   # default button: extra black frame and focus dots
            d.rectangle((bx - 1, y0 + bh - 35, bx + 79, y0 + bh - 11), outline=DARK)
            for px in range(bx + 4, bx + 75, 2):
                d.point([(px, y0 + bh - 30), (px, y0 + bh - 16)], fill=DARK)
        text(d, (bx + 39, y0 + bh - 30), label, anchor="ma")

    # taskbar
    ty = h - 28
    d.rectangle((0, ty, w, h), fill=FACE)
    d.line((0, ty + 1, w, ty + 1), fill=LIGHT)
    bevel(d, (2, ty + 4, 58, h - 3))
    d.rectangle((7, ty + 8, 17, ty + 15), fill=DARK)   # tiny monitor, not a logo
    d.rectangle((8, ty + 9, 16, ty + 14), fill=TEAL)
    d.rectangle((10, ty + 16, 14, ty + 18), fill=DARK)
    text(d, (22, ty + 7), "Start", 11, "Bold")
    bevel(d, (64, ty + 4, 214, h - 3), sunken=True)
    text(d, (72, ty + 8), "hyprland.exe", 11, "Bold")
    bevel(d, (w - 70, ty + 4, w - 3, h - 3), sunken=True)
    text(d, (w - 36, ty + 8), "4:20 PM", anchor="ma")
    return up(img)


def clouds():
    rnd = random.Random(98)
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):   # sky gradient, then ordered-dither it to 16-ish shades
        t = y / h
        d.line((0, y, w, y), fill=(round(40 + 90 * t), round(80 + 110 * t), round(200 + 50 * t)))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    for _ in range(14):
        cx, cy, s = rnd.randrange(-40, w + 40), rnd.randrange(20, h - 120), rnd.uniform(0.6, 1.4)
        for _ in range(9):
            r = rnd.uniform(18, 46) * s
            ox, oy = rnd.uniform(-70, 70) * s, rnd.uniform(-14, 12) * s
            md.ellipse((cx + ox - r, cy + oy - r * 0.8, cx + ox + r, cy + oy + r * 0.8), fill=255)
        md.rectangle((cx - 60 * s, cy + 2 * s, cx + 60 * s, cy + 14 * s), fill=255)   # flat bottoms
    soft = mask.filter(ImageFilter.GaussianBlur(10))
    shade = Image.new("RGB", (w, h), (255, 255, 255))
    # cloud undersides a little grey-blue
    under = Image.new("L", (w, h))
    under.putdata([min(255, max(0, round((y / h) * 180))) for y in range(h) for _ in range(w)])
    shade.paste((200, 210, 235), (0, 0), under)
    img = Image.composite(shade, img, soft)
    # 4x4 Bayer dither down to 9 levels per channel
    bayer = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
    px = img.load()
    for y in range(h):
        for x in range(w):
            k = (bayer[(y % 4) * 4 + x % 4] - 7.5) * 2
            px[x, y] = tuple(max(0, min(255, round((v + k) / 32) * 32)) for v in px[x, y])
    return up(img)


def starfield():
    rnd = random.Random(1998)
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = w / 2, h / 2
    for _ in range(700):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.02, 1.0) ** 1.6 * w * 0.75
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.75
        if not (0 <= x < w and 0 <= y < h):
            continue
        k = r / (w * 0.75)
        streak = 1 + k * 26
        x2, y2 = x - math.cos(a) * streak, y - math.sin(a) * streak * 0.75
        c = round(110 + 145 * min(1, k * 1.6))
        d.line((x2, y2, x, y), fill=(c // 2, c // 2, c // 2))
        d.point((x, y), fill=(c, c, c))
        if k > 0.55:
            d.rectangle((x, y, x + 1, y + 1), fill=(255, 255, 255))
    return up(img)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, fn in (("0-desktop", desktop), ("1-clouds", clouds), ("2-starfield", starfield)):
        fn().save(OUT / f"{name}.png", optimize=True)
        print("wrote", OUT / f"{name}.png")
