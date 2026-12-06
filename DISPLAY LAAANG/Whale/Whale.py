#!/usr/bin/env python3
"""
=== BABY WHALE TAMAGOTCHI ===
A terminal pet game. The whale is pixel art (modelled on the reference image)
drawn with half-block characters and 24-bit colour, floating in a light-blue
ocean with rising bubbles. No image files are needed - everything is drawn in code.

Needs:  pip install pillow
Best in a modern terminal (Windows Terminal, iTerm2, GNOME Terminal, VS Code...).
Set TAMA_COLOR=256 if your terminal doesn't support truecolor.

Controls: [F] Feed  [A] Play  [P] Pet  [S] Sleep  [X] Settings  [Q] Quit
          (in Settings: [G] saves a GIF of the whale's current mood)

Extras:   python whale.py --preview   ->  writes whale_preview.png with every mood
"""
import math
import os
import shutil
import sys
import time

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("This game needs Pillow:  pip install pillow")

try:
    import msvcrt  # Windows
    WINDOWS = True
except ImportError:
    WINDOWS = False
    import select
    import termios
    import tty

# =====================================================================
#  COLOURS / ANSI
# =====================================================================
CYAN = (125, 225, 255)
GREEN = (120, 245, 220)
YELLOW = (255, 220, 135)
RED = (255, 110, 110)
MAGENTA = (255, 120, 165)
WHITE = (240, 246, 255)
PANEL_BG = (22, 50, 92)
BUBBLE = (250, 254, 255)

OCEAN_TOP = (179, 236, 247)      # sampled from the reference background
OCEAN_BOTTOM = (136, 199, 226)

TRUECOLOR = (
    os.environ.get("TAMA_COLOR") != "256"
    and (os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit")
         or "WT_SESSION" in os.environ
         or os.environ.get("TERM_PROGRAM") in ("iTerm.app", "vscode", "WezTerm", "ghostty"))
)
if os.environ.get("TAMA_COLOR") == "24":
    TRUECOLOR = True

_CUBE = (0, 95, 135, 175, 215, 255)
_cache256 = {}


def to256(rgb):
    hit = _cache256.get(rgb)
    if hit is not None:
        return hit
    r, g, b = rgb

    def lv(v):
        return 0 if v < 48 else 1 if v < 115 else (v - 35) // 40
    ri, gi, bi = lv(r), lv(g), lv(b)
    cube = (_CUBE[ri], _CUBE[gi], _CUBE[bi])
    gray_i = min(23, max(0, round(((r + g + b) / 3 - 8) / 10)))
    gv = 8 + 10 * gray_i
    d_cube = sum((a - c) ** 2 for a, c in zip(rgb, cube))
    d_gray = sum((a - gv) ** 2 for a in rgb)
    idx = 16 + 36 * ri + 6 * gi + bi if d_cube <= d_gray else 232 + gray_i
    _cache256[rgb] = idx
    return idx


def fg_code(c):
    return f"\033[38;2;{c[0]};{c[1]};{c[2]}m" if TRUECOLOR else f"\033[38;5;{to256(c)}m"


def bg_code(c):
    return f"\033[48;2;{c[0]};{c[1]};{c[2]}m" if TRUECOLOR else f"\033[48;5;{to256(c)}m"


def ocean(t):
    """Vertical water gradient, t = 0 (surface) .. 1 (deep)."""
    return tuple(int(OCEAN_TOP[i] + (OCEAN_BOTTOM[i] - OCEAN_TOP[i]) * t) for i in range(3))


# =====================================================================
#  THE WHALE  (procedural pixel art, 46 x 38 px)
# =====================================================================
SW, SH = 46, 38

PAL = {
    "O": (56, 84, 123),     # outline + eyes
    "E": (49, 76, 112),
    "b": (171, 205, 219),   # body
    "l": (180, 212, 224),   # body, lit side
    "h": (194, 221, 229),   # highlight
    "p": (213, 229, 230),   # pale rim light
    "s": (158, 188, 207),   # body shadow
    "d": (138, 170, 196),   # deep shadow
    "f": (149, 181, 201),   # flipper
    "F": (181, 208, 222),   # flipper highlight
    "a": (163, 190, 206),   # waving flipper
    "t": (178, 215, 227),   # tail
    "u": (214, 229, 231),   # belly
    "U": (234, 245, 243),   # belly highlight
    "W": (246, 252, 250),   # eye shine
    "B": (238, 176, 192),   # blush
    "T": (232, 134, 156),   # tongue
    "R": (120, 205, 240),   # tear
    "H": (255, 120, 165),   # heart
    "G": (255, 200, 90),    # krill
    "g": (231, 148, 64),
    "z": (78, 110, 156),    # sleepy Z
}

HEART = ["01010", "11111", "01110", "00100"]
Z_BIG = ["####", "..##", ".##.", "####"]
Z_SMALL = ["###", ".#.", "###"]

# Per-frame body settings: (body y offset, tail sway, wave-arm drop, flipper flap)
PARAMS = {
    "happy":  [(1, 0, 0, 0), (1, 0, -1, 0), (2, 1, -2, 1), (2, 1, -1, 1)],
    "hungry": [(1, 0, 1, 0), (2, 0, 1, 0)],
    "sad":    [(2, 0, 2, 1), (2, 0, 2, 1), (2, 0, 2, 1)],
    "love":   [(1, 0, -2, 0), (0, 1, -1, 1), (1, 0, -2, 0)],
    "feed":   [(1, 0, 0, 0), (1, 0, -1, 0), (2, 0, 0, 1), (1, 0, -1, 0)],
    "play":   [(0, 0, -3, 0), (1, 1, 0, 1), (2, 0, -3, 0), (1, 1, 0, 1)],
    "sleep":  [(2, 0, 2, 1), (3, 0, 2, 1)],
}
MOODS = tuple(PARAMS)

# body: a slightly squared-off circle, like the reference
CX, CY, RX, RY, EXP = 20.5, 19.6, 15.4, 14.5, 2.5


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy or 1)))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def in_poly(px, py, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class Sprite:
    """A grid of palette keys. Each 'part' gets its own 1-px outline, like pixel art."""

    def __init__(self):
        self.g = [[None] * SW for _ in range(SH)]

    def put(self, x, y, key):
        if 0 <= x < SW and 0 <= y < SH:
            self.g[y][x] = key

    def part(self, inside, fill):
        cells = {(x, y) for y in range(SH) for x in range(SW)
                 if inside(x + .5, y + .5)}
        for x, y in cells:
            self.g[y][x] = fill(x, y)
        for x, y in cells:
            if any((x + dx, y + dy) not in cells
                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                self.g[y][x] = "O"
        return cells

    def bitmap(self, rows, x0, y0, key):
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                if v in "1#":
                    self.put(x0 + c, y0 + r, key)

    def image(self):
        im = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        px = im.load()
        for y in range(SH):
            for x in range(SW):
                k = self.g[y][x]
                if k:
                    px[x, y] = PAL[k] + (255,)
        return im


def build_pose(mood, f):
    oy, sway, wave, flap = PARAMS[mood][f % len(PARAMS[mood])]
    s = Sprite()

    def P(x, y, key):          # face pixels follow the body bob
        s.put(x, y + oy, key)

    # ---- tail: a little "Y" on a stem, sitting on top of the head ----
    def tail_in(px, py):
        py -= oy
        return (seg_dist(px, py, 20.5, 7.5, 20.5, 4.0) < 1.6
                or seg_dist(px, py, 20.5, 5.0, 16.2 - sway, 1.2) < 1.45
                or seg_dist(px, py, 20.5, 5.0, 24.8 + sway, 1.2) < 1.45)
    s.part(tail_in, lambda x, y: "t")

    # ---- body ----
    def body_in(px, py):
        return (abs((px - CX) / RX) ** EXP + abs((py - oy - CY) / RY) ** EXP) <= 1

    def body_fill(x, y):
        yy = y - oy
        d = ((x + .5 - CX) / RX) * .55 + ((yy + .5 - CY) / RY) * .85
        k = "b"
        if d < -.42:
            k = "l"
        elif d > .62:
            k = "s"
        if d > .95:
            k = "d"
        if (x - 15) ** 2 / 12 + (yy - 9) ** 2 / 2.6 < 1:
            k = "h"
        if (x - 11) ** 2 / 2.4 + (yy - 12) ** 2 / 1.2 < 1:
            k = "h"
        return k
    cells = s.part(body_in, body_fill)

    # pale rim light just inside the left outline
    for yy in range(14, 20):
        row = [x for (x, y) in cells if y == yy + oy]
        if row:
            s.put(min(row) + 1, yy + oy, "p")

    # belly patch
    def belly_in(px, py):
        return abs((px - CX) / 10.4) ** 3 + abs((py - oy - 29.4) / 4.2) ** 3 <= 1
    for x, y in cells:
        if s.g[y][x] != "O" and belly_in(x + .5, y + .5):
            hi = 25.7 < (y - oy) < 28 and abs(x + .5 - CX) < 5.5
            s.g[y][x] = "U" if hi else "u"

    # ---- lower flippers (in front of the body, own outline) ----
    left = [(4.5, 25), (0, 29 + flap), (0, 31 + flap), (1.2, 32.4), (8.6, 32.4), (9, 27)]
    right = [(41 - x, y) for x, y in left]
    s.part(lambda px, py: in_poly(px, py - oy, left),
           lambda x, y: "F" if (x - 0) + (y - oy - 25) <= 4 else "f")
    s.part(lambda px, py: in_poly(px, py - oy, right),
           lambda x, y: "F" if (40 - x) + (y - oy - 25) <= 4 else "f")

    # ---- the waving flipper on the right ----
    w = wave
    arm = [(34.5, 16), (37, 15.5 + w * .5), (38, 18 + w), (42, 17.2 + w),
           (45.2, 17.8 + w), (45.2, 20.2 + w), (43, 21.8 + w * .8),
           (38.5, 22.3 + w * .5), (37, 25), (34.5, 25)]
    s.part(lambda px, py: in_poly(px, py - oy, arm),
           lambda x, y: "F" if (y - oy) <= 18 + w and x > 38 else "a")

    # ---- face ----
    def eye_open(ex):
        for dy in range(5):
            for dx in range(5):
                if (dx in (0, 4)) and (dy in (0, 4)):
                    continue
                P(ex + dx, 19 + dy, "E")
        P(ex + 1, 20, "W")
        P(ex + 3, 22, "W")

    def eye_squint(ex):          # ^ ^
        for x, y in ((0, 22), (1, 21), (2, 20), (3, 21), (4, 22), (1, 22), (3, 22)):
            P(ex + x, y, "E")

    def eye_closed(ex):          # u u
        for x, y in ((0, 21), (1, 22), (2, 22), (3, 22), (4, 21)):
            P(ex + x, y, "E")

    def eye_blink(ex):
        for dx in range(5):
            P(ex + dx, 22, "E")

    def mouth(cells_):
        for x, y, k in cells_:
            P(x, y, k)

    for bx in (8, 29):           # blush
        for dy in (24, 25):
            for dx in range(4):
                P(bx + dx, dy, "B")

    smile = [(17, 23, "E"), (23, 23, "E")] + [(x, 24, "E") for x in range(18, 23)]
    frown = [(17, 24, "E"), (23, 24, "E")] + [(x, 23, "E") for x in range(18, 23)]
    flat = [(x, 24, "E") for x in range(18, 23)]
    tiny = [(x, 24, "E") for x in range(19, 22)]
    open_ = ([(x, 23, "E") for x in range(19, 22)] +
             [(19, 24, "E"), (20, 24, "T"), (21, 24, "E"), (20, 25, "E")])

    if mood == "sleep":
        eye_closed(10), eye_closed(26)
        mouth(tiny)
    elif mood == "love":
        eye_squint(10), eye_squint(26)
        mouth(smile)
    elif mood == "sad":
        eye_open(10), eye_open(26)
        for x, y in ((10, 18), (11, 18), (12, 17), (13, 17),
                     (30, 18), (29, 18), (28, 17), (27, 17)):
            P(x, y, "E")
        mouth(frown)
        t = f % 3
        for x in (12, 28):
            P(x, 24 + t, "R")
            P(x, 25 + t, "R")
    elif mood == "hungry":
        (eye_blink if f % 2 else eye_open)(10)
        (eye_blink if f % 2 else eye_open)(26)
        mouth(flat)
    elif mood == "feed":
        eye_open(10), eye_open(26)
        mouth(open_ if f in (2, 3) else smile)
    else:                        # happy, play
        eye_open(10), eye_open(26)
        mouth(smile)

    # ---- little extras around the whale ----
    if mood == "love":
        s.bitmap(HEART, 1 + f % 2, 10 - 3 * f, "H")
        s.bitmap(HEART, 38 - f % 2, 6 + 3 * ((f + 1) % 3) - 6 + 3, "H")
    elif mood == "feed" and f < 3:
        x, y = ((37, 3), (30, 9), (23, 19))[f]
        for dx, dy, k in ((0, 0, "G"), (1, 0, "G"), (0, 1, "g"), (1, 1, "g")):
            s.put(x + dx, y + dy, k)
    elif mood == "sleep":
        s.bitmap(Z_SMALL, 35, 11 - f, "z")
        s.bitmap(Z_BIG, 39, 4 - f, "z")
    return s.image()


class Whale:
    """Pre-built animation frames + a cache of terminal-sized copies."""

    def __init__(self):
        self.frames = {m: [build_pose(m, f) for f in range(len(PARAMS[m]))]
                       for m in MOODS}
        self._scaled = {}

    def scaled(self, mood, idx, ph):
        key = (mood, idx, ph)
        if key not in self._scaled:
            pw = round(SW * ph / SH)
            method = Image.NEAREST if ph >= SH else Image.BOX
            self._scaled[key] = self.frames[mood][idx].resize((pw, ph), method)
        return self._scaled[key]


# =====================================================================
#  SCREEN: per-row diffing so only changed rows are sent to the terminal
# =====================================================================
class Screen:
    def __init__(self):
        self.W = self.H = 0
        self.cells = []
        self.base = []
        self.prev = []

    def resize(self, W, H):
        self.W, self.H = W, H
        self.cells = [[(ocean(2 * y / (2 * H)), ocean((2 * y + 1) / (2 * H)))] * W
                      for y in range(H)]
        self.base = [self.row_string(y, None) for y in range(H)]
        self.prev = [None] * H
        sys.stdout.write("\033[0m\033[2J")

    def row_string(self, y, over):
        out = []
        cur_fg = cur_bg = None
        row = self.cells[y]
        for x in range(self.W):
            cell = over.get(x) if over else None
            if cell is None:
                fg, bg = row[x]
                ch = "▀"
            else:
                ch, fg, bg = cell
            if bg != cur_bg:
                out.append(bg_code(bg))
                cur_bg = bg
            if fg != cur_fg and ch != " ":
                out.append(fg_code(fg))
                cur_fg = fg
            out.append(ch)
        out.append("\033[0m")
        return "".join(out)

    def flush(self, canvas):
        buf = []
        for y in range(self.H):
            s = (self.row_string(y, canvas.over[y])
                 if y in canvas.over else self.base[y])
            if s != self.prev[y]:
                self.prev[y] = s
                buf.append(f"\033[{y + 1};1H{s}")
        if buf:
            sys.stdout.write("".join(buf))
            sys.stdout.flush()


class Canvas:
    """One frame of sprites/text/panels drawn on top of the ocean."""

    def __init__(self, screen):
        self.scr = screen
        self.over = {}

    def put(self, x, y, ch, fg, bg=None):
        if not (0 <= x < self.scr.W and 0 <= y < self.scr.H):
            return
        if bg is None:   # keep the water colour underneath
            top, bot = self.scr.cells[y][x]
            bg = tuple((a + b) // 2 for a, b in zip(top, bot))
        self.over.setdefault(y, {})[x] = (ch, fg, bg)

    def text(self, x, y, s, fg, bg=None):
        for i, ch in enumerate(s):
            self.put(x + i, y, ch, fg, bg)

    def panel(self, x, y, w, h, lines, border=CYAN):
        w = min(w, self.scr.W - x)
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                top, bot = yy == y, yy == y + h - 1
                left, right = xx == x, xx == x + w - 1
                if top and left:
                    ch = "╔"
                elif top and right:
                    ch = "╗"
                elif bot and left:
                    ch = "╚"
                elif bot and right:
                    ch = "╝"
                elif top or bot:
                    ch = "═"
                elif left or right:
                    ch = "║"
                else:
                    ch = " "
                self.put(xx, yy, ch, border, PANEL_BG)
        row0 = y + 1 + max(0, (h - 2 - len(lines)) // 2)
        for i, line in enumerate(lines):
            segs = [(line, WHITE)] if isinstance(line, str) else line
            total = sum(len(t) for t, _ in segs)
            cx = x + max(1, (w - total) // 2)
            for t, col in segs:
                self.text(cx, row0 + i, t, col, PANEL_BG)
                cx += len(t)


def draw_sprite(cv, spr, cw, ch, x0, y0):
    """Blit an RGBA image with half-blocks: 1 cell = 1 px wide x 2 px tall."""
    px = spr.load()
    scr = cv.scr

    def get(cx, py):
        if 0 <= py < ch:
            r, g, b, a = px[cx, py]
            if a >= 110:
                return (r, g, b)
        return None

    for cy in range((ch + 1) // 2):
        Y = y0 + cy
        if not (0 <= Y < scr.H):
            continue
        for cx in range(cw):
            X = x0 + cx
            if not (0 <= X < scr.W):
                continue
            t, b = get(cx, 2 * cy), get(cx, 2 * cy + 1)
            if t is None and b is None:
                continue
            bt, bb = scr.cells[Y][X]
            if t and b:
                cv.put(X, Y, "▀", t, b)
            elif t:
                cv.put(X, Y, "▀", t, bb)
            else:
                cv.put(X, Y, "▄", b, bt)


RATES = {"happy": 2, "hungry": 1.5, "sad": 3, "love": 5, "feed": 3,
         "play": 5, "sleep": 1.2}


def draw_whale(cv, whale, mood, now, top, bottom):
    seq = whale.frames[mood]
    idx = int(now * RATES[mood]) % len(seq)
    rows = max(8, bottom - top)
    ph = 2 * SH if rows * 2 >= 2 * SH else SH if rows * 2 >= SH else max(16, rows * 2)
    ph -= ph % 2
    spr = whale.scaled(mood, idx, ph)
    pw = spr.width
    dx = int(math.sin(now * 2.5) * 3) if mood == "play" else 0
    y0 = top + max(0, (rows - (ph + 1) // 2) // 2)
    draw_sprite(cv, spr, pw, ph, (cv.scr.W - pw) // 2 + dx, y0)


def draw_bubbles(cv, now):
    W, H = cv.scr.W, cv.scr.H
    for i in range(max(6, W // 8)):
        x = (i * 37 + 11) % W
        speed = 0.9 + (i % 4) * 0.4
        y = H - 1 - int((now * speed + i * 5.3) % (H + 2))
        cv.put(x, y, "°oO"[i % 3], BUBBLE)


# =====================================================================
#  GIFS
# =====================================================================
def make_gif(whale, mood, filename, title):
    scale = 5
    w, h = 360, SH * scale + 56
    font = ImageFont.load_default()
    bg = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(bg)
    for y in range(h):
        d.line((0, y, w, y), fill=ocean(y / h) + (255,))
    frames = []
    for i, pose in enumerate(whale.frames[mood]):
        img = bg.copy()
        dr = ImageDraw.Draw(img)
        dr.text((w // 2 - 3 * len(title), 14), title, fill=PANEL_BG, font=font)
        spr = pose.resize((SW * scale, SH * scale), Image.NEAREST)
        img.alpha_composite(spr, ((w - SW * scale) // 2, 40))
        frames.append(img.convert("RGB"))
    frames[0].save(filename, save_all=True, append_images=frames[1:],
                   duration=300, loop=0)


def make_preview(whale, filename="whale_preview.png"):
    scale, cols = 5, 4
    rows = -(-len(MOODS) // cols)
    cw, ch = SW * scale + 20, SH * scale + 36
    img = Image.new("RGBA", (cw * cols, ch * rows))
    d = ImageDraw.Draw(img)
    for y in range(img.height):
        d.line((0, y, img.width, y), fill=ocean(y / img.height) + (255,))
    font = ImageFont.load_default()
    for n, mood in enumerate(MOODS):
        x, y = (n % cols) * cw, (n // cols) * ch
        spr = whale.frames[mood][0].resize((SW * scale, SH * scale), Image.NEAREST)
        img.alpha_composite(spr, (x + 10, y + 26))
        d.text((x + 12, y + 8), mood.upper(), fill=PANEL_BG, font=font)
    img.convert("RGB").save(filename)
    return filename


# =====================================================================
#  INPUT (cross-platform, non-blocking)
# =====================================================================
class Keyboard:
    def __enter__(self):
        if not WINDOWS:
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        return self

    def __exit__(self, *exc):
        if not WINDOWS:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    def get(self):
        if WINDOWS:
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\x00", "\xe0"):  # arrow / function key prefix
                    msvcrt.getwch()
                    return ""
                return ch.lower()
            return ""
        if select.select([self.fd], [], [], 0)[0]:
            data = os.read(self.fd, 32)
            if data.startswith(b"\x1b"):  # escape sequence (arrows etc.)
                return ""
            return data[:1].decode("utf-8", "ignore").lower()
        return ""


# =====================================================================
#  GAME
# =====================================================================
GAME_DURATION = 600      # survive 10 minutes
TICK = 2.0               # seconds between hunger ticks
MAX_HEARTS = 3


class Game:
    def __init__(self):
        now = time.time()
        self.start = self.last_tick = now
        self.hunger = 25
        self.joy = 70
        self.hearts = MAX_HEARTS
        self.starving_since = None
        self.status = "Your baby whale is happy to see you!"
        self.action = "idle"
        self.action_end = 0.0
        self.sleeping = False
        self.settings_open = False
        self.over = False
        self.won = False

    def remaining(self, now):
        return max(0, GAME_DURATION - int(now - self.start))

    def pose(self, now):
        if self.sleeping:
            return "sleep"
        if now < self.action_end and self.action in ("feed", "play", "love"):
            return self.action
        if self.hunger >= 75 or self.joy < 15:
            return "sad"
        if self.hunger >= 40:
            return "hungry"
        return "happy"

    def mood_text(self, now):
        pose = self.pose(now)
        if pose == "sad":
            return "SAD & STARVING" if self.hunger >= 75 else "LONELY"
        return {"sleep": "SLEEPING", "love": "LOVED <3", "feed": "EATING!",
                "play": "PLAYING!", "hungry": "HUNGRY", "happy": "HAPPY"}[pose]

    def tick(self, now):
        if now - self.last_tick >= TICK:
            self.last_tick = now
            self.hunger = min(100, self.hunger + (5 if self.sleeping else 10))
            self.joy = max(0, self.joy - (0.75 if self.sleeping else 1.5))
        # starving for too long costs a heart
        if self.hunger >= 100:
            if self.starving_since is None:
                self.starving_since = now
            elif now - self.starving_since >= 8:
                self.hearts -= 1
                self.starving_since = now
                self.hunger = 85
                self.status = "Your whale is starving! You lost a heart."
                if self.hearts <= 0:
                    self.over, self.won = True, False
                    self.status = "Your baby whale swam away..."
        else:
            self.starving_since = None
        if self.remaining(now) <= 0 and not self.over:
            self.over, self.won = True, True
            self.status = "You raised your baby whale!"


def handle_key(g, whale, key, now):
    if key == "f":
        g.sleeping = False
        if g.hunger == 0:
            g.status = "Your baby whale is already completely full!"
        else:
            g.hunger = max(0, g.hunger - 25)
            g.joy = min(100, g.joy + 5)
            g.action, g.action_end = "feed", now + 2.4
            g.status = "Yum! You fed your baby whale."
    elif key == "a":
        g.sleeping = False
        if g.hunger >= 75:
            g.status = "Too hungry to play! Feed me first."
        else:
            g.hunger = min(100, g.hunger + 5)
            g.joy = min(100, g.joy + 15)
            g.action, g.action_end = "play", now + 3.0
            g.status = "Your baby whale is swimming around!"
    elif key == "p":
        g.sleeping = False
        if g.hunger >= 75:
            g.status = "Too hungry for cuddles! Feed me first."
        else:
            g.joy = min(100, g.joy + 25)
            if g.hearts < MAX_HEARTS:
                g.hearts += 1
            g.action, g.action_end = "love", now + 2.5
            g.status = "Your baby whale loves you!"
    elif key == "s":
        g.sleeping = not g.sleeping
        g.status = ("Your baby whale is napping. Zzz..." if g.sleeping
                    else "Your baby whale woke up!")
    elif key == "x":
        g.settings_open = not g.settings_open
        g.status = "Settings opened." if g.settings_open else "Settings closed."
    elif key == "g" and g.settings_open:
        mood = g.pose(now)
        try:
            name = f"whale_{mood}.gif"
            make_gif(whale, mood, name, f"BABY WHALE - {g.mood_text(now)}")
            g.status = f"Saved '{name}'!"
        except Exception:
            g.status = "Could not save the GIF."


# =====================================================================
#  SCREEN LAYOUT
# =====================================================================
MIN_W, MIN_H = 72, 28


def meter(value, length=8):
    n = round(value * length / 100)
    return "[" + "█" * n + "·" * (length - n) + "]"


def level_colour(v):
    return GREEN if v >= 60 else YELLOW if v >= 25 else RED


def compose(scr, g, whale, now):
    cv = Canvas(scr)
    W, H = scr.W, scr.H
    draw_bubbles(cv, now)

    title = "~ BABY WHALE TAMAGOTCHI ~"
    tw = len(title) + 6
    cv.panel((W - tw) // 2, 0, tw, 3, [[(title, CYAN)]])

    if g.over:
        if g.won:
            lines = [[("*** YOU DID IT! ***", GREEN)], "",
                     [("Your baby whale grew up happy", WHITE)],
                     [("and healthy. Great parenting!", WHITE)], "",
                     [("[Q]", CYAN), (" Quit Game", WHITE)]]
            border = GREEN
        else:
            lines = [[("!!! GAME OVER !!!", RED)], "",
                     [("YOUR BABY WHALE SWAM AWAY!", RED)],
                     [("You didn't take care of it.", YELLOW)], "",
                     [("[Q]", CYAN), (" Quit Game", WHITE)]]
            border = RED
        w, h = 40, len(lines) + 2
        cv.panel((W - w) // 2, max(4, (H - h) // 2), w, h, lines, border=border)
        return cv

    pose = g.pose(now)
    draw_whale(cv, whale, pose, now, 6, H - 8)

    # --- status strip: hearts, food, mood, time left ---
    full = 100 - g.hunger
    mm, ss = divmod(g.remaining(now), 60)
    hearts = " ".join("♥" if i < g.hearts else "♡" for i in range(MAX_HEARTS))
    segs = [("HEARTS ", CYAN), (hearts, MAGENTA),
            ("   FOOD ", CYAN), (meter(full), level_colour(full)),
            ("   MOOD ", CYAN), (meter(g.joy), level_colour(g.joy)),
            ("   ", WHITE), (f"{mm:02d}:{ss:02d}", RED if g.remaining(now) <= 60 else WHITE)]
    sw = sum(len(t) for t, _ in segs) + 4
    cv.panel((W - sw) // 2, 3, sw, 3, [segs])

    # --- bottom HUD: log + controls ---
    ctrl_text = "[F] Feed   [A] Play   [P] Pet   [S] Sleep   [X] Settings   [Q] Quit"
    ctrl_w = min(W - 2, max(int(W * 0.8), len(ctrl_text) + 4))
    controls = []
    for part in ctrl_text.split("   "):
        controls.append((part[:3], CYAN))
        controls.append((part[3:] + "   ", WHITE))
    controls[-1] = (controls[-1][0].rstrip(), WHITE)
    cv.panel((W - ctrl_w) // 2, H - 4, ctrl_w, 3, [controls])

    log = f"[{g.mood_text(now)}] {g.status}"
    log_w = min(W - 2, max(int(W * 0.6), len(log) + 4))
    cv.panel((W - log_w) // 2, H - 7, log_w, 3, [[(log[:log_w - 4], WHITE)]])

    if g.settings_open:
        settings = [[("SETTINGS", CYAN)],
                    [("F Feed  A Play  P Pet", WHITE)],
                    [("S Sleep  G Save mood GIF", WHITE)],
                    [("X Close  Q Quit", WHITE)]]
        cv.panel(W - 29, 7, 27, 6, settings, border=GREEN)
    return cv


def main():
    whale = Whale()
    g = Game()

    if WINDOWS:
        os.system("")  # enables ANSI escape handling in the Windows console
    scr = Screen()
    out = sys.stdout
    out.write("\033[?1049h\033[?25l\033[?7l")   # alt screen, hide cursor, no wrap
    size = None
    try:
        with Keyboard() as kb:
            while True:
                now = time.time()
                cols, rows = shutil.get_terminal_size((100, 36))
                if (cols, rows) != size:
                    size = (cols, rows)
                    if cols >= MIN_W and rows >= MIN_H:
                        scr.resize(cols, rows)
                    else:
                        out.write("\033[0m\033[2J")

                key = kb.get()
                if key == "q":
                    break

                if cols < MIN_W or rows < MIN_H:
                    msg = f"Window too small ({MIN_W}x{MIN_H} needed). Resize or press Q."
                    out.write(f"\033[{rows // 2};1H\033[2K\033[91m{msg[:cols]}\033[0m")
                    out.flush()
                    time.sleep(0.1)
                    continue

                if not g.over:
                    g.tick(now)
                    if key and not g.over:
                        handle_key(g, whale, key, now)

                scr.flush(compose(scr, g, whale, now))
                time.sleep(0.05)
    finally:
        out.write("\033[0m\033[?7h\033[?25h\033[?1049l")
        out.flush()


if __name__ == "__main__":
    if "--preview" in sys.argv:
        print("Saved", make_preview(Whale()))
        sys.exit()
    try:
        main()
    except KeyboardInterrupt:
        pass