import curses
import time

# ASCII art "images" for the pet's different moods
PET_HAPPY = [
    r"   /\_/\   ",
    r"  ( ^.^ )  ",
    r"  (  _  )  ",
    r"   u   u   "
]

PET_NEUTRAL = [
    r"   /\_/\   ",
    r"  ( o.o )  ",
    r"  (  _  )  ",
    r"   u   u   "
]

PET_SAD = [
    r"   /\_/\   ",
    r"  ( T_T )  ",
    r"  (  _  )  ",
    r"   u   u   "
]

def main(stdscr):
    # Setup curses screen
    curses.curs_set(0)          # Hide the blinking cursor
    stdscr.nodelay(True)        # Make getch() non-blocking so the game runs in real-time
    stdscr.timeout(100)         # Refresh input check every 100ms

    # Setup terminal colors
    curses.start_color()
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)   # Happy
    curses.init_pair(2, curses.COLOR_YELLOW, curses.COLOR_BLACK)  # Neutral
    curses.init_pair(3, curses.COLOR_RED, curses.COLOR_BLACK)     # Sad
    curses.init_pair(4, curses.COLOR_CYAN, curses.COLOR_BLACK)    # UI / Borders

    # Pet stats (0 = full/happy, 100 = starving/sad)
    hunger = 20
    last_tick = time.time()
    status_msg = "Your pet is happy to see you!"

    while True:
        current_time = time.time()
        
        # Increase hunger every 2 seconds
        if current_time - last_tick >= 2.0:
            hunger = min(100, hunger + 10)
            last_tick = current_time

        # Determine pet art, color, and mood based on hunger
        if hunger < 40:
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

        # Clear screen and draw UI
        stdscr.erase()
        
        # Draw title box
        stdscr.attron(curses.color_pair(4))
        stdscr.addstr(1, 2, "=== TERMINAL TAMAGOTCHI ===")
        stdscr.attroff(curses.color_pair(4))

        # Draw Pet ASCII Art
        for idx, line in enumerate(art):
            stdscr.addstr(3 + idx, 8, line, color | curses.A_BOLD)

        # Draw Stats & Progress Bar
        bar_length = 20
        filled = int((hunger / 100) * bar_length)
        hunger_bar = "█" * filled + "-" * (bar_length - filled)

        stdscr.addstr(8, 2, f"Mood:   {mood_text}", color | curses.A_BOLD)
        stdscr.addstr(9, 2, f"Hunger: [{hunger_bar}] {hunger}%")
        stdscr.addstr(11, 2, f"Log: {status_msg}")

        # Draw Controls
        stdscr.attron(curses.color_pair(4))
        stdscr.addstr(13, 2, "Controls: [F] Feed Pet   [P] Pet/Play   [Q] Quit")
        stdscr.attroff(curses.color_pair(4))

        stdscr.refresh()

        # Handle keyboard input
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
                status_msg = "Purr... Your pet loves the attention!"

if __name__ == "__main__":
    curses.wrapper(main)