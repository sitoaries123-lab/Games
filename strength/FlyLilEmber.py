#!/usr/bin/env python3
"""
EMBER: A Baby Dragon in the Dungeon  (v2)

The dragon is pixel art drawn from your reference GIF (rendered with
half-block characters so every terminal cell is two pixels tall).
The dungeon has brick walls, torches, chains, bones, hanging pillars in
the background, and four themed zones that change as you fly deeper.

Controls:  W / UP = flap      F / SPACE = breathe fire
           P = pause          Q = quit        R = restart (game over)

Run:   python3 dragon_dungeon_v2.py      (needs a 256-colour, UTF-8 terminal)
The dungeon automatically fills your whole terminal (resize it and the game rebuilds).
Windows: pip install windows-curses
"""
import curses
import locale
import math
import random
import time

locale.setlocale(locale.LC_ALL, "")

FRAME = 0.055
ZONE_LEN = 450          # scroll steps per dungeon zone

# --------------------------------------------------------------------------
#  Pixel art (taken from the reference GIF)
# --------------------------------------------------------------------------
# letter -> (xterm-256 index, 8-colour fallback)
W_, B_, G_, C_, R_, Y_, K_ = (curses.COLOR_WHITE, curses.COLOR_BLUE,
                              curses.COLOR_GREEN, curses.COLOR_CYAN,
                              curses.COLOR_RED, curses.COLOR_YELLOW,
                              curses.COLOR_BLACK)
PAL = {
    "A": (158, W_),   # mint horns
    "D": (122, C_),   # wings
    "B": (23, B_),    # dark outline
    "C": (30, G_),    # teal body
    "E": (79, G_),    # green face
    "K": (233, K_),   # eyes
    "H": (158, W_),   # muzzle
    "I": (211, R_),   # tongue
    "J": (180, Y_),   # teeth / mouth
    "F": (231, W_),   # eye shine
}

# In-game sprite: 8 x 6 pixels  ->  8 columns x 3 terminal rows (small!)
DRAGON_FRAMES = [
    [  # wings up
        ".A....A.",
        "DACCCCAD",
        ".CKEEKC.",
        ".CEEEEC.",
        "..CIIC..",
        "...BB...",
    ],
    [  # wings down
        ".A....A.",
        ".ACCCCA.",
        "DCKEEKCD",
        "DCEEEECD",
        "..CIIC..",
        "...BB...",
    ],
]
DW = 8
DH = 3

# Title / game-over portrait: 24 x 16 pixels (both animation frames)
PORTRAIT = [
    [
        ".......A........A.......",
        ".......AA......AA.......",
        ".......AAABBBBAAA.......",
        "B......AAAACCAAAA......B",
        "BBBB..BACCCCCCCAA...BBBB",
        "BBDDB.BCCEEEEEECCB.BDDBB",
        ".BDDBBCCKKEEEEKKCCBBDDB.",
        ".BBDDBCEKKEEEEKKECBDDBB.",
        ".BBDDBCEKKEEEEKKECBDDBB.",
        ".BBDDBCEEEKKKKEEECBDDBB.",
        "..BBDBCCEHKIIKHECCBDB...",
        "...BBBCCHJJIIJJECCBBB...",
        ".....BCCCHHHHHHCCCBBC...",
        "......BCCJJJJJJCCBCCCCB.",
        ".....BCBBCHHHHCBBCBBB...",
        ".....BCCCBCHHCBCCCB.....",
    ],
    [
        ".......A........A.......",
        ".......AA......AA.......",
        "B......AAABBBBAAA.......",
        "BBB....AAAACCAAAA....BBB",
        "BBDBB.BACCCCCCCAA..BBDBB",
        "BBDDB.BCCEEEEEECCB.BDDBB",
        ".BDDDBCCKKEEEEKKCCBDDDB.",
        ".BBDDBCEKKEEEEKKECBDDBB.",
        ".BBDDBCEKKEEEEKKECBDDBB.",
        ".BBDDBCEEEKKKKEEECBDDBB.",
        "..BBDBCCEHKIIKHECCBDB...",
        "...BBBCCHJJIIJJECCBBB...",
        ".....BCCCHHHHHHCCCBBC...",
        "......BCCJJJJJJCCBCCCCB.",
        ".....BCBBCHHHHCBBCBBB...",
        ".....BCCCBCHHCBCCCB.....",
    ],
]

# --------------------------------------------------------------------------
#  Dungeon zones
# --------------------------------------------------------------------------
THEMES = [
    dict(name="The Crypt",    rock=(60, B_),  mortar=(238, B_), edge=(103, C_),
         back=(237, B_)),
    dict(name="Mossy Halls",  rock=(65, G_),  mortar=(22, G_),  edge=(108, G_),
         back=(22, G_)),
    dict(name="Lava Forge",   rock=(131, R_), mortar=(52, R_),  edge=(209, Y_),
         back=(52, R_)),
    dict(name="Ice Vault",    rock=(67, C_),  mortar=(24, B_),  edge=(117, W_),
         back=(24, B_)),
]
GOLD = (220, Y_)
EMBER = (214, Y_)
FIRE1, FIRE2 = (196, R_), (214, Y_)
BAT = (135, R_)
WOOD = (94, Y_)
BONE = (252, W_)
CHAIN = (245, W_)
HUD = (87, C_)
HEART = (203, R_)


class Colors:
    def __init__(self):
        self.cache = {}
        self.n = 1
        self.rich = curses.COLORS >= 256

    def idx(self, col):
        if col is None:
            return -1
        return col[0] if self.rich else col[1]

    def pair(self, fg, bg=None):
        key = (self.idx(fg), self.idx(bg))
        if key not in self.cache:
            if self.n >= curses.COLOR_PAIRS:
                return 0
            curses.init_pair(self.n, key[0], key[1])
            self.cache[key] = self.n
            self.n += 1
        return curses.color_pair(self.cache[key])


CL = None


def cp(fg, bg=None):
    return CL.pair(fg, bg)


def safe_put(scr, y, x, s, attr=0):
    h, w = scr.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        s, x = s[-x:], 0
    if x + len(s) > w:
        s = s[: w - x]
    if y == h - 1 and x + len(s) >= w:
        s = s[: max(0, w - x - 1)]
    if not s:
        return
    try:
        scr.addstr(y, x, s, attr)
    except curses.error:
        pass


def draw_pixels(scr, top, left, rows, tint=None, clip=None):
    """Draw pixel rows with half-blocks: 2 pixel rows per terminal row."""
    for r in range(0, len(rows), 2):
        a = rows[r]
        b = rows[r + 1] if r + 1 < len(rows) else "." * len(a)
        for i, (p, q) in enumerate(zip(a, b)):
            if p == "." and q == ".":
                continue
            x, y = left + i, top + r // 2
            if clip and not (clip[0] <= x < clip[2] and clip[1] <= y < clip[3]):
                continue
            pc = tint if tint else PAL.get(p)
            qc = tint if tint else PAL.get(q)
            if p != "." and q != ".":
                safe_put(scr, y, x, "\u2580", cp(pc, qc))
            elif p != ".":
                safe_put(scr, y, x, "\u2580", cp(pc))
            else:
                safe_put(scr, y, x, "\u2584", cp(qc))


# --------------------------------------------------------------------------
#  Game model
# --------------------------------------------------------------------------
class Game:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.dx = max(6, w // 7)                      # dragon's column
        self.max_rock = max(8, h // 3)                # thickest wall
        self.min_gap = max(8, int(h * 0.42))          # narrowest passage
        self.reset()

    def reset(self):
        # (rock rows on top, rock rows on bottom)
        self.cols = [(2, 2)] * self.w
        self.y = (self.h - DH) / 2             # top row of the dragon sprite
        self.vy = 0.0
        self.gems, self.bats, self.fire = [], [], []
        self.torches, self.decor = [], []      # [x,y] / [x,y,char,kind]
        self.score = 0
        self.lives = 3
        self.combo = 0
        self.tick = 0
        self.scrolled = 0
        self.invuln = 0
        self.cooldown = 0
        self.cluster_left = 0
        self.cluster_y = 0
        self.last_torch = 0
        self.dead = False
        self.msg = ""
        self.msg_t = 0
        self.hurt_flash = 0
        for _ in range(self.w):                # pre-fill torches / decor
            self.scrolled += 1
            self.new_column(populate=False)
            self.shift_scenery()
        self.scrolled = 0
        self.say("Fly, little ember!")

    @property
    def theme(self):
        return THEMES[(self.scrolled // ZONE_LEN) % len(THEMES)]

    # ---------- world generation ----------
    def new_column(self, populate=True):
        c, f = self.cols[-1]
        c += random.choice((-1, 0, 0, 1))
        f += random.choice((-1, 0, 0, 1))
        c = max(1, min(c, self.max_rock))
        f = max(1, min(f, self.max_rock))
        if random.random() < 0.06:
            c = min(c + random.randint(2, 4), self.max_rock + 1)   # stalactite
        if random.random() < 0.06:
            f = min(f + random.randint(2, 4), self.max_rock + 1)   # stalagmite
        while self.h - c - f < self.min_gap:
            if random.random() < 0.5 and c > 1:
                c -= 1
            elif f > 1:
                f -= 1
            else:
                break
        self.cols.append((c, f))
        self.cols.pop(0)
        x = self.w - 1

        # scenery
        self.last_torch += 1
        if self.last_torch > 14 and random.random() < 0.06:
            self.torches.append(
                [x, random.randint(c + 1, max(c + 1, self.h - f - 5))])
            self.last_torch = 0
        if random.random() < 0.05:
            for i in range(random.randint(1, 3)):
                self.decor.append([x, c + i, "\u00a6", "chain"])
            self.decor[-1][2] = "o"
        if random.random() < 0.06:
            self.decor.append([x, self.h - f - 1, random.choice("%&"), "bone"])

        if not populate:
            return
        # ember clusters (the "krill")
        if self.cluster_left > 0:
            self.cluster_y += random.choice((-1, 0, 0, 1))
            self.cluster_y = max(c + 1, min(self.cluster_y, self.h - f - 2))
            self.gems.append([x, self.cluster_y, 1])
            self.cluster_left -= 1
        elif random.random() < 0.08:
            self.cluster_left = random.randint(4, 10)
            self.cluster_y = random.randint(c + 1, self.h - f - 2)
        elif random.random() < 0.02:
            self.gems.append([x, self.h - f - 1, 3])   # treasure on the floor
        # bats
        if self.scrolled > 40 and random.random() < 0.03 + min(self.scrolled / 6000, 0.04):
            by = random.randint(c + 3, self.h - f - 4)
            self.bats.append([float(x), float(by), by, random.random() * 6])

    def shift_scenery(self):
        for t in self.torches:
            t[0] -= 1
        for d in self.decor:
            d[0] -= 1
        self.torches = [t for t in self.torches if t[0] >= -1]
        self.decor = [d for d in self.decor if d[0] >= 0]

    # ---------- dragon helpers ----------
    def y0(self):
        return int(round(self.y))

    def hit_rows(self):
        y0 = self.y0()
        return (y0, y0 + 1, y0 + 2)

    def hit_cols(self):
        return range(self.dx + 2, self.dx + 6)

    def flap(self):
        self.vy = -0.85

    def breathe(self):
        if self.cooldown <= 0:
            self.fire.append([self.dx + DW + 0.0, self.y0() + 2])
            self.cooldown = 7

    def is_rock(self, x, y):
        if not 0 <= x < self.w:
            return False
        c, f = self.cols[x]
        return y < c or y >= self.h - f

    def say(self, text):
        self.msg, self.msg_t = text, 36

    def hurt(self, why):
        if self.invuln > 0:
            return
        self.lives -= 1
        self.combo = 0
        self.invuln = 35
        self.hurt_flash = 10
        self.say(why)
        try:
            curses.beep()
        except curses.error:
            pass
        if self.lives <= 0:
            self.dead = True
            return
        c, f = self.cols[self.dx + 4]
        self.y = (c + self.h - f) / 2 - DH / 2
        self.vy = 0

    # ---------- per-tick update ----------
    def update(self):
        self.tick += 1
        self.cooldown -= 1
        self.invuln = max(0, self.invuln - 1)
        self.hurt_flash = max(0, self.hurt_flash - 1)
        self.msg_t = max(0, self.msg_t - 1)

        self.vy = min(self.vy + 0.14, 0.9)
        self.y += self.vy

        div = 2 if self.scrolled < 400 else 1
        if self.tick % div == 0:
            self.scrolled += 1
            self.new_column()
            self.shift_scenery()
            for g in self.gems:
                g[0] -= 1
            self.gems = [g for g in self.gems if g[0] >= 0]
            for b in self.bats:
                b[0] -= 1
            if self.scrolled % ZONE_LEN == 0:
                self.say("Entering: " + self.theme["name"])

        for b in self.bats:
            b[3] += 0.25
            b[1] = b[2] + 2.2 * math.sin(b[3])
            b[0] -= 0.25
        self.bats = [b for b in self.bats if b[0] > -4]

        for fb in self.fire:
            fb[0] += 1.8
        self.fire = [fb for fb in self.fire
                     if fb[0] < self.w and not self.is_rock(int(fb[0]), fb[1])]

        rows = self.hit_rows()
        if any(self.is_rock(x, r) for x in self.hit_cols() for r in rows):
            self.hurt("OUCH! Wall!")
            return

        y0 = self.y0()
        eaten = [g for g in self.gems
                 if self.dx <= g[0] <= self.dx + DW and y0 - 1 <= g[1] <= y0 + DH]
        for g in eaten:
            self.gems.remove(g)
            self.combo += 1
            self.score += g[2] * (1 + self.combo // 5)
            if g[2] == 3:
                self.say("Treasure! +3")
        if eaten and self.combo and self.combo % 10 == 0:
            self.say(f"x{self.combo} EMBER STREAK!")

        for fb in self.fire[:]:
            for b in self.bats[:]:
                if abs(fb[0] - (b[0] + 1)) < 2.4 and fb[1] == int(round(b[1])):
                    self.bats.remove(b)
                    if fb in self.fire:
                        self.fire.remove(fb)
                    self.score += 5
                    self.say("Bat toasted! +5")
                    break

        for b in self.bats[:]:
            bx = int(b[0])
            if (int(round(b[1])) in rows
                    and bx + 2 >= self.dx + 2 and bx <= self.dx + 5):
                self.bats.remove(b)
                self.hurt("Bat bite!")
                break


# --------------------------------------------------------------------------
#  Rendering
# --------------------------------------------------------------------------
def draw_game(scr, g, hi, paused):
    scr.erase()
    oy = 1
    th = g.theme
    rock = cp(th["rock"])
    mortar = cp(th["mortar"]) | curses.A_DIM
    edge = cp(th["edge"])
    back = cp(th["back"]) | curses.A_DIM

    def put(x, y, s, attr=0):
        if 0 <= y < g.h and 0 <= x < g.w:
            safe_put(scr, oy + y, x, s[: g.w - x], attr)

    # HUD
    hearts = "\u2665 " * g.lives
    hud = (f" EMBER \u2502 {th['name']:<12} \u2502 Score {g.score:<5} Best {hi:<5} "
           f"\u2502 Streak {g.combo:<3} \u2502 ")
    safe_put(scr, 0, 0, hud, cp(HUD) | curses.A_BOLD)
    safe_put(scr, 0, len(hud), hearts, cp(HEART) | curses.A_BOLD)

    for x in range(g.w):
        c, f = g.cols[x]
        wx = g.scrolled + x
        bx = g.scrolled // 2 + x           # slow-moving background (parallax)
        pillar = bx % 26 in (0, 1)
        for y in range(c, g.h - f):
            if pillar:
                put(x, y, "\u2592", back)
            elif (bx * 3 + y * 7) % 13 == 0:
                put(x, y, "\u00b7", back)
        for y in range(c):
            ch_edge = y == c - 1
            if (wx + 3 * (y % 2)) % 6 == 0:
                put(x, y, "\u2591", mortar)
            else:
                put(x, y, "\u2593", edge if ch_edge else rock)
        for y in range(g.h - f, g.h):
            ch_edge = y == g.h - f
            if (wx + 3 * (y % 2)) % 6 == 0:
                put(x, y, "\u2591", mortar)
            else:
                put(x, y, "\u2593", edge if ch_edge else rock)

    for tx, ty in g.torches:
        flame = "^*'^"[(g.tick // 2 + tx) % 4]
        put(tx, ty, flame, cp(FIRE2 if (g.tick // 3 + tx) %
            2 else FIRE1) | curses.A_BOLD)
        put(tx, ty + 1, "\u2551", cp(WOOD))
    for dx, dy, ch, kind in g.decor:
        put(dx, dy, ch, cp(CHAIN if kind == "chain" else BONE))

    for gx, gy, val in g.gems:
        if val == 3:
            put(gx, gy, "$", cp(GOLD) | curses.A_BOLD)
        else:
            put(gx, gy, "*" if (g.tick // 3 + gx) % 2 else "\u2022",
                cp(EMBER) | curses.A_BOLD)
    for b in g.bats:
        put(int(b[0]), int(round(b[1])), "/o\\" if int(b[3] * 2) % 2 else "\\o/",
            cp(BAT) | curses.A_BOLD)
    for fx, fy in g.fire:
        put(int(fx), fy, "\u2248", cp(FIRE1 if int(fx) %
            2 else FIRE2) | curses.A_BOLD)

    # the baby dragon (pixel art from the reference GIF)
    if not (g.invuln and g.tick % 4 < 2):
        frame = DRAGON_FRAMES[(g.tick // 3) % 2]
        tint = FIRE1 if g.hurt_flash else None
        draw_pixels(scr, oy + g.y0(), g.dx, frame, tint,
                    clip=(0, oy, g.w, oy + g.h))
        if g.cooldown > 4:
            put(g.dx + DW, g.y0() + 2, "~", cp(FIRE2) | curses.A_BOLD)

    if g.msg_t:
        put((g.w - len(g.msg)) // 2, 1, g.msg, curses.A_BOLD)
    if paused:
        put(g.w // 2 - 4, g.h // 2, " PAUSED ", curses.A_REVERSE)

    safe_put(scr, oy + g.h, 0,
             " W/\u2191 flap   F/SPACE fire   P pause   Q quit   "
             "eat \u2022 embers, grab $, toast bats"[: g.w], curses.A_DIM)
    scr.refresh()


def centered(scr, y, s, attr=0, width=None):
    h, w = scr.getmaxyx()
    safe_put(scr, y, max(0, ((width or w) - len(s)) // 2), s, attr)


def title_screen(scr, w, h):
    scr.nodelay(True)
    t0 = time.time()
    while True:
        k = scr.getch()
        if k in (ord("q"), ord("Q")):
            return False
        if k in (10, 13, 32, curses.KEY_ENTER, ord("w"), ord("W"), curses.KEY_UP):
            return True
        scr.erase()
        frame = int((time.time() - t0) / 0.3) % 2
        top = max(1, (scr.getmaxyx()[0] - 17) // 2)
        left = (w - 24) // 2
        draw_pixels(scr, top, left, PORTRAIT[frame])
        centered(scr, top + 9, "E  M  B  E  R", cp(EMBER) | curses.A_BOLD, w)
        centered(scr, top + 10, "a baby dragon in the dungeon", cp(HUD), w)
        centered(scr, top + 12,
                 "W / \u2191  flap      F / SPACE  breathe fire", 0, w)
        centered(
            scr, top + 13, "eat embers \u2022   grab treasure $   toast bats   dodge walls", curses.A_DIM, w)
        if int((time.time() - t0) / 0.6) % 2 == 0:
            centered(scr, top + 15, "[ press ENTER to fly ]", curses.A_BOLD, w)
        scr.refresh()
        time.sleep(0.05)


def game_over(scr, g, hi, w):
    scr.nodelay(False)
    scr.erase()
    dim = (240, K_)
    t = max(1, (scr.getmaxyx()[0] - 16) // 2)
    draw_pixels(scr, t, (w - 24) // 2, PORTRAIT[0], tint=dim)
    centered(scr, t + 9, "G A M E   O V E R", cp(FIRE1) | curses.A_BOLD, w)
    centered(
        scr, t + 10, f"Your dragon scored {g.score}   (reached {g.theme['name']})", 0, w)
    centered(scr, t + 11, "NEW BEST!" if g.score >= hi and g.score > 0 else f"Best: {hi}",
             cp(GOLD) | curses.A_BOLD, w)
    centered(scr, t + 13, "R = fly again     Q = quit", curses.A_BOLD, w)
    scr.refresh()
    while True:
        k = scr.getch()
        if k in (ord("r"), ord("R")):
            scr.nodelay(True)
            return True
        if k in (ord("q"), ord("Q"), 27):
            return False


def main(scr):
    global CL
    curses.curs_set(0)
    curses.start_color()
    curses.use_default_colors()
    CL = Colors()
    scr.keypad(True)

    def fit():
        rows, cols = scr.getmaxyx()
        return cols - 1, rows - 3          # the game fills the whole terminal

    w, h = fit()
    if w < 52 or h < 16:
        raise SystemExit("Please enlarge your terminal to at least 54x19.")

    if not title_screen(scr, w, h):
        return
    g = Game(w, h)
    hi = 0
    paused = False
    scr.nodelay(True)
    while True:
        start = time.time()
        while (k := scr.getch()) != -1:
            if k in (ord("q"), ord("Q")):
                return
            if k == curses.KEY_RESIZE:
                curses.update_lines_cols()
                nw, nh = fit()
                if nw >= 52 and nh >= 16:
                    w, h = nw, nh
                    g = Game(w, h)         # new size -> fresh dungeon
                    paused = False
                continue
            if k in (ord("p"), ord("P")):
                paused = not paused
            elif not paused:
                if k in (ord("w"), ord("W"), curses.KEY_UP):
                    g.flap()
                elif k in (ord("f"), ord("F"), ord(" ")):
                    g.breathe()
        if not paused:
            g.update()
        hi = max(hi, g.score)
        draw_game(scr, g, hi, paused)
        if g.dead:
            if not game_over(scr, g, hi, w):
                return
            g.reset()
        time.sleep(max(0, FRAME - (time.time() - start)))


if __name__ == "__main__":
    curses.wrapper(main)
