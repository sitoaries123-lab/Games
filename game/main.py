"""
main.py - THE LOST TOWN  (start the game by running this file)

    python main.py

Files that must be in the same folder:
    helpers.py   pacman.py   main.py   and the assets/ folder
"""

import sys

import helpers
import pacman
import mario

# ==========================================
# IMAGES THE TOWN NEEDS  (inside assets/)
# name -> (description, suggested size)
# ==========================================

ASSETS = {
    "menu.png": ("Title screen (16:9)", (640, 360)),
    "archway.png": ("The stone archway you arrive through (16:9)", (640, 360)),
    "town.png": ("Starting town / forest, shown while you choose a path (16:9)", (640, 360)),
}


def check_assets():
    """Every image is required. List the missing ones and stop."""
    all_assets = {**ASSETS, **pacman.ASSETS}
    missing = helpers.missing_assets(all_assets)
    if not missing:
        return True

    print("\nThe game needs these images before it can start.")
    print(f"Put them in this folder:\n  {helpers.ASSET_DIR}\n")
    for name in missing:
        description, (w, h) = all_assets[name]
        print(f"  {name:<18} {str(w) + 'x' + str(h):<9} {description}")
    print("\n(Run  python make_placeholders.py  to create temporary images.)")
    return False


# ==========================================
# SCREENS
# ==========================================

def title_screen():
    """Returns "1" (start) or "3" (exit)."""
    while True:
        helpers.clear()
        helpers.show_screen("menu.png", """
            THE LOST TOWN
            [1] START GAME     [2] HOW TO PLAY     [3] EXIT
        """)
        key = helpers.wait_for_key({"1", "2", "3"})

        if key == "2":
            helpers.clear()
            helpers.center_text("""
                HOW TO PLAY

                You start in a small town at the edge of a forest.
                Press 1, 2 or 3 to choose a path.
                The EAST path leads to the Ghost Maze.
                The WEST path leads to a one-level platform run.
                In the maze: arrows / W A S D to move, Q to leave.
                In the run: A / D or arrows to move, W / SPACE to jump.

                Press any key to go back...
            """)
            helpers.wait_for_key()
        else:
            return key


def ask_name():
    helpers.clear()
    helpers.center_text("What is your name, traveller?")
    columns, rows = helpers.terminal_size()
    sys.stdout.write(f"\033[{rows // 2 + 2};{max(1, (columns - 3) // 2)}H> ")
    sys.stdout.flush()
    name = input().strip()[:16]
    return name or "Adventurer"


def intro(name):
    helpers.clear()
    caption = f"{name} walks through the old stone archway...\nBehind you, the road fades into mist. Ahead, a quiet town waits.\nPress any key to continue..."
    helpers.show_screen("archway.png", caption)
    helpers.wait_for_key()


def town(player):
    message = ""

    while True:
        helpers.clear()
        east_note = " (cleared!)" if player["maze_cleared"] else ""
        west_note = " (cleared!)" if player.get("mario_cleared") else ""
        prompt = f"""
            {player['name']} stands in the town square. Three paths lead away.
            [1] North - the forest trail (not open yet)
            [2] East - the Ghost Maze{east_note}
            [3] West - the Riverland Run{west_note}
            [Q] Quit game
            {message}
        """
        helpers.show_screen("town.png", prompt)
        key = helpers.wait_for_key({"1", "2", "3", "q"})
        message = ""

        if key == "q":
            return
        elif key == "1":
            message = "Fallen trees block the forest trail. Maybe later..."
        elif key == "3":
            result = mario.play()
            if result == "win":
                player["mario_cleared"] = True
                message = "You reached the Riverland flag! The western trail is yours."
            else:
                message = "You return from the Riverland Run."
        elif key == "2":
            result = pacman.play()
            if result == "win":
                player["maze_cleared"] = True
                message = "You cleared the Ghost Maze! The townsfolk cheer."
            elif result == "lose":
                message = "The ghosts chased you out. You stumble back to town."
            else:
                message = "You turn back from the maze."


# ==========================================
# START
# ==========================================

def main():
    helpers.setup_terminal()

    if not check_assets():
        return 1

    player = {"name": "", "maze_cleared": False, "mario_cleared": False}

    try:
        if title_screen() == "3":
            print("\n Goodbye, adventurer!")
            return 0

        player["name"] = ask_name()
        intro(player["name"])
        town(player)
        print("\n Thanks for playing THE LOST TOWN!")
    except KeyboardInterrupt:
        print("\n\n Game closed.")
    finally:
        helpers.show_cursor()

    return 0


if __name__ == "__main__":
    sys.exit(main())
