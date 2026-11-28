"""
theme_tui - make a curses program look like the rest of the desktop.

Reads ~/.config/theme/colors.conf (written by `theme` / matugen, the same file
apply-theme.sh fans out to kitty, waybar, rofi, ...) and turns it into curses
colours, so terminal tools pick up the accent colours, dim text, surface
colour and corner style of whatever theme is active. It watches the file and
re-colours a running program when the theme changes.

    import sys, os
    sys.path.insert(0, os.path.expanduser("~/.local/lib/python"))
    import theme_tui

    T = theme_tui.Theme()           # after curses.start_color()
    C = T.setup()                   # {"primary": attr, "dim": attr, ...}
    ...
    if T.maybe_reload():            # call once per frame; cheap
        scr.clear()                 # colours changed: repaint everything
    T.hi(C["primary"])              # same colour on the highlight (surface) bg
    T.corners                       # "╭╮╰╯", or "┌┐└┘" for rounding = "0" themes

Roles in C:
    fg, variant, dim               text: normal / secondary / faint
    primary, secondary, tertiary   the theme's accent colours (banners, titles)
    error                          the theme's error colour
    red green yellow blue magenta cyan white   ANSI roles mapped to the theme
    chip                           background-coloured text on primary (key hints, tabs)
    sel                            fg on the surface colour (selected rows)
"""
import curses
import os
import time

CONF = os.path.expanduser("~/.config/theme/colors.conf")

FALLBACK = {  # used if colors.conf is missing: plain terminal palette
    "background": None, "surface_container": None, "foreground": None,
    "fg_variant": None, "fg_dim": None, "primary": None, "secondary": None,
    "tertiary": None, "error": None,
}

# role -> colors.conf key (first one present wins)
ROLES = {
    "fg": ["foreground"], "variant": ["fg_variant", "foreground"], "dim": ["fg_dim", "color8"],
    "primary": ["primary", "color3"], "secondary": ["secondary", "color6"],
    "tertiary": ["tertiary", "color5"], "error": ["error", "color1"],
    "red": ["color1", "error"], "green": ["color2"], "yellow": ["color3"], "blue": ["color4"],
    "magenta": ["color5"], "cyan": ["color6"], "white": ["foreground"],
}
ANSI = {"fg": -1, "variant": 7, "dim": 8, "primary": 3, "secondary": 6, "tertiary": 5, "error": 1,
        "red": 1, "green": 2, "yellow": 3, "blue": 4, "magenta": 5, "cyan": 6, "white": 7}

SLOT0 = 100   # palette slots we may redefine (only inside this terminal window)
PAIR0 = 100   # colour pairs we own


def read_conf(path=CONF):
    out = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def hex_rgb(h):
    h = (h or "").lstrip("#")
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def nearest_256(rgb):
    """Closest xterm-256 colour index, for terminals that can't redefine colours."""
    steps = [0, 95, 135, 175, 215, 255]
    def idx(v):
        return min(range(6), key=lambda i: abs(steps[i] - v))
    r, g, b = (idx(c) for c in rgb)
    cube = 16 + 36 * r + 6 * g + b
    cube_rgb = (steps[r], steps[g], steps[b])
    grey = max(0, min(23, round((sum(rgb) / 3 - 8) / 10)))
    grey_rgb = (8 + grey * 10,) * 3
    d = lambda a: sum((x - y) ** 2 for x, y in zip(a, rgb))
    return cube if d(cube_rgb) <= d(grey_rgb) else 232 + grey


class Theme:
    def __init__(self, path=CONF):
        self.path = path
        self.mtime = None
        self.checked = 0.0
        self.vals = {}
        self.C = {}
        self._hi = {}
        self.light = False
        self.corners = "╭╮╰╯"
        self.name = ""

    # ── loading ────────────────────────────────────────────────────────────
    def _load(self):
        try:
            self.mtime = os.stat(self.path).st_mtime
        except OSError:
            self.mtime = None
        self.vals = read_conf(self.path)
        self.corners = "┌┐└┘" if self.vals.get("rounding") == "0" else "╭╮╰╯"
        bg = hex_rgb(self.vals.get("background"))
        self.light = bool(bg) and (299 * bg[0] + 587 * bg[1] + 114 * bg[2]) / 1000 > 128
        self.name = ""
        try:
            with open(self.path) as f:
                first = f.readline()
            if 'from the "' in first:
                self.name = first.split('from the "')[1].split('"')[0]
        except OSError:
            pass

    def _colour(self, key_list, slot):
        """A curses colour number for the first key that exists in colors.conf."""
        for k in key_list:
            rgb = hex_rgb(self.vals.get(k))
            if rgb:
                break
        else:
            return None
        if curses.can_change_color() and curses.COLORS >= 256:
            try:
                curses.init_color(slot, *(round(c * 1000 / 255) for c in rgb))
                return slot
            except curses.error:
                pass
        if curses.COLORS >= 256:
            return nearest_256(rgb)
        return None

    def setup(self):
        """(Re)build the colour pairs. Safe to call again after a theme change."""
        self._load()
        have = bool(self.vals)
        slot = SLOT0
        pair = PAIR0
        fgc = {}
        for role, keys in ROLES.items():
            c = self._colour(keys, slot) if have else None
            slot += 1
            if c is None:
                c = ANSI[role] if ANSI[role] < curses.COLORS else -1
            fgc[role] = c
        surf = self._colour(["surface_container", "color0"], slot) if have else None
        slot += 1
        bgc = self._colour(["background"], slot) if have else None
        slot += 1
        if surf is None:
            surf = 0 if curses.COLORS > 8 else -1
        self.C, self._hi = {}, {}
        for role, c in fgc.items():
            curses.init_pair(pair, c, -1)
            curses.init_pair(pair + 1, c, surf)
            self.C[role] = curses.color_pair(pair)
            self._hi[pair] = curses.color_pair(pair + 1)
            pair += 2
        curses.init_pair(pair, bgc if bgc is not None else (0 if not self.light else 7), fgc["primary"])
        self.C["chip"] = curses.color_pair(pair) | curses.A_BOLD
        self._hi[pair] = self.C["chip"]
        pair += 1
        curses.init_pair(pair, fgc["fg"], surf)
        self.C["sel"] = curses.color_pair(pair)
        self._hi[pair] = self.C["sel"]
        self._hi[0] = self.C["sel"]  # uncoloured text
        return self.C

    def maybe_reload(self, every=1.0):
        """True if colors.conf changed since the last look (and colours were rebuilt)."""
        now = time.time()
        if now - self.checked < every:
            return False
        self.checked = now
        try:
            m = os.stat(self.path).st_mtime
        except OSError:
            m = None
        if m == self.mtime:
            return False
        time.sleep(0.05)  # let `theme` finish writing the file
        self.setup()
        return True

    def hi(self, attr):
        """The same text colour, drawn on the highlight (surface) background."""
        pn = curses.pair_number(attr)
        twin = self._hi.get(pn)
        if twin is None:
            return attr | curses.A_REVERSE
        return (attr & ~curses.A_COLOR) | twin
