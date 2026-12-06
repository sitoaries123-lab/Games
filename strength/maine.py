import sys

import DungeonGame
import imagepro
import mario
import spiritorb
import story


# Images needed to open the game and enter its playable routes.
ASSETS = {
    "menu.jpg": ("Main menu artwork (16:9)", (640, 360)),
    "town.jpg": ("Town map (16:9)", (640, 360)),
}


def check_assets():
    required_assets = {**ASSETS, **spiritorb.ASSETS, **mario.ASSETS}
    missing = imagepro.missing_images(required_assets)

    if not missing:
        return True

    lines = ["MISSING REQUIRED GAME IMAGES", ""]

    for image_name in missing:
        description, (width, height) = required_assets[image_name]
        lines.append(f"{image_name} ({width}x{height}) - {description}")

    lines += [
        "",
        f"Put these images under: {imagepro.ASSETS_DIRECTORY}",
        "",
        "Press any key to exit..."
    ]

    imagepro.clear()
    imagepro.center_block("\n".join(lines))
    imagepro.wait_for_key()
    return False


def _story_image_notice():
    missing = imagepro.missing_images(story.ASSETS)

    if not missing:
        return

    lines = ["STORY IMAGES NOT FOUND - dialogue will still play", ""]

    for image_name in missing:
        description, (width, height) = story.ASSETS[image_name]
        lines.append(f"{image_name} ({width}x{height}) - {description}")

    lines += [
        "",
        f"Put these images under: {imagepro.ASSETS_DIRECTORY}",
        "",
        "Press any key to continue..."
    ]

    imagepro.clear()
    imagepro.center_block("\n".join(lines))
    imagepro.wait_for_key()


def _message(text):
    imagepro.clear()
    imagepro.center_block(f"{text}\n\nPress any key to continue...")
    imagepro.wait_for_key()


def _ask_name():
    imagepro.clear()
    imagepro.center_block("What is your name, traveller?")

    columns, rows = imagepro.terminal_size()
    prompt = "> "
    prompt_column = max(1, (columns - len(prompt)) // 2 + 1)

    sys.stdout.write(f"\033[{rows // 2 + 2};{prompt_column}H{prompt}")
    sys.stdout.flush()

    return input().strip()[:16] or "Adventurer"


def _run_east(state):
    result = spiritorb.play()

    if result == "win":
        state["spirit_army_cleared"] = True
        _message("Every orb has been collected. The spirits fade away and the eastern road is clear.")
    elif result == "lose":
        _message("The spirits drove you out of the maze. You return to town to recover.")
    else:
        _message("You leave the maze and return to town.")


def _run_west(state):
    result = mario.play()

    if result == "win":
        state["goblin_army_cleared"] = True
        _message(
            "You seize the goblin flag. A note tied to its pole reads:\n\n"
            "THE DRAGON EGG HAS NOT HATCHED. RAISE IT, AND RONOA WILL BURN.\n"
            "- THE DEMON LORD"
        )
    else:
        _message("You return from the western road. The goblins still hold their flag.")


def _open_north_if_ready(state):
    armies_cleared = (
        state["spirit_army_cleared"]
        and state["goblin_army_cleared"]
    )

    if armies_cleared and not state["north_open_scene_seen"]:
        story.seer_north_open(state["name"])
        state["north_open_scene_seen"] = True


def main_game(state):
    """Run the opening story, both routes, and the castle campaign."""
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

        east_status = "cleared" if state["spirit_army_cleared"] else "spirits remain"
        west_status = "cleared" if state["goblin_army_cleared"] else "goblins remain"
        north_status = (
            "OPEN"
            if state["spirit_army_cleared"] and state["goblin_army_cleared"]
            else "LOCKED"
        )

        imagepro.clear()
        imagepro.show_screen(
            "town.jpg",
            f"""
                RONOA - TOWN SQUARE
                {state['name']}, the seer waits by the fountain.

                [E] East - Spirit Maze ({east_status})
                [W] West - Goblin Run ({west_status})
                [N] North - Demon Lord's Castle ({north_status})
                [Q] Return to main menu

                The seer says: clear both armies to open the northern road.
            """
        )

        key = imagepro.wait_for_key({"e", "w", "n", "q"})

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
            armies_cleared = (
                state["spirit_army_cleared"]
                and state["goblin_army_cleared"]
            )

            if not armies_cleared:
                _message("The northern road is sealed. Defeat both armies first.")
                continue

            result = DungeonGame.play(state["name"])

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
        _message(
            "MINIGAMES LOCKED\n\n"
            "Defeat the Demon Lord to recover the dragon egg and unlock the pet games."
        )
        return

    while True:
        imagepro.clear()
        imagepro.center_block("""
            RONOA - MINIGAMES

            The dragon egg is safe. It is time to care for the hatchling.
            [1] Care for your baby dragon
            [Q] Back to main menu
        """)

        key = imagepro.wait_for_key({"1", "q"})

        if key == "q":
            return

        import tamagotchi
        tamagotchi.main()


def main():
    imagepro.setup_terminal()

    if not check_assets():
        return 1

    game_state = {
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
            imagepro.clear()

            minigame_status = (
                "UNLOCKED" if game_state["minigames_unlocked"] else "LOCKED"
            )

            imagepro.show_screen(
                "menu.jpg",
                f"""
                    RONOA
                    [1] MAIN GAME
                    [2] MINIGAMES - {minigame_status}
                    [3] EXIT
                """
            )

            # 7 and 8 are intentionally hidden shortcuts for testing/showcase.
            key = imagepro.wait_for_key({"1", "2", "3", "7", "8"})

            if key == "1":
                main_game(game_state)
            elif key == "2":
                minigames_menu(game_state)
            elif key == "7":
                game_state["minigames_unlocked"] = not game_state["minigames_unlocked"]
                status = "unlocked" if game_state["minigames_unlocked"] else "locked"
                _message(f"Showcase switch: minigames are now {status}.")
            elif key == "8":
                # This uses a temporary castle player and does not alter any
                # town, army, unlock, or completion flags.
                DungeonGame.showcase_boss(game_state["name"] or "Adventurer")
            else:
                return 0

    except KeyboardInterrupt:
        imagepro.clear()
        imagepro.center_block("The adventure pauses here.\nPress any key to close.")
        return 0

    finally:
        imagepro.show_cursor()


if __name__ == "__main__":
    sys.exit(main())
