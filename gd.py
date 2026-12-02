#!/usr/bin/env python3
"""
ASCII Geometry Dash - for your terminal.

Run:      python3 geometry_dash.py
Windows:  pip install windows-curses   (then run the same way)

Controls
  SPACE / UP / W   jump (cube)  -  tap to fly up (ship)
  P                pause
  T                toggle practice mode (auto checkpoints) and restart
  R                restart level
  Q                quit

Terminal size needed: 64 x 21 or bigger.

Level legend
  /\\   spike           ::   block        ==   jump pad (auto-launches you)
  ()   portal (green = cube, magenta = ship)
  Hold nothing, auto-run, die on spikes / block sides / pits. Reach 100%.

Everything is built from small pieces in build_level() - edit it to make
your own level!
"""
import curses
import math
import os
import random
import time

os.environ.setdefault("ESCDELAY", "25")

# ------------------------------------------------------------------ physics
FPS = 60
DT = 1.0 / FPS
SPEED = 8.5            # tiles per second (a tile is 2 chars wide, 1 row tall)
GRAV = 115.0           # cube gravity, tiles / s^2
JUMP_V = 25.8          # cube jump velocity (about 2.9 tiles high, 3.8 long)
PAD_V = 36.0           # jump-pad velocity (about 5.6 tiles high)
SHIP_UP = 75.0         # ship acceleration while "boosting"
SHIP_DOWN = 60.0       # ship gravity
SHIP_VMAX = 9.0
JUMP_BUFFER = 6        # frames a jump press is remembered before landing
BOOST_FRAMES = 5       # frames of thrust per ship tap (repeats extend it)
EPS = 1e-6

VIEW_H = 14            # visible tile rows above the ground
TOP = VIEW_H - 1       # highest visible tile row
PCOL = 7               # player's column on screen, in tiles
MIN_COLS, MIN_ROWS = 64, 21


# -------------------------------------------------------------------- level
class Level:
    """Builds a level left-to-right with a moving cursor (self.x)."""

    def __init__(self, start=16):
        self.x = start
        self.blocks = set()      # (x, y)
        self.spikes = set()      # (x, y, 'up'|'down')
        self.pads = set()        # (x, y)
        self.pits = set()        # x columns with no ground
        self.portals = {}        # x -> 'cube' | 'ship'
        self.length = 0

    # -- cursor helpers (all return self so calls can be chained)
    def skip(self, n):
        self.x += n
        return self

    def spike(self, n=1, y=0, d="up"):
        for i in range(n):
            self.spikes.add((self.x + i, y, d))
        self.x += n
        return self

    def spike_at(self, x, y, d="up"):
        self.spikes.add((x, y, d))
        return self

    def block(self, w=1, h=1, y=0):
        for i in range(w):
            for j in range(h):
                self.blocks.add((self.x + i, y + j))
        self.x += w
        return self

    def stairs(self, heights, w=3):
        for h in heights:
            self.block(w, h)
        return self

    def pit(self, w):
        self.pits.update(range(self.x, self.x + w))
        self.x += w
        return self

    def pad(self, y=0):
        self.pads.add((self.x, y))
        self.x += 1
        return self

    def portal(self, mode):
        self.portals[self.x] = mode
        return self

    def corridor(self, segments):
        """Ship tunnel. Each segment is (floor_height, ceiling_start_y, width)."""
        for floor, ceil, w in segments:
            for i in range(w):
                for y in range(floor):
                    self.blocks.add((self.x + i, y))
                for y in range(ceil, TOP + 1):
                    self.blocks.add((self.x + i, y))
            self.x += w
        return self

    def finish(self):
        self.length = self.x
        self.x += 12
        return self

    # -- fast lookup tables, built once after the level is finished
    def index(self):
        self.blocks_at, self.spikes_at, self.pads_at = {}, {}, {}
        for x, y in self.blocks:
            self.blocks_at.setdefault(x, []).append(y)
        for x, y, d in self.spikes:
            self.spikes_at.setdefault(x, []).append((y, d))
        for x, y in self.pads:
            self.pads_at.setdefault(x, []).append(y)
        self.portal_list = sorted(self.portals.items())
        return self

    def mode_at(self, cx):
        mode = "cube"
        for x, m in self.portal_list:
            if cx >= x:
                mode = m
            else:
                break
        return mode


def build_level():
    L = Level(start=16)

    # ---- 1. warm-up: single and double spikes
    L.spike(1).skip(10)
    L.spike(1).skip(9)
    L.spike(2).skip(10)
    L.spike(1).skip(4).spike(1).skip(10)
    L.block(1, 1).skip(9)
    L.block(3, 1).skip(3).spike(1).skip(9)
    L.spike(2).skip(4).block(2, 2).skip(8)

    # ---- 2. gaps and stairs
    L.pit(3).skip(9)
    L.pit(2).skip(6).pit(3).skip(9)
    L.stairs([1, 2, 3, 2, 1], w=4).skip(8)
    L.spike(2).skip(5).spike(2).skip(9)

    # ---- 3. jump pads
    L.pad().skip(1).spike(3).skip(12)
    L.pad().skip(2).block(7, 4).skip(2).spike(2).skip(11)
    L.spike(1).skip(3).block(5, 2)
    L.spike_at(L.x - 3, 2).skip(3).spike(1).skip(10)

    # ---- 4. ship!
    L.portal("ship").skip(4)
    start = L.x
    L.corridor([
        (0, 9, 14), (0, 8, 8), (1, 9, 8), (2, 10, 8), (1, 9, 8),
        (0, 8, 8), (2, 10, 8), (0, 8, 8), (3, 10, 8), (1, 9, 8),
        (0, 7, 8), (2, 9, 8), (0, 7, 8), (0, 9, 8), (0, 9, 6),
    ])
    L.spike_at(start + 34, 0).spike_at(start + 74, 0)
    L.spike_at(start + 54, 8, "down")
    L.portal("cube").skip(10)

    # ---- 5. final gauntlet
    L.spike(2).skip(5).spike(2).skip(5).spike(2).skip(9)
    L.pad().skip(1).spike(3).skip(8)
    L.stairs([1, 2, 1], w=4).skip(3).spike(1).skip(5).pit(3).skip(6).spike(2).skip(10)
    L.finish()
    return L.index()


# -------------------------------------------------------------------- world
class World:
    """Pure simulation (no curses, no wall-clock) so it is easy to test."""

    def __init__(self, level, margin=0.0):
        self.L = level
        self.margin = margin     # makes hazards bigger (used by the level tester)
        self.reset()

    def reset(self):
        self.px = 0.0
        self.py = 0.0
        self.vy = 0.0
        self.mode = "cube"
        self.on_ground = True
        self.buf = 0
        self.boost = 0
        self.rot = 0.0
        self.frame = 0
        self.dead = False
        self.won = False
        self.pads_used = frozenset()

    def snapshot(self):
        return (self.px, self.py, self.vy, self.mode, self.on_ground,
                self.buf, self.boost, self.rot, self.frame, self.pads_used)

    def restore(self, s):
        (self.px, self.py, self.vy, self.mode, self.on_ground,
         self.buf, self.boost, self.rot, self.frame, self.pads_used) = s
        self.dead = False
        self.won = False

    @property
    def progress(self):
        return max(0.0, min(1.0, self.px / self.L.length))

    def step(self, press):
        if self.dead or self.won:
            return
        L = self.L
        m = self.margin
        self.frame += 1
        if press:
            self.buf = JUMP_BUFFER
            self.boost = BOOST_FRAMES

        # ---- vertical dynamics
        if self.mode == "cube":
            self.boost = 0
            if self.buf > 0:
                if self.on_ground:
                    self.vy = JUMP_V
                    self.on_ground = False
                    self.buf = 0
                else:
                    self.buf -= 1
            self.vy -= GRAV * DT
        else:
            a = SHIP_UP if self.boost > 0 else -SHIP_DOWN
            if self.boost > 0:
                self.boost -= 1
            self.vy = max(-SHIP_VMAX, min(SHIP_VMAX, self.vy + a * DT))
            self.buf = 0

        # ---- move forward, then check for side impacts
        self.px += SPEED * DT
        c0 = int(math.floor(self.px + EPS))
        c1 = int(math.floor(self.px + 1 + m - EPS))
        for c in range(c0, c1 + 1):
            if self.py < -EPS and c not in L.pits:
                self.dead = True              # hit the wall of a pit
                return
            for by in L.blocks_at.get(c, ()):
                if self.py < by + 1 - EPS and self.py + 1 > by + EPS:
                    self.dead = True          # hit the side of a block
                    return

        # ---- move vertically and resolve landings / bumps
        self.py += self.vy * DT
        c0 = int(math.floor(self.px + EPS))
        c1 = int(math.floor(self.px + 1 - EPS))
        landed = False
        if self.vy <= 0:
            best = None
            for c in range(c0, c1 + 1):
                for by in L.blocks_at.get(c, ()):
                    if self.py < by + 1 - EPS and self.py + 1 > by + EPS:
                        if best is None or by + 1 > best:
                            best = by + 1.0
                if self.py < 0 and c not in L.pits and (best is None or best < 0):
                    best = 0.0
            if best is not None:
                self.py = best
                self.vy = 0.0
                landed = True
        else:
            ceil = None
            for c in range(c0, c1 + 1):
                for by in L.blocks_at.get(c, ()):
                    if self.py < by + 1 - EPS and self.py + 1 > by + EPS:
                        if ceil is None or by - 1.0 < ceil:
                            ceil = by - 1.0
            if ceil is not None:
                self.py = ceil
                self.vy = 0.0
        self.on_ground = landed
        if self.py < -3.0:
            self.dead = True
            return

        # ---- spikes
        hx0, hx1 = self.px + 0.1, self.px + 0.9
        hy0, hy1 = self.py + 0.05, self.py + 0.85
        for c in range(int(math.floor(self.px)) - 1, int(math.floor(self.px)) + 3):
            for sy, d in L.spikes_at.get(c, ()):
                if d == "up":
                    y0, y1 = sy, sy + 0.55
                else:
                    y0, y1 = sy + 0.45, sy + 1.0
                if (hx0 < c + 0.75 + m and hx1 > c + 0.25 - m and
                        hy0 < y1 + m and hy1 > y0 - m):
                    self.dead = True
                    return

        # ---- jump pads (cube only)
        if self.mode == "cube":
            for c in range(int(math.floor(self.px)) - 1, int(math.floor(self.px)) + 3):
                for pyy in L.pads_at.get(c, ()):
                    if (c, pyy) in self.pads_used:
                        continue
                    if (hx0 < c + 1 and hx1 > c and
                            self.py < pyy + 0.35 and self.py + 0.5 > pyy):
                        self.vy = PAD_V
                        self.on_ground = False
                        self.pads_used = self.pads_used | {(c, pyy)}

        # ---- rotation (cosmetic), portals, finish
        if self.mode == "cube" and not self.on_ground:
            self.rot += 13.3
        else:
            self.rot = 0.0
        new_mode = L.mode_at(self.px + 0.5)
        if new_mode != self.mode:
            self.mode = new_mode
            self.rot = 0.0
            self.vy *= 0.5
            self.buf = 0
        if self.px >= L.length:
            self.won = True


# ---------------------------------------------------------------- rendering
THEMES = [curses.COLOR_BLUE, curses.COLOR_MAGENTA, curses.COLOR_GREEN, curses.COLOR_RED]
P_BLOCK, P_GROUND = 1, 5          # + theme index
P_CUBE, P_SHIP, P_SPIKE, P_PAD = 9, 10, 11, 12
P_PORT_SHIP, P_PORT_CUBE, P_SPARK, P_TEXT = 13, 14, 15, 16
HAS_COLOR = False


def init_colors():
    global HAS_COLOR
    if not curses.has_colors():
        return
    curses.start_color()
    curses.use_default_colors()
    for i, c in enumerate(THEMES):
        curses.init_pair(P_BLOCK + i, curses.COLOR_BLACK, c)
        curses.init_pair(P_GROUND + i, c, -1)
    curses.init_pair(P_CUBE, curses.COLOR_BLACK, curses.COLOR_YELLOW)
    curses.init_pair(P_SHIP, curses.COLOR_BLACK, curses.COLOR_CYAN)
    curses.init_pair(P_SPIKE, curses.COLOR_RED, -1)
    curses.init_pair(P_PAD, curses.COLOR_YELLOW, -1)
    curses.init_pair(P_PORT_SHIP, curses.COLOR_MAGENTA, -1)
    curses.init_pair(P_PORT_CUBE, curses.COLOR_GREEN, -1)
    curses.init_pair(P_SPARK, curses.COLOR_YELLOW, -1)
    curses.init_pair(P_TEXT, curses.COLOR_WHITE, -1)
    HAS_COLOR = True


def col(pair, fallback=0):
    return curses.color_pair(pair) if HAS_COLOR else fallback


def put(scr, y, x, s, attr=0):
    hgt, wid = scr.getmaxyx()
    if y < 0 or y >= hgt or x >= wid:
        return
    if x < 0:
        s, x = s[-x:], 0
    s = s[: wid - x]
    if not s:
        return
    try:
        scr.addstr(y, x, s, attr)
    except curses.error:
        pass


def draw_box(scr, lines, y):
    hgt, wid = scr.getmaxyx()
    width = max(len(s) for s in lines) + 4
    x = (wid - width) // 2
    for i, s in enumerate(lines):
        put(scr, y + i, x, s.center(width), curses.A_REVERSE | (curses.A_BOLD if i == 0 else 0))


def draw(scr, w, ui):
    scr.erase()
    hgt, wid = scr.getmaxyx()
    if hgt < MIN_ROWS or wid < MIN_COLS:
        put(scr, 0, 0, "Terminal too small: need at least %dx%d" % (MIN_COLS, MIN_ROWS))
        scr.refresh()
        return

    L = w.L
    top = 3
    base = top + TOP                       # screen row of tile row y = 0
    cam = w.px - PCOL
    theme = min(int(w.progress * len(THEMES)), len(THEMES) - 1)

    def sx(x):
        return int(round((x - cam) * 2))

    def sy(y):
        return base - int(math.floor(y + 0.5))

    # parallax stars
    shift = int(cam * 0.7)
    for c in range(wid):
        h = ((c + shift) * 2654435761) & 0xFFFFFFFF
        if (h >> 8) % 17 == 0:
            put(scr, top + (h >> 12) % VIEW_H, c, ".", curses.A_DIM)

    block_attr = col(P_BLOCK + theme, curses.A_REVERSE)
    ground_attr = col(P_GROUND + theme, 0) | curses.A_BOLD
    c_lo = int(math.floor(cam)) - 1
    for c in range(c_lo, c_lo + wid // 2 + 3):
        x = sx(c)
        if c not in L.pits:
            put(scr, base + 1, x, "==", ground_attr)
            put(scr, base + 2, x, "##" if c % 2 else "::", ground_attr | curses.A_DIM)
        for by in L.blocks_at.get(c, ()):
            if by <= TOP:
                put(scr, base - by, x, "::", block_attr)
        for syy, d in L.spikes_at.get(c, ()):
            put(scr, base - syy, x, "/\\" if d == "up" else "\\/",
                col(P_SPIKE, 0) | curses.A_BOLD)
        for pyy in L.pads_at.get(c, ()):
            put(scr, base - pyy, x, "==", col(P_PAD, 0) | curses.A_BOLD)
        if c in L.portals:
            pa = col(P_PORT_SHIP if L.portals[c] == "ship" else P_PORT_CUBE, 0) | curses.A_BOLD
            for r in range(top, base + 1):
                put(scr, r, x, "()", pa)
        if c == int(L.length):
            for r in range(top, base + 1):
                put(scr, r, x, "#:" if r % 2 else ":#", curses.A_BOLD)

    # trail
    for (tx, ty) in ui.trail:
        put(scr, sy(ty), sx(tx), ".", col(P_SPARK, 0))

    # player
    if not w.dead and ui.state != "dead":
        if w.mode == "ship":
            glyph, pa = "=>", col(P_SHIP, curses.A_REVERSE)
        else:
            idx = int(((w.rot + 22.5) % 90) // 45)
            glyph = "[]" if idx == 0 else "<>"
            pa = col(P_CUBE, curses.A_REVERSE)
        put(scr, sy(w.py), sx(w.px), glyph, pa | curses.A_BOLD)

    # death sparks
    for p in ui.particles:
        ch = "*" if p[4] > 0.6 else ("+" if p[4] > 0.3 else ".")
        put(scr, sy(p[1]), sx(p[0]), ch, col(P_SPARK, 0) | curses.A_BOLD)

    # HUD
    tag = "  [PRACTICE]" if ui.practice else ""
    put(scr, 0, 1, "ATTEMPT %d   BEST %d%%   %s%s" % (ui.attempt, ui.best, w.mode.upper(), tag),
        curses.A_BOLD)
    barw = min(44, wid - 14)
    filled = int(barw * w.progress)
    put(scr, 1, 1, "[" + "#" * filled + "-" * (barw - filled) + "] %d%%" % int(w.progress * 100))
    put(scr, base + 4, 1, "SPACE/UP jump or fly   P pause   T practice   R restart   Q quit",
        curses.A_DIM)

    if ui.state == "title":
        draw_box(scr, ["G E O M E T R Y   D A S H", "ASCII edition", "",
                       "SPACE jump / tap to fly", "T practice mode   Q quit", "",
                       "press SPACE to start"], top + 3)
    elif ui.state == "paused":
        draw_box(scr, ["PAUSED", "P to resume"], top + 5)
    elif ui.state == "win":
        draw_box(scr, ["LEVEL COMPLETE!", "attempts: %d" % ui.attempt, "",
                       "R play again   Q quit"], top + 4)
    scr.refresh()


# --------------------------------------------------------------------- main
class UI:
    def __init__(self):
        self.state = "title"
        self.attempt = 1
        self.best = 0
        self.practice = False
        self.checkpoints = []
        self.since_restore = 999
        self.trail = []
        self.particles = []
        self.dead_timer = 0.0


def start_run(w, ui, new_attempt=True):
    ui.particles = []
    ui.trail = []
    if ui.practice and ui.checkpoints:
        w.restore(ui.checkpoints[-1])
        ui.since_restore = 0
    else:
        w.reset()
    if new_attempt:
        ui.attempt += 1
    ui.state = "play"


def explode(w, ui):
    ui.state = "dead"
    ui.dead_timer = 0.8
    ui.particles = []
    for _ in range(18):
        ui.particles.append([w.px + 0.5, w.py + 0.5,
                             random.uniform(-6, 6), random.uniform(-2, 11), random.uniform(0.5, 1.0)])
    if not ui.practice:
        ui.best = max(ui.best, int(w.progress * 100))


def main(scr):
    curses.curs_set(0)
    scr.nodelay(True)
    scr.keypad(True)
    init_colors()

    w = World(build_level())
    ui = UI()
    prev = time.perf_counter()
    acc = 0.0

    while True:
        now = time.perf_counter()
        elapsed = min(now - prev, 0.1)
        prev = now
        press = False

        while True:
            k = scr.getch()
            if k == -1:
                break
            if k in (ord("q"), ord("Q")):
                return
            if k in (ord(" "), curses.KEY_UP, ord("w"), ord("W")):
                if ui.state == "title":
                    ui.state = "play"
                    continue
                press = True
            elif k in (ord("p"), ord("P")) and ui.state in ("play", "paused"):
                ui.state = "paused" if ui.state == "play" else "play"
                acc = 0.0
            elif k in (ord("r"), ord("R")):
                ui.checkpoints = []
                w.reset()
                start_run(w, ui)
            elif k in (ord("t"), ord("T")):
                ui.practice = not ui.practice
                ui.checkpoints = []
                w.reset()
                start_run(w, ui)

        if ui.state == "play":
            acc += elapsed
            while acc >= DT and ui.state == "play":
                acc -= DT
                w.step(press)
                press = False
                ui.since_restore += 1
                if w.frame % 3 == 0:
                    ui.trail.append((w.px, w.py))
                    ui.trail = [t for t in ui.trail[-10:]]
                if w.dead:
                    # practice mode: if we die right after a respawn, fall back one checkpoint
                    if ui.practice and ui.since_restore < 20 and len(ui.checkpoints) > 1:
                        ui.checkpoints.pop()
                    explode(w, ui)
                elif w.won:
                    ui.best = 100
                    ui.state = "win"
                elif ui.practice and w.frame % 75 == 0 and (w.on_ground or w.mode == "ship"):
                    ui.checkpoints.append(w.snapshot())
        elif ui.state == "dead":
            ui.dead_timer -= elapsed
            for p in ui.particles:
                p[0] += p[2] * elapsed
                p[1] += p[3] * elapsed
                p[3] -= 30 * elapsed
                p[4] -= elapsed
            ui.particles = [p for p in ui.particles if p[4] > 0]
            if ui.dead_timer <= 0:
                start_run(w, ui)
                acc = 0.0

        draw(scr, w, ui)
        time.sleep(max(0.0, DT - (time.perf_counter() - now)))


if __name__ == "__main__":
    curses.wrapper(main)