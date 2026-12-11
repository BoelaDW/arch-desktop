"""
tui_kit - shared look for my curses menus (airwave style).

    sys.path.insert(0, os.path.expanduser("~/.local/lib/python"))
    import tui_kit as K

    class App(K.Base):
        NAME = "palette"                  # banner text (A-Z, space, -)
        def draw(self):                   # paint a frame, end with self.scr.refresh()
            H, W = self.frame()           # erase + theme reload + size check
            ...
    K.main(App, "what it does", list_fn=None)

Base gives: colours from ~/.config/theme/colors.conf via theme_tui (live reload),
put/box/hl/chip, a "future"-font banner with per-tool entrance + idle effects, footer key chips,
a status message, and modal ask / confirm / pager / countdown boxes.
"""
import argparse
import math
import curses
import os
import random
import shutil
import subprocess
import sys
import textwrap
import time
import unicodedata

sys.path.insert(0, os.path.expanduser("~/.local/lib/python"))
try:
    import theme_tui
except ImportError:
    theme_tui = None
import tui_fx as FX

NOISE = "░▒▓<>/\\|*+#%=~01"
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
SPARK = " ▁▂▃▄▅▆▇█"

# figlet "future"-style capitals, 3 rows each
FONT = {
    "A": ["┏━┓", "┣━┫", "╹ ╹"], "B": ["┏┓ ", "┣┻┓", "┗━┛"], "C": ["┏━╸", "┃  ", "┗━╸"],
    "D": ["╺┳┓", " ┃┃", "╺┻┛"], "E": ["┏━╸", "┣╸ ", "┗━╸"], "F": ["┏━╸", "┣╸ ", "╹  "],
    "G": ["┏━╸", "┃╺┓", "┗━┛"], "H": ["╻ ╻", "┣━┫", "╹ ╹"], "I": ["╻", "┃", "╹"],
    "J": ["  ╻", "  ┃", "┗━┛"], "K": ["╻┏ ", "┣┻┓", "╹ ╹"], "L": ["╻  ", "┃  ", "┗━╸"],
    "M": ["┏┳┓", "┃┃┃", "╹ ╹"], "N": ["┏┓╻", "┃┗┫", "╹ ╹"], "O": ["┏━┓", "┃ ┃", "┗━┛"],
    "P": ["┏━┓", "┣━┛", "╹  "], "Q": ["┏━┓", "┃┏┫", "┗┻┛"], "R": ["┏━┓", "┣┳┛", "╹┗╸"],
    "S": ["┏━┓", "┗━┓", "┗━┛"], "T": ["╺┳╸", " ┃ ", " ╹ "], "U": ["╻ ╻", "┃ ┃", "┗━┛"],
    "V": ["╻ ╻", "┃┏┛", "┗┛ "], "W": ["╻ ╻", "┃╻┃", "┗┻┛"], "X": ["╻ ╻", "┏╋┛", "╹ ╹"],
    "Y": ["╻ ╻", "┗┳┛", " ╹ "], "Z": ["╺━┓", "┏━┛", "┗━╸"], " ": [" ", " ", " "],
    "-": ["   ", "╺━╸", "   "],
}


def banner_lines(text, font="future"):
    rows = ["", "", ""]
    for ch in text.upper():
        g = FONT.get(ch, FONT[" "])
        for i in range(3):
            rows[i] += g[i]
    return FX.translate(rows, font or "future")


# ── text helpers ────────────────────────────────────────────────────────────

def cwidth(c):
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def swidth(s):
    return sum(cwidth(c) for c in s)


def fit(s, w):
    if w <= 0:
        return ""
    if swidth(s) <= w:
        return s
    out, used = [], 0
    for c in s:
        if used + cwidth(c) > w - 1:
            break
        out.append(c)
        used += cwidth(c)
    return "".join(out) + "…"


def wrap(text, w):
    out = []
    for para in text.split("\n"):
        out += textwrap.wrap(para, max(1, w), replace_whitespace=False, drop_whitespace=False) or [""]
    return out


def ago(t):
    if not t:
        return "never"
    d = time.time() - t
    if d < 90:
        return "just now"
    if d < 3600:
        return f"{d / 60:.0f} min ago"
    if d < 86400:
        return f"{d / 3600:.0f} h ago"
    return f"{d / 86400:.0f} days ago"


# ── kitty graphics (images inside the terminal) ────────────────────────────

class KittyImage:
    """Show one picture at a cell rectangle via `kitten icat`. No-op outside kitty."""
    def __init__(self):
        self.enabled = bool(os.environ.get("KITTY_WINDOW_ID")) and bool(shutil.which("kitten"))
        self.cur = None

    def _icat(self, *args):
        try:
            with open("/dev/tty", "wb") as tty:
                subprocess.run(["kitten", "icat", "--stdin=no", "--silent", *args],
                               stdout=tty, stderr=subprocess.DEVNULL, timeout=5)
        except (OSError, subprocess.SubprocessError):
            self.enabled = False

    def show(self, path, x, y, w, h):
        """True if it drew something new (the caller should repaint text: icat moves the cursor)."""
        if not self.enabled or not path or w < 4 or h < 2:
            self.clear()
            return False
        key = (path, x, y, w, h)
        if key == self.cur:
            return False
        self.clear()
        self._icat("--place", f"{w}x{h}@{x}x{y}", "--scale-up", "--align", "center", path)
        self.cur = key
        return True

    def clear(self):
        if self.cur:
            self._icat("--clear")
            self.cur = None

    def forget(self):
        """The screen was cleared (kitty drops images then): redraw on next show()."""
        self.cur = None


# ── base app ────────────────────────────────────────────────────────────────

class Base:
    NAME = "menu"
    REVEAL = "decrypt"      # banner entrance (see banner())
    IDLE = None             # banner idle effect
    SPINNER = SPIN          # frames for the intro spinner
    MIN = (60, 14)          # smallest usable W, H
    TICK = 80               # ms between frames (animations)
    # looks from tui_fx (None = the house default); browse them all with `stylebook`
    FONT_STYLE = None       # banner font
    BANNER_COLOR = None     # banner tint
    LOADER = None           # replaces the intro extra() when set ("none" = no loader)
    BORDER = None           # box() frame
    SELECT = None           # row() selected style
    CHIPS = None            # footer() key hints
    ENTRANCE = None         # entering() list-row arrival

    def __init__(self, scr, plain=False):
        self.scr, self.plain = scr, plain
        self.BANNER = banner_lines(self.NAME, self.FONT_STYLE)
        self._born = time.time()
        self.msg = None
        self._modal = 0         # >0 while a modal draws over the frame: one refresh per frame
        self.img = KittyImage()
        curses.curs_set(0)
        curses.start_color()
        curses.use_default_colors()
        self.C = {}
        for i, (n, c) in enumerate([("red", curses.COLOR_RED), ("green", curses.COLOR_GREEN),
                                     ("yellow", curses.COLOR_YELLOW), ("blue", curses.COLOR_BLUE),
                                     ("magenta", curses.COLOR_MAGENTA), ("cyan", curses.COLOR_CYAN),
                                     ("white", curses.COLOR_WHITE)], 1):
            curses.init_pair(i, c, -1)
            self.C[n] = curses.color_pair(i)
        if curses.COLORS >= 16:
            curses.init_pair(8, 8, -1)
            self.C["dim"] = curses.color_pair(8)
        else:
            self.C["dim"] = self.C["white"] | curses.A_DIM
        for k, v in (("primary", "blue"), ("secondary", "cyan"), ("tertiary", "magenta"),
                     ("error", "red"), ("fg", "white"), ("variant", "white")):
            self.C[k] = self.C[v]
        self.T = None
        if theme_tui:
            try:
                self.T = theme_tui.Theme()
                self.C.update(self.T.setup())
            except curses.error:
                self.T = None
        scr.keypad(True)
        curses.raw()
        scr.timeout(self.TICK)

    # ── primitives ───────────────────────────────────────────────────────
    def hl(self, attr, on=True):
        if not on:
            return attr
        return self.T.hi(attr) if self.T else attr | curses.A_REVERSE

    def chip(self):
        return self.C.get("chip", self.C["cyan"] | curses.A_REVERSE | curses.A_BOLD)

    @property
    def corners(self):
        return self.T.corners if self.T else "╭╮╰╯"

    def put(self, y, x, s, attr=0):
        H, W = self.scr.getmaxyx()
        if 0 <= y < H and 0 <= x < W:
            try:
                self.scr.addstr(y, x, fit(s, W - x), attr)
            except curses.error:
                pass

    def center(self, y, s, attr=0, x0=0, w=None):
        W = w if w is not None else self.scr.getmaxyx()[1] - x0
        self.put(y, x0 + max(0, (W - swidth(s)) // 2), s, attr)

    def box(self, y, x, h, w, attr, title=None, fill=True):
        tl, tr, bl, br, top, bot, lft, rgt = FX.border_chars(self, self.BORDER)
        self.put(y, x, tl + top * (w - 2) + tr, attr)
        for r in range(1, h - 1):
            self.put(y + r, x, lft, attr)
            if fill:
                self.put(y + r, x + 1, " " * (w - 2), 0)
            self.put(y + r, x + w - 1, rgt, attr)
        self.put(y + h - 1, x, bl + bot * (w - 2) + br, attr)
        if self.BORDER == "shadow":
            for r in range(1, h):
                self.put(y + r, x + w, "░", self.C["dim"])
            self.put(y + h, x + 1, "░" * w, self.C["dim"])
        if title:
            self.put(y, x + 2, f" {title} ", attr | curses.A_BOLD)

    # ── banner: an entrance style while the intro runs, an idle effect after ──
    #   REVEAL: decrypt | neon | type | scatter | rain | paint | ink
    #   IDLE:   None | buzz | press | ripple | cycle | shimmer
    def _banner_setup(self):
        rng = random.Random(self.NAME)
        cells = [(r, c, ch) for r, line in enumerate(self.BANNER) for c, ch in enumerate(line) if ch != " "]
        self._cells = cells
        self._delay = {(r, c): rng.uniform(0.05, 0.6) for r, c, _ in cells}          # decrypt
        self._col_delay = {c: rng.uniform(0.0, 0.35) for c in range(self.banner_w)}  # rain
        self._scatter = {(r, c): (rng.randint(-8, 8), rng.randint(-30, 30)) for r, c, _ in cells}
        # column ranges of each letter (for neon / buzz / press)
        self._letters, x = [], 0
        for ch in self.NAME.upper():
            w = len(FONT.get(ch, FONT[" "])[0])
            if ch != " ":
                self._letters.append((x, x + w))
            x += w
        self._last_cell = max(((r, c) for r, c, _ in cells), key=lambda rc: (rc[1], -rc[0]), default=None)
        bottom = sorted({c for r, c, _ in cells if r == 2}) or [0]
        self._drip_col = lambda now: bottom[random.Random(int(now // 2.6)).randrange(len(bottom))]

    def set_banner(self, name=None, font=None):
        """Change the banner text / font at runtime."""
        if name is not None:
            self.NAME = name
        if font is not None:
            self.FONT_STYLE = font
        self.BANNER = banner_lines(self.NAME, self.FONT_STYLE)
        self.__dict__.pop("_cells", None)

    def _letter_of(self, c):
        for i, (a, b) in enumerate(self._letters):
            if a <= c < b:
                return i
        return -1

    def banner(self, y, x, t=None):
        """t = seconds since the intro started (entrance), None = steady (idle effect)."""
        if not hasattr(self, "_cells"):
            self._banner_setup()
        grad = [self.C["primary"], self.C["secondary"], self.C["tertiary"]]
        bw = max(1, self.banner_w)
        now = time.time()
        style = self.REVEAL if t is not None and not self.plain else None
        p = min(1.0, t / 0.7) if t is not None else 1.0
        ease = 1 - (1 - p) ** 3

        tint = FX.COLOURS.get(self.BANNER_COLOR or "gradient", FX.COLOURS["gradient"])[1]

        def colour(r, c):
            if self.IDLE == "cycle" and style is None and not self.plain:
                return grad[int((c + now * 6) // max(1, bw / 3)) % 3] | curses.A_BOLD
            return tint(self, r, c, bw, self._letter_of(c), now) | curses.A_BOLD

        fx_reveal = FX.REVEALS.get(style, (None, None))[1] if t is not None and p < 1 else None
        for r, c, ch in self._cells:
            a = colour(r, c)
            if fx_reveal:
                fx_reveal(self, y, x, r, c, ch, a, t, p, ease, bw, now)
                continue
            if style == "decrypt":
                if self._delay[(r, c)] > t:
                    self.put(y + r, x + c, random.choice(NOISE), self.C["dim"])
                    continue
            elif style == "neon":            # letters stutter on like a sign warming up
                li = self._letter_of(c)
                flick = random.Random(int(now * 18) * 31 + li).random()
                if flick > p * p:
                    if flick < p * p + 0.25:      # half-lit tube
                        self.put(y + r, x + c, ch, self.C["dim"])
                    continue
            elif style == "type":            # typed left to right behind a caret
                front = p * (bw + 1)
                if c >= front:
                    if int(front) == c and r == 1:
                        self.put(y + r, x + c, "▌", self.C["primary"] | curses.A_BOLD)
                    continue
            elif style == "scatter":         # pieces fly in from all over and snap together
                dy, dx = self._scatter[(r, c)]
                self.put(y + r + round(dy * (1 - ease)), x + c + round(dx * (1 - ease)), ch,
                         a if p > 0.85 else self.C["dim"])
                continue
            elif style == "rain":            # each column drops into place
                d = self._col_delay[c]
                fall = (t - d) / 0.3
                if fall <= 0:
                    continue
                if fall < 1:
                    yy = y + r - round((1 - fall) ** 2 * (r + 4))
                    if yy >= 0:
                        self.put(yy, x + c, ch, self.C["secondary"])
                    continue
            elif style == "ink":             # ink bleeds out from the middle: · ░ ▒ then the letter
                d = abs(c - bw / 2) / (bw / 2) + self._delay[(r, c)] * 0.35
                k = p * 1.6 - d
                if k <= 0:
                    continue
                if k < 0.3:
                    self.put(y + r, x + c, "·░▒"[min(2, int(k / 0.1))],
                             self.C["dim"] if k < 0.1 else self.C["primary"])
                    continue
            elif style == "paint":           # a wet edge sweeps across, colour behind it
                front = p * (bw + 6)
                if c >= front:
                    continue
                if c >= front - 3:
                    self.put(y + r, x + c, "░▒▓"[min(2, int(front - c))], self.C["primary"])
                    continue
            elif style is None and not self.plain:
                if self._idle_cell(y, x, r, c, ch, a, now, bw):
                    continue
            self.put(y + r, x + c, ch, a)

    def _idle_cell(self, y, x, r, c, ch, a, now, bw):
        """Draw an idle-effect version of one banner cell; True if handled."""
        idle = self.IDLE
        if idle in FX.IDLES:
            return FX.IDLES[idle][1](self, y, x, r, c, ch, a, now, bw)
        if idle == "buzz":                   # one letter buzzes like a failing neon tube
            ph = now % 6
            li = int(now // 6) % max(1, len(self._letters))
            if ph < 0.45 and self._letter_of(c) == li and int(now * 22) % 3 == 0:
                self.put(y + r, x + c, ch, self.C["dim"])
                return True
        elif idle == "press":                # a random key-letter gets pressed now and then
            ph = now % 3.5
            li = random.Random(int(now // 3.5)).randrange(max(1, len(self._letters)))
            if ph < 0.22 and self._letter_of(c) == li:
                self.put(y + r, x + c, ch, self.chip())
                return True
        elif idle == "ripple":               # a pulse travels out from the middle
            ph = (now % 4) * 18
            if abs(abs(c - bw / 2) - ph) < 1.2:
                self.put(y + r, x + c, ch, self.C["fg"] | curses.A_BOLD)
                return True
        elif idle == "shimmer":              # a glint slides across every few seconds
            ph = (now % 6) * 30 - 10
            if 0 <= ph - c - r < 2:
                self.put(y + r, x + c, ch, self.C["fg"] | curses.A_BOLD)
                return True
        return False

    @property
    def banner_w(self):
        return swidth(self.BANNER[0])

    def say(self, text, col="green"):
        self.msg = (text, col, time.time())

    def footer(self, keys, H=None, W=None):
        if H is None:
            H, W = self.scr.getmaxyx()
        self.put(H - 2, 0, "─" * W, self.C["dim"])
        if self.msg and time.time() - self.msg[2] < 5:
            self.put(H - 2, 2, f" {self.msg[0]} ", self.C.get(self.msg[1], self.C["fg"]) | curses.A_BOLD)
        self.keys_line(H - 1, 1, keys, W)

    def keys_line(self, y, x, keys, W):
        draw = FX.CHIPS.get(self.CHIPS or "chip", FX.CHIPS["chip"])[1]
        for k, label in keys:
            if x + swidth(k) + swidth(label) + 5 >= W:
                break
            x += draw(self, y, x, k, label)

    def row(self, y, x, w, text, attr, on):
        """One list row in the SELECT style (on = selected)."""
        FX.SELECTS.get(self.SELECT or "surface", FX.SELECTS["surface"])[1](self, y, x, w, text, attr, on)

    # hand-drawn multi-column rows: rowin(i) first, then rowfill + rowmark, and rowattr(attr, on) per cell
    def _rowstyle(self):
        return FX.ROWSTYLE.get(self.SELECT or "surface", FX.ROWSTYLE["surface"])

    def rowin(self, i, since=None):
        """False while row i hasn't arrived yet (ENTRANCE); remembers its effect for rowattr."""
        self._rowfx = self.entering(i, since)
        return self._rowfx.get("show", True)

    def rowfill(self, y, x, w, on):
        if on and self._rowstyle()[0]:
            self.put(y, x, " " * w, self.hl(0))

    def rowmark(self, y, x, on):
        tint, mon, moff, _ = self._rowstyle()
        a = self.C["primary"] | curses.A_BOLD if on else self.C["dim"]
        self.put(y, x, mon if on else moff, self.hl(a, on and tint))

    def rowattr(self, attr, on):
        lvl = getattr(self, "_rowfx", {}).get("level")
        if lvl == "flash":
            return attr | curses.A_REVERSE
        if lvl in ("dim", "variant"):
            return self.C[lvl]
        if not on:
            return attr
        tint, _, _, extra = self._rowstyle()
        return self.hl(attr | extra) if tint else attr | extra

    def entering(self, i, since=None):
        """How list row i arrives (ENTRANCE). dict: show, dx, dy, level (dim/variant/flash), chars."""
        if self.plain or not self.ENTRANCE:
            return {"show": True}
        t = time.time() - (self._born if since is None else since)
        return FX.ENTRANCES.get(self.ENTRANCE, FX.ENTRANCES["none"])[1](i, t)

    def frame(self):
        """Start a frame: theme reload, erase, size guard. Returns (H, W) or None if too small."""
        if self.T and self.T.maybe_reload():
            self.wipe()
            self.on_retheme()
        H, W = self.scr.getmaxyx()
        self.scr.erase()
        if W < self.MIN[0] or H < self.MIN[1]:
            self.put(0, 0, f"{self.NAME} needs {self.MIN[0]}×{self.MIN[1]} · make the window bigger",
                     self.C["yellow"])
            self.scr.refresh()
            return None
        return H, W

    def wipe(self):
        """Full repaint (also drops kitty images, so forget them)."""
        self.scr.clear()
        self.img.forget()

    def show(self):
        """End of draw(): refresh, unless a modal will draw on top first (no flicker)."""
        if not self._modal:
            self.scr.refresh()

    def on_retheme(self):
        pass

    def draw(self):
        raise NotImplementedError

    def key(self):
        try:
            return self.scr.get_wch()
        except curses.error:
            return None

    # ── intro: banner decrypt while work happens ─────────────────────────
    def intro(self, ready=lambda: True, extra=None, text="loading…", minimum=0.7):
        """Banner entrance while work happens. extra(y, W, t) may use 3 rows from y."""
        start = time.time()
        if self.LOADER and self.LOADER != "own":
            extra = FX.LOADERS.get(self.LOADER, (None, None))[1] or None
            extra = (lambda y, W, t, f=extra: f(self, y, W, t)) if extra else None
        self.scr.timeout(30)
        while not ready() or (not self.plain and time.time() < start + minimum):
            H, W = self.scr.getmaxyx()
            self.scr.erase()
            y = max(0, H // 2 - 5)
            t = time.time() - start
            self.banner(y, (W - self.banner_w) // 2, None if self.plain else t)
            if extra and not self.plain:
                extra(y + 4, W, t)
            if text:
                frames = self.SPINNER
                sp = frames[int(t * 12) % len(frames)]
                self.center(y + 8, f"{sp} {text}", self.C["dim"])
            self.scr.refresh()
            if self.scr.getch() in (27, ord("q")) and ready():
                break
        self.scr.timeout(self.TICK)
        self._born = time.time()

    # ── modals (drawn over the current frame) ────────────────────────────
    def ask(self, title, label, secret=False, initial=""):
        self._modal += 1
        self.img.clear()
        try:
            return self._ask(title, label, secret, initial)
        finally:
            self._modal -= 1

    def _ask(self, title, label, secret=False, initial=""):
        text, show = initial, False
        while True:
            self.draw()
            H, W = self.scr.getmaxyx()
            w = min(60, W - 4)
            x, y = (W - w) // 2, H // 2 - 3
            self.box(y, x, 6, w, self.C["primary"], title)
            self.put(y + 2, x + 2, label, self.C["dim"])
            shown = text if (show or not secret) else "•" * len(text)
            blink = "▏" if int(time.time() * 2) % 2 else " "
            self.put(y + 3, x + 2, fit(shown[-(w - 6):] + blink, w - 4), self.C["fg"] | curses.A_BOLD)
            tip = "⏎ ok · esc cancel" + (" · ^r show" if secret else "")
            self.put(y + 5, x + w - swidth(tip) - 3, f" {tip} ", self.C["dim"])
            self.scr.refresh()
            ch = self.key()
            if ch is None:
                continue
            if ch in ("\x1b", "\x03"):
                return None
            if ch in ("\n", "\r", curses.KEY_ENTER):
                return text
            if ch in ("\x7f", "\b", curses.KEY_BACKSPACE):
                text = text[:-1]
            elif ch == "\x15":
                text = ""
            elif ch == "\x12":
                show = not show
            elif isinstance(ch, str) and ch.isprintable():
                text += ch

    def confirm(self, question, danger=True):
        self._modal += 1
        self.img.clear()
        try:
            return self._confirm(question, danger)
        finally:
            self._modal -= 1

    def _confirm(self, question, danger=True):
        while True:
            self.draw()
            H, W = self.scr.getmaxyx()
            w = min(max(swidth(question) + 6, 30), W - 4)
            x, y = (W - w) // 2, H // 2 - 2
            self.box(y, x, 5, w, self.C["error"] if danger else self.C["primary"])
            self.put(y + 1, x + 3, fit(question, w - 6), self.C["fg"] | curses.A_BOLD)
            self.put(y + 3, x + 3, " y ", self.chip())
            self.put(y + 3, x + 7, "yes    ", self.C["dim"])
            self.put(y + 3, x + 14, " n ", self.chip())
            self.put(y + 3, x + 18, "no", self.C["dim"])
            self.scr.refresh()
            ch = self.key()
            if ch in ("y", "Y"):
                return True
            if ch in ("n", "N", "\x1b", "q", "\x03"):
                return False

    def countdown(self, what, seconds=3):
        self._modal += 1
        self.img.clear()
        try:
            return self._countdown(what, seconds)
        finally:
            self._modal -= 1

    def _countdown(self, what, seconds=3):
        """'<what> in 3… 2… 1…' — any key cancels. True if it ran out."""
        end = time.time() + seconds
        self.scr.timeout(50)
        while True:
            left = end - time.time()
            if left <= 0:
                self.scr.timeout(self.TICK)
                return True
            self.draw()
            H, W = self.scr.getmaxyx()
            w = min(46, W - 4)
            x, y = (W - w) // 2, H // 2 - 3
            self.box(y, x, 6, w, self.C["error"])
            self.center(y + 1, f"{what} in {math.ceil(left)}…", self.C["fg"] | curses.A_BOLD, x, w)
            bar = w - 6
            done = round(bar * (1 - left / seconds))
            self.put(y + 3, x + 3, "█" * done, self.C["error"])
            self.put(y + 3, x + 3 + done, "░" * (bar - done), self.C["dim"])
            self.center(y + 4, "any key cancels", self.C["dim"], x, w)
            self.scr.refresh()
            if self.scr.getch() != -1:
                self.scr.timeout(self.TICK)
                return False

    def pager(self, title, lines, attrs=None):
        self._modal += 1
        self.img.clear()
        try:
            return self._pager(title, lines, attrs)
        finally:
            self._modal -= 1

    def _pager(self, title, lines, attrs=None):
        top = 0
        while True:
            self.draw()
            H, W = self.scr.getmaxyx()
            w = min(max([swidth(l) for l in lines] + [swidth(title) + 4]) + 6, W - 2)
            h = min(len(lines) + 4, H - 2)
            x, y = (W - w) // 2, (H - h) // 2
            self.box(y, x, h, w, self.C["primary"], title)
            for i, l in enumerate(lines[top:top + h - 4]):
                a = attrs[top + i] if attrs else self.C["fg"]
                self.put(y + 2 + i, x + 3, fit(l, w - 6), a)
            more = len(lines) > h - 4
            self.put(y + h - 1, x + w - 16, " ↑↓ · any key " if more else " any key ", self.C["dim"])
            self.scr.refresh()
            ch = self.key()
            if ch is None or ch == curses.KEY_RESIZE:
                continue
            if more and ch in (curses.KEY_DOWN, "j"):
                top = min(top + 1, len(lines) - (h - 4))
            elif more and ch in (curses.KEY_UP, "k"):
                top = max(0, top - 1)
            else:
                return

    # ── list helpers ─────────────────────────────────────────────────────
    def clamp(self, sel, top, n, rows):
        sel = max(0, min(sel, n - 1)) if n else 0
        if sel < top:
            top = sel
        if sel >= top + rows:
            top = sel - rows + 1
        top = max(0, min(top, max(0, n - rows)))
        return sel, top


def main(cls, description, list_fn=None, extra_args=None):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--plain", action="store_true", help="no animations")
    if list_fn:
        ap.add_argument("--list", action="store_true", help="print as plain text and exit")
    if extra_args:
        extra_args(ap)
    a = ap.parse_args()
    if list_fn and (a.list or not sys.stdout.isatty()):
        return list_fn(a)
    os.environ.setdefault("ESCDELAY", "25")
    plain = a.plain or bool(os.environ.get("NO_COLOR"))
    result = {}
    try:
        curses.wrapper(lambda s: result.update(r=cls(s, plain, a).run() if _takes_args(cls)
                                               else cls(s, plain).run()))
    except KeyboardInterrupt:
        pass
    after = result.get("r")
    if callable(after):     # e.g. run a command once the terminal is restored
        return after()
    return 0


def _takes_args(cls):
    import inspect
    return len(inspect.signature(cls.__init__).parameters) > 3
