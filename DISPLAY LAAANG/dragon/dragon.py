#!/usr/bin/env python3
"""
=== TERMINAL TAMAGOTCHI ===
Terminal-only pet game. The dungeon room artwork is drawn right in
the terminal using half-block characters (▀) and 24-bit colour.

Needs:  pip install pillow
Keep tamagotchi_bg.png in the same folder as this script.
Best in a modern terminal (Windows Terminal, iTerm2, GNOME Terminal, VS Code...).
Set TAMA_COLOR=256 if your terminal doesn't support truecolor.

Controls: [F] Feed   [P] Pet & Love   [X] Settings   [G] Save Mood GIF (in Settings)   [Q] Quit
Extras:   python pet.py --preview  ->  writes dragon_preview.png with every pose
"""
import os
import sys
import time
import shutil

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter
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

PET_RUNAWAY = [
    r"      /\_/\ ",
    r"     ( T.T )",
    r"      > ^ < ",
    r"     /|   |\ ",
    r"    / |   | \ ",
    r"      |   |   ",
    r"     _|   |_  ",
    r"   BYE BYE... "
]

PET_HAPPY = [
    r"      /\_/\           /\_/\      ",
    r"     / 0.0 \_________/ 0.0 \     ",
    r"    /                       \    ",
    r"   |      ^           ^      |   ",
    r"   |     ( ^   ___   ^ )     |   ",
    r"   |          \___/          |   ",
    r"    \                       /    ",
    r"     \____/           \____/     "
]

PET_NEUTRAL = [
    r"      /\_/\           /\_/\      ",
    r"     / 0.0 \_________/ 0.0 \     ",
    r"    /                       \    ",
    r"   |      o           o      |   ",
    r"   |     ( o   ___   o )     |   ",
    r"   |          -----          |   ",
    r"    \                       /    ",
    r"     \____/           \____/     "
]

# Multi-frame crying animation when hunger >= 75
PET_SAD_FRAMES = [
    [
        r"      /\_/\           /\_/\      ",
        r"     / . . \_________/ . . \     ",
        r"    /                       \    ",
        r"   |      T           T      |   ",
        r"   |     ( T   ___   T )     |   ",
        r"   |          /   \          |   ",
        r"    \                       /    ",
        r"     \____/           \____/     "
    ],
    [
        r"       ___             ___       ",
        r"     / . . \_________/ . . \     ",
        r"    /                       \    ",
        r"   |      T           T      |   ",
        r"   |     ( ;   ___   ; )     |   ",
        r"   |      '   /~~~\   '      |   ",
        r"    \                       /    ",
        r"     \____/           \____/     "
    ],
    [
        r"       ___             ___       ",
        r"     / . . \_________/ . . \     ",
        r"    /                       \    ",
        r"   |      T           T      |   ",
        r"   |     ( T   ___   T )     |   ",
        r"   |      |   /   \   |      |   ",
        r"    \     .           .     /    ",
        r"     \____/           \____/     "
    ]
]

# Multi-frame animation when petting
PET_LOVE_FRAMES = [
    [
        r"  ♥   /\_/\           /\_/\   ♥  ",
        r"     / 0.0 \_________/ 0.0 \     ",
        r"    /                       \    ",
        r"   |      ^           ^      |   ",
        r"   |     ( >   ___   < )     |   ",
        r"   |          \___/          |   ",
        r"    \                       /    ",
        r"     \____/           \____/     "
    ],
    [
        r" ♥ ♥  /\_/\           /\_/\  ♥ ♥ ",
        r"     / 0.0 \_________/ 0.0 \     ",
        r"    /                       \    ",
        r"   |      *           *      |   ",
        r"   |     ( ^   www   ^ )     |   ",
        r"   |          \___/          |   ",
        r"    \                       /    ",
        r"    \____/             \____/    "
    ],
    [
        r"♥   ♥ /\_/\           /\_/\ ♥   ♥",
        r"     / 0.0 \_________/ 0.0 \     ",
        r"    /                       \    ",
        r"   |      ^           ^      |   ",
        r"   |     ( ^   ___   ^ )     |   ",
        r"   |          \___/          |   ",
        r"    \                       /    ",
        r"     \____/           \____/     "
    ]
]


def create_pet_gif(frame_list, filename="dragon_mood.gif", title="TAMAGOTCHI", color=(120, 255, 160), accent=None):
    """Generates an animated .gif file from any list of ASCII frames."""
    frames = []
    bg_color = (24, 24, 36)
    font = ImageFont.load_default()

    # If a single static pose is passed, wrap it in a 2-frame subtle bounce
    if isinstance(frame_list[0], str):
        frame_list = [frame_list, frame_list]

    for idx, frame_lines in enumerate(frame_list):
        img = Image.new("RGB", (360, 240), color=bg_color)
        draw = ImageDraw.Draw(img)

        draw.text((115, 15), title, fill=(100, 220, 255), font=font)

        if accent == "hearts":
            heart_y = 40 - (idx * 6)
            draw.text((55, heart_y), "<3  <3", fill=(255, 105, 180), font=font)
            draw.text((265, heart_y - 4), "<3  <3",
                      fill=(255, 105, 180), font=font)
        elif accent == "tears":
            tear_y = 40 + (idx * 6)
            draw.text((65, tear_y), "T_T", fill=(100, 180, 255), font=font)
            draw.text((275, tear_y), "T_T", fill=(100, 180, 255), font=font)

        y_pos = 65 + (idx % 2) * 2
        for line in frame_lines:
            clean_line = line.replace("♥", " ")
            draw.text((75, y_pos), clean_line, fill=color, font=font)
            y_pos += 18

        frames.append(img)

    frames[0].save(
        filename,
        save_all=True,
        append_images=frames[1:],
        duration=300,
        loop=0
    )


# =====================================================================
#  BACKGROUND IMAGE  ->  terminal cells
# =====================================================================
BG_FILE = "Empty Tamagotchi Dungeon Room.png"
REF_W, REF_H = 1536, 1024

# Remove the reference HUD and redraw it from live game state.
BAKED_UI = [
    (100, 15, 1225, 122),     # title and hearts
    (1230, 15, 1520, 145),    # timer
    (490, 128, 1360, 208),    # hunger and mood meters
    (55, 830, 1485, 995),     # action buttons
]


def find_background():
    here = os.path.dirname(os.path.abspath(__file__))
    # Accept a copy beside the script, the current working directory, or the
    # matching Downloads location supplied with this project.
    candidates = (
        os.path.join(here, BG_FILE),
        os.path.join(os.getcwd(), BG_FILE),
        os.path.join(os.path.expanduser("~"),
                     "Documents", "Downloads", BG_FILE),
    )
    for path in dict.fromkeys(candidates):
        if os.path.isfile(path):
            return path
    return None


def clean_background(img):
    """Erase the painted-in HUD by fading the pixels above each box into the pixels below it."""
    img = img.convert("RGB")
    sx, sy = img.width / REF_W, img.height / REF_H
    grad = Image.linear_gradient("L")  # black (top) -> white (bottom)
    for (x0, y0, x1, y1) in BAKED_UI:
        x0, x1 = max(0, int(x0 * sx) - 4), min(img.width, int(x1 * sx) + 4)
        y0, y1 = max(0, int(y0 * sy) - 4), min(img.height, int(y1 * sy) + 4)
        w, h = x1 - x0, y1 - y0

        def strip(ya, yb):
            s = img.crop((x0, ya, x1, yb)).resize((w, 1), Image.BOX)
            s = s.resize((max(1, w // 14), 1),
                         Image.BOX).resize((w, 1), Image.BILINEAR)
            return s.resize((w, h), Image.NEAREST)

        top = strip(max(0, y0 - 5), max(1, y0)) if y0 > 0 else None
        bottom = strip(min(img.height - 1, y1), min(img.height, y1 + 5))
        top = top or bottom
        patch = Image.composite(bottom, top, grad.resize((w, h)))
        patch = patch.filter(ImageFilter.GaussianBlur(5))
        img.paste(patch, (x0, y0))
    return img


def fallback_background(W, H):
    """Plain night-purple gradient used if the PNG can't be found."""
    cells = []
    for y in range(H):
        t0, t1 = (2 * y) / (2 * H), (2 * y + 1) / (2 * H)
        def c(t): return (int(20 + 30 * t), int(14 + 14 * t), int(48 + 40 * t))
        cells.append([(c(t0), c(t1))] * W)
    return cells


# =====================================================================
#  COLOURS / ANSI
# =====================================================================
CYAN = (90, 240, 255)
GREEN = (120, 255, 140)
TEAL = (67, 235, 221)
YELLOW = (255, 220, 100)
RED = (255, 100, 100)
MAGENTA = (255, 105, 180)
WHITE = (240, 240, 255)
GREY = (150, 150, 180)
PANEL_BG = (6, 6, 20)
SILHOUETTE = (5, 5, 18)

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
    def lv(v): return 0 if v < 48 else 1 if v < 115 else (v - 35) // 40
    ri, gi, bi = lv(r), lv(g), lv(b)
    cube_rgb = (_CUBE[ri], _CUBE[gi], _CUBE[bi])
    gray_i = min(23, max(0, round(((r + g + b) / 3 - 8) / 10)))
    gv = 8 + 10 * gray_i
    d_cube = sum((a - c) ** 2 for a, c in zip(rgb, cube_rgb))
    d_gray = sum((a - gv) ** 2 for a in rgb)
    idx = 16 + 36 * ri + 6 * gi + bi if d_cube <= d_gray else 232 + gray_i
    _cache256[rgb] = idx
    return idx


def fg_code(c):
    return f"\033[38;2;{c[0]};{c[1]};{c[2]}m" if TRUECOLOR else f"\033[38;5;{to256(c)}m"


def bg_code(c):
    return f"\033[48;2;{c[0]};{c[1]};{c[2]}m" if TRUECOLOR else f"\033[48;5;{to256(c)}m"


def darken(a, b, k=0.35):
    return (int((a[0] + b[0]) / 2 * k), int((a[1] + b[1]) / 2 * k), int((a[2] + b[2]) / 2 * k))


# =====================================================================
#  SCREEN: cached background + per-row diffing (only changed rows are sent)
# =====================================================================
class Screen:
    def __init__(self, bg_image):
        self.bg_image = bg_image
        self.W = self.H = 0
        self.cells = []
        self.base_rows = []
        self.prev = []

    def resize(self, W, H):
        self.W, self.H = W, H
        if self.bg_image is not None:
            small = self.bg_image.resize((W, H * 2), Image.LANCZOS)
            px = small.load()
            self.cells = [[(px[x, 2 * y], px[x, 2 * y + 1])
                           for x in range(W)] for y in range(H)]
        else:
            self.cells = fallback_background(W, H)
        self.base_rows = [self.row_string(y, None) for y in range(H)]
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
            s = self.row_string(
                y, canvas.over[y]) if y in canvas.over else self.base_rows[y]
            if s != self.prev[y]:
                self.prev[y] = s
                buf.append(f"\033[{y + 1};1H{s}")
        if buf:
            sys.stdout.write("".join(buf))
            sys.stdout.flush()


class Canvas:
    """One frame's worth of text/panels drawn on top of the background."""

    def __init__(self, screen):
        self.scr = screen
        self.over = {}

    def put(self, x, y, ch, fg, bg=None):
        if not (0 <= x < self.scr.W and 0 <= y < self.scr.H):
            return
        if bg is None:  # transparent: tint of the background underneath
            top, bot = self.scr.cells[y][x]
            bg = darken(top, bot, 0.45)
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
        inner_h = h - 2
        row0 = y + 1 + max(0, (inner_h - len(lines)) // 2)
        for i, line in enumerate(lines):
            segs = [(line, WHITE)] if isinstance(line, str) else line
            total = sum(len(t) for t, _ in segs)
            cx = x + max(1, (w - total) // 2)
            for t, col in segs:
                self.text(cx, row0 + i, t, col, PANEL_BG)
                cx += len(t)


def draw_art(cv, art, color, top_y):
    """Pet sprite: neon outline on a dark silhouette, like the mockup's cat."""
    W = cv.scr.W
    block_w = max(len(l) for l in art)
    x0 = (W - block_w) // 2
    for i, line in enumerate(art):
        body = [j for j, ch in enumerate(line) if ch not in " ♥"]
        first, last = (body[0], body[-1]) if body else (0, -1)
        for j, ch in enumerate(line):
            if ch == " " and not (i > 0 and first < j < last):
                continue
            if ch == "♥":
                cv.put(x0 + j, top_y + i, ch, MAGENTA)
            else:
                cv.put(x0 + j, top_y + i, ch, color, SILHOUETTE)


def draw_dragon_reaction(cv, action, now, top_y):
    """Draw small terminal animation frames around the baby dragon in the scene."""
    center = cv.scr.W // 2
    phase = int(now * 4) % 3
    if action == "love":
        frames = [
            [("<3", -16, -1), ("<3", 12, 0)],
            [("<3", -19, -3), ("<3", 15, -2), ("*", 0, -5)],
            [("<3", -13, -4), ("<3", 9, -5)],
        ]
        for label, dx, dy in frames[phase]:
            cv.text(center + dx, top_y + dy, label, MAGENTA)
    elif action == "feed":
        frames = [
            [("*  FOOD  *", -5, -5)],
            [("*  YUM!  *", -5, -6), ("+", -12, -2)],
            [("*  NOM!  *", -5, -5), ("+", 12, -1)],
        ]
        for label, dx, dy in frames[phase]:
            cv.text(center + dx, top_y + dy, label, YELLOW)
    elif action == "sad":
        drop = phase
        cv.text(center - 13, top_y - 1 + drop, "T", CYAN)
        cv.text(center + 12, top_y - 2 + drop, "T", CYAN)
        if phase == 2:
            cv.text(center - 14, top_y + 2, "v", CYAN)
            cv.text(center + 13, top_y + 1, "v", CYAN)


# =====================================================================
#  PIXEL-ART CAT  (cut out of the room image, redrawn per mood)
# =====================================================================
# where the painted cat sits on the 1536x1024 mockup
CAT_BOX = (605, 372, 930, 668)
CAT_W, CAT_H = 325, 296
# padding around the cat (room for floating hearts)
OX, OY, PAD_R, PAD_B = 50, 70, 50, 6
HEART_PIXELS = ["0110110", "1111111",
                "1111111", "0111110", "0011100", "0001000"]
SPRITE_KINDS = ("happy", "love", "hungry", "sad")


def _heart(d, x, y, u=6, col=(255, 105, 180, 255)):
    for r, row in enumerate(HEART_PIXELS):
        for c, v in enumerate(row):
            if v == "1":
                d.rectangle((x + c * u, y + r * u, x + c * u +
                            u - 1, y + r * u + u - 1), fill=col)


def _extract_cat(img):
    """Cut the neon cat out of the mockup -> RGBA with a dark halo and transparent surroundings."""
    sx, sy = img.width / REF_W, img.height / REF_H
    box = (int(CAT_BOX[0] * sx), int(CAT_BOX[1] * sy),
           int(CAT_BOX[2] * sx), int(CAT_BOX[3] * sy))
    crop = img.convert("RGB").crop(box).resize((CAT_W, CAT_H), Image.LANCZOS)
    r, g, b = crop.split()
    def on(ch, lo): return ch.point(lambda v: 255 if v > lo else 0)
    outline = ImageChops.multiply(
        ImageChops.multiply(on(g, 185), on(r, 120)), on(b, 150))
    closed = outline.filter(ImageFilter.MaxFilter(
        11))           # close gaps in the outline
    filled = closed.copy()
    # paint the outside
    ImageDraw.floodfill(filled, (0, 0), 128)
    inside = filled.point(lambda v: 0 if v == 128 else 255).filter(
        ImageFilter.MinFilter(11))
    inside = ImageChops.lighter(inside, outline)
    thick = ImageChops.multiply(outline.filter(
        ImageFilter.MaxFilter(5)), inside)  # bolder lines
    crop.paste((211, 250, 178), mask=thick)
    halo = inside.filter(ImageFilter.MaxFilter(15))

    canvas = Image.new("RGBA", (CAT_W + OX + PAD_R,
                       CAT_H + OY + PAD_B), (0, 0, 0, 0))
    canvas.paste(Image.new("RGBA", (CAT_W, CAT_H),
                 (2, 5, 28, 255)), (OX, OY), halo)
    canvas.paste(crop.convert("RGBA"), (OX, OY), inside)
    return canvas


def _tint(base, kind):
    r, g, b, a = base.split()
    if kind == "hungry":   # green -> warm yellow
        nr, ng, nb = g, g.point(lambda v: int(
            v * .88)), b.point(lambda v: int(v * .55))
    else:                  # green -> soft red
        nr, ng, nb = g, r.point(lambda v: int(
            v * .5)), b.point(lambda v: int(v * .6))
    mask = ImageChops.multiply(g.point(lambda v: 255 if v > 120 else 0),
                               ImageChops.subtract(g, b, 1, 20).point(lambda v: 255 if v > 0 else 0))
    out = base.copy()
    out.paste(Image.merge("RGBA", (nr, ng, nb, a)), mask=mask)
    return out


class SpriteSet:
    def __init__(self, bg_img):
        base = _extract_cat(bg_img)
        self.size = base.size
        self._scaled = {}
        self.frames = {k: self._variants(base, k) for k in SPRITE_KINDS}

    def _variants(self, base, kind):
        def R(x0, y0, x1, y1): return (x0 + OX, y0 + OY, x1 + OX, y1 + OY)
        INT = (1, 16, 50, 255)
        if kind == "happy":
            return [base.copy(), base.copy()]
        if kind == "love":
            frames = []
            for t in range(3):
                im = base.copy()
                d = ImageDraw.Draw(im)
                for i, x in enumerate((46, 190, 336)):
                    _heart(d, x, 34 - 12 * ((t + i) % 3))
                frames.append(im)
            return frames
        ol = (255, 225, 120, 255) if kind == "hungry" else (255, 120, 120, 255)
        tinted = _tint(base, kind)
        frames = []
        for t in range(2 if kind == "hungry" else 3):
            im = tinted.copy()
            d = ImageDraw.Draw(im)
            for box in ((66, 80, 134, 124), (158, 80, 222, 124), (116, 112, 174, 144)):
                # wipe the happy face
                d.rectangle(R(*box), fill=INT)
            if kind == "hungry" and t == 1:                        # blink
                d.rectangle(R(88, 100, 114, 107), fill=ol)
                d.rectangle(R(176, 100, 202, 107), fill=ol)
            else:
                d.rectangle(R(92, 86, 110, 112), fill=ol)
                d.rectangle(R(178, 86, 196, 112), fill=ol)
            if kind == "hungry":
                d.rectangle(R(134, 124, 156, 131), fill=ol)        # flat mouth
            else:
                d.rectangle(R(134, 122, 156, 129), fill=ol)        # frown
                d.rectangle(R(134, 129, 142, 138), fill=ol)
                d.rectangle(R(148, 129, 156, 138), fill=ol)
                for x in (92, 178):                                # falling tears
                    y = 114 + t * 10
                    d.rectangle(R(x + 2, y, x + 9, y + 14),
                                fill=(140, 205, 255, 255))
            frames.append(im)
        return frames

    def fit(self, max_cols, max_px_h):
        w, h = self.size
        ch = max(8, min(max_px_h, 72))
        ch -= ch % 2
        cw = max(1, round(w * ch / h))
        if cw > max_cols:
            cw = max_cols
            ch = max(2, round(h * cw / w))
            ch -= ch % 2
        return cw, ch

    def scaled(self, kind, idx, cw, ch):
        key = (kind, idx, cw, ch)
        if key not in self._scaled:
            self._scaled[key] = self.frames[kind][idx].resize(
                (cw, ch), Image.LANCZOS)
        return self._scaled[key]


def draw_sprite(cv, spr, cw, ch, x0, y0, dy=0):
    """Blit an RGBA image using half-blocks: 1 cell = 1 px wide x 2 px tall."""
    px = spr.load()
    scr = cv.scr

    def get(cx, py):
        py -= dy
        if 0 <= py < ch:
            r, g, b, a = px[cx, py]
            if a >= 110:
                return (r, g, b)
        return None

    for cy in range((ch + dy + 1) // 2):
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


def make_baby_dragon_frames():
    """Build crisp pixel-art baby dragon poses for the terminal scene."""
    palette = {
        "outline": (8, 33, 52, 255), "wing": (45, 199, 155, 255),
        "wing_light": (207, 255, 224, 255), "body": (33, 137, 132, 255),
        "body_light": (64, 194, 161, 255), "belly": (173, 255, 206, 255),
        "horn": (210, 255, 225, 255), "eye": (8, 25, 37, 255),
        "shine": (255, 255, 255, 255), "blush": (255, 139, 171, 255),
        "tear": (100, 205, 255, 255), "gold": (255, 205, 73, 255),
    }

    def pose(mood, frame):
        im = Image.new("RGBA", (32, 30), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        p = palette
        # Tail, then little wings (their tips lift and lower between frames).
        d.polygon([(22, 22), (27, 20), (30, 22),
                  (27, 24), (23, 25)], fill=p["outline"])
        d.polygon([(23, 22), (27, 21), (29, 22),
                  (27, 23), (24, 24)], fill=p["body"])
        lift = frame % 2
        d.polygon([(8, 14), (5, 10-lift), (1, 8-lift), (2, 16),
                  (5, 20), (10, 19)], fill=p["outline"])
        d.polygon([(7, 15), (5, 11-lift), (3, 10-lift), (4, 16),
                  (6, 18), (9, 18)], fill=p["wing_light"])
        d.polygon([(24, 14), (27, 10-lift), (31, 8-lift),
                  (30, 16), (27, 20), (22, 19)], fill=p["outline"])
        d.polygon([(25, 15), (27, 11-lift), (29, 10-lift), (28, 16),
                  (26, 18), (23, 18)], fill=p["wing_light"])
        # Feet, round body, cream belly, and two tiny horns.
        d.ellipse((7, 22, 14, 28), fill=p["outline"])
        d.ellipse((18, 22, 25, 28), fill=p["outline"])
        d.ellipse((8, 23, 13, 27), fill=p["body"])
        d.ellipse((19, 23, 24, 27), fill=p["body"])
        d.ellipse((7, 7, 25, 26), fill=p["outline"])
        d.ellipse((8, 8, 24, 25), fill=p["body"])
        d.ellipse((10, 10, 22, 21), fill=p["body_light"])
        d.ellipse((12, 16, 20, 25), fill=p["belly"])
        d.line((13, 19, 19, 19), fill=(225, 179, 143, 255), width=1)
        d.line((13, 22, 19, 22), fill=(225, 179, 143, 255), width=1)
        d.polygon([(10, 9), (10, 4), (14, 8)], fill=p["horn"])
        d.polygon([(18, 8), (22, 4), (22, 10)], fill=p["horn"])
        # Face changes by mood while the same baby dragon design stays intact.
        if mood == "sad":
            d.line((11, 13, 13, 14), fill=p["eye"], width=2)
            d.line((19, 14, 21, 13), fill=p["eye"], width=2)
            d.rectangle((15, 16, 17, 17), fill=p["eye"])
            d.rectangle((10, 15 + frame % 3, 11, 18 + frame %
                        3), fill=p["tear"])
            d.rectangle((21, 14 + frame % 3, 22, 17 + frame %
                        3), fill=p["tear"])
        elif mood == "sleep":
            d.line((11, 14, 13, 14), fill=p["eye"], width=2)
            d.line((19, 14, 21, 14), fill=p["eye"], width=2)
            d.rectangle((15, 17, 17, 18), fill=p["eye"])
        elif mood == "feed" and frame % 2:
            d.rectangle((11, 12, 13, 14), fill=p["eye"])
            d.rectangle((19, 12, 21, 14), fill=p["eye"])
            d.ellipse((15, 15, 18, 19), fill=p["eye"])
            d.rectangle((25, 16, 28, 18), fill=p["gold"])
        else:
            d.rectangle((11, 12, 13, 15), fill=p["eye"])
            d.rectangle((19, 12, 21, 15), fill=p["eye"])
            d.point((11, 12), fill=p["shine"])
            d.point((19, 12), fill=p["shine"])
            if mood == "love":
                d.rectangle((14, 16, 18, 17), fill=p["eye"])
                d.rectangle((10, 16, 11, 17), fill=p["blush"])
                d.rectangle((21, 16, 22, 17), fill=p["blush"])
            else:
                d.rectangle((14, 16, 18, 18), fill=p["eye"])
                d.rectangle((15, 18, 17, 19), fill=(255, 137, 164, 255))
        if mood == "love":
            _heart(d, 3 + (frame % 2), 1, u=1)
            _heart(d, 23 - (frame % 2), 2, u=1)
        elif mood == "feed":
            d.rectangle((5 + frame % 2, 4, 7 + frame % 2, 6), fill=p["gold"])
            d.point((26, 5 + frame % 2), fill=p["gold"])
        elif mood == "play":
            d.point((4 + frame, 4), fill=p["gold"])
            d.point((27 - frame, 3), fill=p["gold"])
            d.rectangle((15, 1 + frame % 2, 17, 2 + frame %
                        2), fill=p["shine"])
        elif mood == "sleep":
            d.point((26, 5), fill=p["wing_light"])
        return im

    return {mood: [pose(mood, frame) for frame in range(count)]
            for mood, count in (("happy", 2), ("love", 3), ("feed", 3),
                                ("play", 3), ("sleep", 2), ("sad", 3))}


def draw_baby_dragon(cv, frames, mood, now):
    sequence = frames[mood]
    idx = int(now * (5 if mood == "love" else 3)) % len(sequence)
    H, W = cv.scr.H, cv.scr.W
    ch = max(16, min(36, int(H * 0.66)))
    ch -= ch % 2
    cw = max(1, round(sequence[idx].width * ch / sequence[idx].height))
    sprite = sequence[idx].resize((cw, ch), Image.NEAREST)
    y0 = min(int(H * 0.39), H - 8 - (ch + 1) // 2)
    dy = (idx % 2) if mood == "happy" else 0
    draw_sprite(cv, sprite, cw, ch, (W - cw) // 2, y0, dy)


def draw_dungeon_action(cv, action, now):
    """Cycle small cyan/teal pixel-style effects around the dungeon dragon."""
    center, top = cv.scr.W // 2, max(7, int(cv.scr.H * 0.47))
    frame = int(now * 4) % 3
    if action == "pet":
        patterns = [("♥", -12, 0), ("♥", 10, -1), ("♥", -2, -4)]
        for glyph, dx, dy in patterns[:2 + frame % 2]:
            cv.text(center + dx, top + dy, glyph, MAGENTA)
    elif action == "feed":
        labels = ["  v  ", " .v. ", "YUM!"]
        cv.text(center - 2, top - 4, labels[frame], GREEN)
        cv.text(center - 13, top + (frame % 2), "*", YELLOW)
        cv.text(center + 12, top + 1 - (frame % 2), "+", YELLOW)
    elif action == "play":
        for glyph, dx, dy in (("*", -16, -2 + frame % 2),
                              ("+", 14, -3 + (frame + 1) % 2),
                              ("*", -9 + frame % 2, -6)):
            cv.text(center + dx, top + dy, glyph, TEAL)
    elif action == "sleep":
        cv.text(center - 2, top - 6 + frame % 2, "z Z", CYAN)
    elif action == "sad":
        cv.text(center - 12, top + frame % 3, "T", TEAL)
        cv.text(center + 11, top - 1 + frame % 3, "T", TEAL)
        cv.text(center - 13, top + 3, "v", CYAN)
        cv.text(center + 12, top + 2, "v", CYAN)
    else:
        cv.text(center - 15, top - 4 + frame % 2, "+", TEAL)
        cv.text(center + 14, top - 5 + (frame + 1) % 2, "+", TEAL)


def create_sprite_gif(sprites, kind, filename, title, color):
    """Animated GIF of the pixel-art cat in its current mood."""
    bg = (24, 24, 36)
    font = ImageFont.load_default()
    w = 300
    h = round(sprites.size[1] * w / sprites.size[0])
    frames = []
    for i, spr in enumerate(sprites.frames[kind]):
        img = Image.new("RGB", (360, h + 44), bg)
        d = ImageDraw.Draw(img)
        d.text((180 - 3 * len(title), 12), title, fill=color, font=font)
        small = spr.resize((w, h), Image.LANCZOS)
        bob = (i % 2) * 4 if kind in ("happy", "hungry") else 0
        img.paste(small, (30, 34 + bob), small)
        frames.append(img)
    frames[0].save(filename, save_all=True,
                   append_images=frames[1:], duration=300, loop=0)


def create_dragon_gif(dragon_frames, kind, filename, title, color):
    """Save the same baby-dragon poses used by the live terminal animation."""
    kind = kind if kind in dragon_frames else "happy"
    bg = Image.new("RGBA", (360, 260), (24, 24, 36, 255))
    font = ImageFont.load_default()
    frames = []
    for pose in dragon_frames[kind]:
        img = bg.copy()
        d = ImageDraw.Draw(img)
        d.text((180 - 3 * len(title), 12), title, fill=color, font=font)
        sprite = pose.resize((256, 240), Image.NEAREST)
        img.alpha_composite(sprite, (52, 42))
        frames.append(img.convert("RGB"))
    frames[0].save(filename, save_all=True, append_images=frames[1:],
                   duration=300, loop=0)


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
GAME_DURATION = 600  # 10 minutes


class Game:
    def __init__(self):
        self.hunger = 25
        self.last_tick = self.start = time.time()
        self.status = "Your pet is happy to see you!"
        self.pet_anim_end = 0.0
        self.feed_anim_end = 0.0
        self.over = False
        self.sprites = None
        self.dragon_frames = None
        self.action = "idle"
        self.action_end = 0.0
        self.sleeping = False
        self.settings_open = False
        self.hearts = 3

    def remaining(self, now):
        return max(0, GAME_DURATION - int(now - self.start))

    def mood(self, now):
        """-> (art, colour, mood text)"""
        if self.sleeping:
            return PET_HAPPY, CYAN, "SLEEPING"
        if now < self.pet_anim_end:
            art = PET_LOVE_FRAMES[int((now * 6) % len(PET_LOVE_FRAMES))]
            return art, MAGENTA, "LOVED <3"
        if now < self.feed_anim_end:
            return PET_HAPPY, GREEN, "EATING!"
        if self.hunger < 40:
            return PET_HAPPY, GREEN, "HAPPY"
        if self.hunger < 75:
            return PET_NEUTRAL, YELLOW, "HUNGRY"
        art = PET_SAD_FRAMES[int((now * 2.5) % len(PET_SAD_FRAMES))]
        return art, RED, "SAD & STARVING"


MIN_W, MIN_H = 72, 28


def compose(scr, g, now):
    cv = Canvas(scr)
    W, H = scr.W, scr.H
    remaining = g.remaining(now)
    mm, ss = divmod(remaining, 60)

    # --- title (top centre) and timer (top right) ---
    timer_w = 18
    title_w = min(max(31, int(W * 0.62)), W - 2 * (timer_w + 2))
    cv.panel((W - title_w) // 2, 0, title_w, 3,
             [[("=== DUNGEON TAMAGOTCHI ===", CYAN)]])
    tcol = RED if remaining <= 60 else WHITE
    cv.panel(W - timer_w - 1, 0, timer_w, 4,
             [[("TIME LEFT:", CYAN)], [(f"{mm:02d}:{ss:02d}", tcol)]])

    if g.over:
        lines = [[("!!! GAME OVER !!!", RED)], ""]
        block_w = max(len(l) for l in PET_RUNAWAY)
        lines += [[(l.ljust(block_w), RED)] for l in PET_RUNAWAY]
        lines += ["", [("YOUR PET RAN AWAY!", RED)],
                  [("You failed to take care of your pet.", YELLOW)], "",
                  [("[Q]", CYAN), (" Quit Game", WHITE)]]
        h = len(lines) + 2
        w = 44
        cv.panel((W - w) // 2, max(4, (H - h) // 2 + 1),
                 w, h, lines, border=RED)
        return cv

    art, color, mood_text = g.mood(now)
    # Dungeon-style hearts and meters, refreshed from the live game values.
    cv.text(8, 4, "♥ " * g.hearts, GREEN)
    cv.text(8, 5, "HEARTS", CYAN)
    meter_len = max(6, min(11, W // 9))
    hunger_x, mood_x = W // 3, (2 * W) // 3
    cv.text(hunger_x, 4, "FOOD", CYAN)
    cv.text(hunger_x, 5, "[" + "█" * round(g.hunger * meter_len / 100) +
            "·" * (meter_len - round(g.hunger * meter_len / 100)) + "]",
            GREEN if g.hunger < 40 else YELLOW if g.hunger < 75 else RED)
    mood_value = 100 - g.hunger
    cv.text(mood_x, 4, "MOOD", CYAN)
    cv.text(mood_x, 5, "[" + "█" * round(mood_value * meter_len / 100) +
            "·" * (meter_len - round(mood_value * meter_len / 100)) + "]",
            GREEN if mood_value >= 60 else YELLOW if mood_value >= 30 else RED)

    action = current_pose(g, now)
    if g.dragon_frames:
        draw_baby_dragon(cv, g.dragon_frames, action, now)

    # --- bottom HUD: mood / log / controls ---
    ctrl_text = "[F] Feed   [A] Play   [P] Pet   [S] Sleep   [X] Settings   [Q] Quit"
    ctrl_w = min(W - 2, max(int(W * 0.8), len(ctrl_text) + 4))
    controls = []
    for part in ctrl_text.split("   "):
        controls.append((part[:3], CYAN))
        controls.append((part[3:] + "   ", WHITE))
    controls[-1] = (controls[-1][0].rstrip(), WHITE)
    cv.panel((W - ctrl_w) // 2, H - 4, ctrl_w, 3, [controls])

    log = f"Log: {g.status}"
    log_w = min(W - 2, max(int(W * 0.53), len(log) + 4))
    cv.panel((W - log_w) // 2, H - 7, log_w, 3, [[(log[:log_w - 4], WHITE)]])

    if g.settings_open:
        settings = [[("SETTINGS", CYAN)],
                    [("F Feed  A Play  P Pet", WHITE)],
                    [("S Sleep  G Save Mood GIF", WHITE)],
                    [("X Close  Q Quit", WHITE)]]
        cv.panel(W - 29, 9, 27, 8, settings, border=TEAL)
    return cv


POSE_LABELS = {  # pose -> (GIF title, title colour)
    "happy": ("HAPPY DRAGON", (120, 255, 160)),
    "love": ("LOVED DRAGON <3", (255, 105, 180)),
    "feed": ("YUM! EATING", (255, 220, 100)),
    "play": ("PLAYTIME!", (125, 225, 255)),
    "sleep": ("SLEEPING... Zzz", (125, 225, 255)),
    "sad": ("FEED ME PLEASE!", (255, 100, 100)),
}


def current_pose(g, now):
    """The pose the dragon is in right now (used for drawing and for saving GIFs)."""
    if g.sleeping:
        return "sleep"
    if now < g.action_end:
        return "love" if g.action == "pet" else g.action
    if g.hunger >= 75:
        return "sad"
    return "happy"


def make_preview(dragon_frames, filename="dragon_preview.png"):
    """Contact sheet with the first frame of every pose."""
    scale, cols = 5, 3
    kinds = list(dragon_frames)
    rows = -(-len(kinds) // cols)
    sw, sh = dragon_frames[kinds[0]][0].size
    cw, ch = sw * scale + 20, sh * scale + 36
    img = Image.new("RGBA", (cw * cols, ch * rows), (24, 24, 36, 255))
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    for n, kind in enumerate(kinds):
        x, y = (n % cols) * cw, (n // cols) * ch
        spr = dragon_frames[kind][0].resize((sw * scale, sh * scale), Image.NEAREST)
        img.alpha_composite(spr, (x + 10, y + 26))
        d.text((x + 12, y + 8), kind.upper(), fill=(125, 225, 255), font=font)
    img.convert("RGB").save(filename)
    return filename


def save_gif(g, kind, art, name, title, color, accent=None):
    if g.dragon_frames:
        create_dragon_gif(g.dragon_frames, kind, name, title, color)
    elif g.sprites:
        create_sprite_gif(g.sprites, kind, name, title, color)
    else:
        create_pet_gif(art, name, title, color, accent)


def handle_key(g, key, now):
    if key == "f":
        g.sleeping = False
        if g.hunger == 0:
            g.status = "Your pet is already completely full!"
        else:
            g.hunger = max(0, g.hunger - 25)
            g.feed_anim_end = now + 2.4
            g.action, g.action_end = "feed", now + 2.4
            g.status = "Yum! You fed your pet."
    elif key == "a":
        g.sleeping = False
        if g.hunger >= 75:
            g.status = "Too hungry to play! Feed me first."
        else:
            g.hunger = min(100, g.hunger + 5)
            g.action, g.action_end = "play", now + 3.0
            g.status = "Your dragon is playing in the dungeon!"
    elif key == "p":
        g.sleeping = False
        if g.hunger >= 75:
            g.status = "Too hungry to play! Feed me first."
        else:
            g.pet_anim_end = now + 2.5
            g.action, g.action_end = "pet", now + 2.5
            g.status = "Your dragon loves you!"
    elif key == "s":
        g.sleeping = not g.sleeping
        if g.sleeping:
            g.action = "sleep"
            g.status = "Your dragon curled up for a nap."
        else:
            g.action = "idle"
            g.status = "Your dragon woke up."
    elif key == "x":
        g.settings_open = not g.settings_open
        g.status = "Settings opened." if g.settings_open else "Settings closed."
    elif key == "g" and g.settings_open:
        pose = current_pose(g, now)
        title, color = POSE_LABELS[pose]
        name = f"dragon_{pose}.gif"
        try:
            create_dragon_gif(g.dragon_frames, pose, name, title, color)
            g.status = f"Saved '{name}'!"
        except Exception:
            g.status = "Could not save the GIF."


def main():
    path = find_background()
    original = Image.open(path).convert("RGB") if path else None
    bg = clean_background(original) if original else None

    g = Game()
    g.dragon_frames = make_baby_dragon_frames()
    g.sprites = None
    if bg is None:
        g.status = f"{BG_FILE} not found - put it next to this script."

    if WINDOWS:
        os.system("")  # enables ANSI escape handling in the Windows console
    scr = Screen(bg)
    out = sys.stdout
    # alt screen, hide cursor, no autowrap
    out.write("\033[?1049h\033[?25l\033[?7l")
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
                    out.write(
                        f"\033[{rows // 2};1H\033[2K\033[91m{msg[:cols]}\033[0m")
                    out.flush()
                    time.sleep(0.1)
                    continue

                if g.remaining(now) <= 0 and not g.over:
                    g.over = True
                    g.status = "Your pet ran away because you ran out of time!"

                if not g.over:
                    if now - g.last_tick >= 2.0:
                        g.hunger = min(100, g.hunger +
                                       (5 if g.sleeping else 10))
                        g.last_tick = now
                    if key:
                        handle_key(g, key, now)

                scr.flush(compose(scr, g, now))
                time.sleep(0.05)
    finally:
        out.write("\033[0m\033[?7h\033[?25h\033[?1049l")
        out.flush()



if __name__ == "__main__":
    if "--preview" in sys.argv:
        print("Saved", make_preview(make_baby_dragon_frames()))
        sys.exit()
    try:
        main()
    except KeyboardInterrupt:
        pass