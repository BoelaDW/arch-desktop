"""
tui_fx - the big catalogue of looks for tui_kit menus.

tui_kit.Base reads these class attributes; every name below is a valid value:

    FONT_STYLE    banner font            FONTS
    BANNER_COLOR  how the banner is tinted  COLOURS
    REVEAL        banner entrance        REVEALS   (+ tui_kit built-ins)
    IDLE          banner idle effect     IDLES     (+ tui_kit built-ins)
    SPINNER       spinner frames         SPINNERS  (value = the frames string)
    LOADER        3-row loading animation LOADERS
    BORDER        box drawing            BORDERS
    SELECT        selected-row style     SELECTS   (use Base.row())
    CHIPS         footer key hints       CHIPS
    ENTRANCE      how list rows arrive   ENTRANCES (use Base.entering())

Each catalogue maps name -> (one-line description, function or data).
stylebook (~/.local/bin/stylebook) is the browser for all of it.
"""
import curses
import math
import random

NOISE = "░▒▓<>/\\|*+#%=~01"


def _grad(app):
    return [app.C["primary"], app.C["secondary"], app.C["tertiary"]]


def _ease_bounce(x):
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d
        return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d
        return n * x * x + 0.9375
    x -= 2.625 / d
    return n * x * x + 0.984375


# ── fonts: the "future" glyphs, re-drawn with other strokes ─────────────────
_HEAVY = "┏┓┗┛┣┫┳┻╋━┃╸╹╺╻"


def _tr(to):
    return str.maketrans(_HEAVY, to)


FONTS = {
    "future": ("heavy strokes, the house style", None),
    "light":  ("thin single lines", _tr("┌┐└┘├┤┬┴┼─│╴╵╶╷")),
    "round":  ("thin lines, rounded corners", _tr("╭╮╰╯├┤┬┴┼─│╴╵╶╷")),
    "double": ("double-line, art deco", _tr("╔╗╚╝╠╣╦╩╬═║═║═║")),
    "ascii":  ("plain ascii, old BBS", _tr("++++++++#-|-|-|")),
    "block":  ("solid blocks", _tr("█" * 15)),
    "shade":  ("shaded blocks", _tr("▓" * 15)),
    "braille": ("braille dots", _tr("⣿" * 15)),
    "dots":   ("dotted, like lights", _tr("●" * 15)),
    "stencil": ("broken heavy strokes", _tr("┏┓┗┛┣┫┳┻╋╍╏╸╹╺╻")),
}


def translate(rows, font):
    tbl = FONTS.get(font, FONTS["future"])[1]
    return [r.translate(tbl) for r in rows] if tbl else rows


# ── banner colour modes: attr for one cell ──────────────────────────────────
def _col_gradient(app, r, c, bw, li, now):
    return _grad(app)[min(2, c * 3 // bw)]


COLOURS = {
    "gradient": ("three accents left to right", _col_gradient),
    "rows":     ("one accent per row", lambda a, r, c, bw, li, now: _grad(a)[r % 3]),
    "mono":     ("just the primary accent", lambda a, r, c, bw, li, now: a.C["primary"]),
    "letters":  ("accents alternate per letter", lambda a, r, c, bw, li, now: _grad(a)[max(0, li) % 3]),
    "diagonal": ("slanted accent bands", lambda a, r, c, bw, li, now: _grad(a)[int((c + r * 3) / max(1, bw / 4)) % 3]),
    "duo":      ("primary then tertiary halves", lambda a, r, c, bw, li, now: a.C["primary"] if c < bw / 2 else a.C["tertiary"]),
    "plain":    ("foreground text colour", lambda a, r, c, bw, li, now: a.C["fg"]),
    "outline":  ("accent edges, faint middle", lambda a, r, c, bw, li, now: a.C["primary"] if r != 1 else a.C["variant"]),
}


# ── reveals: fn(app, y, x, r, c, ch, a, t, p, ease, bw, now) draws one cell ──
# p runs 0 -> 1 over 0.7 s; everything must be settled by p = 1.

def _rv_glitch(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    k = round((1 - p) * 7)
    rng = random.Random(int(now * 20) * 7 + r)
    off = rng.randint(-k, k) if k else 0
    if random.random() < (1 - p) * 0.5:
        ch = random.choice(NOISE)
        a = random.choice(_grad(app))
    app.put(y + r, x + c + off, ch, a)


def _rv_wave(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    front = p * (bw + 8)
    if c > front:
        return
    lift = 1 if 0 <= front - c < 4 else 0
    app.put(y + r - lift, x + c, ch, app.C["fg"] | curses.A_BOLD if lift else a)


def _rv_slide(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    d = -1 if r % 2 == 0 else 1
    off = round((1 - ease) * (bw + 12)) * d
    app.put(y + r, x + c + off, ch, a if p > 0.8 else app.C["variant"])


def _rv_bounce(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    n = max(1, len(app._letters))
    li = max(0, app._letter_of(c))
    start = li / n * 0.55
    k = (p - start) / 0.45
    if k <= 0:
        return
    dy = round((1 - _ease_bounce(min(1.0, k))) * 6)
    app.put(y + r - dy, x + c, ch, a)


def _rv_matrix(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    d = app._col_delay.get(c, 0) * 1.3
    head = (p - d) / max(0.1, 1 - d) * 7 - 1
    if p >= 1 or head >= r + 2:
        app.put(y + r, x + c, ch, a)
    elif head >= r + 0.5:
        app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD)
    elif head > r - 3:
        app.put(y + r, x + c, random.choice("0123456789abcdef:."), app.C["green"])


def _rv_fade(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    li = max(0, app._letter_of(c))
    d = random.Random(li * 13 + 5).uniform(0, 0.5)
    k = (p - d) / 0.4
    if k <= 0:
        return
    app.put(y + r, x + c, ch, app.C["dim"] if k < 0.33 else app.C["variant"] if k < 0.66 else a)


def _rv_spiral(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    ang = (math.atan2((r - 1) * 3, c - bw / 2) + math.pi) / (2 * math.pi)
    k = p * 1.15 - ang
    if k <= 0:
        return
    app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD if k < 0.07 else a)


def _rv_sparkle(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    k = p - app._delay[(r, c)] * 1.25
    if k <= 0:
        return
    if k < 0.12:
        app.put(y + r, x + c, "✦" if k < 0.06 else "+", app.C["fg"] | curses.A_BOLD)
    else:
        app.put(y + r, x + c, ch, a)


def _rv_stamp(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    if p < 0.18:
        return
    if p < 0.45:
        shake = (-1, 1, 0)[int(now * 30) % 3]
        app.put(y + r, x + c + shake, ch, a | curses.A_REVERSE)
    else:
        app.put(y + r, x + c, ch, a)


def _rv_blueprint(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    kind = 0 if ch in "━─═╸╺-╴╶╍" else 1 if ch in "┃│║╹╻|╵╷╏" else 2
    start = (0.0, 0.3, 0.55)[kind]
    if p < start:
        app.put(y + r, x + c, "·", app.C["dim"])
    elif p < 0.92:
        app.put(y + r, x + c, ch, app.C["secondary"])
    else:
        app.put(y + r, x + c, ch, a)


def _rv_fire(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    thr = (2 - r) / 3 * 0.6 + app._delay[(r, c)] * 0.3
    k = p - thr
    if k < 0:
        if k > -0.12:
            app.put(y + r, x + c, random.choice("^'\"`*"), app.C["error"])
        return
    app.put(y + r, x + c, ch, app.C["yellow"] | curses.A_BOLD if k < 0.1 else a)


def _rv_pixel(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    k = p * 1.5 - app._delay[(r, c)] * 0.8
    if k <= 0:
        return
    if k < 0.6:
        app.put(y + r, x + c, "█▓▒"[min(2, int(k / 0.2))], a)
    else:
        app.put(y + r, x + c, ch, a)


def _rv_curtain(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    gap = (1 - ease) * bw / 2
    if abs(c - bw / 2) < gap:
        return
    edge = abs(abs(c - bw / 2) - gap) < 1.2 and p < 1
    app.put(y + r, x + c, "┃" if edge else ch, app.C["dim"] if edge else a)


def _rv_zip(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    front = ease * (bw + 2)
    pos = c if r != 1 else bw - 1 - c
    if pos > front:
        return
    app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD if front - pos < 2 and p < 1 else a)


def _rv_morse(app, y, x, r, c, ch, a, t, p, ease, bw, now):
    li = max(0, app._letter_of(c))
    n = max(1, len(app._letters))
    on = p * n * 1.2 - li
    if on <= 0:
        return
    if on < 1 and r == 1:
        app.put(y + r, x + c, "·" if int(now * 14) % 2 else "━", app.C["fg"] | curses.A_BOLD)
    elif on >= 1:
        app.put(y + r, x + c, ch, a)


REVEALS_BUILTIN = {
    "decrypt": "random noise resolves into letters",
    "neon":    "letters stutter on like a neon sign",
    "type":    "typed in left to right behind a caret",
    "scatter": "pieces fly in from all over and snap together",
    "rain":    "each column drops into place",
    "paint":   "a wet brush edge sweeps across",
    "ink":     "ink bleeds out from the middle",
}

REVEALS = {
    "glitch":    ("rows tear sideways, then lock in", _rv_glitch),
    "wave":      ("a wave rolls across and leaves letters", _rv_wave),
    "slide":     ("rows slide in from alternate sides", _rv_slide),
    "bounce":    ("letters drop in one by one and bounce", _rv_bounce),
    "matrix":    ("falling code leaves the letters behind", _rv_matrix),
    "fade":      ("each letter fades up at its own pace", _rv_fade),
    "spiral":    ("swept in like a clock hand", _rv_spiral),
    "sparkle":   ("cells pop in with a little star", _rv_sparkle),
    "stamp":     ("slams down inverted, shakes, settles", _rv_stamp),
    "blueprint": ("drafted: lines, then uprights, then joints", _rv_blueprint),
    "fire":      ("burns in from the bottom up", _rv_fire),
    "pixel":     ("solid blocks erode into letters", _rv_pixel),
    "curtain":   ("a curtain pulls open from the middle", _rv_curtain),
    "zip":       ("rows zip in, the middle one backwards", _rv_zip),
    "morse":     ("each letter is tapped out, then appears", _rv_morse),
}


# ── idle effects: fn(app, y, x, r, c, ch, a, now, bw) -> True if it drew ─────

def _id_wave(app, y, x, r, c, ch, a, now, bw):
    if math.sin(c * 0.35 - now * 4) > 0.8:
        app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD)
        return True


def _id_breathe(app, y, x, r, c, ch, a, now, bw):
    s = (math.sin(now * 1.4) + 1) / 2
    if s < 0.45:
        app.put(y + r, x + c, ch, app.C["dim"] if s < 0.18 else app.C["variant"])
        return True


def _id_glitch(app, y, x, r, c, ch, a, now, bw):
    ph = now % 3.2
    if ph < 0.14:
        rng = random.Random(int(now // 3.2) * 3 + r)
        off = rng.choice((-2, -1, 0, 1, 2))
        if random.random() < 0.15:
            ch = random.choice(NOISE)
        app.put(y + r, x + c + off, ch, rng.choice(_grad(app)))
        return True


def _id_sparkle(app, y, x, r, c, ch, a, now, bw):
    rng = random.Random(int(now * 4))
    picks = {app._cells[rng.randrange(len(app._cells))][:2] for _ in range(2)}
    if (r, c) in picks:
        app.put(y + r, x + c, "✦", app.C["fg"] | curses.A_BOLD)
        return True


def _id_scan(app, y, x, r, c, ch, a, now, bw):
    if int(now * 4) % 8 == r:
        app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD)
        return True


def _id_cursor(app, y, x, r, c, ch, a, now, bw):
    if (r, c) == app._last_cell and int(now * 2) % 2:
        app.put(y + 1, x + bw + 1, "█", app.C["primary"])
    return False


def _id_drip(app, y, x, r, c, ch, a, now, bw):
    if r == 2 and c == app._drip_col(now):
        k = (now % 2.6) / 1.2
        if k < 1:
            app.put(y + 3 + int(k * 3), x + c, "•∙·"[min(2, int(k * 3))], app.C["secondary"])
    return False


def _id_heartbeat(app, y, x, r, c, ch, a, now, bw):
    ph = now % 2.2
    if ph < 0.1 or 0.24 < ph < 0.34:
        app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD)
        return True


def _id_rainbow(app, y, x, r, c, ch, a, now, bw):
    li = app._letter_of(c)
    app.put(y + r, x + c, ch, _grad(app)[(li + int(now * 2.5)) % 3] | curses.A_BOLD)
    return True


def _id_static(app, y, x, r, c, ch, a, now, bw):
    if random.random() < 0.04:
        app.put(y + r, x + c, ch, app.C["dim"])
        return True


def _id_comet(app, y, x, r, c, ch, a, now, bw):
    head = (now % 5) * (bw + 20) / 2 - 10
    d = head - c
    if 0 <= d < 6 and r == 1:
        app.put(y + r, x + c, ch, app.C["fg"] | curses.A_BOLD if d < 2 else app.C["variant"])
        return True


IDLES_BUILTIN = {
    "none":    "the banner sits still",
    "buzz":    "one letter buzzes like a failing tube",
    "press":   "a letter gets pressed like a key",
    "ripple":  "a pulse travels out from the middle",
    "cycle":   "colours slowly drift along",
    "shimmer": "a diagonal glint slides across",
}

IDLES = {
    "wave":      ("bright bands roll through constantly", _id_wave),
    "breathe":   ("the whole banner slowly breathes", _id_breathe),
    "glitch":    ("a row tears sideways for a blink", _id_glitch),
    "sparkle":   ("random cells twinkle", _id_sparkle),
    "scan":      ("a scanline steps down the rows", _id_scan),
    "cursor":    ("a block cursor blinks after the name", _id_cursor),
    "drip":      ("a drop falls off the bottom edge", _id_drip),
    "heartbeat": ("lub-dub flash every couple of seconds", _id_heartbeat),
    "rainbow":   ("letters step through the accents", _id_rainbow),
    "static":    ("faint flickering interference", _id_static),
    "comet":     ("a comet streaks through the middle row", _id_comet),
}


# ── spinners ────────────────────────────────────────────────────────────────
SPINNERS = {
    "braille":  ("classic braille dots", "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"),
    "orbit":    ("a dot walking a braille ring", "⣾⣽⣻⢿⡿⣟⣯⣷"),
    "moon":     ("half-moons turning", "◐◓◑◒"),
    "quadrant": ("a square hopping corners", "▖▘▝▗"),
    "arc":      ("an arc sweeping round", "◜◠◝◞◡◟"),
    "shade":    ("block shading pulse", "░▒▓█▓▒"),
    "ripple":   ("circles growing and shrinking", "·∘○◯○∘"),
    "line":     ("the old | / - \\", "|/-\\"),
    "bar":      ("a bar filling up", "▁▂▃▄▅▆▇█▇▆▅▄▃▂"),
    "grow":     ("a bar growing sideways", "▏▎▍▌▋▊▉█▉▊▋▌▍▎"),
    "triangle": ("a triangle tumbling", "◢◣◤◥"),
    "square":   ("a square turning", "◰◳◲◱"),
    "dice":     ("dice faces", "⚀⚁⚂⚃⚄⚅"),
    "star":     ("a star twinkling", "✶✸✹✺✹✸"),
    "diamond":  ("a diamond filling", "◇◈◆◈"),
    "arrow":    ("an arrow going round", "←↖↑↗→↘↓↙"),
    "pulse":    ("dots pulsing", "∙●∙ "),
    "toggle":   ("a switch flipping", "⊶⊷"),
    "hamburger": ("stacked lines", "☱☲☴☲"),
    "bounce":   ("a ball in a box", "⠁⠂⠄⡀⢀⠠⠐⠈"),
    "cross":    ("a plus turning to an x", "+×"),
    "box":      ("a box drawing itself", "┤┘┴└├┌┬┐"),
    "clock":    ("a clock hand (box lines)", "╵╶╷╴"),
    "flip":     ("a card flipping", "_-‾-"),
    "wide":     ("a dot crossing a track", "∙··  ·∙·  ··∙  ·∙·"),
}


# ── loaders: fn(app, y, W, t) draws an animation in 3 rows from y ──────────

def _mid(W, w):
    return max(0, (W - w) // 2)


def _ld_blocks(app, y, W, t):
    w = 30; x = _mid(W, w)
    p = (t % 2.4) / 2.0
    full = min(w * 8, int(p * w * 8))
    s = "█" * (full // 8) + (" ▏▎▍▌▋▊▉"[full % 8] if full < w * 8 else "")
    app.put(y + 1, x - 1, "▕", app.C["dim"]); app.put(y + 1, x + w, "▏", app.C["dim"])
    app.put(y + 1, x, s.ljust(w), app.C["primary"])


def _ld_classic(app, y, W, t):
    w = 30; x = _mid(W, w)
    n = int(((t % 2.2) / 2.0) * w)
    n = min(w, n)
    app.put(y + 1, x, "█" * n, app.C["primary"]); app.put(y + 1, x + n, "░" * (w - n), app.C["dim"])
    app.put(y + 2, x + w - 4, f"{100 * n // w:3d}%", app.C["dim"])


def _ld_braille(app, y, W, t):
    w = 24; x = _mid(W, w)
    steps = " ⡀⣀⣄⣤⣦⣶⣷⣿"
    for i in range(w):
        k = int(t * 14 - i) % (len(steps) * 2)
        k = k if k < len(steps) else 2 * len(steps) - 1 - k
        app.put(y + 1, x + i, steps[k], app.C["secondary"])


def _ld_bounce(app, y, W, t):
    w = 28; x = _mid(W, w)
    ph = (t * 1.1) % 2
    pos = round((ph if ph < 1 else 2 - ph) * (w - 1))
    app.put(y + 1, x - 1, "▕" + " " * w + "▏", app.C["dim"])
    for k in range(1, 4):
        tp = pos - k if ph < 1 else pos + k
        if 0 <= tp < w:
            app.put(y + 1, x + tp, "·", app.C["dim"])
    app.put(y + 1, x + pos, "●", app.C["primary"] | curses.A_BOLD)


def _ld_wave(app, y, W, t):
    w = 32; x = _mid(W, w)
    lv = " ▁▂▃▄▅▆▇█"
    for i in range(w):
        h = (math.sin(i * 0.4 - t * 5) + 1) / 2 * 16
        top = max(0, min(8, int(h - 8)))
        bot = max(0, min(8, int(h)))
        a = _grad(app)[min(2, i * 3 // w)]
        app.put(y + 1, x + i, lv[top], a)
        app.put(y + 2, x + i, lv[bot], a)


def _ld_eq(app, y, W, t):
    n = 14; x = _mid(W, n * 2)
    lv = " ▁▂▃▄▅▆▇█"
    for i in range(n):
        f = int(t * 9)
        a0 = random.Random(f * 31 + i).random()
        a1 = random.Random((f + 1) * 31 + i).random()
        fr = t * 9 - f
        h = int((a0 + (a1 - a0) * fr) * 24)
        a = _grad(app)[min(2, i * 3 // n)]
        for row in range(3):
            seg = max(0, min(8, h - (2 - row) * 8))
            app.put(y + row, x + i * 2, lv[seg], a)


def _ld_ecg(app, y, W, t):
    w = 36; x = _mid(W, w)
    beat = "────────╱╲  ╱────────────"
    low = "          ╲╱              "
    top = "         ╱╲               "
    L = len(beat)
    for i in range(w):
        k = (i + int(t * 16)) % L
        age = (w - i) / w
        a = app.C["error"] if age < 0.25 else app.C["dim"] if age > 0.7 else app.C["secondary"]
        for row, s in ((0, top), (1, beat), (2, low)):
            if s[k] != " ":
                app.put(y + row, x + w - 1 - i, s[k] if row != 1 or s[k] != "╱" else "╱", a)


def _ld_helix(app, y, W, t):
    w = 32; x = _mid(W, w)
    for i in range(w):
        ph = i * 0.45 - t * 4
        s = math.sin(ph)
        ra, rb = round(1 - s), round(1 + s)
        front = math.cos(ph) > 0
        if ra != rb and i % 2 == 0:
            for rr in range(min(ra, rb) + 1, max(ra, rb)):
                app.put(y + rr, x + i, "┊", app.C["dim"])
        app.put(y + ra, x + i, "●" if front else "∙", app.C["primary"] if front else app.C["dim"])
        app.put(y + rb, x + i, "∙" if front else "●", app.C["dim"] if front else app.C["tertiary"])


def _ld_orbit(app, y, W, t):
    cx = W // 2
    app.put(y + 1, cx, "◉", app.C["primary"] | curses.A_BOLD)
    for k in range(5):
        ang = t * 4 - k * 0.35
        px, py = cx + round(math.cos(ang) * 9), y + 1 + round(math.sin(ang) * 1.2)
        app.put(py, px, "●∙∙··"[k], app.C["secondary"] if k == 0 else app.C["dim"])


def _ld_stars(app, y, W, t):
    w = 40; x = _mid(W, w)
    rng = random.Random(3)
    for _ in range(18):
        row, sp, x0 = rng.randrange(3), rng.choice((4, 9, 16)), rng.random() * w
        px = int((x0 - t * sp) % w)
        app.put(y + row, x + px, {4: "·", 9: "∙", 16: "✦"}[sp],
                app.C["dim"] if sp == 4 else app.C["variant"] if sp == 9 else app.C["fg"] | curses.A_BOLD)


def _ld_matrix(app, y, W, t):
    w = 30; x = _mid(W, w)
    for i in range(0, w, 2):
        rng = random.Random(i)
        sp, off = rng.uniform(3, 8), rng.random() * 10
        head = (t * sp + off) % 7 - 2
        for row in range(3):
            d = head - row
            if 0 <= d < 3:
                ch = random.Random(int(t * 10) + i * 7 + row).choice("01アイウ:.<>=")
                ch = ch if ord(ch) < 0x3000 else "01"[row % 2]
                app.put(y + row, x + i, ch, app.C["fg"] | curses.A_BOLD if d < 1 else app.C["green"])


def _ld_fire(app, y, W, t):
    w = 30; x = _mid(W, w)
    f = int(t * 12)
    for i in range(w):
        rng = random.Random(f * 97 + i)
        h = rng.random() * 3 * (1 - abs(i - w / 2) / (w / 1.6))
        for row in range(3):
            lvl = h - (2 - row)
            if lvl > 0:
                ch = "▓" if lvl > 0.8 else "▒" if lvl > 0.4 else "░"
                a = app.C["yellow"] if row == 2 else app.C["error"] if row == 1 else app.C["tertiary"]
                app.put(y + row, x + i, ch, a)


def _snake_path(w):
    return ([(0, i) for i in range(w)] + [(1, w - 1)] + [(2, i) for i in range(w - 1, -1, -1)] + [(1, 0)])


def _ld_snake(app, y, W, t):
    w = 24; x = _mid(W, w)
    path = _snake_path(w)
    head = int(t * 20) % len(path)
    for k, ch in enumerate("█▓▓▒▒░░·"):
        r, c = path[(head - k) % len(path)]
        app.put(y + r, x + c, ch, app.C["primary"] if k < 3 else app.C["secondary"] if k < 6 else app.C["dim"])


def _ld_dots(app, y, W, t):
    x = _mid(W, 9)
    for i in range(3):
        ph = (t * 2.2 - i * 0.18) % 1
        up = ph < 0.25
        app.put(y + (0 if up else 1), x + i * 4, "●", _grad(app)[i] | curses.A_BOLD)


def _ld_cradle(app, y, W, t):
    x = _mid(W, 11)
    s = math.sin(t * 5)
    for i in range(5):
        dx = 0
        if i == 0 and s < 0:
            dx = round(s * 2.4)
        if i == 4 and s > 0:
            dx = round(s * 2.4)
        string = "╲" if dx < 0 else "╱" if dx > 0 else "│"
        app.put(y, x + i * 2 + (dx // 2 if dx else 0), string, app.C["dim"])
        app.put(y + 1, x + i * 2 + dx, "●", app.C["primary"] if i in (0, 4) else app.C["variant"])
    app.put(y - 1 if y > 0 else y, x - 1, "━" * 11, app.C["dim"])


def _ld_hourglass(app, y, W, t):
    w = 20; x = _mid(W, w)
    p = (t % 3) / 3
    top = round((1 - p) * w)
    bot = round(p * w)
    app.put(y, x + (w - top) // 2, "▄" * top, app.C["tertiary"])
    if int(t * 8) % 2:
        app.put(y + 1, x + w // 2, "·", app.C["fg"])
    else:
        app.put(y + 1, x + w // 2, "∙", app.C["variant"])
    app.put(y + 2, x + (w - bot) // 2, "▀" * bot, app.C["primary"])


def _ld_pingpong(app, y, W, t):
    w = 30; x = _mid(W, w)
    ph = (t * 1.3) % 2
    bx = round((ph if ph < 1 else 2 - ph) * (w - 3)) + 1
    by = round((math.sin(t * 3.1) + 1))
    lp = max(0, min(2, by + (1 if ph > 1.2 else 0)))
    rp = max(0, min(2, by - (1 if ph < 0.8 else 0)))
    app.put(y + lp, x, "▐", app.C["primary"]); app.put(y + rp, x + w - 1, "▌", app.C["tertiary"])
    app.put(y + by, x + bx, "●", app.C["fg"] | curses.A_BOLD)
    for r in range(3):
        app.put(y + r, x + w // 2, "┊", app.C["dim"])


def _ld_scanner(app, y, W, t):
    w = 30; x = _mid(W, w)
    ph = (t * 0.9) % 2
    pos = (ph if ph < 1 else 2 - ph) * (w - 1)
    for i in range(w):
        d = abs(i - pos)
        ch = "█" if d < 1 else "▓" if d < 2.5 else "▒" if d < 4.5 else "░" if d < 7 else "─"
        app.put(y + 1, x + i, ch, app.C["error"] if d < 4.5 else app.C["dim"])


def _ld_march(app, y, W, t):
    w = 30; x = _mid(W, w)
    for i in range(w):
        k = (i - int(t * 14)) % 6
        a = (app.C["primary"] | curses.A_BOLD, app.C["primary"], app.C["secondary"],
             app.C["dim"], app.C["dim"], app.C["dim"])[k]
        app.put(y + 1, x + i, "›", a)


def _ld_typing(app, y, W, t):
    words = ["warming up", "fetching bits", "almost there", "one moment"]
    cyc = t % 8
    word = words[int(t // 2) % len(words)]
    ph = cyc % 2
    n = int(min(1, ph / 1.2) * len(word)) if ph < 1.5 else int((2 - ph) / 0.5 * len(word))
    s = word[:n]
    x = _mid(W, 16)
    app.put(y + 1, x, s, app.C["variant"])
    app.put(y + 1, x + len(s), "▍" if int(t * 3) % 2 else " ", app.C["primary"])


def _ld_tiles(app, y, W, t):
    n = 10; x = _mid(W, n * 3)
    for i in range(n):
        ph = (t * 1.4 - i * 0.09) % 1.6
        ch = "■" if ph < 0.6 else "▪" if ph < 0.9 else "·"
        app.put(y + 1, x + i * 3, ch, _grad(app)[i % 3] if ph < 0.6 else app.C["dim"])


LOADERS = {
    "own":       ("keep this tool's own loader", None),
    "none":      ("no loader, just the spinner line", False),
    "blocks":    ("smooth eighth-block progress bar", _ld_blocks),
    "classic":   ("█░ bar with a percentage", _ld_classic),
    "braille":   ("braille levels rippling", _ld_braille),
    "bounce":    ("a ball bouncing between walls", _ld_bounce),
    "wave":      ("a two-row sine wave", _ld_wave),
    "equaliser": ("jumping equaliser bars", _ld_eq),
    "ecg":       ("a heartbeat monitor trace", _ld_ecg),
    "helix":     ("a spinning DNA double helix", _ld_helix),
    "orbit":     ("a moon orbiting a planet", _ld_orbit),
    "stars":     ("a parallax starfield", _ld_stars),
    "matrix":    ("little columns of falling code", _ld_matrix),
    "fire":      ("a crackling campfire", _ld_fire),
    "snake":     ("a snake circling a track", _ld_snake),
    "dots":      ("three dots hopping in turn", _ld_dots),
    "cradle":    ("a swinging newton's cradle", _ld_cradle),
    "hourglass": ("sand running through", _ld_hourglass),
    "pingpong":  ("two paddles rallying", _ld_pingpong),
    "scanner":   ("a glowing bar sweeping back and forth", _ld_scanner),
    "march":     ("chevrons marching right", _ld_march),
    "typing":    ("status words typed and erased", _ld_typing),
    "tiles":     ("tiles flipping in a wave", _ld_tiles),
}


# ── borders: (tl, tr, bl, br, top, bottom, left, right), shadow? ────────────
BORDERS = {
    "theme":   ("follow the theme (round, or square if rounding=0)", None),
    "rounded": ("thin, rounded corners", ("╭", "╮", "╰", "╯", "─", "─", "│", "│")),
    "square":  ("thin, square corners", ("┌", "┐", "└", "┘", "─", "─", "│", "│")),
    "heavy":   ("thick lines", ("┏", "┓", "┗", "┛", "━", "━", "┃", "┃")),
    "double":  ("double lines", ("╔", "╗", "╚", "╝", "═", "═", "║", "║")),
    "mixed":   ("heavy top and bottom, thin sides", ("┍", "┑", "┕", "┙", "━", "━", "│", "│")),
    "dashed":  ("dashed thin lines", ("╭", "╮", "╰", "╯", "╌", "╌", "╎", "╎")),
    "dotted":  ("dotted lines", ("·", "·", "·", "·", "·", "·", "┊", "┊")),
    "ascii":   ("+--+ plain ascii", ("+", "+", "+", "+", "-", "-", "|", "|")),
    "block":   ("solid half-block frame", ("▛", "▜", "▙", "▟", "▀", "▄", "▌", "▐")),
    "shadow":  ("rounded, with a drop shadow", ("╭", "╮", "╰", "╯", "─", "─", "│", "│")),
    "brackets": ("only the corners", ("┌", "┐", "└", "┘", " ", " ", " ", " ")),
    "none":    ("no frame at all", (" ",) * 8),
}


def border_chars(app, name):
    spec = BORDERS.get(name or "theme", BORDERS["theme"])[1]
    if spec is None:
        tl, tr, bl, br = app.corners
        return (tl, tr, bl, br, "─", "─", "│", "│")
    return spec


# ── selected-row styles: fn(app, y, x, w, text, attr, on) ──────────────────
def _pad(text, w):
    from tui_kit import fit, swidth
    s = fit(text, w)
    return s + " " * max(0, w - swidth(s))


def _sel_surface(app, y, x, w, text, attr, on):
    app.put(y, x, _pad(" " + text, w), app.hl(attr, on))


def _sel_reverse(app, y, x, w, text, attr, on):
    app.put(y, x, _pad(" " + text, w), attr | curses.A_REVERSE if on else attr)


def _sel_marker(mark, idle=" "):
    def f(app, y, x, w, text, attr, on):
        app.put(y, x, mark if on else idle, app.C["primary"] | curses.A_BOLD)
        app.put(y, x + 2, _pad(text, w - 2), (attr | curses.A_BOLD) if on else attr)
    return f


def _sel_accent(app, y, x, w, text, attr, on):
    app.put(y, x, "▸ " if on else "  ", app.C["primary"] | curses.A_BOLD)
    app.put(y, x + 2, _pad(text, w - 2), app.C["primary"] | curses.A_BOLD if on else attr)


def _sel_bracket(app, y, x, w, text, attr, on):
    from tui_kit import fit, swidth
    s = fit(text, w - 4)
    app.put(y, x, "[" if on else " ", app.C["primary"] | curses.A_BOLD)
    app.put(y, x + 1, " " + s, attr | curses.A_BOLD if on else attr)
    if on:
        app.put(y, x + 2 + swidth(s) + 1, "]", app.C["primary"] | curses.A_BOLD)


def _sel_underline(app, y, x, w, text, attr, on):
    from tui_kit import fit
    app.put(y, x + 1, fit(text, w - 1), attr | curses.A_BOLD | curses.A_UNDERLINE if on else attr)


def _sel_gutter(app, y, x, w, text, attr, on):
    app.put(y, x, _pad("▎" + text, w), app.hl(attr, on))
    if on:
        app.put(y, x, "▎", app.hl(app.C["primary"], True) | curses.A_BOLD)


def _sel_pill(app, y, x, w, text, attr, on):
    from tui_kit import fit, swidth
    if not on:
        app.put(y, x + 1, fit(text, w - 2), attr)
        return
    s = " " + fit(text, w - 4) + " "
    app.put(y, x, "", app.C["primary"])
    app.put(y, x + 1, s, app.chip())
    app.put(y, x + 1 + swidth(s), "", app.C["primary"])


def _sel_glow(app, y, x, w, text, attr, on):
    app.put(y, x, _pad(" " + text, w), app.hl(app.C["primary"] | curses.A_BOLD, on) if on else attr)
    if on:
        app.put(y, x + w - 2, "◂", app.hl(app.C["primary"], True) | curses.A_BOLD)


def _sel_numbered(app, y, x, w, text, attr, on):
    app.put(y, x, "◆ " if on else "◇ ", app.C["primary"] if on else app.C["dim"])
    app.put(y, x + 2, _pad(text, w - 2), app.hl(attr, on))


SELECTS = {
    "surface":   ("tinted background bar (current)", _sel_surface),
    "reverse":   ("inverted colours", _sel_reverse),
    "bar":       ("a left bar marker ▌", _sel_marker("▌")),
    "arrow":     ("a ❯ pointer", _sel_marker("❯")),
    "accent":    ("▸ pointer, row turns accent colour", _sel_accent),
    "bracket":   ("[ wrapped in brackets ]", _sel_bracket),
    "underline": ("bold and underlined", _sel_underline),
    "dot":       ("● filled vs ○ empty dots", _sel_marker("●", "○")),
    "gutter":    ("tinted bar with an accent edge", _sel_gutter),
    "pill":      ("a rounded accent pill", _sel_pill),
    "glow":      ("accent text on tint with a ◂ tag", _sel_glow),
    "diamond":   ("◆ / ◇ markers with tint", _sel_numbered),
}


# how hand-drawn multi-column rows show selection (Base.rowfill / rowmark / rowattr):
# name -> (tinted background?, marker when selected, marker otherwise, extra attr on the selected text)
ROWSTYLE = {
    "surface":   (True, "▶", " ", 0),
    "reverse":   (False, "▶", " ", curses.A_REVERSE),
    "bar":       (False, "▌", " ", curses.A_BOLD),
    "arrow":     (False, "❯", " ", curses.A_BOLD),
    "accent":    (False, "▸", " ", curses.A_BOLD),
    "bracket":   (False, "[", " ", curses.A_BOLD),
    "underline": (False, " ", " ", curses.A_BOLD | curses.A_UNDERLINE),
    "dot":       (False, "●", "○", curses.A_BOLD),
    "gutter":    (True, "▎", " ", 0),
    "pill":      (True, "▐", " ", curses.A_BOLD),
    "glow":      (True, "◂", " ", curses.A_BOLD),
    "diamond":   (True, "◆", "◇", 0),
}

# ── footer key hints: fn(app, y, x, key, label) -> width used ───────────────
def _ch_chip(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, f" {k} ", app.chip())
    app.put(y, x + swidth(k) + 2, f" {label}", app.C["dim"])
    return swidth(k) + swidth(label) + 4


def _ch_bracket(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, f"[{k}]", app.C["primary"] | curses.A_BOLD)
    app.put(y, x + swidth(k) + 2, f" {label}", app.C["dim"])
    return swidth(k) + swidth(label) + 5


def _ch_pill(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, "", app.C["primary"])
    app.put(y, x + 1, k, app.chip())
    app.put(y, x + 1 + swidth(k), "", app.C["primary"])
    app.put(y, x + swidth(k) + 2, f" {label}", app.C["dim"])
    return swidth(k) + swidth(label) + 5


def _ch_plain(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, k, app.C["fg"] | curses.A_BOLD)
    app.put(y, x + swidth(k), f" {label}", app.C["dim"])
    return swidth(k) + swidth(label) + 4


def _ch_slash(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, k, app.C["primary"] | curses.A_BOLD)
    app.put(y, x + swidth(k), f"/{label}", app.C["dim"])
    return swidth(k) + swidth(label) + 3


def _ch_angle(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, f"‹{k}›", app.C["tertiary"] | curses.A_BOLD)
    app.put(y, x + swidth(k) + 2, f" {label}", app.C["variant"])
    return swidth(k) + swidth(label) + 5


def _ch_keycap(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, f"▕{k}▏", app.hl(app.C["fg"] | curses.A_BOLD, True))
    app.put(y, x + swidth(k) + 2, f" {label}", app.C["dim"])
    return swidth(k) + swidth(label) + 5


def _ch_dotted(app, y, x, k, label):
    from tui_kit import swidth
    app.put(y, x, label, app.C["dim"])
    app.put(y, x + swidth(label), f" {k}", app.C["secondary"] | curses.A_BOLD)
    app.put(y, x + swidth(label) + swidth(k) + 1, "  ·", app.C["dim"])
    return swidth(k) + swidth(label) + 5


CHIPS = {
    "chip":    ("solid accent chips (current)", _ch_chip),
    "bracket": ("[k] label", _ch_bracket),
    "pill":    ("rounded powerline pills", _ch_pill),
    "plain":   ("bold key, faint label", _ch_plain),
    "slash":   ("k/label, compact", _ch_slash),
    "angle":   ("‹k› label in the third accent", _ch_angle),
    "keycap":  ("▕k▏ little keycaps", _ch_keycap),
    "trailing": ("label first, key after", _ch_dotted),
}


# ── list entrances: fn(i, t) -> dict(show, dx, level, chars) ────────────────
def _en_none(i, t):
    return {"show": True}


def _en_cascade(i, t):
    return {"show": t > i * 0.045}


def _en_slide(i, t):
    k = max(0.0, min(1.0, (t - i * 0.03) / 0.3))
    return {"show": k > 0, "dx": round((1 - (1 - (1 - k) ** 3)) * 24) if k < 1 else 0}


def _en_fade(i, t):
    k = (t - i * 0.035) / 0.3
    return {"show": k > 0, "level": "dim" if k < 0.4 else "variant" if k < 0.8 else None}


def _en_type(i, t):
    k = t - i * 0.05
    return {"show": k > 0, "chars": int(k * 120)}


def _en_flash(i, t):
    k = t - i * 0.04
    return {"show": k > 0, "level": "flash" if k < 0.08 else None}


def _en_zip(i, t):
    k = max(0.0, min(1.0, (t - i * 0.03) / 0.3))
    d = -1 if i % 2 else 1
    return {"show": k > 0, "dx": d * round((1 - k) ** 2 * 30)}


def _en_drop(i, t):
    k = max(0.0, min(1.0, (t - i * 0.05) / 0.25))
    return {"show": k > 0, "dy": -round((1 - k) * 3)}


ENTRANCES = {
    "none":    ("rows are just there", _en_none),
    "cascade": ("rows appear top to bottom", _en_cascade),
    "slide":   ("rows glide in from the right", _en_slide),
    "fade":    ("rows fade up one after another", _en_fade),
    "type":    ("each row types itself out", _en_type),
    "flash":   ("rows flash on, inverted for a blink", _en_flash),
    "zip":     ("rows fly in from both sides", _en_zip),
    "drop":    ("rows drop down into place", _en_drop),
}


# ── the catalogue, in the order stylebook shows it ──────────────────────────
def catalogue():
    """[(key, title, attr, [(name, desc)])]"""
    rv = [(n, d) for n, d in REVEALS_BUILTIN.items()] + [(n, d) for n, (d, _) in REVEALS.items()]
    idl = [(n, d) for n, d in IDLES_BUILTIN.items()] + [(n, d) for n, (d, _) in IDLES.items()]
    two = lambda cat: [(n, v[0]) for n, v in cat.items()]
    return [
        ("reveal",  "entrance",  "REVEAL",       rv),
        ("idle",    "idle",      "IDLE",         idl),
        ("font",    "font",      "FONT_STYLE",   two(FONTS)),
        ("colour",  "colour",    "BANNER_COLOR", two(COLOURS)),
        ("spinner", "spinner",   "SPINNER",      two(SPINNERS)),
        ("loader",  "loader",    "LOADER",       two(LOADERS)),
        ("border",  "border",    "BORDER",       two(BORDERS)),
        ("select",  "selection", "SELECT",       two(SELECTS)),
        ("chips",   "key hints", "CHIPS",        two(CHIPS)),
        ("entrance", "list in",  "ENTRANCE",     two(ENTRANCES)),
    ]
