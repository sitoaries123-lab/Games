"""
pacman.py - the EAST path of the town: the Ghost Maze (a Pac-Man style game).

How it works
  * The maze is a grid of text (see MAZE below).
  * Every tile is one of YOUR images, shrunk to TILE x TILE pixels.
  * Each frame is built as ONE Pillow image, then printed in the terminal
    with helpers.image_to_ansi().  No Tkinter, no pygame.

pacman.play() returns:  "win"  "lose"  or  "quit"
"""

import random
import sys
import time

from PIL import Image

import helpers

# ==========================================
# IMAGES THIS MINIGAME NEEDS  (inside assets/pacman/)
# name -> (description, suggested size)
# ==========================================

WALL_IMG = "pacman/wall.png"
FLOOR_IMG = "pacman/floor.png"
PELLET_IMG = "pacman/pellet.png"
PLAYER_IMG = "pacman/player.png"
GHOST_IMG = "pacman/ghost.png"
WIN_IMG = "pacman/win.png"
LOSE_IMG = "pacman/lose.png"

ASSETS = {
    WALL_IMG: ("Maze wall tile (square)", (64, 64)),
    FLOOR_IMG: ("Floor tile behind everything (square)", (64, 64)),
    PELLET_IMG: ("Pellet - bold dot filling about half the picture, transparent PNG", (64, 64)),
    PLAYER_IMG: ("Your character, transparent PNG (square)", (64, 64)),
    GHOST_IMG: ("Ghost enemy, transparent PNG (square)", (64, 64)),
    WIN_IMG: ("Shown when you clear the maze (16:9)", (640, 360)),
    LOSE_IMG: ("Shown when the ghosts get you (16:9)", (640, 360)),
}

# ==========================================
# SETTINGS - change these to tune the game
# ==========================================

TILE = 4             # pixels per maze tile. Keep it EVEN (2, 4, 6, 8...).
                     # 4 -> each tile is 4 characters wide and 2 rows tall.
TICK = 0.14          # seconds per step (smaller = faster game)
START_LIVES = 3
GHOST_SPEED = 0.65   # 1.0 = as fast as you, 0.5 = half your speed
CHASE_CHANCE = 0.6   # how often a ghost heads toward you instead of wandering
RELEASE_TICKS = 15   # ghosts leave their start one by one, this many steps apart
PELLET_SCORE = 10

# ==========================================
# THE MAZE
#   #  wall      .  pellet      P  player start      G  ghost start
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

class Ghost:
    def __init__(self, start, release_at):
        self.start = start
        self.pos = start
        self.dir = (0, 0)
        self.release_at = release_at


class Game:
    def __init__(self):
        self.walls = set()
        self.pellets = set()
        self.ghost_starts = []
        self.player_start = None

        for y, row in enumerate(MAZE):
            for x, char in enumerate(row):
                if char == "#":
                    self.walls.add((x, y))
                elif char == ".":
                    self.pellets.add((x, y))
                elif char == "P":
                    self.player_start = (x, y)
                elif char == "G":
                    self.ghost_starts.append((x, y))

        self.lives = START_LIVES
        self.score = 0
        self.reset_positions()

    def reset_positions(self):
        self.player = self.player_start
        self.player_dir = (0, 0)   # direction we are moving
        self.wanted = (0, 0)       # direction the player asked for
        self.tick = 0
        self.ghost_progress = 0.0
        self.ghosts = [
            Ghost(start, (i + 1) * RELEASE_TICKS)
            for i, start in enumerate(self.ghost_starts)
        ]

    def is_open(self, pos):
        x, y = pos
        return 0 <= x < MAZE_W and 0 <= y < MAZE_H and pos not in self.walls

    def ghost_on_player(self):
        return any(g.pos == self.player for g in self.ghosts)

    def lose_life(self):
        self.lives -= 1
        return "lose" if self.lives <= 0 else "hit"

    def move_ghost(self, ghost):
        options = [d for d in DIRS.values() if self.is_open(_add(ghost.pos, d))]
        if not options:
            return

        # Don't turn around unless it is a dead end.
        reverse = (-ghost.dir[0], -ghost.dir[1])
        forward = [d for d in options if d != reverse]
        if forward:
            options = forward

        if random.random() < CHASE_CHANCE:
            def distance(d):
                nx, ny = _add(ghost.pos, d)
                return abs(nx - self.player[0]) + abs(ny - self.player[1])

            best = min(distance(d) for d in options)
            options = [d for d in options if distance(d) == best]

        ghost.dir = random.choice(options)
        ghost.pos = _add(ghost.pos, ghost.dir)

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

        if self.player in self.pellets:
            self.pellets.discard(self.player)
            self.score += PELLET_SCORE

        if not self.pellets:
            return "win"
        if self.ghost_on_player():
            return self.lose_life()

        # --- ghosts ---
        self.ghost_progress += GHOST_SPEED
        if self.ghost_progress >= 1.0:
            self.ghost_progress -= 1.0
            for ghost in self.ghosts:
                if self.tick >= ghost.release_at:
                    self.move_ghost(ghost)

        if self.ghost_on_player():
            return self.lose_life()

        return "playing"


# ==========================================
# DRAWING (Pillow)
# ==========================================

def _load_tile(name):
    img = Image.open(helpers.asset_path(name)).convert("RGBA")
    return img.resize((TILE, TILE), helpers.LANCZOS)


class Renderer:
    def __init__(self):
        self.floor = _load_tile(FLOOR_IMG)
        self.wall = _load_tile(WALL_IMG)
        self.pellet = _load_tile(PELLET_IMG)
        self.player = _load_tile(PLAYER_IMG)
        self.ghost = _load_tile(GHOST_IMG)

        # Walls and floor never change, so draw them only once.
        self.base = Image.new("RGB", (MAZE_W * TILE, MAZE_H * TILE), (0, 0, 0))
        for y, row in enumerate(MAZE):
            for x, char in enumerate(row):
                self._paste(self.base, self.floor, (x, y))
                if char == "#":
                    self._paste(self.base, self.wall, (x, y))

    @staticmethod
    def _paste(canvas, tile, cell):
        canvas.paste(tile, (cell[0] * TILE, cell[1] * TILE), tile)

    def frame(self, game):
        img = self.base.copy()
        for cell in game.pellets:
            self._paste(img, self.pellet, cell)
        for ghost in game.ghosts:
            self._paste(img, self.ghost, ghost.pos)
        self._paste(img, self.player, game.player)
        return img


def _draw(game, renderer, message=""):
    """Center maze and HUD together in the available terminal area."""
    columns, rows = helpers.terminal_size()
    maze_lines = helpers.image_to_ansi(renderer.frame(game))
    hud = [
        f"SCORE {game.score:<6}  LIVES {game.lives}  PELLETS LEFT {len(game.pellets):<4}",
        "Arrow keys / WASD = move    Q = leave the maze",
        message,
    ]
    total_rows = len(maze_lines) + len(hud) + 1
    top = max(1, (rows - total_rows) // 2 + 1)
    left = max(1, (columns - MAZE_W * TILE) // 2 + 1)
    for index, line in enumerate(maze_lines):
        sys.stdout.write(f"\033[{top + index};{left}H{line}\033[0m")
    hud_top = top + len(maze_lines) + 1
    for index, text in enumerate(hud):
        clean = text.strip()
        col = max(1, (columns - len(clean)) // 2 + 1)
        sys.stdout.write(f"\033[{hud_top + index};{col}H{clean}\033[K")
    sys.stdout.write("\033[J")
    sys.stdout.flush()


# ==========================================
# RUNNING THE MINIGAME
# ==========================================

def _needed_size():
    columns = MAZE_W * TILE
    rows = MAZE_H * TILE // 2 + HUD_LINES + 1
    return columns, rows


def _terminal_big_enough():
    """Ask the player to enlarge the window if the maze would not fit."""
    need_cols, need_rows = _needed_size()
    while True:
        cols, rows = helpers.terminal_size()
        if cols >= need_cols and rows >= need_rows:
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
        THE GHOST MAZE

        Ghosts haunt the old maze east of town.
        Eat every pellet to clear the maze.
        Touch a ghost and you lose a life. You have 3 lives.
        Move: arrow keys or W A S D     Leave: Q
        Ghosts wake up one by one - move fast!

        Press any key to start...
    """)
    return helpers.wait_for_key()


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
                    _draw(game, renderer, f"A ghost caught you!  Lives left: {game.lives}")
                    time.sleep(1.2)
                    game.reset_positions()
                    kb.flush()
                    _draw(game, renderer)

                else:  # "win" or "lose"
                    _draw(game, renderer)
                    time.sleep(0.8)
                    return state

                next_tick = max(next_tick + TICK, time.monotonic())
    finally:
        helpers.show_cursor()


def _result_screen(result):
    helpers.clear()
    if result == "win":
        helpers.show_screen(WIN_IMG, "The maze is silent. Every pellet is yours!\nPress any key to return to town...")
    else:
        helpers.show_screen(LOSE_IMG, "The ghosts got you...\nPress any key to return to town...")
    helpers.wait_for_key()


def play():
    """Run the whole minigame. Returns "win", "lose" or "quit"."""
    if not _terminal_big_enough():
        return "quit"

    _intro()

    game = Game()
    renderer = Renderer()
    result = _run(game, renderer)

    if result in ("win", "lose"):
        _result_screen(result)
    return result
