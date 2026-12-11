"""Shared night-sky model for the Ly login (make-starfield.py) and hyprlock (lock-starfield).

Sparse dim stars; every ~2.5 s one star slowly twinkles (+ * +), and once per
30 s loop a shooting star drifts across the top third. Colours are roles
("dim", "fg", "accent") that each front end maps onto the current theme.
"""
import random

TICK = 0.1     # seconds per tick
LOOP = 300     # ticks per loop (30 s)


def sky(w, h, stars=70, seed=7):
    """Return (stars, events): stars = [(x, y, ch)], events = {tick: {(x, y): (ch, role)}}."""
    rng = random.Random(seed)
    star_list = [(rng.randrange(w), rng.randrange(h), rng.choice(".·")) for _ in range(stars)]
    events = {}

    def put(t, x, y, ch, role):
        if 0 <= x < w and 0 <= y < h:
            events.setdefault(t % LOOP, {})[(x, y)] = (ch, role)

    # twinkles: one star every 2.5 s, each state held 0.6 s
    for start in range(5, LOOP - 30, 25):
        x, y, _ = rng.choice(star_list)
        for i, (ch, role) in enumerate([("+", "dim"), ("*", "fg"), ("+", "dim")]):
            for k in range(6):
                put(start + i * 6 + k, x, y, ch, role)

    # one shooting star, drifting down-right with a short tail
    sx, sy, start = rng.randrange(w // 12, w // 2), rng.randrange(2, max(3, h // 4)), 140
    for step in range(14):
        hx, hy = sx + step * 3, sy + step
        for k, (ch, role) in enumerate([("*", "fg"), ("-", "accent"), ("·", "accent")]):
            if step - k >= 0:
                put(start + step, hx - k * 3, hy - k, ch, role)
    return star_list, events


def frame(w, h, star_list, overrides):
    """Return a h x w grid of (ch, role|None)."""
    grid = [[(" ", None)] * w for _ in range(h)]
    for x, y, ch in star_list:
        grid[y][x] = (ch, "dim")
    for (x, y), cell in overrides.items():
        grid[y][x] = cell
    return grid
