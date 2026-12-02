import curses
import time
from PIL import Image, ImageDraw, ImageFont

# Bigger, multi-line ASCII art for the pet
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

PET_SAD = [
    r"      /\_/\           /\_/\      ",
    r"     / 0.0 \_________/ 0.0 \     ",
    r"    /                       \    ",
    r"   |      T           T      |   ",
    r"   |     ( T   ___   T )     |   ",
    r"   |          /   \          |   ",
    r"    \                       /    ",
    r"     \____/           \____/     "
]

# Bigger 3-frame animation when petting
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

def create_pet_gif(filename="pet_love.gif"):
    """Generates a larger, animated .gif file of the happy pet."""
    frames = []
    bg_color = (24, 24, 36)
    pet_color = (120, 255, 160)
    heart_color = (255, 105, 180)
    font = ImageFont.load_default()

    for idx, frame_lines in enumerate(PET_LOVE_FRAMES):
        img = Image.new("RGB", (360, 240), color=bg_color)
        draw = ImageDraw.Draw(img)

        draw.text((120, 15), "TAMAGOTCHI LOVE!", fill=(100, 220, 255), font=font)
        heart_y = 40 - (idx * 6)
        draw.text((55, heart_y), "<3  <3", fill=heart_color, font=font)
        draw.text((265, heart_y - 4), "<3  <3", fill=heart_color, font=font)

        y_pos = 65
        for line in frame_lines:
            clean_line = line.replace("♥", " ")
            draw.text((75, y_pos), clean_line, fill=pet_color, font=font)
            y_pos += 18

        frames.append(img)

    frames[0].save(
        filename,
        save_all=True,
        append_images=frames[1:],
        duration=250,
        loop=0
    )

def draw_centered(stdscr, y, text, attr=0):
    """Calculates horizontal center and draws text safely."""
    max_y, max_x = stdscr.getmaxyx()
    if 0 <= y < max_y:
        x = max(0, (max_x - len(text)) // 2)
        trimmed_text = text[: max_x - x - 1]
        if trimmed_text:
            try:
                stdscr.addstr(y, x, trimmed_text, attr)
            except curses.error:
                pass

def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(100)

    curses.start_color()
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
    curses.init_pair(2, curses.COLOR_YELLOW, curses.COLOR_BLACK)
    curses.init_pair(3, curses.COLOR_RED, curses.COLOR_BLACK)
    curses.init_pair(4, curses.COLOR_CYAN, curses.COLOR_BLACK)
    curses.init_pair(5, curses.COLOR_MAGENTA, curses.COLOR_BLACK)

    hunger = 20
    last_tick = time.time()
    status_msg = "Your pet is happy to see you!"
    pet_anim_end = 0.0

    # Total vertical height of our UI block (title + 8 art lines + stats + controls)
    ui_height = 17

    while True:
        max_y, max_x = stdscr.getmaxyx()
        stdscr.erase()

        # Require enough room for the larger pet art
        if max_y < ui_height + 2 or max_x < 56:
            draw_centered(stdscr, max_y // 2 - 1, "Terminal window is too small!", curses.color_pair(3) | curses.A_BOLD)
            draw_centered(stdscr, max_y // 2, f"Current: {max_x}x{max_y} | Needed: 56x{ui_height + 2}")
            draw_centered(stdscr, max_y // 2 + 1, "Drag the terminal taller/wider or press Q to quit.")
            stdscr.refresh()
            if stdscr.getch() in (ord('q'), ord('Q')):
                break
            continue

        current_time = time.time()
        if current_time - last_tick >= 2.0:
            hunger = min(100, hunger + 10)
            last_tick = current_time

        if current_time < pet_anim_end:
            frame_index = int((current_time * 6) % len(PET_LOVE_FRAMES))
            art = PET_LOVE_FRAMES[frame_index]
            color = curses.color_pair(5)
            mood_text = "LOVED <3"
        elif hunger < 40:
            art = PET_HAPPY
            color = curses.color_pair(1)
            mood_text = "HAPPY"
        elif hunger < 75:
            art = PET_NEUTRAL
            color = curses.color_pair(2)
            mood_text = "HUNGRY"
        else:
            art = PET_SAD
            color = curses.color_pair(3)
            mood_text = "SAD & STARVING"

        # Calculate starting Y row so the entire block is vertically centered
        start_y = max(1, (max_y - ui_height) // 2)

        # Draw centered title
        draw_centered(stdscr, start_y, "=== TERMINAL TAMAGOTCHI ===", curses.color_pair(4) | curses.A_BOLD)

        # Draw centered giant pet art
        for idx, line in enumerate(art):
            draw_centered(stdscr, start_y + 2 + idx, line, color | curses.A_BOLD)

        # Draw centered stats & progress bar
        bar_length = 24
        filled = int((hunger / 100) * bar_length)
        hunger_bar = "#" * filled + "-" * (bar_length - filled)

        draw_centered(stdscr, start_y + 11, f"Mood: {mood_text}", color | curses.A_BOLD)
        draw_centered(stdscr, start_y + 12, f"Hunger: [{hunger_bar}] {hunger}%")
        draw_centered(stdscr, start_y + 14, f"Log: {status_msg}")
        draw_centered(stdscr, start_y + 16, "Controls: [F] Feed Pet   [P] Pet & Make GIF   [Q] Quit", curses.color_pair(4))

        stdscr.refresh()

        key = stdscr.getch()
        if key in (ord('q'), ord('Q')):
            break
        elif key in (ord('f'), ord('F')):
            if hunger == 0:
                status_msg = "Your pet is already completely full!"
            else:
                hunger = max(0, hunger - 25)
                status_msg = "Yum! You fed your pet."
        elif key in (ord('p'), ord('P')):
            if hunger >= 75:
                status_msg = "Too hungry to play! Feed me first."
            else:
                pet_anim_end = current_time + 2.5
                create_pet_gif("pet_love.gif")
                status_msg = "Purr! Saved animated 'pet_love.gif' to your folder!"

if __name__ == "__main__":
    curses.wrapper(main)