"""
mario.py - THE RIVERLAND RUN  (picture edition)

An original side-scrolling adventure for the town's WEST path.
Everything on screen comes from PNG pictures that you draw, so the game
needs the images listed in ASSETS below before it can start.

Put the pictures in this folder (next to the .py files):

    assets/riverland/

Drawn with Pillow + the standard library only (no Tkinter, no pygame).
The picture is always centered in the terminal, and it re-centers itself
if you resize the window or go full screen.
"""
import math
import os
import sys
import time

from PIL import Image, ImageOps

import helpers

# ==========================================
# IMAGES THIS LEVEL NEEDS  (inside assets/riverland/)
# name -> (description, suggested size in pixels)
# Sizes are only suggestions: any size works as long as the SHAPE matches
# (a 1x2 hero must stay tall and thin, 16:9 scenes stay wide, etc.).
# ==========================================

ASSETS = {
    "riverland/intro.png":
        ("Intro screen shown before the run starts (16:9)", (640, 360)),
    "riverland/win.png":
        ("'Level complete' screen (16:9)", (640, 360)),
    "riverland/bg_sky.png":
        ("Level background: sky, hills, far trees (16:9, no characters)", (640, 360)),
    "riverland/ground_top.png":
        ("Ground tile with a grassy top - the walkable surface (square tile)", (16, 16)),
    "riverland/ground_fill.png":
        ("Ground tile for the dirt under the surface (square tile)", (16, 16)),
    "riverland/ledge.png":
        ("Floating stone/wood ledge tile you can jump onto (square tile)", (16, 16)),
    "riverland/water.png":
        ("River water tile filling the gaps (square tile, opaque)", (16, 16)),
    "riverland/hero.png":
        ("Your hero standing/running, facing RIGHT, transparent background (1 wide x 2 tall)", (16, 32)),
    "riverland/coin.png":
        ("Collectible coin, transparent background (square)", (16, 16)),
    "riverland/crawler.png":
        ("Mossback: a slow ground critter you can stomp, facing RIGHT (square, transparent)", (16, 16)),
    "riverland/bat.png":
        ("Dusk bat: flies in the air, cannot be stomped (square, transparent)", (16, 16)),
    "riverland/goal.png":
        ("The beacon / banner at the end of the level, transparent (1 wide x 3 tall)", (16, 48)),
}

# Optional pictures. The game works without them.
OPTIONAL_ASSETS = {
    "riverland/hero_jump.png":
        ("Your hero in mid-air, facing RIGHT, transparent (1 wide x 2 tall)", (16, 32)),
}

# ==========================================
# LEVEL LAYOUT  (one tile = one grid square; row 0 is the top)
# ==========================================

LEVEL_WIDTH = 124
LEVEL_HEIGHT = 14
GROUND_Y = 11            # row of the walkable ground surface
GOAL_X = 119             # column of the finish beacon
START_X = 2.0
CHECKPOINTS = (2.0, 49.0, 84.0)

# Floating ledges: (first column, last column, row). You can jump up through
# them from below and land on top.
PLATFORMS = [
    (9, 14, 8), (18, 23, 6), (25, 28, 9),
    (34, 39, 8), (43, 48, 5), (52, 58, 8),
    (60, 62, 9), (68, 73, 7), (77, 82, 5),
    (86, 89, 8), (95, 101, 7), (105, 110, 5),
]
# River gaps in the ground: (first column, last column)
GAPS = [(30, 33), (63, 66), (90, 93)]

COIN_TILES = [
    (11, 5), (13, 5), (20, 3), (22, 3), (27, 6),
    (36, 5), (39, 5), (45, 2), (47, 2), (55, 5),
    (65, 5), (70, 4), (73, 4), (79, 2), (81, 2),
    (87, 5), (96, 4), (99, 4), (107, 2), (110, 2),
]

# ==========================================
# VIEW + FEEL
# ==========================================

VIEW_COLS = 22           # tiles visible left-to-right
VIEW_TOP = 2             # first level row that is shown
VIEW_ROWS = 12           # tiles visible top-to-bottom
MAX_PIXEL = 8            # biggest on-screen size of one tile (pixels)
FPS = 15

HW, HH = 0.7, 1.9        # hero collision box (tiles)
RUN_SPEED = 6.0          # tiles per second
GRAVITY = 38.0
JUMP_V = -17.0
MAX_FALL = 22.0
STOMP_BOUNCE = -11.0
COYOTE = 0.12            # grace time to still jump after leaving a ledge
JUMP_BUFFER = 0.12       # jump pressed slightly before landing still counts
MAX_HEARTS = 3
INVULN = 1.6             # seconds of safety after being hurt


# ==========================================
# LEVEL QUERIES
# ==========================================

def in_gap(tx):
    return any(a <= tx <= b for a, b in GAPS)


def ground_wall(tx, row):
    """Solid ground block (dirt) at this tile? Used for side collisions."""
    if tx < 0 or tx >= LEVEL_WIDTH:
        return row >= GROUND_Y
    return row >= GROUND_Y and not in_gap(tx)


def top_solid(tx, row):
    """Can the hero land on top of this tile?"""
    if ground_wall(tx, row):
        return True
    return any(a <= tx <= b and row == r for a, b, r in PLATFORMS)


# ==========================================
# GAME STATE (no drawing in here)
# ==========================================

class RunState:
    def __init__(self):
        self.coins = set(COIN_TILES)
        self.total_coins = len(COIN_TILES)
        self.crawlers = [
            {"x": 16.0, "left": 15.0, "right": 22.0, "dir": 1},
            {"x": 41.0, "left": 35.0, "right": 47.0, "dir": -1},
            {"x": 75.0, "left": 69.0, "right": 80.0, "dir": 1},
            {"x": 103.0, "left": 96.0, "right": 109.0, "dir": -1},
        ]
        self.bats = [
            {"x": 26.0, "left": 24.0, "right": 31.0, "dir": 1, "base": 4.5, "amp": 0.7, "phase": 0.0, "y": 4.5},
            {"x": 55.0, "left": 52.0, "right": 60.0, "dir": -1, "base": 3.8, "amp": 0.8, "phase": 1.5, "y": 3.8},
            {"x": 101.0, "left": 98.0, "right": 106.0, "dir": 1, "base": 4.2, "amp": 0.9, "phase": 3.0, "y": 4.2},
        ]
        self.hearts = MAX_HEARTS
        self.checkpoint = START_X
        self.t = 0.0
        self.invuln = 0.0
        self.direction = 0
        self.facing = 1
        self.vx = self.vy = 0.0
        self.coyote = 0.0
        self.jump_buffer = 0.0
        self.grounded = True
        self.won = False
        self.message = "Reach the beacon at the end of the valley!"
        self.message_time = 4.0
        self.x = START_X
        self.y = GROUND_Y - HH
        self.cam = max(0.0, self.x - VIEW_COLS / 2)

    # ----- helpers -----
    def say(self, text, seconds=3.0):
        self.message = text
        self.message_time = seconds

    def respawn(self):
        self.x = self.checkpoint
        self.y = GROUND_Y - HH
        self.vx = self.vy = 0.0
        self.direction = 0
        self.grounded = True
        self.invuln = INVULN

    def hurt(self, reason):
        if reason != "water" and self.invuln > 0:
            return
        self.hearts -= 1
        if self.hearts <= 0:
            self.hearts = MAX_HEARTS
            self.respawn()
            self.say("You were swept back to the last checkpoint!")
        elif reason == "water":
            self.respawn()
            self.say("Splash! Back to the checkpoint.")
        else:
            self.vy = -9.0
            self.grounded = False
            self.invuln = INVULN
            self.say("Ouch!", 1.5)

    # ----- one step of the game -----
    def update(self, dt, jump):
        self.t += dt
        self.invuln = max(0.0, self.invuln - dt)
        self.message_time = max(0.0, self.message_time - dt)

        self.coyote = COYOTE if self.grounded else max(0.0, self.coyote - dt)
        self.jump_buffer = JUMP_BUFFER if jump else max(0.0, self.jump_buffer - dt)
        if self.jump_buffer > 0 and self.coyote > 0:
            self.vy = JUMP_V
            self.grounded = False
            self.coyote = 0.0
            self.jump_buffer = 0.0

        # --- sideways ---
        self.vx = self.direction * RUN_SPEED
        if self.vx:
            self.facing = 1 if self.vx > 0 else -1
        nx = self.x + self.vx * dt
        nx = max(0.0, min(LEVEL_WIDTH - HW - 0.01, nx))
        rows = range(int(math.floor(self.y)), int(math.floor(self.y + HH - 1e-6)) + 1)
        if nx > self.x:
            tx = int(math.floor(nx + HW))
            if any(ground_wall(tx, r) for r in rows):
                nx = tx - HW - 1e-3
        elif nx < self.x:
            tx = int(math.floor(nx))
            if any(ground_wall(tx, r) for r in rows):
                nx = tx + 1 + 1e-3
        self.x = nx

        # --- up and down ---
        self.vy = min(MAX_FALL, self.vy + GRAVITY * dt)
        old_feet = self.y + HH
        ny = self.y + self.vy * dt
        landed = False
        if self.vy >= 0:
            new_feet = ny + HH
            x0 = int(math.floor(self.x))
            x1 = int(math.floor(self.x + HW - 1e-6))
            for row in range(int(math.ceil(old_feet - 1e-6)), int(math.floor(new_feet)) + 1):
                if any(top_solid(tx, row) for tx in range(x0, x1 + 1)):
                    self.y = row - HH
                    self.vy = 0.0
                    landed = True
                    break
        if not landed:
            self.y = ny
        self.grounded = landed

        # fell into the river
        if self.y + HH >= GROUND_Y + 2.0:
            self.hurt("water")

        # --- checkpoints ---
        for cp in CHECKPOINTS:
            if self.x >= cp > self.checkpoint:
                self.checkpoint = cp
                self.say("Checkpoint reached!", 2.0)

        # --- coins ---
        for coin in list(self.coins):
            cx, cy = coin
            if (self.x < cx + 0.8 and self.x + HW > cx + 0.2 and
                    self.y < cy + 0.8 and self.y + HH > cy + 0.2):
                self.coins.remove(coin)

        # --- critters ---
        hx0, hx1, hy0, hy1 = self.x, self.x + HW, self.y, self.y + HH
        for c in self.crawlers[:]:
            c["x"] += c["dir"] * 1.6 * dt
            if c["x"] <= c["left"] or c["x"] >= c["right"]:
                c["dir"] *= -1
            ex0, ex1, ey0, ey1 = c["x"] + 0.1, c["x"] + 0.9, GROUND_Y - 0.8, GROUND_Y
            if hx1 > ex0 and hx0 < ex1 and hy1 > ey0 and hy0 < ey1:
                if self.vy > 0 and old_feet <= ey0 + 0.45:
                    self.crawlers.remove(c)
                    self.vy = STOMP_BOUNCE
                    self.grounded = False
                else:
                    self.hurt("critter")
        for b in self.bats:
            b["x"] += b["dir"] * 2.2 * dt
            if b["x"] <= b["left"] or b["x"] >= b["right"]:
                b["dir"] *= -1
            b["y"] = b["base"] + b["amp"] * math.sin(self.t * 3.0 + b["phase"])
            bx0, bx1, by0, by1 = b["x"] + 0.1, b["x"] + 0.9, b["y"] + 0.2, b["y"] + 0.8
            if hx1 > bx0 and hx0 < bx1 and hy1 > by0 and hy0 < by1:
                self.hurt("bat")

        # --- camera ---
        target = self.x + HW / 2 - VIEW_COLS / 2
        target = max(0.0, min(LEVEL_WIDTH - VIEW_COLS, target))
        self.cam += (target - self.cam) * min(1.0, dt * 8.0)

        if self.x + HW / 2 >= GOAL_X:
            self.won = True


# ==========================================
# PICTURES -> SCALED SPRITES
# ==========================================

_RAW = {}
_SCALED = {}


def _raw(name):
    if name not in _RAW:
        with Image.open(helpers.asset_path(name)) as opened:
            _RAW[name] = opened.convert("RGBA")
    return _RAW[name]


def _sprite(name, w_tiles, h_tiles, p, flip=False):
    """The picture scaled to (w_tiles x h_tiles) tiles of p pixels each."""
    key = (name, w_tiles, h_tiles, p, flip)
    if key not in _SCALED:
        size = (max(1, int(round(w_tiles * p))), max(1, int(round(h_tiles * p))))
        img = _raw(name).resize(size, helpers.LANCZOS)
        _SCALED[key] = ImageOps.mirror(img) if flip else img
    return _SCALED[key]


def _has(name):
    return os.path.isfile(helpers.asset_path(name))


def _make_view(cols, rows):
    """Everything that depends on the terminal size (pixel scale, terrain...)."""
    p = max(2, min(MAX_PIXEL, (cols - 2) // VIEW_COLS, (rows - 5) // (VIEW_ROWS // 2)))
    width, height = VIEW_COLS * p, VIEW_ROWS * p

    bg = _raw("riverland/bg_sky.png").resize((width, height), helpers.LANCZOS).convert("RGBA")

    terrain = Image.new("RGBA", (LEVEL_WIDTH * p, VIEW_ROWS * p), (0, 0, 0, 0))
    for tx in range(LEVEL_WIDTH):
        for ty in range(VIEW_TOP, VIEW_TOP + VIEW_ROWS):
            name = None
            if ty >= GROUND_Y:
                if in_gap(tx):
                    name = "riverland/water.png"
                else:
                    name = "riverland/ground_top.png" if ty == GROUND_Y else "riverland/ground_fill.png"
            elif any(a <= tx <= b and ty == r for a, b, r in PLATFORMS):
                name = "riverland/ledge.png"
            if name:
                tile = _sprite(name, 1, 1, p)
                terrain.paste(tile, (tx * p, (ty - VIEW_TOP) * p), tile)
    goal = _sprite("riverland/goal.png", 1, 3, p)
    terrain.paste(goal, (GOAL_X * p, (GROUND_Y - 3 - VIEW_TOP) * p), goal)

    return {"p": p, "w": width, "h": height, "bg": bg, "terrain": terrain}


def _compose(state, view):
    """Build the current frame as one Pillow image."""
    p, width, height = view["p"], view["w"], view["h"]
    canvas = view["bg"].copy()
    cam_px = int(round(state.cam * p))
    cam_px = max(0, min(LEVEL_WIDTH * p - width, cam_px))

    def put(img, x_tiles, y_tiles):
        px = int(round(x_tiles * p)) - cam_px
        py = int(round((y_tiles - VIEW_TOP) * p))
        if px + img.width <= 0 or px >= width:
            return
        canvas.paste(img, (px, py), img)

    coin = _sprite("riverland/coin.png", 1, 1, p)
    for cx, cy in state.coins:
        put(coin, cx, cy)
    for b in state.bats:
        put(_sprite("riverland/bat.png", 1, 1, p, flip=b["dir"] < 0), b["x"], b["y"])
    for c in state.crawlers:
        put(_sprite("riverland/crawler.png", 1, 1, p, flip=c["dir"] < 0), c["x"], GROUND_Y - 1)

    blink = state.invuln > 0 and int(state.t * 10) % 2 == 0
    if not blink:
        name = "riverland/hero.png"
        if not state.grounded and _has("riverland/hero_jump.png"):
            name = "riverland/hero_jump.png"
        hero = _sprite(name, 1, 2, p, flip=state.facing < 0)
        put(hero, state.x - (1 - HW) / 2, state.y + HH - 2.0)

    # terrain goes last so the hero sinks behind the river water
    terrain = view["terrain"].crop((cam_px, 0, cam_px + width, height))
    canvas.paste(terrain, (0, 0), terrain)
    return canvas


def _hud_lines(state):
    hearts = "♥ " * state.hearts if state.hearts else "-"
    got = state.total_coins - len(state.coins)
    pct = min(100, int(state.x / GOAL_X * 100))
    return [
        f"HEARTS {hearts.strip()}      COINS {got:02d}/{state.total_coins}      DISTANCE {pct:3d}%",
        "A/D or arrows: run   S: stop   W / SPACE / UP: jump   Q: leave",
        state.message if state.message_time > 0 else "",
    ]


def _draw(state, view, size, cache):
    """Draw the frame centered in the window; only rewrite lines that changed."""
    cols, rows = size
    lines = helpers.image_to_ansi(_compose(state, view))
    hud = _hud_lines(state)
    block_rows = len(lines) + 1 + len(hud)
    top = max(1, (rows - block_rows) // 2 + 1)
    left = max(1, (cols - view["w"]) // 2 + 1)

    out = []
    old = cache.get("lines")
    for i, line in enumerate(lines):
        if not old or i >= len(old) or old[i] != line:
            out.append(f"\033[{top + i};{left}H{line}\033[0m")
    hud_top = top + len(lines) + 1
    old_hud = cache.get("hud")
    for i, text in enumerate(hud):
        if not old_hud or old_hud[i] != text:
            col = max(1, (cols - len(text)) // 2 + 1)
            out.append(f"\033[{hud_top + i};1H\033[2K\033[{hud_top + i};{col}H{text}")
    cache["lines"], cache["hud"] = lines, hud

    sys.stdout.write("".join(out))
    sys.stdout.flush()


# ==========================================
# THE GAME LOOP
# ==========================================

def _run_level():
    state = RunState()
    size = None
    view = None
    cache = {}
    last = time.monotonic()

    helpers.clear()
    helpers.hide_cursor()
    try:
        with helpers.Keyboard() as kb:
            kb.flush()
            while True:
                frame_start = time.monotonic()
                jump = False
                while True:
                    key = kb.get(0)
                    if key is None:
                        break
                    if key in ("q", "ESC"):
                        return "quit"
                    if key in ("a", "LEFT"):
                        state.direction = -1
                    elif key in ("d", "RIGHT"):
                        state.direction = 1
                    elif key in ("s", "DOWN"):
                        state.direction = 0
                    elif key in ("w", " ", "UP", "ENTER"):
                        jump = True

                now = time.monotonic()
                dt = min(0.08, now - last)
                last = now
                state.update(dt, jump)
                if state.won:
                    return "win"

                current = helpers.terminal_size()
                if current != size:
                    size = current
                    view = _make_view(*size)
                    helpers.clear()
                    cache = {}
                _draw(state, view, size, cache)

                spare = 1.0 / FPS - (time.monotonic() - frame_start)
                if spare > 0:
                    time.sleep(spare)
    finally:
        helpers.show_cursor()


def play():
    """Play the Riverland Run. Returns 'win' or 'quit'."""
    missing = helpers.missing_assets(ASSETS)
    if missing:
        helpers.clear()
        lines = ["THE RIVERLAND RUN needs these pictures first:", ""]
        for name in missing:
            description, (w, h) = ASSETS[name]
            lines.append(f"{name}   ({w}x{h})")
        lines += ["", f"Put them in: {helpers.ASSET_DIR}", "", "Press any key to go back..."]
        helpers.center_text("\n".join(lines))
        helpers.wait_for_key()
        return "quit"

    helpers.clear()
    helpers.show_screen("riverland/intro.png", """
        THE RIVERLAND RUN
        Run and jump along the river valley to reach the beacon at the far end.
        A / D or arrows: run (S stops)     W / SPACE / UP: jump
        Stomp mossbacks from above. Dodge the dusk bats. Don't fall in the river!
        Press any key to begin...
    """)
    helpers.wait_for_key()

    result = _run_level()
    if result == "win":
        helpers.clear()
        helpers.show_screen("riverland/win.png", """
            RIVERLAND CLEARED!
            You reached the beacon at the end of the valley.
            Press any key to return to town...
        """)
        helpers.wait_for_key()
    helpers.clear()
    return result
