"""
pacman.py - the EAST path of Ronoa: the SPIRIT MAZE (a Pac-Man style game).

Story: spirits haunt the old maze east of the town. They are fed by glowing
orbs. Collect EVERY orb and the spirits starve and fade away.

How it works
  * The maze is a grid of text (see MAZE below).
  * Every tile is one of YOUR images, scaled to the biggest size that fits
    your terminal window (so a full-screen window gives a bigger maze).
  * Each frame is built as ONE Pillow image, then printed in the terminal
    with helpers.image_to_ansi().  No Tkinter, no pygame.
  * The maze and its text are always centered in the window.

pacman.play() returns:  "win"  "lose"  or  "quit"
"""

import random
import sys
import time

import helpers

# ==========================================
# IMAGES THIS MINIGAME NEEDS  (inside assets/pacman/)
# name -> (description, suggested size)
# ==========================================

WALL_IMG = "pacman/wall.png"
FLOOR_IMG = "pacman/floor.png"
ORB_IMG = "pacman/pellet.png"
PLAYER_IMG = "pacman/player.png"
SPIRIT_IMG = "pacman/ghost.png"
WIN_IMG = "pacman/win.png"
LOSE_IMG = "pacman/lose.png"

ASSETS = {
    WALL_IMG: ("Maze wall tile (square)", (64, 64)),
    FLOOR_IMG: ("Floor tile behind everything (square)", (64, 64)),
    ORB_IMG: ("Glowing orb - bold dot filling about half the picture, transparent PNG", (64, 64)),
    PLAYER_IMG: ("Your hero, transparent PNG (square)", (64, 64)),
    SPIRIT_IMG: ("Spirit enemy, transparent PNG (square)", (64, 64)),
    WIN_IMG: ("Shown when every orb is collected and the spirits fade (16:9)", (640, 360)),
    LOSE_IMG: ("Shown when the spirits get you (16:9)", (640, 360)),
}

# ==========================================
# SETTINGS - change these to tune the game
# ==========================================

MAX_TILE = 10          # biggest tile size in pixels (always kept EVEN)
MIN_TILE = 2
TICK = 0.14            # seconds per step (smaller = faster game)
START_LIVES = 3
SPIRIT_SPEED_FULL = 0.70   # spirit speed while ALL orbs are still on the map
SPIRIT_SPEED_LOW = 0.40    # spirit speed when almost no orbs are left (starving)
CHASE_CHANCE = 0.6     # how often a spirit heads toward you instead of wandering
RELEASE_TICKS = 15     # spirits leave their start one by one, this many steps apart
ORB_SCORE = 10

# ==========================================
# THE MAZE
#   #  wall      .  orb      P  player start      G  spirit start
# ==========================================

MAZE = [
    "###################",
    "#........#........#",
    "#.##.###.#.###.##.#",
    "#.................#",
    "#.##.#.#####.#.##.#",
    "#....#..GGG..#....#",
    "#.##.#.#####.#.##.#",
    "#.................#",
    "#.##.###.#.###.##.#",
    "#........P........#",
    "###################",
]

MAZE_W = len(MAZE[0])
MAZE_H = len(MAZE)

DIRS = {"UP": (0, -1), "DOWN": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0)}
KEYMAP = {
    "UP": "UP", "w": "UP",
    "DOWN": "DOWN", "s": "DOWN",
    "LEFT": "LEFT", "a": "LEFT",
    "RIGHT": "RIGHT", "d": "RIGHT",
}

HUD_LINES = 3


def _add(pos, direction):
    return (pos[0] + direction[0], pos[1] + direction[1])


# ==========================================
# GAME LOGIC (no drawing in here)
# ==========================================

class Spirit:
    def __init__(self, start, release_at):
        self.start = start
        self.pos = start
        self.dir = (0, 0)
        self.release_at = release_at


class Game:
    def __init__(self):
        self.walls = set()
        self.orbs = set()
        self.spirit_starts = []
        self.player_start = None

        for y, row in enumerate(MAZE):
            for x, char in enumerate(row):
                if char == "#":
                    self.walls.add((x, y))
                elif char == ".":
                    self.orbs.add((x, y))
                elif char == "P":
                    self.player_start = (x, y)
                elif char == "G":
                    self.spirit_starts.append((x, y))

        self.total_orbs = len(self.orbs)
        self.lives = START_LIVES
        self.score = 0
        self.reset_positions()

    def reset_positions(self):
        self.player = self.player_start
        self.player_dir = (0, 0)   # direction we are moving
        self.wanted = (0, 0)       # direction the player asked for
        self.tick = 0
        self.spirit_progress = 0.0
        self.spirits = [
            Spirit(start, (i + 1) * RELEASE_TICKS)
            for i, start in enumerate(self.spirit_starts)
        ]

    # --- the orbs feed the spirits ---
    def orb_ratio(self):
        return len(self.orbs) / self.total_orbs if self.total_orbs else 0.0

    def spirit_speed(self):
        ratio = self.orb_ratio()
        return SPIRIT_SPEED_LOW + (SPIRIT_SPEED_FULL - SPIRIT_SPEED_LOW) * ratio

    def fade_level(self):
        """0 = strong, 1 = weakening, 2 = nearly starved (used for drawing)."""
        ratio = self.orb_ratio()
        return 0 if ratio > 0.5 else 1 if ratio > 0.2 else 2

    def is_open(self, pos):
        x, y = pos
        return 0 <= x < MAZE_W and 0 <= y < MAZE_H and pos not in self.walls

    def spirit_on_player(self):
        return any(s.pos == self.player for s in self.spirits)

    def lose_life(self):
        self.lives -= 1
        return "lose" if self.lives <= 0 else "hit"

    def move_spirit(self, spirit):
        options = [d for d in DIRS.values() if self.is_open(_add(spirit.pos, d))]
        if not options:
            return

        # Don't turn around unless it is a dead end.
        reverse = (-spirit.dir[0], -spirit.dir[1])
        forward = [d for d in options if d != reverse]
        if forward:
            options = forward

        if random.random() < CHASE_CHANCE:
            def distance(d):
                nx, ny = _add(spirit.pos, d)
                return abs(nx - self.player[0]) + abs(ny - self.player[1])

            best = min(distance(d) for d in options)
            options = [d for d in options if distance(d) == best]

        spirit.dir = random.choice(options)
        spirit.pos = _add(spirit.pos, spirit.dir)

    def step(self):
        """
        Advance the game by one tick.
        Returns "playing", "hit" (lost a life), "lose" (no lives) or "win".
        """
        self.tick += 1

        # --- player ---
        if self.wanted != (0, 0) and self.is_open(_add(self.player, self.wanted)):
            self.player_dir = self.wanted
        if self.player_dir != (0, 0):
            target = _add(self.player, self.player_dir)
            if self.is_open(target):
                self.player = target

        if self.player in self.orbs:
            self.orbs.discard(self.player)
            self.score += ORB_SCORE

        if not self.orbs:
            return "win"          # the last orb is gone: the spirits starve
        if self.spirit_on_player():
            return self.lose_life()

        # --- spirits (slower and weaker the fewer orbs remain) ---
        self.spirit_progress += self.spirit_speed()
        if self.spirit_progress >= 1.0:
            self.spirit_progress -= 1.0
            for spirit in self.spirits:
                if self.tick >= spirit.release_at:
                    self.move_spirit(spirit)

        if self.spirit_on_player():
            return self.lose_life()

        return "playing"


# ==========================================
# DRAWING (Pillow)
# ==========================================

def choose_tile():
    """Biggest even tile size that fits the window (0 if even the smallest does not)."""
    columns, rows = helpers.terminal_size()
    by_width = (columns - 2) // MAZE_W
    by_height = ((rows - HUD_LINES - 3) * 2) // MAZE_H
    tile = min(by_width, by_height, MAX_TILE)
    tile -= tile % 2
    return tile if tile >= MIN_TILE else 0


def _load_tile(name, tile, fallback):
    return helpers.load_image(name, (tile, tile), fallback)


def _with_alpha(img, factor):
    """A copy of a transparent picture, made see-through by `factor` (0..1)."""
    out = img.copy()
    alpha = out.getchannel("A").point(lambda v: int(v * factor))
    out.putalpha(alpha)
    return out


class Renderer:
    def __init__(self, tile):
        from PIL import Image

        self.Image = Image
        self.tile = tile
        self.floor = _load_tile(FLOOR_IMG, tile, (24, 28, 52, 255))
        self.wall = _load_tile(WALL_IMG, tile, (70, 90, 170, 255))
        self.orb = _load_tile(ORB_IMG, tile, (255, 214, 96, 0))
        if self.orb.getchannel("A").getextrema()[1] == 0:   # no picture: draw a dot
            from PIL import ImageDraw
            r = max(1, tile // 4)
            c = tile // 2
            ImageDraw.Draw(self.orb).ellipse([c - r, c - r, c + r, c + r], fill=(255, 214, 96, 255))
        self.player = _load_tile(PLAYER_IMG, tile, (120, 220, 140, 255))
        spirit = _load_tile(SPIRIT_IMG, tile, (200, 120, 255, 255))
        # strong, weakening, nearly starved
        self.spirit_levels = [spirit, _with_alpha(spirit, 0.75), _with_alpha(spirit, 0.5)]

        # Walls and floor never change, so draw them only once.
        self.base = Image.new("RGB", (MAZE_W * tile, MAZE_H * tile), (0, 0, 0))
        for y, row in enumerate(MAZE):
            for x, char in enumerate(row):
                self._paste(self.base, self.floor, (x, y))
                if char == "#":
                    self._paste(self.base, self.wall, (x, y))

    def _paste(self, canvas, sprite, cell):
        canvas.paste(sprite, (cell[0] * self.tile, cell[1] * self.tile), sprite)

    def frame(self, game, spirit_alpha=None):
        img = self.base.copy()
        for cell in game.orbs:
            self._paste(img, self.orb, cell)
        if spirit_alpha is None:
            sprite = self.spirit_levels[game.fade_level()]
        else:
            sprite = _with_alpha(self.spirit_levels[0], max(0.0, spirit_alpha))
        if spirit_alpha is None or spirit_alpha > 0:
            for spirit in game.spirits:
                self._paste(img, sprite, spirit.pos)
        self._paste(img, self.player, game.player)
        return img


def _draw(game, renderer, message="", spirit_alpha=None):
    """Center maze and HUD together in the available terminal area."""
    columns, rows = helpers.terminal_size()
    maze_lines = helpers.image_to_ansi(renderer.frame(game, spirit_alpha))
    hud = [
        f"SCORE {game.score:<6}  LIVES {game.lives}  ORBS LEFT {len(game.orbs):<4}",
        "Arrow keys / WASD = move    Q = leave the maze",
        message,
    ]
    total_rows = len(maze_lines) + len(hud) + 1
    top = max(1, (rows - total_rows) // 2 + 1)
    left = max(1, (columns - MAZE_W * renderer.tile) // 2 + 1)
    for index, line in enumerate(maze_lines):
        sys.stdout.write(f"\033[{top + index};{left}H{line}\033[0m")
    hud_top = top + len(maze_lines) + 1
    for index, text in enumerate(hud):
        clean = text.strip()
        col = max(1, (columns - len(clean)) // 2 + 1)
        sys.stdout.write(f"\033[{hud_top + index};1H\033[2K\033[{hud_top + index};{col}H{clean}")
    sys.stdout.flush()


# ==========================================
# RUNNING THE MINIGAME
# ==========================================

def _terminal_big_enough():
    """Ask the player to enlarge the window if even the smallest maze would not fit."""
    need_cols = MAZE_W * MIN_TILE + 2
    need_rows = MAZE_H * MIN_TILE // 2 + HUD_LINES + 4
    while True:
        cols, rows = helpers.terminal_size()
        if choose_tile():
            return True
        helpers.clear()
        helpers.center_text(
            f"The maze needs a bigger terminal window.\n"
            f"Needed: {need_cols} x {need_rows}    Yours: {cols} x {rows}\n\n"
            "Enlarge the window or zoom out, then press any key.\n"
            "Press Q to go back to town."
        )
        if helpers.wait_for_key() == "q":
            return False


def _intro():
    helpers.clear()
    helpers.center_text("""
        THE SPIRIT MAZE

        Spirits haunt the old maze east of Ronoa.
        They are fed by the glowing orbs scattered in the corridors.
        Collect EVERY orb and the spirits will starve and fade away.
        The fewer orbs remain, the slower and weaker the spirits get.
        Touch a spirit and you lose a life. You have 3 lives.
        Move: arrow keys or W A S D     Leave: Q
        Spirits wake up one by one - move fast!

        Press any key to start...
    """)
    return helpers.wait_for_key()


def _fade_spirits(game, renderer):
    """The last orb is gone: the spirits fade out, one soft step at a time."""
    steps = 8
    for i in range(steps + 1):
        _draw(game, renderer, "The orbs are gone... the spirits fade away!",
              spirit_alpha=0.75 * (1 - i / steps))
        time.sleep(0.15)


def _run(game, renderer):
    helpers.clear()
    helpers.hide_cursor()
    try:
        with helpers.Keyboard() as kb:
            kb.flush()
            _draw(game, renderer)
            next_tick = time.monotonic() + TICK

            while True:
                # Read keys until it is time for the next step.
                while True:
                    remaining = next_tick - time.monotonic()
                    if remaining <= 0:
                        break
                    key = kb.get(remaining)
                    if key is None:
                        break
                    if key in ("q", "ESC"):
                        return "quit"
                    direction = KEYMAP.get(key)
                    if direction:
                        game.wanted = DIRS[direction]

                state = game.step()

                if state == "playing":
                    _draw(game, renderer)

                elif state == "hit":
                    _draw(game, renderer, f"A spirit caught you!  Lives left: {game.lives}")
                    time.sleep(1.2)
                    game.reset_positions()
                    kb.flush()
                    _draw(game, renderer)

                elif state == "win":
                    _fade_spirits(game, renderer)
                    time.sleep(0.5)
                    return "win"

                else:  # "lose"
                    _draw(game, renderer)
                    time.sleep(0.8)
                    return "lose"

                next_tick = max(next_tick + TICK, time.monotonic())
    finally:
        helpers.show_cursor()


def _result_screen(result):
    helpers.clear()
    if result == "win":
        helpers.show_screen(WIN_IMG, "Every orb is gone. The spirits fade into the night, starved of their power!\n"
                                     "Press any key to return to town...")
    else:
        helpers.show_screen(LOSE_IMG, "The spirits caught you...\nPress any key to return to town...")
    helpers.wait_for_key()


def play():
    """Run the whole minigame. Returns "win", "lose" or "quit"."""
    if not _terminal_big_enough():
        return "quit"

    _intro()

    # (Re)check the size: the player may have resized the window meanwhile.
    if not _terminal_big_enough():
        return "quit"
    game = Game()
    renderer = Renderer(choose_tile())
    result = _run(game, renderer)

    if result in ("win", "lose"):
        _result_screen(result)
    return result