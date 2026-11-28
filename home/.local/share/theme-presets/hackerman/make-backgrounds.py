#!/usr/bin/env python3
"""Render the hackerman preset's wallpapers into backgrounds/ (1920x1080).

  0-digital-rain   falling glyph columns with bright heads and fading tails
  1-terminal       a CRT session: hex dump, scrolling log, ACCESS GRANTED box
  2-circuit        PCB traces and vias glowing on a dark board

Deterministic (fixed seeds), so re-running reproduces the same images.
"""
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
OUT = Path(__file__).resolve().parent / "backgrounds"
FONT = "/usr/share/fonts/TTF/JetBrainsMono-{}.ttf"
BG = (3, 7, 4)
GREEN = (0, 255, 65)


def font(size, weight="Regular"):
    return ImageFont.truetype(FONT.format(weight), size)


def mix(c, k):
    return tuple(round(v * k) for v in c)


def glow(img, radius=6, strength=1.0):
    """Add a blurred copy on top: the phosphor bloom."""
    blur = img.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        blur = blur.point(lambda v: min(255, round(v * strength)))
    return ImageChops.add(img, blur)


def crt(img, scan=0.82, vignette=0.55):
    """Scanlines plus a dark vignette towards the corners."""
    lines = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(lines)
    for y in range(0, H, 3):
        d.line((0, y, W, y), fill=round(255 * scan))
    mask = Image.new("L", (W // 8, H // 8), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((-W // 16, -H // 14, W // 8 + W // 16, H // 8 + H // 14), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BICUBIC)
    mask = mask.point(lambda v: round(255 * (1 - vignette) + v * vignette))
    shade = ImageChops.multiply(lines, mask)
    return ImageChops.multiply(img, Image.merge("RGB", (shade, shade, shade)))


def digital_rain():
    rnd = random.Random(1337)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    glyphs = "0123456789ABCDEF<>/\\|=+*#$%&@:;{}[]?!^~ZXWVNKH"
    for size, alpha in ((14, 0.28), (20, 0.55), (28, 1.0)):   # far -> near
        f = font(size, "Bold" if size > 20 else "Regular")
        step = round(size * 0.78)
        for x in range(0, W, step):
            if rnd.random() < 0.45:
                continue
            length = rnd.randint(6, 34)
            head = rnd.randint(-5, H // size + 10)
            for i in range(length):
                y = (head - i) * size
                if y < -size or y > H:
                    continue
                k = (1 - i / length) ** 1.6 * alpha
                c = mix((200, 255, 215), 0.35 + 0.65 * alpha) if i == 0 else mix(GREEN, 0.25 + 0.75 * k)
                if i and k < 0.04:
                    break
                d.text((x, y), rnd.choice(glyphs), font=f, fill=mix(c, max(k, 0.12)) if i else c)
    return crt(glow(img, 5, 0.9))


def terminal():
    rnd = random.Random(31337)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f, fb = font(17), font(17, "Bold")
    lh = 25
    dim, mid, hi = mix(GREEN, 0.35), mix(GREEN, 0.6), GREEN

    # left column: hex dump
    x, y = 70, 60
    addr = 0x7ffd3a40
    while y < H - 60:
        row = bytes(rnd.randrange(256) for _ in range(16))
        hexs = " ".join(f"{b:02x}" for b in row)
        asc = "".join(chr(b) if 33 <= b < 127 else "." for b in row)
        d.text((x, y), f"{addr:08x}", font=f, fill=mid)
        d.text((x + 120, y), hexs, font=f, fill=dim)
        d.text((x + 620, y), asc, font=f, fill=mix(GREEN, 0.45))
        addr += 16
        y += lh

    # right column: session log
    log = [
        ("$ ", "ssh -p 2222 root@10.13.37.1"),
        ("", "[*] negotiating cipher ... chacha20-poly1305"),
        ("", "[*] bypassing firewall (layer 7) ......... OK"),
        ("", "[*] spoofing MAC de:ad:be:ef:13:37 ....... OK"),
        ("", "[*] rerouting through 7 proxies .......... OK"),
        ("$ ", "./hackerman --mainframe --time-travel"),
        ("", "[+] uplink established"),
        ("", "[+] decrypting kernel keyring"),
        ("", "    [####################------] 68%"),
        ("", "    [##########################] 100%"),
        ("", "[+] root shell spawned (uid=0)"),
        ("# ", "cat /etc/shadow | john --stdin"),
        ("", "    loaded 1337 password hashes"),
        ("", "    cracked: hunter2"),
        ("# ", "whoami"),
        ("", "hackerman"),
        ("# ", "_"),
    ]
    x, y = 1060, 60
    for prompt, text in log:
        if prompt:
            d.text((x, y), prompt, font=fb, fill=hi)
            d.text((x + 22, y), text, font=fb, fill=(190, 255, 205))
        else:
            d.text((x, y), text, font=f, fill=mid if text.startswith("    ") else hi)
        y += lh
    d.rectangle((x + 22, y - lh + 3, x + 32, y - 4), fill=hi)   # block cursor

    # centre: ACCESS GRANTED banner
    fbig = font(84, "ExtraBold")
    msg = "ACCESS GRANTED"
    bw = d.textlength(msg, font=fbig)
    bx, by = (W - bw) / 2, H / 2 + 60
    pad = 46
    d.rectangle((bx - pad, by - pad + 8, bx + bw + pad, by + 110 + pad), fill=BG, outline=hi, width=4)
    d.rectangle((bx - pad + 12, by - pad + 20, bx + bw + pad - 12, by + 110 + pad - 12), outline=dim, width=2)
    d.text((bx, by), msg, font=fbig, fill=hi)
    sub = "// welcome back, hackerman"
    fs = font(26, "Bold")
    d.text(((W - d.textlength(sub, font=fs)) / 2, by + 108), sub, font=fs, fill=mid)

    return crt(glow(img, 7, 1.1), scan=0.75)


def circuit():
    rnd = random.Random(42)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    G = 30
    cols, rows = W // G + 1, H // G + 1
    used = set()

    # faint grid dots
    for gx in range(cols):
        for gy in range(rows):
            d.point((gx * G, gy * G), fill=mix(GREEN, 0.12))

    # chips first, so traces route around them and the title corner stays clear
    chips = []
    while len(chips) < 6:
        cw, ch = rnd.randint(4, 8), rnd.randint(3, 5)
        cx, cy = rnd.randrange(2, cols - 10), rnd.randrange(2, rows - 7)
        cells = {(x, y) for x in range(cx - 1, cx + cw + 2) for y in range(cy - 1, cy + ch + 2)}
        if cells & used or (cx + cw > cols - 22 and cy + ch > rows - 8):
            continue
        used |= cells
        chips.append((cx * G, cy * G, cw * G, ch * G))
    used |= {(x, y) for x in range(cols - 20, cols) for y in range(rows - 7, rows - 2)}

    dirs = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    for _ in range(170):
        gx, gy = rnd.randrange(cols), rnd.randrange(rows)
        if (gx, gy) in used:
            continue
        bright = rnd.random() < 0.22
        c = mix(GREEN, rnd.uniform(0.75, 1.0) if bright else rnd.uniform(0.18, 0.38))
        w = 3 if bright else 2
        pts = [(gx, gy)]
        dx, dy = rnd.choice(dirs[:4])
        for _ in range(rnd.randint(4, 26)):
            if rnd.random() < 0.25:   # 45 degree bends, PCB style
                options = [(a, b) for a, b in dirs if (a, b) != (-dx, -dy) and abs(a - dx) + abs(b - dy) <= 1]
                dx, dy = rnd.choice(options or [(dx, dy)])
            nx, ny = gx + dx, gy + dy
            if not (0 <= nx < cols and 0 <= ny < rows) or (nx, ny) in used:
                break
            used.add((nx, ny))
            gx, gy = nx, ny
            pts.append((gx, gy))
        if len(pts) < 3:
            continue
        xy = [(px * G, py * G) for px, py in pts]
        d.line(xy, fill=c, width=w, joint="curve")
        for px, py in (xy[0], xy[-1]):   # vias at both ends
            r = 7 if bright else 5
            d.ellipse((px - r, py - r, px + r, py + r), outline=c, width=2, fill=BG)
            d.ellipse((px - 2, py - 2, px + 2, py + 2), fill=c)

    # a few chips with pin rows
    for cx, cy, cw, ch in chips:
        d.rectangle((cx, cy, cx + cw, cy + ch), fill=(6, 18, 10), outline=mix(GREEN, 0.55), width=2)
        for px in range(cx + G // 2, cx + cw, G // 2):
            d.rectangle((px - 3, cy - 9, px + 3, cy - 1), fill=mix(GREEN, 0.45))
            d.rectangle((px - 3, cy + ch + 1, px + 3, cy + ch + 9), fill=mix(GREEN, 0.45))
        label = f"HKR-{rnd.randint(1000, 9999)}"
        d.text((cx + 12, cy + 10), label, font=font(16, "Bold"), fill=mix(GREEN, 0.5))

    fbig = font(64, "ExtraBold")
    msg = "> HACKERMAN_"
    d.text((W - d.textlength(msg, font=fbig) - 90, H - 150), msg, font=fbig, fill=GREEN)
    return crt(glow(img, 6, 1.0), scan=0.88, vignette=0.6)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, fn in (("0-digital-rain", digital_rain), ("1-terminal", terminal), ("2-circuit", circuit)):
        fn().save(OUT / f"{name}.png", optimize=True)
        print("wrote", OUT / f"{name}.png")
