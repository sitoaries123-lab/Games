from PIL import Image
import random
import time
import os

# ==========================================
# THE LOST DUNGEON - TERMINAL ADVENTURE GAME
# ==========================================

IMAGE_FOLDER = "assets"


def show_image(filename, width=50):
    """
    Displays an image inside the terminal.

    filename = image filename inside assets folder
    width = image width in terminal characters

    You can change width to make images bigger or smaller.
    """

    path = os.path.join(IMAGE_FOLDER, filename)

    # Check if image exists
    if not os.path.exists(path):
        print(f"[Image not found: {path}]")
        return

    try:
        img = Image.open(path).convert("RGB")

        # Keep the original image proportions.
        new_height = max(
            1,
            int(img.height / img.width * width)
        )

        img = img.resize((width, new_height))

        pixels = img.load()

        print()

        # Each terminal character displays two pixels.
        for y in range(0, new_height, 2):
            for x in range(width):

                top = pixels[x, y]

                if y + 1 < new_height:
                    bottom = pixels[x, y + 1]
                else:
                    bottom = top

                # 24-bit terminal colors
                print(
                    f"\033[38;2;{top[0]};{top[1]};{top[2]}m"
                    f"\033[48;2;{bottom[0]};{bottom[1]};{bottom[2]}m"
                    "▀",
                    end=""
                )

            print("\033[0m")

        print("\033[0m")

    except Exception as error:
        print(f"Could not display image: {error}")


# ==========================================
# SCENE IMAGE SETTINGS
# ==========================================

SCENE_IMAGES = {
    "menu": "menu.png",
    "Goblin": "goblin.png",
    "Skeleton": "skeleton.png",
    "Orc": "orc.png",
    "Dark Knight": "dark_knight.png",
    "potion": "potion.png",
    "treasure": "treasure.png",
    "boss": "boss.png",
    "victory": "victory.png",
    "game_over": "game_over.png"
}


def show_scene(scene_name, width=50):
    """
    Displays the image assigned to a scene.

    To change an image, edit SCENE_IMAGES above.
    """

    filename = SCENE_IMAGES.get(scene_name)

    if filename:
        show_image(filename, width)


def clear():
    os.system("cls" if os.name == "nt" else "clear")

def slow_print(text, delay=0.02):
    for char in text:
        print(char, end="", flush=True)
        time.sleep(delay)
    print()

def line():
    print("=" * 45)

# PLAYER
player = {
    "name": "",
    "hp": 100,
    "max_hp": 100,
    "attack": 15,
    "potions": 3,
    "gold": 0,
    "floor": 1
}

# MONSTERS
monsters = [
    {"name": "Goblin", "hp": 30, "attack": 8, "gold": 10},
    {"name": "Skeleton", "hp": 40, "attack": 10, "gold": 15},
    {"name": "Orc", "hp": 60, "attack": 14, "gold": 25},
    {"name": "Dark Knight", "hp": 80, "attack": 18, "gold": 40}
]

boss = {
    "name": "THE DUNGEON LORD",
    "hp": 180,
    "attack": 25,
    "gold": 150
}

# DISPLAY STATUS
def show_status():
    line()
    print(f" HERO: {player['name']}")
    print(f" HP: {player['hp']}/{player['max_hp']}")
    print(f" ATTACK: {player['attack']}")
    print(f" POTIONS: {player['potions']}")
    print(f" GOLD: {player['gold']}")
    print(f" FLOOR: {player['floor']}")
    line()

# PLAYER ATTACK
def attack_enemy(enemy):
    damage = random.randint(
        player["attack"] - 5,
        player["attack"] + 10
    )

    if random.random() < 0.15:
        damage *= 2
        print("\nCRITICAL HIT!")

    enemy["hp"] -= damage
    print(f"\nYou attacked {enemy['name']}!")
    print(f"You dealt {damage} damage!")

# BATTLE SYSTEM
def battle(enemy):
    print(f"\nA wild {enemy['name']} appeared!")
    # Display the monster's image
    if enemy["name"] == boss["name"]:
        show_scene("boss", width=55)
    else:
        show_scene(enemy["name"], width=45)
    time.sleep(1)

    while enemy["hp"] > 0 and player["hp"] > 0:

        print("\n")
        line()
        print(f"{enemy['name']} HP: {enemy['hp']}")
        print(f"Your HP: {player['hp']}")
        line()

        print("1. Attack")
        print("2. Use Health Potion")
        print("3. Run Away")

        choice = input("\nChoose your action: ")

        if choice == "1":
            attack_enemy(enemy)

            if enemy["hp"] <= 0:
                print(f"\nYou defeated {enemy['name']}!")
                player["gold"] += enemy["gold"]
                print(f"You received {enemy['gold']} gold!")
                return True

        elif choice == "2":
            show_scene("potion", width=35)
            if player["potions"] > 0:
                healing = 35
                player["hp"] = min(
                    player["max_hp"],
                    player["hp"] + healing
                )
                player["potions"] -= 1

                print(f"\nYou recovered {healing} HP!")
            else:
                print("\nYou have no potions left!")
                continue

        elif choice == "3":
            if enemy["name"] == boss["name"]:
                print("\nYou cannot escape the final boss!")
                continue

            if random.random() < 0.5:
                print("\nYou successfully escaped!")
                return False
            else:
                print("\nYou failed to escape!")

        else:
            print("\nInvalid choice!")
            continue

        # Enemy attacks
        if enemy["hp"] > 0:
            damage = random.randint(
                max(1, enemy["attack"] - 5),
                enemy["attack"] + 5
            )

            player["hp"] -= damage
            print(f"\n{enemy['name']} attacked you!")
            print(f"You received {damage} damage!")

    return player["hp"] > 0

# TREASURE ROOM
def treasure_room():
    show_scene("treasure", width=45)
    print("\nYou discovered a treasure room!")

    reward = random.randint(20, 60)
    player["gold"] += reward

    print(f"You found {reward} gold!")

    if random.random() < 0.5:
        player["potions"] += 1
        print("You also found a health potion!")

# DUNGEON EXPLORATION
def explore():
    while player["hp"] > 0 and player["floor"] <= 5:

        clear()
        print("""
        #############################################
                 THE LOST DUNGEON
        #############################################
        """)

        show_status()

        print("\nYou are exploring the dungeon...")
        print("\n1. Explore the next room")
        print("2. Check your status")
        print("3. Rest (restore 15 HP)")
        print("4. Quit game")

        choice = input("\nChoose an action: ")

        if choice == "1":

            event = random.choice([
                "monster",
                "monster",
                "treasure",
                "empty"
            ])

            if event == "monster":
                available = monsters[:min(player["floor"], 4)]
                enemy = random.choice(available).copy()
                battle(enemy)

            elif event == "treasure":
                treasure_room()

            else:
                print("\nThe room is empty...")
                print("You hear strange noises nearby.")

            if player["hp"] <= 0:
                break

            print("\n")
            input("Press ENTER to continue...")

            # Progress to next floor
            player["floor"] += 1

        elif choice == "2":
            show_status()
            input("\nPress ENTER to continue...")

        elif choice == "3":
            player["hp"] = min(
                player["max_hp"],
                player["hp"] + 15
            )
            print("\nYou rested and recovered 15 HP!")
            input("\nPress ENTER to continue...")

        elif choice == "4":
            print("\nYou abandoned your adventure.")
            return

        else:
            print("\nInvalid choice!")
            time.sleep(1)

    # FINAL BOSS
    if player["hp"] > 0:

        clear()
        line()
        slow_print("YOU HAVE REACHED THE FINAL CHAMBER!")
        slow_print("THE DUNGEON LORD IS WAITING...")
        line()

        input("\nPress ENTER to face the final boss...")

        final_boss = boss.copy()
        battle(final_boss)

        if player["hp"] > 0 and final_boss["hp"] <= 0:
            show_scene("victory", width=55)
            print("""
            #############################################
                         VICTORY!
            #############################################

            You defeated the Dungeon Lord!

            The dungeon is finally free.
            You are now a legendary hero!
            """)
            print(f"Final Gold: {player['gold']}")
        else:
            print("\nThe Dungeon Lord has defeated you...")

    else:
        show_scene("game_over", width=55)
        print("""
        #############################################
                       GAME OVER
        #############################################

        Your adventure has ended.
        The dungeon claims another victim...
        """)

    print("\nThanks for playing THE LOST DUNGEON!")

# MAIN MENU
def main():
    show_scene("menu", width=55)
    clear()

    print("""
    ============================================
                 THE LOST DUNGEON
             A TERMINAL ADVENTURE GAME
    ============================================

                  [1] START GAME
                  [2] HOW TO PLAY
                  [3] EXIT
    """)

    choice = input("Select an option: ")

    if choice == "1":
        clear()

        player["name"] = input("Enter your hero name: ")

        if not player["name"].strip():
            player["name"] = "Adventurer"

        print(f"\nWelcome, {player['name']}!")
        slow_print("Your adventure begins...")
        time.sleep(1)

        explore()

    elif choice == "2":
        print("""
        HOW TO PLAY:

        - Explore the dungeon room by room.
        - Fight monsters to earn gold.
        - Find treasures and health potions.
        - Use potions to restore your HP.
        - Survive five floors.
        - Defeat the Dungeon Lord to win!

        Press ENTER to return.
        """)
        input()
        main()

    elif choice == "3":
        print("\nGoodbye, adventurer!")

    else:
        print("\nInvalid option!")
        time.sleep(1)
        main()

if __name__ == "__main__":
    main()