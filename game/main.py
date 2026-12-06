"""Ronoa: story campaign launcher for the terminal game."""
import sys

import DungeonGame
import helpers
import mario
import pacman
import story

# Only these images are needed to open the game and enter its playable routes.
# Story illustrations are optional: missing ones are listed before the story,
# while the dialogue remains playable without placeholder art.
ASSETS = {
    "menu.png": ("Main menu artwork (16:9)", (640, 360)),
    "town.jpg": ("Top-down town map (16:9)", (640, 360)),
}


def check_assets():
    required = {**ASSETS, **pacman.ASSETS, **mario.ASSETS}
    missing = helpers.missing_assets(required)
    if not missing:
        return True

    lines = ["RONOA IS MISSING REQUIRED GAME IMAGES", ""]
    for name in missing:
        description, (width, height) = required[name]
        lines.append(f"{name} ({width}x{height}) — {description}")
    lines += ["", f"Put them under: {helpers.ASSET_DIR}", "", "Press any key to exit..."]
    helpers.clear()
    helpers.center_block("\n".join(lines))
    helpers.wait_for_key()
    return False


def _story_image_notice():
    missing = helpers.missing_assets(story.ASSETS)
    if not missing:
        return
    lines = ["STORY ART NOT FOUND — dialogue will still play", ""]
    for name in missing:
        description, (width, height) = story.ASSETS[name]
        lines.append(f"{name} ({width}x{height})")
    lines += ["", f"Put these under: {helpers.ASSET_DIR}", "", "Press any key to continue..."]
    helpers.clear()
    helpers.center_block("\n".join(lines))
    helpers.wait_for_key()


def _message(text):
    helpers.clear()
    helpers.center_block(f"{text}\n\nPress any key to continue...")
    helpers.wait_for_key()


def _ask_name():
    helpers.clear()
    helpers.center_block("What is your name, traveller?")
    columns, rows = helpers.terminal_size()
    prompt = "> "
    sys.stdout.write(f"\033[{rows // 2 + 2};{max(1, (columns - len(prompt)) // 2 + 1)}H{prompt}")
    sys.stdout.flush()
    return input().strip()[:16] or "Adventurer"


def _run_east(state):
    result = pacman.play()
    if result == "win":
        state["spirit_army_cleared"] = True
        _message("Every orb has been gathered. The spirits fade away and the eastern road falls silent.")
    elif result == "lose":
        _message("The spirits drove you from the maze. You return to Ronoa to recover.")
    else:
        _message("You leave the Spirit Maze and return to Ronoa.")


def _run_west(state):
    result = mario.play()
    if result == "win":
        state["goblin_army_cleared"] = True
        _message("You seize the goblin flag. A note tied to its pole reads:\n\n"
                 "THE DRAGON EGG HAS NOT HATCHED. RAISE IT, AND RONOA WILL BURN.\n"
                 "— THE DEMON LORD")
    else:
        _message("You return from the western road. The goblins still hold their flag.")


def _open_north_if_ready(state):
    if (state["spirit_army_cleared"] and state["goblin_army_cleared"]
            and not state["north_open_scene_seen"]):
        story.seer_north_open(state["name"])
        state["north_open_scene_seen"] = True


def main_game(state):
    """Run opening story, the two army routes, and the castle campaign."""
    if state["completed"]:
        _message("The Demon Lord is defeated. Ronoa is safe, and the dragon egg minigame is unlocked.")
        return

    if not state["name"]:
        state["name"] = _ask_name()
    if not state["opening_seen"]:
        _story_image_notice()
        story.opening(state["name"])
        story.seer_intro(state["name"])
        state["opening_seen"] = True

    while True:
        _open_north_if_ready(state)
        east = "cleared" if state["spirit_army_cleared"] else "spirits remain"
        west = "cleared" if state["goblin_army_cleared"] else "goblins remain"
        north = "OPEN" if state["spirit_army_cleared"] and state["goblin_army_cleared"] else "LOCKED"
        helpers.clear()
        helpers.show_screen("town.jpg", f"""
            RONOA — TOWN SQUARE
            {state['name']}, the seer waits by the fountain.

            [E] East — Spirit Maze ({east})
            [W] West — Goblin Run ({west})
            [N] North — Demon Lord's Castle ({north})
            [Q] Return to main menu

            The seer says: break both armies to open the northern road.
        """)
        key = helpers.wait_for_key({"e", "w", "n", "q"})

        if key == "q":
            return
        if key == "e":
            if state["spirit_army_cleared"]:
                _message("The spirits are gone. The eastern road is safe.")
            else:
                _run_east(state)
        elif key == "w":
            if state["goblin_army_cleared"]:
                _message("The goblin army has scattered. Their flag is already yours.")
            else:
                _run_west(state)
        elif key == "n":
            if not (state["spirit_army_cleared"] and state["goblin_army_cleared"]):
                _message("The northern road is sealed. Defeat both the spirits and the goblin army first.")
                continue
                
            # Diretso na agad sa Easy difficulty
            result = DungeonGame.play(state["name"], difficulty="easy")
            
            if result == "win":
                story.egg_and_ending(state["name"])
                state["completed"] = True
                state["minigames_unlocked"] = True
                return
            if result == "lose":
                _message("Ronoa's healers carry you home. Regain your strength, then return to the castle.")
            else:
                _message("You leave the castle and return to the town square.")


def minigames_menu(state):
    if not state["minigames_unlocked"]:
        _message("MINIGAMES LOCKED\n\nDefeat the Demon Lord to recover the dragon egg and unlock the pet games.")
        return

    while True:
        helpers.clear()
        helpers.center_block("""
            RONOA — MINIGAMES

            Choose your Tamagotchi pet style:
            [1] Baby Dragon
            [2] Baby Whale skin
            [3] Baby Yeti skin
            [Q] Back to main menu
        """)
        key = helpers.wait_for_key({"1", "2", "3", "q"})
        if key == "q":
            return
        if key == "1":
            from dragon import dragon as pet_game
        elif key == "2":
            from whale import whale as pet_game
        else:
            from yeti import yeti as pet_game
        pet_game.main()


def main():
    helpers.setup_terminal()
    if not check_assets():
        return 1

    state = {
        "name": "",
        "opening_seen": False,
        "spirit_army_cleared": False,
        "goblin_army_cleared": False,
        "north_open_scene_seen": False,
        "completed": False,
        "minigames_unlocked": False,
    }

    try:
        while True:
            helpers.clear()
            minigame_label = "UNLOCKED" if state["minigames_unlocked"] else "LOCKED"
            helpers.show_screen("menu.png", f"""
                RONOA
                [1] MAIN GAME
                [2] MINIGAMES — {minigame_label}
                [3] EXIT
            """)
            key = helpers.wait_for_key({"1", "2", "3"})
            if key == "1":
                main_game(state)
            elif key == "2":
                minigames_menu(state)
            else:
                return 0
    except KeyboardInterrupt:
        helpers.clear()
        helpers.center_block("The adventure pauses here.\nPress any key to close.")
        return 0
    finally:
        helpers.show_cursor()


if __name__ == "__main__":
    sys.exit(main())