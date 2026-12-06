"""
helpers.py - shared tools used by the whole game.

  * show_image()      prints a picture inside the terminal (Pillow only)
  * image_to_ansi()   turns any Pillow image into terminal lines
  * Keyboard          reads single key presses (no ENTER needed)
  * clear / slow_print / wait_for_key ...

No Tkinter, no pygame - just Pillow and the standard library.
"""
import atexit
import os
import shutil
import sys
import textwrap
import time

from PIL import Image

if os.name == "nt":
    import msvcrt
else:
    import select
    import termios
    import tty


# ==========================================
# WHERE THE IMAGES LIVE
# ==========================================
# The "assets" folder must sit NEXT TO the .py files.
# (We build the path from this file's location, so the game works
#  no matter which folder you start it from.)

ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# Best resize filter. Works on old and new Pillow versions.
LANCZOS = getattr(Image, "Resampling", Image).LANCZOS


def asset_path(name):
    """'pacman/wall.png' -> full path inside the assets folder."""
    return os.path.join(ASSET_DIR, *name.split("/"))


def missing_assets(names):
    """Return the asset names that do not exist yet."""
    return [n for n in names if not os.path.isfile(asset_path(n))]


def load_image(name, size, fallback):
    """Load and resize an asset, or create a solid-color fallback image.

    Tile-based games use this so an unreadable image cannot crash rendering.
    ``name`` is relative to the shared assets folder and ``size`` is a
    ``(width, height)`` tuple in pixels.
    """
    try:
        with Image.open(asset_path(name)) as opened:
            return opened.convert("RGBA").resize(size, LANCZOS)
    except (OSError, ValueError, TypeError):
        return Image.new("RGBA", size, fallback)


# ==========================================
# TERMINAL SETUP
# ==========================================

def _enable_windows_ansi():
    """Windows needs 'virtual terminal processing' switched on for colours."""
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # standard output
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        os.system("")  # old trick that also switches it on


def setup_terminal():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if os.name == "nt":
        _enable_windows_ansi()
    atexit.register(show_cursor)


def terminal_size():
    """(columns, rows) of the terminal window."""
    size = shutil.get_terminal_size((80, 24))
    return size.columns, size.lines


def clear():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def hide_cursor():
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()


def show_cursor():
    try:
        sys.stdout.write("\033[?25h\033[0m")
        sys.stdout.flush()
    except Exception:
        pass


def slow_print(text, delay=0.02):
    for char in text:
        print(char, end="", flush=True)
        time.sleep(delay)
    print()


# ==========================================
# SHOWING IMAGES IN THE TERMINAL
# ==========================================

def image_to_ansi(img):
    """
    Convert a Pillow image into a list of terminal lines.

    Every character is a half block "▀": its text colour is the TOP pixel
    and its background colour is the BOTTOM pixel, so one character shows
    two pixels. Colours are only re-sent when they change (much faster).
    """
    img = img.convert("RGB")
    width, height = img.size
    pixels = img.load()
    lines = []

    for y in range(0, height, 2):
        parts = []
        last = None
        for x in range(width):
            top = pixels[x, y]
            bottom = pixels[x, y + 1] if y + 1 < height else top
            if (top, bottom) != last:
                parts.append(
                    f"\033[38;2;{top[0]};{top[1]};{top[2]}m"
                    f"\033[48;2;{bottom[0]};{bottom[1]};{bottom[2]}m"
                )
                last = (top, bottom)
            parts.append("▀")
        parts.append("\033[0m")
        lines.append("".join(parts))

    return lines


def _image_lines(filename, width, max_rows=None):
    """Load an asset, scale it for terminal cells, and return colored lines."""
    path = asset_path(filename)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)

    with Image.open(path) as opened:
        img = opened.convert("RGBA")

    # Blend transparent sprites over a dark background before terminal output.
    background = Image.new("RGBA", img.size, (8, 14, 28, 255))
    background.alpha_composite(img)
    img = background.convert("RGB")

    columns, _ = terminal_size()
    width = max(1, min(int(width), columns - 2))
    # A terminal cell is roughly twice as tall as it is wide; half-blocks use
    # two image pixels per cell row, so this keeps the source aspect ratio.
    height = max(2, int(round(img.height / img.width * width)))
    height += height % 2
    if max_rows is not None and height > max_rows * 2:
        height = max(2, int(max_rows * 2))
        height -= height % 2
        width = max(1, int(round(img.width * height / img.height)))

    # LANCZOS is sharp for photographic/painted scenes when reducing them.
    img = img.resize((width, height), LANCZOS)
    return image_to_ansi(img), width


def show_image(filename, width=None, max_rows=None, top_row=None):
    """Render an asset centered in the terminal; return its terminal row count."""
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


def center_text(text, top_row=None):
    """Print a multiline block centered horizontally, optionally at a row."""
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
    """Compatibility name used by story/game modules for centered text."""
    return center_text(text)


def show_screen(filename, text, width=None, gap=1):
    """Center a scene image and its caption/menu together as one screen block."""
    columns, rows = terminal_size()
    lines = textwrap.dedent(str(text)).strip("\n").splitlines()
    if width is None:
        width = columns - 4
    # Reserve room for the text and a small margin, then let the image use the
    # remaining terminal height. Wider terminals therefore show more detail.
    available_rows = max(2, rows - len(lines) - gap - 2)
    try:
        image_lines, pixel_width = _image_lines(filename, width, available_rows)
    except Exception as error:
        clear()
        center_text(f"[Could not display {filename}: {error}]\n\n" + "\n".join(lines))
        return False
    image_rows = len(image_lines)
    total_rows = image_rows + gap + len(lines)
    first_row = max(1, (rows - total_rows) // 2 + 1)
    left = max(1, (columns - pixel_width) // 2 + 1)
    for index, line in enumerate(image_lines):
        sys.stdout.write(f"\033[{first_row + index};{left}H{line}\033[0m")
    center_text("\n".join(lines), first_row + image_rows + gap)
    sys.stdout.flush()
    return True


# ==========================================
# KEYBOARD (single key presses, no ENTER)
# ==========================================

_WINDOWS_ARROWS = {"H": "UP", "P": "DOWN", "K": "LEFT", "M": "RIGHT"}
_UNIX_ARROWS = {b"A": "UP", b"B": "DOWN", b"C": "RIGHT", b"D": "LEFT"}


def _normalize(char):
    if char in ("\r", "\n"):
        return "ENTER"
    if char == "\x1b":
        return "ESC"
    if char == "\x03":
        raise KeyboardInterrupt
    return char.lower()


class Keyboard:
    """
    Use it like this:

        with Keyboard() as kb:
            key = kb.get(timeout=0.1)   # None if nothing was pressed

    Keys come back as: "UP" "DOWN" "LEFT" "RIGHT" "ENTER" "ESC",
    or the lowercase character ("w", "q", "1", ...).
    Anything unknown comes back as "OTHER".
    """

    def __enter__(self):
        self.fd = None
        self.old = None
        if os.name != "nt" and sys.stdin.isatty():
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """Restore terminal settings after keyboard input ends."""
        if self.fd is not None and self.old is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
        return False

    def flush(self):
        """Throw away keys that were pressed earlier."""
        if os.name == "nt":
            while msvcrt.kbhit():
                msvcrt.getwch()
        elif self.fd is not None:
            termios.tcflush(self.fd, termios.TCIFLUSH)

    def get(self, timeout=None):
        if os.name == "nt":
            return self._get_windows(timeout)
        return self._get_unix(timeout)

    def _get_windows(self, timeout):
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            if msvcrt.kbhit():
                char = msvcrt.getwch()
                if char in ("\x00", "\xe0"):  # arrow / function keys
                    return _WINDOWS_ARROWS.get(msvcrt.getwch(), "OTHER")
                return _normalize(char)
            if deadline is not None and time.monotonic() >= deadline:
                return None
            time.sleep(0.005)

    def _get_unix(self, timeout):
        if self.fd is None:  # not a real terminal: nothing to read
            if timeout:
                time.sleep(timeout)
            return None

        ready, _, _ = select.select([self.fd], [], [], timeout)
        if not ready:
            return None

        data = os.read(self.fd, 1)
        if not data:
            return "ESC"

        if data == b"\x1b":
            # Arrow keys arrive as ESC [ A  (3 bytes). Collect the rest.
            rest = b""
            while len(rest) < 8 and select.select([self.fd], [], [], 0.01)[0]:
                rest += os.read(self.fd, 1)
            if not rest:
                return "ESC"
            if rest[:1] in (b"[", b"O") and len(rest) == 2:
                return _UNIX_ARROWS.get(rest[1:2], "OTHER")
            return "OTHER"

        if data[0] >= 0x80:
            return "OTHER"
        return _normalize(data.decode("ascii", "ignore"))


def wait_for_key(valid=None, prompt=None):
    """
    Wait for ONE key press and return it.
    valid = optional set of accepted keys, e.g. {"1", "2", "3"}
    """
    if prompt:
        print(prompt, end="", flush=True)

    with Keyboard() as kb:
        kb.flush()
        while True:
            key = kb.get()
            if valid is None or key in valid:
                return key



def wait_enter(prompt=None):
    """Wait for Enter or Space, optionally showing a centered prompt."""
    if prompt:
        center_block(prompt)
    return wait_for_key({"ENTER", " "})
