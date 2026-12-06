"""
imagepro.py
this is so it acts as the image processing script
that other files can call to use
also pillow is required for this to work
"""
import os
import sys
import time
import atexit
import builtins
import re
import shutil
import textwrap
import ctypes
import msvcrt
try:
    from PIL import Image
except ImportError:
    sys.exit("Failed to import required modules. Please ensure you have Pillow installed.")

#   path to the assets folder

ASSETS_DIRECTORY = os.path.join(os.path.dirname(__file__), "assets")

# Shared terminal control sequences used by every game module.
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"
CLEAR_SCREEN = "\033[2J"
CURSOR_HOME = "\033[H"
RESET = "\033[0m"
_ANSI_RE = re.compile(r"\033\[[0-9;]*m")

#   resize filter thing

LANCZOS = getattr(Image, "Resampling", Image).LANCZOS

#   assets shi

def asset_path(name):
    return os.path.join(ASSETS_DIRECTORY, *name.split("/"))

def missing_images(names):
    return [amogus for amogus in names if not os.path.isfile(asset_path(amogus))]

def load_image(name, size, substitute):
    try: 
        with Image.open(asset_path(name)) as opened:
            return opened.convert("RGBA").resize(size, LANCZOS)
    except (OSError, ValueError, TypeError):
        return Image.new("RGBA", size, substitute)
    
#   terminal stuff

def _enable_windows_ansi():
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # standard output
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        os.system("")

#   colums then rows

def terminal_size():
    size = shutil.get_terminal_size((80, 24))
    return size.columns, size.lines

def flush():
    sys.stdout.flush()

def goto(row, col=1):
    """Move the terminal cursor to a one-based row and column."""
    sys.stdout.write(f"\033[{row};{col}H")
    flush()

def clear():
    sys.stdout.write(CLEAR_SCREEN + CURSOR_HOME)
    flush()

def hide_cursor():
    sys.stdout.write(HIDE_CURSOR)
    flush()

def show_cursor():
    try:
        sys.stdout.write(SHOW_CURSOR + RESET)
        flush()
    except Exception:
        pass

def setup_terminal():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    _enable_windows_ansi()
    atexit.register(show_cursor)

#   make images work,, text color is top pixel and background color is bottom pixel

def image_to_ansi(image):
    image = image.convert("RGB")
    width, height = image.size
    pixels = image.load()
    terminalLines = []

    for y in range(0, height, 2):
        lineParts = []
        lastColor = None
        for x in range(width):
            top = pixels[x, y]
            bottom = pixels[x, y + 1] if y + 1 < height else top
            if (top, bottom) != lastColor:
                lineParts.append(
                    f"\033[38;2;{top[0]};{top[1]};{top[2]}m"
                    f"\033[48;2;{bottom[0]};{bottom[1]};{bottom[2]}m"
                )
                lastColor = (top, bottom)
            lineParts.append("▀")
        lineParts.append("\033[0m")
        terminalLines.append("".join(lineParts))
    return terminalLines

_SPRITE_CACHE = {}

def rgb_grid_to_ansi(grid, brightness=1.0):
    """Convert a resized RGB pixel grid into ANSI half-block lines."""
    height = len(grid)
    width = len(grid[0]) if height else 0
    lines = []
    for y in range(0, height, 2):
        top = grid[y]
        bottom = grid[y + 1] if y + 1 < height else top
        pieces = []
        for x in range(width):
            tr, tg, tb = (min(255, int(channel * brightness)) for channel in top[x])
            br, bg, bb = (min(255, int(channel * brightness)) for channel in bottom[x])
            pieces.append(
                f"\033[38;2;{tr};{tg};{tb}m\033[48;2;{br};{bg};{bb}m▀"
            )
        pieces.append(RESET)
        lines.append("".join(pieces))
    return lines

def get_sprite(filename, width=50):
    """Load and cache an asset as ANSI lines plus its RGB pixel grid."""
    key = (filename, width)
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]
    path = asset_path(filename)
    try:
        with Image.open(path) as opened:
            img = opened.convert("RGB")
        height = max(1, int(img.height / img.width * width))
        img = img.resize((width, height), LANCZOS)
        pixels = img.load()
        grid = [[pixels[x, y] for x in range(width)] for y in range(height)]
        result = image_to_ansi(img), grid
    except (OSError, ValueError, TypeError, ZeroDivisionError):
        result = ([f"[Image not found: {filename}]"], None)
    _SPRITE_CACHE[key] = result
    return result

def sprite_column(lines):
    """Return a one-based column that centers ANSI sprite lines."""
    width = max((len(_ANSI_RE.sub("", line)) for line in lines), default=0)
    columns, _ = terminal_size()
    return max(1, (columns - width) // 2 + 1)

def draw_sprite_at(lines, row, col=None, x_offset=0, y_offset=0):
    """Draw ANSI sprite lines starting at a one-based terminal position."""
    if col is None:
        col = sprite_column(lines)
    for index, line in enumerate(lines):
        goto(row + index + y_offset, col + x_offset)
        sys.stdout.write(line)
    flush()

def _image_lines(filename, width, max_rows=None):
    path = asset_path(filename)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with Image.open(path) as opened:
        img = opened.convert("RGBA")

    background = Image.new("RGBA", img.size, (8, 14, 28, 255))
    background.alpha_composite(img)
    img = background.convert("RGB")
    columns, _ = terminal_size()
    width = max(1, min(int(width), columns - 2))
    height = max(2, int(round(img.height / img.width * width)))
    height += height % 2

    if max_rows is not None and height > max_rows * 2:
        height = max(2, int(max_rows * 2))
        height -= height % 2
        width = max(1, int(round(img.width * height / img.height)))

    img = img.resize((width, height), LANCZOS)
    return image_to_ansi(img), width

def show_image(filename, width=None, max_rows=None, top_row=None):
    columns, rows = terminal_size()
    if width is None:
        width = columns - 4
    if max_rows is None:
        max_rows = max(2, rows - 4)
    try:
        lines, pixel_width = _image_lines(filename, width, max_rows)
        image_rows = len(lines)
        left = max(1, (columns - pixel_width) // 2 + 1)
        if top_row is None:
            top_row = max(1, (rows - image_rows) // 2 + 1)
        for index, line in enumerate(lines):
            sys.stdout.write(f"\033[{top_row + index};{left}H{line}\033[0m")
        sys.stdout.write(f"\033[{min(rows, top_row + image_rows)};1H\033[0m")
        sys.stdout.flush()
        return image_rows
    except Exception as error:
        print(f"[Could not display {filename}: {error}]")
        return 0

def centered_text(text, top_row=None):
    columns, rows = terminal_size()
    lines = textwrap.dedent(str(text)).strip("\n").splitlines()
    if top_row is None:
        top_row = max(1, (rows - len(lines)) // 2 + 1)
    for index, line in enumerate(lines):
        clean = line.strip()
        left = max(1, (columns - len(clean)) // 2 + 1)
        sys.stdout.write(f"\033[{top_row + index};{left}H{clean}\033[K")
    sys.stdout.flush()
    return len(lines)

def center_block(text):
    return centered_text(text)

def center_padding(text):
    columns, _ = terminal_size()
    visible = _ANSI_RE.sub("", str(text))
    return " " * max(0, (columns - len(visible)) // 2)

def centered_print(*values, sep=" ", end="\n", file=None, flush=False):
    """Print centered lines, with the familiar print() arguments."""
    if file is not None and file is not sys.stdout:
        return builtins.print(*values, sep=sep, end=end, file=file, flush=flush)
    text = sep.join(str(value) for value in values)
    lines = textwrap.dedent(text).splitlines() or [""]
    for index, row in enumerate(lines):
        row = row.rstrip()
        if row.strip():
            sys.stdout.write(center_padding(row))
        sys.stdout.write(row)
        if index < len(lines) - 1:
            sys.stdout.write("\n")
    sys.stdout.write(end)
    if flush:
        sys.stdout.flush()

def show_screen(filename, text, width=None, gap=1):
    columns, rows = terminal_size()
    lines = textwrap.dedent(str(text)).strip("\n").splitlines()
    if width is None:
        width = columns - 4
    available_rows = max(2, rows - len(lines) - gap - 2)
    try:
        image_lines, pixel_width = _image_lines(filename, width, available_rows)
    except Exception as error:
        clear()
        centered_text(f"[Could not display {filename}: {error}]\n\n" + "\n".join(lines))
        return False
    image_rows = len(image_lines)
    total_rows = image_rows + gap + len(lines)
    first_row = max(1, (rows - total_rows) // 2 + 1)
    left = max(1, (columns - pixel_width) // 2 + 1)
    for index, line in enumerate(image_lines):
        sys.stdout.write(f"\033[{first_row + index};{left}H{line}\033[0m")
    centered_text("\n".join(lines), first_row + image_rows + gap)
    sys.stdout.flush()
    return True

#   keyboard stuff 
def normalize_key(char):
    if char in ("\r", "\n"):
        return "ENTER"
    if char == "\x1b":
        return "ESC"
    if char == "\x03":
        raise KeyboardInterrupt
    return char.lower()

class Keyboard:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def flush(self):
        while msvcrt.kbhit():
            msvcrt.getwch()

    def get(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout

        while True:
            if msvcrt.kbhit():
                key = msvcrt.getwch()
                if key in ("\x00", "\xe0"):
                    msvcrt.getwch()
                    return "OTHER"
                return normalize_key(key)
            if deadline is not None and time.monotonic() >= deadline:
                return None
            time.sleep(0.005)

def wait_for_key(valid_keys=None, prompt=None):
    if prompt:
        print(prompt, end="", flush=True)
    with Keyboard() as keyboard:
        keyboard.flush()
        while True:
            key = keyboard.get()
            if valid_keys is None or key in valid_keys:
                return key

def wait_enter(prompt=None):
    if prompt:
        center_block(prompt)
    return wait_for_key({"ENTER", " "})
