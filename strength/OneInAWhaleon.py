#!/usr/bin/env python3
"""One in a Krillion: a terminal quiz about RPGs and dungeon games.

The baby whale is built from whale_happy.gif. Its four frames drive the bobbing,
and the face (eyes, mouth, blush) is repainted pixel-by-pixel on top of them so the
whale reacts to how niche your answer was:

    no answer .... sleepy, drifts off (zzz)
    0 krill ...... confused, shaking its head (? and a sweat drop)
    1 krill ...... content little smile, a few bubbles
    2 krill ...... big smile, rosy cheeks, sparkles
    3 krill ...... ^ ^ eyes, open mouth, bouncing
    4 krill ...... heart eyes, flips side to side, floating hearts
    5 krill ...... star eyes, hopping, water spout and confetti
"""
from __future__ import annotations

import difflib
import json
import math
import os
import random
import re
import shutil
import sys
import textwrap
import time
import unicodedata
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:  # the game still works, with a plain ASCII whale
    Image = None
    ImageDraw = None

HERE = Path(__file__).resolve().parent
ASSET = HERE / "whale_happy.gif"
QUESTION_FILE = HERE / "questions.txt"
SCORE_FILE = HERE / "krillion_scores.json"

QUESTIONS_PER_DIVE = 5
MAX_BASE_KRILL = 5 * QUESTIONS_PER_DIVE
MAX_COMBO_KRILL = QUESTIONS_PER_DIVE - 1
MAX_TOTAL_KRILL = MAX_BASE_KRILL + MAX_COMBO_KRILL

# ----------------------------------------------------------------------------
# Questions
# ----------------------------------------------------------------------------


def load_questions():
    """Read prompt, answer label, score, and aliases from questions.txt."""
    questions = []
    prompt = None
    answers = []
    if not QUESTION_FILE.exists():
        return questions
    for raw_line in QUESTION_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("Q:"):
            if prompt is not None and answers:
                questions.append((prompt, answers))
            prompt = line[2:].strip()
            answers = []
            continue
        if prompt is None:
            continue
        try:
            score_text, label, aliases_text = line.split("|", 2)
            score = int(score_text.strip())
            if not 1 <= score <= 5:
                continue
            aliases = [label.strip()] + [a.strip() for a in aliases_text.split(";") if a.strip()]
            answers.append((label.strip(), score, aliases))
        except ValueError:
            continue
    if prompt is not None and answers:
        questions.append((prompt, answers))
    return questions


QUESTIONS = load_questions()
if not QUESTIONS:
    raise SystemExit("No playable questions found in questions.txt")


def normalize(text: str) -> str:
    """Lowercase, strip accents/punctuation/leading articles so 'The Nexus' == 'nexus'."""
    text = text.replace("&", " and ").replace("'", "").replace("\u2019", "")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    for article in ("the ", "a ", "an "):
        if text.startswith(article) and len(text) > len(article) + 2:
            text = text[len(article):]
    return text


def match_answer(raw: str, answers):
    """Return ((label, points), was_fuzzy). Exact aliases win; small typos still count."""
    key = normalize(raw)
    if not key:
        return None, False
    best, best_ratio = None, 0.0
    for label, points, aliases in answers:
        for alias in aliases:
            na = normalize(alias)
            if key == na:
                return (label, points), False
            if len(key) >= 5 and len(na) >= 5 and re.findall(r"\d+", key) == re.findall(r"\d+", na):
                ratio = difflib.SequenceMatcher(None, key, na).ratio()
                if ratio > best_ratio:
                    best, best_ratio = (label, points), ratio
    if best and best_ratio >= 0.84:
        return best, True
    return None, False


def draw_questions(deck):
    """Deal questions without repeats until the whole bank has been used."""
    k = min(QUESTIONS_PER_DIVE, len(QUESTIONS))
    if len(deck) < k:
        deck[:] = random.sample(QUESTIONS, k=len(QUESTIONS))
    return [deck.pop() for _ in range(k)]


# ----------------------------------------------------------------------------
# Scores
# ----------------------------------------------------------------------------


def load_scores():
    try:
        data = json.loads(SCORE_FILE.read_text(encoding="utf-8"))
        return {"best": int(data.get("best", 0)), "runs": int(data.get("runs", 0))}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"best": 0, "runs": 0}


def save_scores(scores):
    try:
        SCORE_FILE.write_text(json.dumps(scores), encoding="utf-8")
    except OSError:
        pass


def rank_for(score):
    """(message, whale mood) for the final screen."""
    if score >= 22:
        return "The whale crowns you Keeper of the Deep Cuts!", 5
    if score >= 14:
        return "The whale swims alongside a seasoned RPG explorer.", 4
    if score >= 7:
        return "The whale says: nice run, adventurer!", 3
    return "The whale offers you a beginner's map. Try another dive!", 1


# ----------------------------------------------------------------------------
# Whale reactions (text)
# ----------------------------------------------------------------------------

REACTIONS = {
    "skip": (["The whale yawns and drifts off for a second... zzz"], "(-.-)zZ"),
    0: ([
        "The whale tilts its head. That one's outside this dungeon's bestiary!",
        "The whale blinks slowly. Is that even in a dungeon?",
        "The whale shakes its head and a bubble pops. Not in the bestiary!",
    ], "(-_-)?"),
    1: ([
        "The whale gives you a polite little splash. A classic answer!",
        "The whale smiles. Everybody's been here before!",
    ], "(^ ^)"),
    2: ([
        "The whale perks up and sparkles. A nice pick, adventurer!",
        "The whale blushes. Good taste!",
    ], "(o o)"),
    3: ([
        "The whale does a happy bubble wiggle. Getting niche!",
        "The whale bounces. Now we're getting somewhere!",
    ], "(> <)"),
    4: ([
        "The whale flips with delight! Deep-cut knowledge!",
        "The whale spins around with hearts in its eyes!",
    ], "(* ^ *)"),
    5: ([
        "The whale found treasure in your brain. Ultra-niche!",
        "The whale launches a victory spout! Legendary!",
    ], "(\u2605 \u25bd \u2605)"),
}

# ----------------------------------------------------------------------------
# Pixel whale (built from whale_happy.gif)
# ----------------------------------------------------------------------------
# whale_happy.gif is 360x246 pixel art drawn on 5x5 blocks. All coordinates below are
# in "native" art pixels (the gif divided by 5).

GIF_SIZE = (360, 246)
BLOCK = 5
SPR_BOX = (12, 8, 59, 44)             # crop around the whale: x0, y0, x1, y1
SPR_W, SPR_H = SPR_BOX[2] - SPR_BOX[0], SPR_BOX[3] - SPR_BOX[1]
CANVAS_H = 42                          # full-size scene height in pixels (2 per row)
TEXT_ROWS = 8                          # rows reserved for text below the scene

OUTLINE = (56, 84, 123, 255)
WHITE = (214, 229, 231, 255)
GOLD = (255, 205, 60, 255)
HEART_RED = (238, 86, 120, 255)
TONGUE = (240, 130, 150, 255)
BLUSH_STRONG = (255, 140, 170, 255)

LEFT_EYE_X, RIGHT_EYE_X, EYE_Y = 23, 39, 28     # 5x5 eyes
MOUTH_X, MOUTH_Y = 29, 32                       # 9x3 mouth area
BLUSH_BOXES = ((21, 33), (42, 33))              # 4x2 cheeks
HEAD_SAMPLE, BLUSH_SAMPLE = (33, 30), (22, 33)

EYES = {
    "dot":   [".....", ".###.", ".#o#.", ".###.", "....."],
    "happy": [".....", ".....", ".###.", "#...#", "....."],
    "sleep": [".....", ".....", ".....", "#####", "....."],
    "heart": [".r.r.", "rrrrr", "rrrrr", ".rrr.", "..r.."],
    "star":  ["..g..", ".ggg.", "ggggg", ".ggg.", ".g.g."],
}
EYE_COLORS = {"#": OUTLINE, "o": WHITE, "g": GOLD, "r": HEART_RED}

MOUTHS = {
    "big":   ["#.......#", ".#######.", "........."],
    "open":  [".#######.", ".#ppppp#.", "..#####.."],
    "wavy":  [".#.#.#.#.", "..#.#.#..", "........."],
    "flat":  [".........", "..#####..", "........."],
    "o":     ["...###...", "...#.#...", "...###..."],
}
MOUTH_COLORS = {"#": OUTLINE, "p": TONGUE}

MOODS = {
    "idle": dict(eyes=None, mouth=None, blush="on"),
    "miss": dict(eyes="dot", mouth="wavy", blush="off"),
    "skip": dict(eyes="sleep", mouth="flat", blush="on"),
    1: dict(eyes=None, mouth=None, blush="on"),
    2: dict(eyes=None, mouth="big", blush="strong"),
    3: dict(eyes="happy", mouth="open", blush="strong"),
    4: dict(eyes="heart", mouth="open", blush="strong"),
    5: dict(eyes="star", mouth="open", blush="strong"),
}

# Tiny effect sprites ('#' = pixel).
HEART = [".#.#.", "#####", "#####", ".###.", "..#.."]
SPARK = ["..#..", ".###.", "#####", ".###.", "..#.."]
PLUS = [".#.", "###", ".#."]
QMARK = [".###.", "#...#", "...#.", "..#..", "..#..", ".....", "..#.."]
DROP = [".#.", "###", "###", ".#."]
BUBBLE = [".#.", "#.#", ".#."]
Z_BIG = ["####", "..#.", ".#..", "####"]
Z_SMALL = ["###", ".#.", "###"]
CONFETTI = [(255, 120, 150), (255, 220, 90), (120, 230, 200), (150, 170, 255), (255, 160, 90)]

OCEAN_TOP, OCEAN_BOTTOM = (16, 86, 128), (5, 27, 54)
THEME = "\x1b[48;2;5;27;54m\x1b[38;2;226;245;248m"
RESET = "\x1b[0m"
GOLD_TEXT, CYAN_TEXT = (255, 211, 126), (104, 225, 239)

if Image is not None:
    RES = getattr(Image, "Resampling", Image)
    TRANSPOSE = getattr(Image, "Transpose", Image)


def fg(c):
    return f"\x1b[38;2;{c[0]};{c[1]};{c[2]}m"


def bg(c):
    return f"\x1b[48;2;{c[0]};{c[1]};{c[2]}m"


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def cutout(img):
    """Make the sky backdrop transparent by flood-filling in from the edges.

    The whale has a dark outline, so only the outside is removed and the pale belly stays.
    """
    spr = img.convert("RGBA")
    w, h = spr.size
    px = spr.load()
    stack = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)]
    stack += [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    seen = set()
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h):
            continue
        seen.add((x, y))
        if px[x, y][0] < 90:  # outline
            continue
        px[x, y] = (0, 0, 0, 0)
        stack.extend(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
    return spr


def load_frames():
    """Return [(sprite, dy)] for every gif frame, or [] if the art can't be loaded."""
    if Image is None or not ASSET.exists():
        return []
    try:
        gif = Image.open(ASSET)
        frames, top0 = [], None
        for i in range(getattr(gif, "n_frames", 1)):
            gif.seek(i)
            rgb = gif.convert("RGB")
            native = rgb.resize((rgb.width // BLOCK, rgb.height // BLOCK), RES.NEAREST)
            box = native.crop(SPR_BOX)
            bpx = box.load()
            top = next((y for y in range(box.height)
                        if any(bpx[x, y][0] < 90 for x in range(box.width))), 0)
            top0 = top if top0 is None else top0
            frames.append((cutout(box), top - top0))
        return frames
    except Exception:
        return []


def paint_face(spr, dy, cfg, mouth_override=None):
    """Repaint eyes, mouth and cheeks on a copy of one gif frame."""
    spr = spr.copy()
    px = spr.load()
    w, h = spr.size

    def at(x, y):
        return x - SPR_BOX[0], y - SPR_BOX[1] + dy

    def put(x, y, color):
        sx, sy = at(x, y)
        if 0 <= sx < w and 0 <= sy < h and px[sx, sy][3]:
            px[sx, sy] = color

    def fill(x0, y0, x1, y1, color):
        for yy in range(y0, y1 + 1):
            for xx in range(x0, x1 + 1):
                put(xx, yy, color)

    def stamp(x0, y0, pattern, colors):
        for r, row in enumerate(pattern):
            for c, ch in enumerate(row):
                if ch in colors:
                    put(x0 + c, y0 + r, colors[ch])

    head = px[at(*HEAD_SAMPLE)]
    eyes = cfg["eyes"]
    if eyes:
        for ex in (LEFT_EYE_X, RIGHT_EYE_X):
            fill(ex, EYE_Y, ex + 4, EYE_Y + 4, head)
            stamp(ex, EYE_Y, EYES[eyes], EYE_COLORS)
    blush = cfg["blush"]
    if blush == "off":
        for bx, by in BLUSH_BOXES:
            fill(bx, by, bx + 3, by + 1, head)
    elif blush == "strong":
        for bx, by in BLUSH_BOXES:
            fill(bx, by, bx + 3, by + 1, BLUSH_STRONG)
    mouth = mouth_override or cfg["mouth"]
    if mouth:
        fill(MOUTH_X, MOUTH_Y, MOUTH_X + 8, MOUTH_Y + 1, head)
        stamp(MOUTH_X, MOUTH_Y, MOUTHS[mouth], MOUTH_COLORS)
    return spr


def motion(mood, n, settle):
    """(dx, dy, mirrored, gif_frame) for animation step n."""
    if settle:
        return 0, 0, False, 0
    amp = {"idle": 0, "miss": 0, "skip": 1, 0: 0, 1: 1, 2: 2, 3: 3, 4: 3, 5: 5}[mood]
    gframe = (n // 2) % 4
    dx = dy = 0
    mirror = False
    if mood == "miss":
        dx = round(3 * math.sin(n * 2.2) * max(0.0, 1 - n / 14))
    elif mood == "skip":
        dy = round(math.sin(n * 0.3) * amp)
    elif mood in (1, 2, 3, 4, 5):
        dy = -round(abs(math.sin(n * 0.55)) * amp)
        if mood == 3:
            dx = round(math.sin(n * 0.9) * 2)
        if mood == 4:
            mirror = (n // 3) % 2 == 1
        if mood == 5:
            dx = round(math.sin(n * 0.6) * 2)
    return dx, dy, mirror, gframe


def put_px(px, w, h, x, y, color):
    x, y = int(round(x)), int(round(y))
    if 0 <= x < w and 0 <= y < h:
        px[x, y] = color


def stamp_fx(px, w, h, x, y, pattern, color):
    for r, row in enumerate(pattern):
        for c, ch in enumerate(row):
            if ch == "#":
                put_px(px, w, h, x + c, y + r, color)


def draw_effects(img, mood, n, ox, oy, sw, sh):
    """Little floating extras around the whale: ?, zzz, bubbles, sparkles, hearts, spout."""
    px = img.load()
    w, h = img.size
    k = sw / SPR_W

    def fx(x, y, pattern, color):
        stamp_fx(px, w, h, x, y, pattern, color)

    def side_x(i):
        return ox - 12 + (i * 5) % 9 if i % 2 == 0 else ox + sw + 3 + (i * 5) % 9

    base_y = oy + sh * 0.75
    if mood == "miss":
        fx(ox + sw * 0.72, oy - 4 + 1.5 * math.sin(n * 0.6), QMARK, GOLD_TEXT)
        fx(ox + sw * 0.08, oy + sh * 0.22 + (n * 0.7) % 7, DROP, (150, 215, 250))
        return
    if mood == "skip":
        for i in range(1 + (n // 4) % 3):
            fx(ox + sw * 0.72 + i * 4, oy + 4 - i * 4, Z_BIG if i == 0 else Z_SMALL, CYAN_TEXT)
        return
    if mood == "idle":
        return
    bubbles = {1: 3, 2: 4, 3: 6, 4: 2, 5: 4}[mood]
    for i in range(bubbles):
        ph = (n * (0.7 + 0.1 * (i % 3)) + i * 5.3) % 18
        x = side_x(i) + math.sin(ph * 0.6 + i) * 1.5
        fx(x, base_y - ph / 18 * base_y, BUBBLE, (120, 200, 225))
    if mood >= 2:
        spots = [(-0.18, 0.15), (1.08, 0.10), (-0.10, 0.55), (1.12, 0.50)]
        for i, (fx_, fy_) in enumerate(spots):
            if (n // 2 + i) % 3 == 0:
                continue
            pattern = SPARK if (n + i) % 4 < 2 else PLUS
            fx(ox + sw * fx_, oy + sh * fy_, pattern, (255, 236, 150))
    if mood == 4:
        for i in range(4):
            ph = (n * 0.7 + i * 4) % 16
            x = side_x(i) + math.sin(ph * 0.5 + i) * 2
            fx(x, base_y - ph / 16 * base_y, HEART, (255, 110, 150))
    if mood == 5:
        sx, sy = ox + 20 * k, oy + 1 * k
        for i in range(6):
            t = (n * 0.55 + i * 0.85) % 5.2
            x = sx + (i - 2.5) * t * 0.8
            y = sy - (4.4 * t - 0.85 * t * t)
            put_px(px, w, h, x, y, (235, 250, 255))
            put_px(px, w, h, x + 1, y, (170, 225, 245))
        for i in range(14):
            x = ox - 14 + (i * 53) % (sw + 28)
            y = (n * 1.3 + i * 7) % h
            put_px(px, w, h, x, y, CONFETTI[i % len(CONFETTI)])
            put_px(px, w, h, x, y + 1, CONFETTI[i % len(CONFETTI)])


ASCII_FACES = {"idle": ("o o", "u"), "miss": ("O o", "~"), "skip": ("- -", "o"), 1: ("o o", "u"),
               2: ("o o", "w"), 3: ("^ ^", "D"), 4: ("^ ^", "D"), 5: ("* *", "D")}


def ascii_whale(mood):
    eyes, mouth = ASCII_FACES[mood]
    return [
        "            .-~~~~-.",
        f"        .-~  ( {eyes} )  ~-.",
        f"       (        {mouth}        )",
        "        `-._  \\___/  _.-'",
        "             /   \\",
    ]


class Stage:
    """Draws the whale scene at the top of the terminal and leaves text room below it."""

    def __init__(self):
        self.tty = sys.stdout.isatty()
        self.frames = load_frames() if self.tty else []
        if self.frames and (Image.open(ASSET).size != GIF_SIZE):
            self.frames = []  # face coordinates only fit the original art
        self.mode = "pixel" if self.frames else ("ascii" if self.tty else "plain")
        self.cache = {}
        self.scene = False
        self.text_row = 1
        self.refresh()

    # -- layout ------------------------------------------------------------
    def refresh(self):
        if self.mode != "pixel":
            return
        cols, rows = shutil.get_terminal_size((100, 30))
        cols -= 1
        avail = max(0, rows - 1 - TEXT_ROWS)
        s = min(1.0, 2 * avail / CANVAS_H, cols / (SPR_W + 8))
        self.scene = s >= 0.45
        if not self.scene:
            return
        ch = int(CANVAS_H * s)
        size = (cols, ch - ch % 2, max(8, round(SPR_W * s)), max(6, round(SPR_H * s)))
        if size != getattr(self, "size", None):
            self.cache.clear()
        self.size = size
        self.cols, self.ch, self.sw, self.sh = size
        self.text_row = 2 + self.ch // 2

    # -- sprites -----------------------------------------------------------
    def sprite(self, mood, gframe, mirror, mouth):
        key = (mood, gframe, mirror, mouth, self.sw)
        if key not in self.cache:
            base, dy = self.frames[gframe % len(self.frames)]
            spr = paint_face(base, dy, MOODS[mood], mouth)
            if mirror:
                spr = spr.transpose(TRANSPOSE.FLIP_LEFT_RIGHT)
            if self.sw != SPR_W:
                spr = spr.convert("RGBa").resize((self.sw, self.sh), RES.BOX).convert("RGBA")
            self.cache[key] = spr
        return self.cache[key]

    def render(self, mood, n, settle):
        img = Image.new("RGB", (self.cols, self.ch))
        d = ImageDraw.Draw(img)
        for y in range(self.ch):
            d.line([(0, y), (self.cols, y)], fill=lerp(OCEAN_TOP, OCEAN_BOTTOM, y / max(1, self.ch - 1)))
        px = img.load()
        for i in range(16):  # drifting background bubbles
            x = (i * 37 + 13) % self.cols
            y = self.ch - ((n * (1 + i % 3) * 0.6 + i * 11) % self.ch)
            put_px(px, self.cols, self.ch, x, y, (70, 170, 200))
        dx, dy, mirror, gframe = motion(mood, n, settle)
        mouth = ("o" if (n // 6) % 2 else "flat") if mood == "skip" and not settle else None
        spr = self.sprite(mood, gframe, mirror, mouth)
        k = self.sw / SPR_W
        ox = (self.cols - self.sw) // 2 + round(dx * k)
        oy = max(0, self.ch - self.sh + round(dy * k))
        img.paste(spr, (ox, oy), spr)
        draw_effects(img, mood, n, ox, oy, self.sw, self.sh)
        return img

    # -- ANSI output ---------------------------------------------------------
    def to_ansi(self, img, first_row):
        px = img.load()
        w, h = img.size
        out = []
        for r in range(0, h, 2):
            parts = [f"\x1b[{first_row + r // 2};1H"]
            last = (None, None)
            for x in range(w):
                top, bot = px[x, r], px[x, min(r + 1, h - 1)]
                if (top, bot) != last:
                    parts.append(f"{fg(top)}{bg(bot)}")
                    last = (top, bot)
                parts.append("\u2580")
            out.append("".join(parts))
        return "".join(out)

    def banner(self, left, right):
        text_bg = bg(OCEAN_TOP)
        pieces = [f"\x1b[1;1H{text_bg}{' ' * self.cols}"]
        title = "ONE IN A KRILLION"
        pieces.append(f"\x1b[1;{max(1, (self.cols - len(title)) // 2 + 1)}H{fg(GOLD_TEXT)}{title}")
        if left:
            pieces.append(f"\x1b[1;2H{fg(CYAN_TEXT)}{left}")
        if right:
            pieces.append(f"\x1b[1;{max(1, self.cols - len(right))}H{fg(CYAN_TEXT)}{right}")
        return "".join(pieces)

    # -- public API -----------------------------------------------------------
    def new_screen(self):
        self.refresh()
        if self.tty:
            sys.stdout.write(THEME + "\x1b[H\x1b[2J")
            sys.stdout.flush()
        else:
            print()

    def text_home(self):
        if self.mode == "pixel" and self.scene:
            sys.stdout.write(f"{THEME}\x1b[{self.text_row};1H\x1b[J")
            sys.stdout.flush()

    def show(self, mood, n=6, left="", right="", settle=True):
        if self.mode == "pixel" and self.scene:
            img = self.render(mood, n, settle)
            sys.stdout.write("\x1b7\x1b[?25l" + self.banner(left, right) + self.to_ansi(img, 2)
                             + THEME + "\x1b8\x1b[?25h")
            sys.stdout.flush()
        else:
            print("\n".join("  " + line for line in ascii_whale(mood)))

    def animate(self, mood, frames, left="", right="", delay=0.085):
        if self.mode == "pixel" and self.scene:
            for n in range(frames):
                self.show(mood, n=n, left=left, right=right, settle=False)
                time.sleep(delay)
            self.show(mood, n=frames, left=left, right=right, settle=True)
        else:
            self.show(mood, left=left, right=right)

    def goodbye(self):
        if self.tty:
            sys.stdout.write(RESET + "\x1b[?25h")
            sys.stdout.flush()


# ----------------------------------------------------------------------------
# Game
# ----------------------------------------------------------------------------


def say(text=""):
    print("  " + text if text else "")


def krill_meter(points):
    return "\u2605" * points + "\u2606" * (5 - points)


def play(stage, deck, scores):
    width = max(30, min(shutil.get_terminal_size((100, 30)).columns - 6, 90))
    stage.new_screen()
    stage.show("idle", right="RPG & DUNGEON QUIZ")
    stage.text_home()
    say("ONE IN A KRILLION")
    say("A niche-answer RPG & dungeon quiz")
    say("Common answers earn 1 krill; deep cuts earn up to 5.")
    say("Answer with a game item, character, spell, etc. (type 'skip' to pass.)")
    say("Chain two deep cuts (3+ krill) in a row for combo bonus krill!")
    say()
    stage.animate("idle", 10, right="RPG & DUNGEON QUIZ")
    input("  Press Enter to dive in...")

    score, streak, log = 0, 0, []
    asked = draw_questions(deck)
    total = len(asked)
    for i, (prompt, answers) in enumerate(asked, 1):
        left = f"DIVE {i}/{total}"
        stage.new_screen()
        stage.show("idle", left=left, right=f"KRILL {score}")
        stage.text_home()
        say(f"Dive {i}/{total}  |  Krill: {score}")
        say()
        for line in textwrap.wrap(prompt, width):
            say(line)
        answer = input("  Your answer: ").strip()

        skipped = not answer or normalize(answer) in {"skip", "pass"}
        matched, fuzzy = (None, False) if skipped else match_answer(answer, answers)
        points = matched[1] if matched else 0
        if points >= 3:
            streak += 1
        else:
            streak = 0
        bonus = 1 if streak >= 2 else 0
        score += points + bonus

        mood = "skip" if skipped else ("miss" if points == 0 else points)
        texts, face = REACTIONS[0 if mood == "miss" else mood]
        reaction = random.choice(texts)
        stage.text_home()
        stage.animate(mood, 12 + (points if not skipped else 0) * 3, left=left, right=f"KRILL {score}")
        say(f"You said: {answer}" if not skipped else "(No answer)")
        if matched:
            note = "  (close enough!)" if fuzzy else ""
            say(f"{krill_meter(points)}  The krill judge recognizes: {matched[0]}{note}")
        elif not skipped:
            say(f"{krill_meter(0)}  The krill judge doesn't recognize that answer yet.")
        if bonus:
            say(f"Combo x{streak}! +1 bonus krill")
        say(f"{face}  {reaction}")
        say(f"+{points + bonus} krill  |  Total: {score}")
        legend = max(answers, key=lambda a: a[1])
        log.append((prompt, "(skipped)" if skipped else answer, points + bonus, legend[0]))
        if i < total:
            input("\n  Press Enter for the next question...")

    # Final celebration
    message, mood = rank_for(score)
    new_best = score > scores["best"]
    scores["runs"] += 1
    if new_best:
        scores["best"] = score
    save_scores(scores)
    stage.new_screen()
    stage.show("idle", left="EXPEDITION COMPLETE", right=f"KRILL {score}")
    stage.text_home()
    stage.animate(mood, 28, left="EXPEDITION COMPLETE", right=f"KRILL {score}")
    say(f"Expedition complete! You collected {score} krill ({MAX_BASE_KRILL} from answers + combo bonuses).")
    say(message)
    say("New personal best!" if new_best and scores["runs"] > 1 else f"Personal best: {scores['best']} krill")
    input("\n  Press Enter to see your expedition log...")

    stage.new_screen()
    say("EXPEDITION LOG")
    say()
    for n, (prompt, answer, pts, legend) in enumerate(log, 1):
        say(f"{n}. {prompt}")
        say(f"   You: {answer}  ->  +{pts} krill")
        if pts < 5:
            say(f"   Deepest cut: {legend}")
    say()


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if os.name == "nt":
        os.system("")  # turns on ANSI colors in the Windows console
    stage = Stage()
    scores = load_scores()
    deck = []
    try:
        while True:
            play(stage, deck, scores)
            say("1) Dive again\n  2) Quit")
            choice = input("  Choose [1]: ").strip().lower()
            if choice in ("2", "q", "quit", "n", "no"):
                say("\n  The whale waves goodbye. Thanks for playing!\n")
                break
    finally:
        stage.goodbye()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.stdout.write(RESET + "\x1b[?25h")
        print("\n\n  The whale waves goodbye.\n")