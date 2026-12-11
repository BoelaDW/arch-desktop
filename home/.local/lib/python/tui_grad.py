"""
tui_grad - gradients, derived accents, slim fonts, frames, rules, textures and
status lines for my curses tools. Every colour is computed from the active
theme (colors.conf or a preset's colors.toml); nothing here hard-codes a palette.

    import tui_grad as G
    vals = G.load_vals()                  # colors.conf (or G.load_vals("phaeton"))
    pal = G.Pal(vals)                     # after curses.start_color()
    ramp = pal.ramp_attrs(G.accent_stops("ember", vals), 16)
    G.grad_rows(pal, scr, y, x, G.font_rows("ROUTER", "pixel"), ramp, "flow")

Catalogues (name -> (description, ...)) are browsed by ~/.local/bin/stylelab:
ACCENTS, GRADIENTS, FONTS, FRAMES, RULES, SELECTS, TEXTURES, STATUSES, CURSORS, SPACINGS.

Gradients are mixed in OKLab, so they stay smooth and don't go muddy in the
middle the way plain RGB blends do.
"""
import curses
import math
import os
import random
import re
import time
import unicodedata

CONF = os.path.expanduser("~/.config/theme/colors.conf")
PRESET_DIR = os.path.expanduser("~/.local/share/theme-presets")

# ── colour maths ────────────────────────────────────────────────────────────

def hex_rgb(h):
    h = (h or "").strip().lstrip("#")
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return None


def rgb_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c):
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _cbrt(x):
    return math.copysign(abs(x) ** (1 / 3), x)


def to_oklab(hexc):
    r, g, b = (_lin(c) for c in hex_rgb(hexc))
    l = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def from_oklab(L, a, b):
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return rgb_hex((_gam(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
                    _gam(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
                    _gam(-0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)))


def mix(h1, h2, t):
    a, b = to_oklab(h1), to_oklab(h2)
    return from_oklab(*(x + (y - x) * t for x, y in zip(a, b)))


def lch(hexc):
    L, a, b = to_oklab(hexc)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def from_lch(L, C, H):
    return from_oklab(L, C * math.cos(math.radians(H)), C * math.sin(math.radians(H)))


def shift(hexc, dh=0.0, dl=0.0, kc=1.0):
    """Rotate hue by dh degrees, add dl to lightness, scale chroma by kc (OKLCH)."""
    L, C, H = lch(hexc)
    return from_lch(max(0, min(1, L + dl)), C * kc, H + dh)


def ramp(stops, n):
    """n colours evenly along the stops (hex list), blended in OKLab."""
    stops = [s for s in stops if hex_rgb(s)] or ["#888888"]
    if len(stops) == 1 or n == 1:
        return [stops[0]] * n
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(stops) - 1)
        k = min(int(t), len(stops) - 2)
        out.append(mix(stops[k], stops[k + 1], t - k))
    return out


def luminance(hexc):
    r, g, b = (_lin(c) for c in hex_rgb(hexc))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(h1, h2):
    a, b = sorted((luminance(h1), luminance(h2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# ── theme values ────────────────────────────────────────────────────────────

def read_conf(path=CONF):
    out = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


_TOML_MAP = {  # colors.conf key <- preset colors.toml keys (first found), mirrors ~/.local/bin/theme
    "background": ["background"], "surface_container": ["lighter_background"],
    "foreground": ["foreground"], "fg_variant": ["light_foreground"], "fg_dim": ["dark_foreground"],
    "primary": ["accent"], "secondary": ["secondary", "cyan"], "tertiary": ["tertiary", "magenta"],
    "error": ["red"], "color0": ["lighter_background"], "color1": ["red"], "color2": ["green"],
    "color3": ["yellow"], "color4": ["blue"], "color5": ["magenta"], "color6": ["cyan"],
    "color7": ["light_foreground"], "color8": ["muted"], "color9": ["bright_red"],
    "color10": ["bright_green"], "color11": ["bright_yellow"], "color12": ["bright_blue"],
    "color13": ["bright_magenta"], "color14": ["bright_cyan"], "color15": ["bright_foreground"],
}


def presets():
    try:
        return sorted(d for d in os.listdir(PRESET_DIR) if os.path.isfile(os.path.join(PRESET_DIR, d, "colors.toml")))
    except OSError:
        return []


def current_preset():
    try:
        with open(CONF) as f:
            m = re.search(r'from the "([^"]+)" preset', f.readline())
        return m.group(1) if m else None
    except OSError:
        return None


def load_vals(preset=None):
    """colors.conf values, or a preset's colors.toml mapped to the same keys
    (plus its extras like orange/brown/selection, kept under their own names)."""
    if not preset:
        return read_conf()
    raw = {}
    try:
        with open(os.path.join(PRESET_DIR, preset, "colors.toml")) as f:
            for line in f:
                m = re.match(r'\s*([a-z_]+)\s*=\s*"([^"]*)"', line)
                if m:
                    raw[m.group(1)] = m.group(2)
    except OSError:
        return read_conf()
    out = dict(raw)
    for k, src in _TOML_MAP.items():
        for s in src:
            if s in raw:
                out[k] = raw[s]
                break
    return out


def role(vals, name):
    keys = {"bg": ["background"], "surface": ["surface_container", "color0"], "fg": ["foreground"],
            "variant": ["fg_variant", "foreground"], "dim": ["fg_dim", "color8"],
            "muted": ["color8", "fg_dim"], "primary": ["primary", "color3"],
            "secondary": ["secondary", "color6"], "tertiary": ["tertiary", "color5"],
            "error": ["error", "color1"], "bright": ["color15", "foreground"],
            "yellow": ["color11", "color3"], "blue": ["color4"], "green": ["color2"],
            "orange": ["orange", "color9"]}[name]
    for k in keys:
        if hex_rgb(vals.get(k)):
            return vals[k]
    return {"bg": "#101010", "fg": "#d0d0d0"}.get(name, "#888888")


# ── accents: extra colours that come out of the palette you already have ────

def _a(vals, *names):
    return [role(vals, n) for n in names]


def _deep(vals, n):          # the accent sunk most of the way into the background
    return mix(role(vals, n), role(vals, "bg"), 0.6)


def _lift(vals, n, t=0.55):  # the accent pushed toward bright foreground
    return mix(role(vals, n), role(vals, "bright"), t)


def _comp(vals, dh=180):
    p = role(vals, "primary")
    L, C, H = lch(p)
    return from_lch(L, max(C, 0.09), H + dh)


ACCENTS = {
    "trio":     ("primary → secondary → tertiary, smooth (today's three accents, blended)",
                 lambda v: _a(v, "primary", "secondary", "tertiary")),
    "glow":     ("one accent from deep to bright: mono, sleek, never off-theme",
                 lambda v: [_deep(v, "primary"), role(v, "primary"), _lift(v, "primary")]),
    "steel":    ("greys from dim to bright, ending on the accent: grey + one hot colour",
                 lambda v: [role(v, "muted"), role(v, "variant"), role(v, "primary")]),
    "spark":    ("all grey, the accent only at the very end, like a lit fuse",
                 lambda v: [role(v, "muted"), role(v, "dim"), role(v, "dim"), role(v, "primary")]),
    "ember":    ("tertiary → primary → bright: warm, like coals",
                 lambda v: [role(v, "tertiary"), role(v, "primary"), _lift(v, "primary", 0.7)]),
    "heat":     ("error red → primary → yellow: hotter, more contrast",
                 lambda v: _a(v, "error", "primary", "yellow")),
    "dusk":     ("primary → tertiary: two-tone sunset",
                 lambda v: _a(v, "primary", "tertiary")),
    "tide":     ("primary → secondary: warm to cool",
                 lambda v: _a(v, "primary", "secondary")),
    "frost":    ("secondary → bright: cool and clean",
                 lambda v: [_deep(v, "secondary"), role(v, "secondary"), _lift(v, "secondary", 0.7)]),
    "night":    ("blue → tertiary → primary: the palette's own synthwave",
                 lambda v: _a(v, "blue", "tertiary", "primary")),
    "analog":   ("the accent ±35° in hue: rich but still the same family",
                 lambda v: [shift(role(v, "primary"), -35), role(v, "primary"), shift(role(v, "primary"), 35)]),
    "contrast": ("accent → its opposite hue: one deliberate clash for punch",
                 lambda v: [role(v, "primary"), _comp(v)]),
    "split":    ("opposite hue ±30° around the accent: bold, three-way",
                 lambda v: [_comp(v, 150), role(v, "primary"), _comp(v, 210)]),
    "neon":     ("the accent with chroma turned up: same hue, more electric",
                 lambda v: [shift(role(v, "primary"), -20, 0.02, 1.5), shift(role(v, "primary"), 0, 0.08, 1.6),
                            shift(role(v, "primary"), 25, 0.12, 1.3)]),
    "ash":      ("pure greys only, no accent: monochrome terminal",
                 lambda v: [role(v, "muted"), role(v, "fg"), role(v, "bright")]),
}


def accent_stops(name, vals):
    return ACCENTS.get(name, ACCENTS["trio"])[1](vals)


# ── curses colour allocation ────────────────────────────────────────────────

def nearest_256(hexc):
    rgb = [round(c * 255) for c in hex_rgb(hexc)]
    steps = [0, 95, 135, 175, 215, 255]
    idx = lambda v: min(range(6), key=lambda i: abs(steps[i] - v))
    r, g, b = (idx(c) for c in rgb)
    cube = 16 + 36 * r + 6 * g + b
    cr = (steps[r], steps[g], steps[b])
    grey = max(0, min(23, round((sum(rgb) / 3 - 8) / 10)))
    gr = (8 + grey * 10,) * 3
    d = lambda a: sum((x - y) ** 2 for x, y in zip(a, rgb))
    return cube if d(cr) <= d(gr) else 232 + grey


class Pal:
    """Turns hex colours into curses attrs, allocating colour slots and pairs
    from SLOT0 up (tui_kit/theme_tui own the ones below). Pair numbers must
    stay under 256 to fit in an attr, so ramps should be ~16 steps."""
    SLOT0 = 140

    def __init__(self, vals):
        self.limit = min(curses.COLORS, 256) if curses.has_colors() else 0
        self.can = curses.can_change_color() and curses.COLORS >= 256
        self.pair_limit = min(curses.COLOR_PAIRS, 256)
        self.reset(vals)

    base_bg = None               # paint every pair on this background (previewing another preset)

    def reset(self, vals=None):
        if vals is not None:
            self.vals = vals
        self.cmap, self.pmap = {}, {}
        self.next_slot = self.SLOT0
        self.next_pair = self.SLOT0
        self.full = False

    def begin_frame(self):
        if self.full:            # ran out last frame: start over cleanly
            self.reset()

    def col(self, hexc):
        if hexc is None:
            return -1
        if hexc in self.cmap:
            return self.cmap[hexc]
        c = -1
        if self.can and self.next_slot < self.limit:
            rgb = hex_rgb(hexc)
            try:
                curses.init_color(self.next_slot, *(round(x * 1000) for x in rgb))
                c = self.next_slot
                self.next_slot += 1
            except curses.error:
                c = nearest_256(hexc)
        elif self.limit >= 256:
            if self.can:
                self.full = True
            c = nearest_256(hexc)
        self.cmap[hexc] = c
        return c

    def attr(self, fg, bg=None, bold=False):
        if bg is None:
            bg = self.base_bg
        key = (fg, bg)
        if key not in self.pmap:
            if self.next_pair >= self.pair_limit:
                self.full = True
                return curses.A_BOLD if bold else 0
            try:
                curses.init_pair(self.next_pair, self.col(fg), self.col(bg))
            except curses.error:
                return curses.A_BOLD if bold else 0
            self.pmap[key] = curses.color_pair(self.next_pair)
            self.next_pair += 1
        return self.pmap[key] | (curses.A_BOLD if bold else 0)

    def r(self, name, bold=False, bg=None):
        """attr for a theme role (fg on the default background, or on role bg)."""
        return self.attr(role(self.vals, name), role(self.vals, bg) if bg else None, bold)

    def ramp_attrs(self, stops, n=16, bold=False, bg=None):
        return [self.attr(h, bg, bold) for h in ramp(stops, n)]


# ── where the gradient runs: fn(r, c, rows, cols, now) -> 0..1 ──────────────

def _flow(r, c, h, w, now):
    t = (c / max(1, w - 1) - now * 0.25) % 1.0
    return 1 - abs(2 * t - 1)


def _shine(r, c, h, w, now):
    x = (now * 0.6) % 2.2 - 0.6                       # a bright band every ~3.7 s
    d = abs(c / max(1, w - 1) - x - r * 0.04)
    return 1.0 if d < 0.035 else 0.85 if d < 0.08 else 0.25


GRADIENTS = {
    "across":   ("left to right", lambda r, c, h, w, now: c / max(1, w - 1)),
    "down":     ("top to bottom, like a sunset sky", lambda r, c, h, w, now: r / max(1, h - 1)),
    "diagonal": ("slanted", lambda r, c, h, w, now: min(1, (c + r * 3) / max(1, w + h * 3 - 4))),
    "center":   ("bright in the middle, falling off at the edges",
                 lambda r, c, h, w, now: 1 - abs(c / max(1, w - 1) * 2 - 1)),
    "edges":    ("bright at the edges, dark in the middle",
                 lambda r, c, h, w, now: abs(c / max(1, w - 1) * 2 - 1)),
    "flow":     ("the gradient drifts slowly sideways", _flow),
    "breathe":  ("the whole thing slides up and down the ramp",
                 lambda r, c, h, w, now: 0.5 + 0.5 * math.sin(now * 1.4 + c / max(1, w) * 1.5)),
    "shine":    ("dim, with a bright glint sweeping through", _shine),
    "steps":    ("hard bands instead of a smooth blend",
                 lambda r, c, h, w, now: min(3, int(c / max(1, w) * 4)) / 3),
    "flat":     ("no gradient: the brightest colour only", lambda r, c, h, w, now: 1.0),
}


def grad_rows(app_put, y, x, rows, ramp_attrs, mode="across", now=None, skip_space=True):
    """Draw text rows with a gradient. app_put(y, x, s, attr)."""
    now = time.time() if now is None else now
    f = GRADIENTS.get(mode, GRADIENTS["across"])[1]
    h = len(rows)
    w = max((swidth(r) for r in rows), default=1)
    n = len(ramp_attrs)
    for ri, row in enumerate(rows):
        cx = x
        for ch in row:
            cw = swidth(ch)
            if not (skip_space and ch == " "):
                t = max(0.0, min(1.0, f(ri, cx - x, h, w, now)))
                app_put(y + ri, cx, ch, ramp_attrs[min(n - 1, int(t * (n - 1) + 0.5))])
            cx += cw


def swidth(s):
    w = 0
    for ch in s:
        if unicodedata.combining(ch):
            continue
        w += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return w


# ── fonts ───────────────────────────────────────────────────────────────────
# 3x5 pixel font, drawn with half blocks into 3 rows (or full blocks into 5)
PIX = {
    "A": [".#.", "#.#", "###", "#.#", "#.#"], "B": ["##.", "#.#", "##.", "#.#", "##."],
    "C": [".##", "#..", "#..", "#..", ".##"], "D": ["##.", "#.#", "#.#", "#.#", "##."],
    "E": ["###", "#..", "##.", "#..", "###"], "F": ["###", "#..", "##.", "#..", "#.."],
    "G": [".##", "#..", "#.#", "#.#", ".##"], "H": ["#.#", "#.#", "###", "#.#", "#.#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"], "J": ["..#", "..#", "..#", "#.#", ".#."],
    "K": ["#.#", "#.#", "##.", "#.#", "#.#"], "L": ["#..", "#..", "#..", "#..", "###"],
    "M": ["#.#", "###", "###", "#.#", "#.#"], "N": ["##.", "#.#", "#.#", "#.#", "#.#"],
    "O": [".#.", "#.#", "#.#", "#.#", ".#."], "P": ["##.", "#.#", "##.", "#..", "#.."],
    "Q": [".#.", "#.#", "#.#", "##.", ".##"], "R": ["##.", "#.#", "##.", "#.#", "#.#"],
    "S": [".##", "#..", ".#.", "..#", "##."], "T": ["###", ".#.", ".#.", ".#.", ".#."],
    "U": ["#.#", "#.#", "#.#", "#.#", "###"], "V": ["#.#", "#.#", "#.#", "#.#", ".#."],
    "W": ["#.#", "#.#", "###", "###", "#.#"], "X": ["#.#", "#.#", ".#.", "#.#", "#.#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."], "Z": ["###", "..#", ".#.", "#..", "###"],
    " ": ["..", "..", "..", "..", ".."], "-": ["...", "...", "###", "...", "..."],
}


def _pixels(text):
    rows = ["", "", "", "", ""]
    for ch in text.upper():
        g = PIX.get(ch, PIX[" "])
        for i in range(5):
            rows[i] += g[i] + "."
    return [r[:-1] for r in rows]


def _half(px, on="█", top="▀", bot="▄"):
    px = px + ["." * len(px[0])]
    out = []
    for i in range(0, 6, 2):
        a, b = px[i], px[i + 1]
        out.append("".join(on if x == "#" and y == "#" else top if x == "#" else bot if y == "#" else " "
                           for x, y in zip(a, b)))
    return out


SMALLCAPS = dict(zip("abcdefghijklmnopqrstuvwxyz", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ"))


def _kit(font):
    def f(text):
        try:
            from tui_kit import banner_lines
            return banner_lines(text, font)
        except Exception:
            return [text.upper()]
    return f


FONTS = {
    "future":  ("today's heavy box-drawing capitals", _kit("future")),
    "round":   ("thin rounded box-drawing capitals (your stylebook pick)", _kit("round")),
    "light":   ("thin square box-drawing capitals", _kit("light")),
    "pixel":   ("3×5 pixel font in half blocks: chunky but only 3 rows",
                lambda t: _half(_pixels(t))),
    "pixel-thin": ("pixel font in ▀▄ halves only: lighter, more retro",
                   lambda t: _half(_pixels(t), "█", "▀", "▄")),
    "tall":    ("5-row pixel font in solid blocks: loud, great with vertical gradients",
                lambda t: [r.replace("#", "█").replace(".", " ") for r in _pixels(t)]),
    "dots":    ("5-row pixel font in dots: LED sign",
                lambda t: [r.replace("#", "●").replace(".", " ") for r in _pixels(t)]),
    "shade":   ("5-row pixel font in ▓ with ░ ghosts: textured",
                lambda t: [r.replace("#", "▓").replace(".", " ") for r in _pixels(t)]),
    "slim":    ("one line, lower case, letter-spaced: minimal",
                lambda t: [" ".join(t.lower())]),
    "caps":    ("one line, small capitals, letter-spaced",
                lambda t: [" ".join(SMALLCAPS.get(c, c) for c in t.lower())]),
    "wide":    ("one line of full-width letters", lambda t: ["".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else "　" for c in t.upper())]),
    "slash":   ("// path style: one line, hacker", lambda t: ["// " + t.lower()]),
    "tag":     ("▐ name ▌ in a solid tag", lambda t: ["▐ " + t.upper() + " ▌"]),
    "bracket": ("[ name ] with spacing", lambda t: ["[ " + " ".join(t.upper()) + " ]"]),
}


def font_rows(text, font):
    return FONTS.get(font, FONTS["future"])[1](text)


# ── rules (horizontal lines) ────────────────────────────────────────────────
# fn(w) -> (string, colour mode) ; colour mode: "dim" | "ramp" | "fade" (ramp sinking into the background)

def _dissolve(w):
    parts = "━" * (w * 4 // 10) + "─" * (w * 3 // 10) + "╌" * (w * 15 // 100)
    tail = "".join("·" if i % 2 == 0 else " " for i in range(w - len(parts)))
    return parts + tail


RULES = {
    "thin":     ("a quiet single line", lambda w: ("─" * w, "dim")),
    "gradient": ("thin line in the accent gradient", lambda w: ("─" * w, "ramp")),
    "heavy":    ("thick line in the gradient", lambda w: ("━" * w, "ramp")),
    "fade":     ("thick on the left, fading into the background", lambda w: ("━" * w, "fade")),
    "dissolve": ("solid → thin → dashed → dots", lambda w: (_dissolve(w), "fade")),
    "dashed":   ("╌ dashes", lambda w: ("╌" * w, "dim")),
    "dotted":   ("· · · dots", lambda w: ("· " * (w // 2) + " " * (w % 2), "dim")),
    "double":   ("═ double line", lambda w: ("═" * w, "ramp")),
    "blocks":   ("█▓▒░ shading off to nothing", lambda w: ("█" * (w // 8) + "▓" * (w // 8) + "▒" * (w // 6) + "░" * (w // 5), "fade")),
    "chevron":  ("››› marching chevrons", lambda w: ("›" * w, "ramp")),
    "ticks":    ("┼───┼ a ruler", lambda w: ("".join("┼" if i % 8 == 0 else "─" for i in range(w)), "dim")),
    "wave":     ("∿ a sine wave", lambda w: ("∿" * w, "ramp")),
    "scan":     ("▔ a thin overline", lambda w: ("▔" * w, "ramp")),
    "none":     ("no lines, just space", lambda w: (" " * w, "dim")),
}


# ── frames: fn(lab, y, x, h, w, title) ─ lab gives put/acc/dim/rule/ramp ───

def _fr_box(L, y, x, h, w, title, corners="╭╮╰╯"):
    tl, tr, bl, br = corners
    a = L.dim
    L.put(y, x, tl + "─" * (w - 2) + tr, a)
    for r in range(1, h - 1):
        L.put(y + r, x, "│", a)
        L.put(y + r, x + w - 1, "│", a)
    L.put(y + h - 1, x, bl + "─" * (w - 2) + br, a)
    if title:
        L.put(y, x + 2, f" {title} ", L.acc)
    return y + 1, x + 2, h - 2, w - 4


def _fr_hairline(L, y, x, h, w, title):
    t = f"─ {title} " if title else ""
    L.put(y, x, t, L.acc)
    L.rule(y, x + swidth(t), w - swidth(t))
    return y + 1, x + 1, h - 1, w - 2


def _fr_underline(L, y, x, h, w, title):
    L.put(y, x, title or "", L.acc)
    L.rule(y + 1, x, w)
    return y + 2, x, h - 2, w


def _fr_rail(L, y, x, h, w, title):
    for r in range(h):
        L.put(y + r, x, "▎", L.ramp_at(1 - r / max(1, h - 1)))
    if title:
        L.put(y, x + 2, title, L.acc)
    return y + (1 if title else 0), x + 2, h - (1 if title else 0), w - 2


def _fr_brackets(L, y, x, h, w, title):
    a = L.dim
    L.put(y, x, "┌─", a); L.put(y, x + w - 2, "─┐", a)
    L.put(y + h - 1, x, "└─", a); L.put(y + h - 1, x + w - 2, "─┘", a)
    if title:
        L.put(y, x + 3, f" {title} ", L.acc)
    return y + 1, x + 2, h - 2, w - 4


def _fr_header(L, y, x, h, w, title):
    L.put(y, x, " " * w, L.surface)
    L.put(y, x + 1, f"{title or ''}", L.surface_acc)
    return y + 1, x + 1, h - 1, w - 2


def _fr_tab(L, y, x, h, w, title):
    t = f" {title} " if title else ""
    L.put(y, x, "╭" + "─" * swidth(t) + "╮", L.dim)
    L.put(y + 1, x, "│", L.dim); L.put(y + 1, x + 1, t, L.acc)
    L.put(y + 1, x + 1 + swidth(t), "╰" + "─" * (w - swidth(t) - 3) + "╮", L.dim)
    for r in range(2, h - 1):
        L.put(y + r, x, "│", L.dim); L.put(y + r, x + w - 1, "│", L.dim)
    L.put(y + h - 1, x, "╰" + "─" * (w - 2) + "╯", L.dim)
    return y + 2, x + 2, h - 3, w - 4


def _fr_hud(L, y, x, h, w, title):
    L.put(y, x, "◢" + "▀" * 2, L.acc); L.put(y, x + w - 3, "▀" * 2 + "◣", L.acc)
    L.put(y + h - 1, x, "◥" + "▄" * 2, L.dim); L.put(y + h - 1, x + w - 3, "▄" * 2 + "◤", L.dim)
    if title:
        L.put(y, x + 4, f" {title.upper()} ", L.acc)
    return y + 1, x + 2, h - 2, w - 4


def _fr_lines(L, y, x, h, w, title):
    L.rule(y, x, w)
    L.rule(y + h - 1, x, w)
    if title:
        L.put(y, x + 2, f" {title} ", L.acc)
    return y + 1, x + 1, h - 2, w - 2


def _fr_none(L, y, x, h, w, title):
    if title:
        L.put(y, x, title, L.acc)
    return y + (2 if title else 0), x, h - (2 if title else 0), w


FRAMES = {
    "box":       ("full rounded box (today)", _fr_box),
    "hairline":  ("just a titled line on top: sleek", _fr_hairline),
    "underline": ("title, then a rule under it", _fr_underline),
    "rail":      ("a gradient bar down the left edge", _fr_rail),
    "brackets":  ("corner marks only", _fr_brackets),
    "header":    ("tinted title strip, no lines", _fr_header),
    "tab":       ("a folder tab on a box", _fr_tab),
    "hud":       ("◢ angled HUD corners ◣", _fr_hud),
    "lines":     ("rules above and below, open sides", _fr_lines),
    "none":      ("no frame: whitespace does the work", _fr_none),
}


# ── selected row: fn(lab, y, x, w, text, on) ────────────────────────────────

def _pad(s, w):
    from tui_kit import fit
    s = fit(s, w)
    return s + " " * max(0, w - swidth(s))


def _se_fade(L, y, x, w, text, on):
    if not on:
        L.put(y, x + 2, _pad(text, w - 2), L.fg)
        return
    bg = L.fade_bg(w)
    s = _pad("  " + text, w)
    cx = x
    for i, ch in enumerate(s):
        L.put(y, cx, ch, bg[i])
        cx += swidth(ch)


def _se_rail(L, y, x, w, text, on):
    L.put(y, x, "▎" if on else " ", L.acc)
    if on:
        L.grad_text(y, x + 2, _pad(text, w - 2).rstrip())
    else:
        L.put(y, x + 2, _pad(text, w - 2), L.fg)


def _se_glowtext(L, y, x, w, text, on):
    if on:
        L.put(y, x, "›", L.acc)
        L.grad_text(y, x + 2, text)
    else:
        L.put(y, x + 2, _pad(text, w - 2), L.variant)


def _se_surface(L, y, x, w, text, on):
    L.put(y, x, _pad("  " + text, w), L.sel if on else L.fg)


def _se_arrow(L, y, x, w, text, on):
    L.put(y, x, "❯" if on else " ", L.acc)
    L.put(y, x + 2, _pad(text, w - 2), L.bright if on else L.variant)


def _se_dimrest(L, y, x, w, text, on):
    L.put(y, x + 2, _pad(text, w - 2), L.bright if on else L.muted)
    if on:
        L.put(y, x, "▸", L.acc)


def _se_block(L, y, x, w, text, on):
    if on:
        L.put(y, x, "█", L.acc)
        L.put(y, x + 1, _pad(" " + text, w - 1), L.surface_acc)
    else:
        L.put(y, x + 2, _pad(text, w - 2), L.fg)


def _se_bracket(L, y, x, w, text, on):
    if on:
        L.put(y, x, "[", L.acc)
        L.put(y, x + 2, text, L.bright)
        L.put(y, x + 3 + swidth(text), "]", L.acc)
    else:
        L.put(y, x + 2, _pad(text, w - 2), L.variant)


def _se_underscore(L, y, x, w, text, on):
    L.put(y, x + 2, _pad(text, w - 2), (L.bright | curses.A_UNDERLINE) if on else L.variant)
    if on:
        L.put(y, x, "_", L.acc)


SELECTS = {
    "fade":      ("accent glow that fades out along the row", _se_fade),
    "rail":      ("▎ accent bar + gradient text", _se_rail),
    "glowtext":  ("› marker, the row's text in the gradient", _se_glowtext),
    "dimrest":   ("selected row bright, every other row faded right down", _se_dimrest),
    "block":     ("█ solid accent block + tinted strip", _se_block),
    "arrow":     ("❯ pointer, bright text (close to today)", _se_arrow),
    "surface":   ("tinted bar (the old default)", _se_surface),
    "bracket":   ("[ wrapped ] like a terminal prompt", _se_bracket),
    "underscore": ("underlined, _ marker", _se_underscore),
}


# ── textures for empty / loading space: fn(lab, y, x, h, w, now) ────────────

def _tx_horizon(L, y, x, h, w, now):
    sun_h = max(2, h // 2 - 1)
    cx = x + w // 2
    r = min(w // 4, sun_h * 2)
    sun = L.ramp_list(sun_h)
    for i in range(sun_h):                         # sun: rows of a half disc, with stripes cut out
        yy = y + i
        dy = (sun_h - i) / sun_h
        half = int(r * math.sqrt(max(0, 1 - dy * dy)))
        if i >= sun_h // 2 and (i - sun_h // 2) % 2 == 1:
            continue
        L.put(yy, cx - half, "█" * (2 * half), sun[sun_h - 1 - i])
    hy = y + sun_h
    L.put(hy, x, "▁" * w, L.acc)
    gh = h - sun_h - 1                              # grid rows under the horizon
    if gh <= 0:
        return
    phase = (now * 0.8) % 1.0
    lines = set()
    for d in range(1, 12):                          # horizontal lines, perspective spaced, scrolling in
        z = d - phase
        if z > 0.35:
            row = round(gh * 0.9 / z)
            if 1 <= row <= gh:
                lines.add(row)
    for i in range(1, gh + 1):
        depth = i / gh
        row = [" "] * w
        if i in lines:
            row = ["─"] * w
        for k in range(-6, 7):                      # rays out of the vanishing point
            px = int(w / 2 + k * (w / 7) * depth * 1.3)
            if 0 <= px < w:
                ch = "╱" if k < 0 else "╲" if k > 0 else "│"
                row[px] = "┼" if i in lines and k == 0 else ch
        L.put(hy + i, x, "".join(row), L.ramp_at(0.35 + 0.6 * depth) if i in lines else L.ramp_at(0.25 * depth + 0.05))


def _tx_scan(L, y, x, h, w, now):
    k = int(now * 8) % max(1, h)
    for i in range(h):
        if i == k:
            L.put(y + i, x, "▔" * w, L.ramp_at(0.9))
        elif i % 2 == 0:
            L.put(y + i, x, "─" * w, L.faint)


def _tx_dots(L, y, x, h, w, now):
    for i in range(h):
        for j in range(0, w, 4):
            d = math.hypot((j - w / 2) / 2, i - h / 2)
            lit = abs(d - (now * 6) % (w / 2)) < 1.2
            L.put(y + i, x + j, "•" if lit else "·", L.ramp_at(0.8) if lit else L.faint)


def _tx_stars(L, y, x, h, w, now):
    rng = random.Random(7)
    for _ in range(w * h // 9):
        sy, sx, sp = rng.randrange(h), rng.randrange(w), rng.uniform(0.5, 3)
        tw = math.sin(now * sp + sx) > 0.6
        L.put(y + sy, x + sx, "✦" if tw else "·", L.ramp_at(rng.random()) if tw else L.faint)


def _tx_rain(L, y, x, h, w, now):
    rng = random.Random(3)
    for col in range(0, w, 3):
        sp, off = rng.uniform(4, 10), rng.uniform(0, 30)
        head = int(now * sp + off) % (h + 6)
        for k in range(6):
            yy = head - k
            if 0 <= yy < h:
                ch = "01ﾊﾐﾋｰｳｼﾅﾓﾆ"[(col + yy + int(now * 3)) % 11]
                L.put(y + yy, x + col, ch, L.ramp_at(1 - k / 6) if k else L.bright)


def _tx_circuit(L, y, x, h, w, now):
    rng = random.Random(11)
    for i in range(h):
        line = ""
        for j in range(w):
            v = rng.random()
            line += "─" if v < 0.35 else "┼" if v < 0.38 else "┐" if v < 0.41 else "└" if v < 0.44 else "•" if v < 0.47 else " "
        L.put(y + i, x, line, L.faint)
    p = int(now * 18)
    py, px = y + (p // w) % h, x + p % w
    L.put(py, px, "●", L.acc)


def _tx_waves(L, y, x, h, w, now):
    for i in range(h):
        s = "".join("~" if math.sin(j * 0.35 + now * 2 + i * 0.9) > 0.3 else " " for j in range(w))
        L.put(y + i, x, s, L.ramp_at(i / max(1, h - 1)))


def _tx_noise(L, y, x, h, w, now):
    rng = random.Random(int(now * 6))
    for i in range(h):
        L.put(y + i, x, "".join(rng.choice("  ░  ·  ") for _ in range(w)), L.faint)


TEXTURES = {
    "horizon": ("synthwave sun over a scrolling grid, in your accent", _tx_horizon),
    "scan":    ("faint scanlines with one bright line sweeping down", _tx_scan),
    "dots":    ("a dot grid with a ripple travelling out", _tx_dots),
    "stars":   ("a quiet twinkling starfield", _tx_stars),
    "rain":    ("falling code, the hacker classic", _tx_rain),
    "circuit": ("circuit traces with a signal running through", _tx_circuit),
    "waves":   ("rolling waves in the gradient", _tx_waves),
    "noise":   ("faint flickering static", _tx_noise),
    "none":    ("empty space stays empty", lambda L, y, x, h, w, now: None),
}


# ── status line: fn(lab, y, x, w, tool, now) ────────────────────────────────

def _st_prompt(L, y, x, w, tool, now):
    user = os.environ.get("USER", "me")
    L.put(y, x, "⣿ ", L.acc)
    L.put(y, x + 2, f"{user}@{tool}", L.variant)
    L.put(y, x + 4 + len(user) + len(tool), "~ ready", L.dim)
    L.cursor(y, x + 12 + len(user) + len(tool))


def _st_powerline(L, y, x, w, tool, now):
    segs = [f" {tool} ", " ready ", time.strftime(" %H:%M ")]
    cols = L.ramp_hex(len(segs))
    cx = x
    for i, s in enumerate(segs):
        L.put(y, cx, s, L.seg(cols[i]))
        cx += swidth(s)
        L.put(y, cx, "", L.fgc(cols[i]))
        cx += 1


def _st_brackets(L, y, x, w, tool, now):
    L.put(y, x, f"[ {tool} ]", L.acc)
    L.put(y, x + len(tool) + 5, "[ ready ]", L.dim)
    L.put(y, x + w - 9, time.strftime("[ %H:%M ]"), L.dim)


def _st_minimal(L, y, x, w, tool, now):
    L.put(y, x, "●", L.ramp_at(0.5 + 0.5 * math.sin(now * 3)))
    L.put(y, x + 2, "ready", L.dim)


def _st_hud(L, y, x, w, tool, now):
    L.put(y, x, f"◢ {tool.upper()} ◣", L.acc)
    L.rule(y, x + len(tool) + 6, w - len(tool) - 16)
    L.put(y, x + w - 8, time.strftime("%H:%M:%S"), L.dim)


def _st_ticker(L, y, x, w, tool, now):
    msg = f"  {tool} online · all systems nominal · theme {L.preset or 'current'} · "
    k = int(now * 8) % len(msg)
    L.put(y, x, "▶ ", L.acc)
    L.put(y, x + 2, (msg[k:] + msg * 3)[:w - 2], L.dim)


STATUSES = {
    "prompt":    ("⣿ you@tool ~ ready▌ like a shell prompt", _st_prompt),
    "powerline": ("gradient powerline segments", _st_powerline),
    "brackets":  ("[ tool ] [ ready ]           [ 14:05 ]", _st_brackets),
    "hud":       ("◢ TOOL ◣ ─── clock, sci-fi HUD", _st_hud),
    "ticker":    ("a scrolling news ticker", _st_ticker),
    "minimal":   ("● ready: a breathing dot and a word", _st_minimal),
    "none":      ("no status line", lambda L, y, x, w, tool, now: None),
}


# ── cursors after the banner / prompt ───────────────────────────────────────
CURSORS = {
    "block":     ("█ blinking block", "█ "),
    "bar":       ("▌ blinking half block", "▌ "),
    "under":     ("_ blinking underscore", "_ "),
    "pulse":     ("░▒▓█▓▒ a block that breathes", "░▒▓█▓▒"),
    "braille":   ("⣿ dots filling and draining", "⡀⣀⣄⣤⣦⣶⣷⣿⣷⣶⣦⣤⣄⣀"),
    "none":      ("no cursor", " "),
}


SPACINGS = {
    "compact": ("rows packed tight", 0),
    "comfy":   ("a blank line between groups (today-ish)", 1),
    "airy":    ("lots of breathing room, wide margins", 2),
}
