from PIL import Image, ImageSequence
import random
import time
import os
import sys
import json
import math

# ==========================================
# THE LOST DUNGEON - TERMINAL ADVENTURE GAME
#       Enhanced Edition with Animations & Egg Prizes
# ==========================================

# Enable ANSI on Windows
os.system("")

GAME_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGE_FOLDER = os.path.join(GAME_DIR, "assets")
SAVE_FILE = os.path.join(GAME_DIR, "dungeon_save.json")
TAMAGOTCHI_FOLDER = os.path.join(GAME_DIR, "Tamagotchi")

# ==========================================
# ANSI HELPERS
# ==========================================
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"
CLEAR_SCREEN = "\033[2J"
CURSOR_HOME = "\033[H"
RESET = "\033[0m"


def goto(row, col=1):
    """Move cursor to row, col (1-indexed)."""
    sys.stdout.write(f"\033[{row};{col}H")
    sys.stdout.flush()


def hide_cursor():
    sys.stdout.write(HIDE_CURSOR)
    sys.stdout.flush()


def show_cursor():
    sys.stdout.write(SHOW_CURSOR)
    sys.stdout.flush()


def clear():
    sys.stdout.write(CLEAR_SCREEN + CURSOR_HOME)
    sys.stdout.flush()


def flush():
    sys.stdout.flush()


# ==========================================
# IMAGE RENDERING & GIF PLAYER
# ==========================================
_ANSI_CACHE = {}
_RGB_CACHE = {}


def _render_to_rgb(image_obj, width):
    try:
        img = image_obj.convert("RGB")
        new_height = max(1, int(img.height / img.width * width))
        img = img.resize((width, new_height))
        pixels = img.load()
        return [[pixels[x, y] for x in range(width)] for y in range(new_height)]
    except Exception:
        return None


def _rgb_to_ansi(grid, brightness=1.0):
    lines = []
    h = len(grid)
    w = len(grid[0]) if h else 0
    for y in range(0, h, 2):
        top = grid[y]
        bottom = grid[y + 1] if y + 1 < h else grid[y]
        line = ""
        for x in range(w):
            tr, tg, tb = (min(255, int(c * brightness)) for c in top[x])
            br, bg, bb = (min(255, int(c * brightness)) for c in bottom[x])
            line += f"\033[38;2;{tr};{tg};{tb}m\033[48;2;{br};{bg};{bb}m▀"
        line += RESET
        lines.append(line)
    return lines


def get_sprite(filename, width=50):
    """Return cached list of ANSI lines for a sprite."""
    key = (filename, width)
    if key in _ANSI_CACHE:
        return _ANSI_CACHE[key], _RGB_CACHE[key]
    
    path = os.path.join(IMAGE_FOLDER, filename)
    if not os.path.exists(path):
        msg = [f"[Image not found: {filename}]"]
        _ANSI_CACHE[key] = msg
        _RGB_CACHE[key] = None
        return msg, None
    try:
        img = Image.open(path)
        grid = _render_to_rgb(img, width)
        lines = _rgb_to_ansi(grid)
        _ANSI_CACHE[key] = lines
        _RGB_CACHE[key] = grid
        return lines, grid
    except Exception:
        return [f"[Error loading {filename}]"], None


def play_gif(gif_path, width, row, col, loops=2):
    full_path = os.path.join(TAMAGOTCHI_FOLDER, gif_path)
    if not os.path.exists(full_path):
        return False

    try:
        img = Image.open(full_path)
        for _ in range(loops):
            for frame in ImageSequence.Iterator(img):
                grid = _render_to_rgb(frame, width)
                if not grid: continue
                ansi_lines = _rgb_to_ansi(grid)
                for i, line in enumerate(ansi_lines):
                    goto(row + i, col)
                    sys.stdout.write(line)
                flush()
                duration = frame.info.get('duration', 100) / 1000.0
                time.sleep(duration)
        return True
    except Exception:
        return False


def show_image(filename, width=50):
    lines, _ = get_sprite(filename, width)
    print()
    for line in lines:
        print(line)
    print()


def draw_sprite_at(lines, row, col=1, x_offset=0, y_offset=0):
    for i, line in enumerate(lines):
        goto(row + i + y_offset, col + x_offset)
        sys.stdout.write(line)
    flush()


# ==========================================
# SCENE IMAGES
# ==========================================
SCENE_IMAGES = {
    "menu": "menu.png",
    "Goblin": "goblin.png",
    "Skeleton": "skeleton.png",
    "Orc": "goblin.png",
    "Dark Knight": "dark_knight.png",
    "potion": "potion.png",
    "treasure": "treasure.png",
    "boss": "boss.png",
    "victory": "victory.png",
    "game_over": "game_over.png",
    "egg": "egg.png"
}


def show_scene(scene_name, width=50):
    filename = SCENE_IMAGES.get(scene_name)
    if filename:
        show_image(filename, width)


# ==========================================
# ANIMATIONS
# ==========================================
def slow_print(text, delay=0.02):
    try:
        import msvcrt
        for i, char in enumerate(text):
            if msvcrt.kbhit():
                msvcrt.getwch()
                sys.stdout.write(text[i:] + "\n")
                flush()
                return
            sys.stdout.write(char)
            flush()
            time.sleep(delay)
        sys.stdout.write("\n")
    except ImportError:
        for char in text:
            sys.stdout.write(char)
            flush()
            time.sleep(delay)
        sys.stdout.write("\n")


def line():
    print("=" * 45)


def press_any_key(prompt="\n[Press any key to continue]"):
    print(prompt, end="", flush=True)
    try:
        import readchar
        readchar.readkey()
    except ImportError:
        input()
    print()


def torch_flicker(text, cycles=8):
    colors = ["\033[38;5;214m", "\033[38;5;208m", "\033[38;5;202m", "\033[38;5;220m"]
    for _ in range(cycles):
        c = random.choice(colors)
        sys.stdout.write(f"\r{c}{text}{RESET}")
        flush()
        time.sleep(random.uniform(0.05, 0.12))
    sys.stdout.write(f"\r{text}\n")
    flush()


def screen_shake(rows_back=2, intensity=3, delay=0.04):
    for _ in range(intensity):
        sys.stdout.write(f"\033[{rows_back}A\033[2C")
        flush()
        time.sleep(delay)
        sys.stdout.write(f"\033[2D")
        flush()
        time.sleep(delay)


def red_flash():
    sys.stdout.write("\033[41m\033[2J\033[H" + " " * 200)
    sys.stdout.write(RESET)
    flush()
    time.sleep(0.06)


def animate_hp_bar(old, new, max_hp, width=20, delay=0.02):
    if old == new:
        _draw_hp_line(new, max_hp, width)
        print()
        return
    step = 1 if new < old else -1
    for hp in range(old, new + step, step):
        _draw_hp_line(hp, max_hp, width)
        flush()
        time.sleep(delay)
    _draw_hp_line(new, max_hp, width)
    print()


def _draw_hp_line(hp, max_hp, width=20):
    filled = max(0, min(width, int(width * hp / max_hp)))
    if hp > max_hp * 0.5:
        color = "\033[32m"
    elif hp > max_hp * 0.25:
        color = "\033[33m"
    else:
        color = "\033[31m"
    bar = f"{color}{'█' * filled}\033[90m{'░' * (width - filled)}{RESET}"
    sys.stdout.write(f"\rHP: [{bar}] {hp}/{max_hp}")


def floating_damage(dmg, crit=False):
    color = "\033[1;31m" if crit else "\033[33m"
    prefix = "★ CRIT! " if crit else ""
    for i in range(3):
        sys.stdout.write(f"\r{prefix}{color}{dmg} dmg{RESET}" + " " * (i * 2))
        flush()
        time.sleep(0.07)
    sys.stdout.write("\n")


def idle_bob(sprite_lines, row, col=1, cycles=2):
    for _ in range(cycles):
        draw_sprite_at(sprite_lines, row, col, y_offset=0)
        time.sleep(0.15)
        draw_sprite_at(sprite_lines, row, col, y_offset=1)
        time.sleep(0.15)
    draw_sprite_at(sprite_lines, row, col, y_offset=0)


def dissolve_sprite(sprite_lines, rgb_grid, row, col=1, steps=12):
    if rgb_grid is None:
        return
    for step in range(steps, -1, -1):
        brightness = step / steps
        faded = _rgb_to_ansi(rgb_grid, brightness)
        for i, line_ in enumerate(faded):
            if brightness < 0.4 and random.random() < (0.4 - brightness):
                line_ = " " * len(line_)
            goto(row + i, col)
            sys.stdout.write(line_)
        flush()
        time.sleep(0.06)


def fade_to_black(rgb_grid, row, col=1, steps=10):
    if rgb_grid is None:
        return
    for step in range(steps, -1, -1):
        faded = _rgb_to_ansi(rgb_grid, step / steps)
        for i, line_ in enumerate(faded):
            goto(row + i, col)
            sys.stdout.write(line_)
        flush()
        time.sleep(0.08)


def flash_sprite(sprite_lines, rgb_grid, row, col=1, flashes=2):
    for _ in range(flashes):
        for i, line_ in enumerate(sprite_lines):
            goto(row + i, col)
            sys.stdout.write("\033[7m" + line_ + RESET)
        flush()
        time.sleep(0.08)
        draw_sprite_at(sprite_lines, row, col)
        time.sleep(0.08)


# ==========================================
# PLAYER / MONSTERS
# ==========================================
def new_player():
    return {
        "name": "",
        "hp": 100,
        "max_hp": 100,
        "attack": 15,
        "potions": 3,
        "gold": 0,
        "floor": 1,
        "difficulty": "easy"
    }


player = new_player()

MONSTERS = [
    {"name": "Goblin", "hp": 30, "attack": 8, "gold": 10},
    {"name": "Skeleton", "hp": 40, "attack": 10, "gold": 15},
    {"name": "Orc", "hp": 60, "attack": 14, "gold": 25},
    {"name": "Dark Knight", "hp": 80, "attack": 18, "gold": 40},
]

BOSS = {
    "name": "THE DEMON LORD",
    "hp": 180,
    "attack": 25,
    "gold": 150,
}

# ==========================================
# SAVE / LOAD
# ==========================================
def save_game():
    try:
        with open(SAVE_FILE, "w") as f:
            json.dump(player, f)
        return True
    except Exception:
        return False


def load_game():
    global player
    try:
        with open(SAVE_FILE) as f:
            player = json.load(f)
        return True
    except Exception:
        return False


def has_save():
    return os.path.exists(SAVE_FILE)


# ==========================================
# STATUS DISPLAY
# ==========================================
def show_status(animate=False):
    line()
    print(f" HERO: {player['name']}  [{player.get('difficulty', 'easy').upper()}]")
    if animate:
        sys.stdout.write(f" ")
        animate_hp_bar(0, player["hp"], player["max_hp"])
    else:
        _draw_hp_line(player["hp"], player["max_hp"])
        print()
    print(f" ATTACK: {player['attack']}")
    print(f" POTIONS: {player['potions']}")
    print(f" GOLD: {player['gold']}")
    print(f" FLOOR: {player['floor']}")
    line()


# ==========================================
# COMBAT
# ==========================================
def attack_enemy(enemy):
    damage = random.randint(player["attack"] - 5, player["attack"] + 10)
    crit = random.random() < 0.15
    if crit:
        damage *= 2
    enemy["hp"] = max(0, enemy["hp"] - damage)
    print(f"\nYou strike the {enemy['name']}!")
    floating_damage(damage, crit=crit)
    if crit:
        screen_shake(2, intensity=2)
    return damage, crit


def enemy_attack(enemy):
    old_hp = player["hp"]
    damage = random.randint(max(1, enemy["attack"] - 5), enemy["attack"] + 5)
    player["hp"] = max(0, player["hp"] - damage)
    print(f"\n{enemy['name']} attacks!")
    sys.stdout.write("Your ")
    animate_hp_bar(old_hp, player["hp"], player["max_hp"], width=20, delay=0.015)
    if damage >= enemy["attack"]:
        red_flash()


def battle(enemy):
    diff = player.get("difficulty", "easy").lower()
    if diff == "easy":
        enemy["hp"] = int(enemy["hp"] * 0.65)
        enemy["attack"] = int(enemy["attack"] * 0.65)
    elif diff == "hard":
        enemy["hp"] = int(enemy["hp"] * 1.35)
        enemy["attack"] = int(enemy["attack"] * 1.35)
        
    clear()
    print(f"\nA wild {enemy['name']} appears!\n")
    scene_key = "boss" if enemy["name"] == BOSS["name"] else enemy["name"]
    width = 55 if scene_key == "boss" else 45
    sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES.get(scene_key, ""), width)

    sprite_row = 4
    draw_sprite_at(sprite_lines, sprite_row)
    idle_bob(sprite_lines, sprite_row, cycles=2)

    defending = False

    while enemy["hp"] > 0 and player["hp"] > 0:
        if random.random() < 0.3:
            idle_bob(sprite_lines, sprite_row, cycles=1)

        print()
        line()
        print(f"{enemy['name']} HP: {enemy['hp']}")
        _draw_hp_line(player["hp"], player["max_hp"])
        print()
        line()
        print("1. Attack")
        print("2. Use Health Potion")
        print("3. Defend")
        print("4. Run Away")
        print("5. Save Game")

        choice = input("\nChoose your action: ")

        if choice == "1":
            _, crit = attack_enemy(enemy)
            if crit:
                flash_sprite(sprite_lines, rgb_grid, sprite_row)
            if enemy["hp"] <= 0:
                dissolve_sprite(sprite_lines, rgb_grid, sprite_row)
                print(f"\nYou defeated {enemy['name']}!")
                player["gold"] += enemy["gold"]
                print(f"You received {enemy['gold']} gold!")
                return True

        elif choice == "2":
            if player["potions"] <= 0:
                print("\nYou have no potions left!")
                continue
            if player["hp"] >= player["max_hp"]:
                print("\nYou're already at full health!")
                continue
            old_hp = player["hp"]
            player["hp"] = min(player["max_hp"], player["hp"] + 35)
            player["potions"] -= 1
            print("\nYou drink a potion...")
            sys.stdout.write("Healing ")
            animate_hp_bar(old_hp, player["hp"], player["max_hp"], width=20, delay=0.03)

        elif choice == "3":
            defending = True
            print("\nYou raise your guard, preparing to block the next blow.")
            time.sleep(0.5)

        elif choice == "4":
            if enemy["name"] == BOSS["name"]:
                print("\nYou cannot escape the final boss!")
                continue
            if random.random() < 0.5:
                print("\nYou successfully escaped!")
                return False
            else:
                print("\nYou failed to escape!")

        elif choice == "5":
            if save_game():
                print("\nGame saved.")
            else:
                print("\nSave failed.")
            continue

        else:
            print("\nInvalid choice!")
            continue

        if enemy["hp"] > 0 and player["hp"] > 0:
            if defending:
                old_hp = player["hp"]
                damage = random.randint(max(1, enemy["attack"] - 5), enemy["attack"] + 5)
                damage = damage // 2
                player["hp"] = max(0, player["hp"] - damage)
                print(f"\n{enemy['name']} strikes — you block most of it!")
                sys.stdout.write("Your ")
                animate_hp_bar(old_hp, player["hp"], player["max_hp"], width=20, delay=0.01)
                defending = False
            else:
                enemy_attack(enemy)

    return player["hp"] > 0

# ==========================================
# EGG HATCHING & TAMAGOTCHI
# ==========================================
def egg_hatching_sequence():
    chances = 3
    while chances > 0:
        clear()
        lines, _ = get_sprite(SCENE_IMAGES.get("egg", ""), 40)
        if lines and not lines[0].startswith("["):
            draw_sprite_at(lines, 2, 10)
        else:
            print("       .-\"\"\"-.\n      /       \\\n     |         |\n      \\       /\n       '-...-'")

        print(f"\n\n      Hatch Attempts Remaining: {chances}/3\n")
        print("      [1] Try to Hatch")
        print("      [2] Leave it for now\n")
        
        choice = input("      Choose: ").strip()
        
        if choice == "1":
            print("\n      You tap the egg...")
            time.sleep(1)
            if random.random() < 0.5: # 50% success rate
                print("      CRACK!\n      The egg hatches successfully!")
                time.sleep(1.5)
                return True
            else:
                chances -= 1
                print("      ...Nothing happens. A small crack appears.")
                time.sleep(1.5)
                if chances == 0:
                    clear()
                    print("\n\n      *CRASH*")
                    print("      The egg shatters into a thousand pieces...")
                    print("      You will have to fight the Demon Lord again.")
                    press_any_key()
                    return False
        elif choice == "2":
            return False
    return False

def launch_tamagotchi(pet_type):
    try:
        if pet_type == "dragon":
            from Tamagotchi.dragon import dragon as pet_game
        elif pet_type == "whale":
            from Tamagotchi.whale import whale as pet_game
        elif pet_type == "yeti":
            from Tamagotchi.yeti import yeti as pet_game
        else:
            return
            
        print(f"\nLoading {pet_type.capitalize()} minigame...")
        time.sleep(1)
        pet_game.main()
    except ImportError as e:
        print(f"\nError loading {pet_type} minigame: {e}")
        press_any_key()


# ==========================================
# TREASURE
# ==========================================
def treasure_room():
    sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES["treasure"], 45)
    clear()
    draw_sprite_at(sprite_lines, 2)
    for _ in range(6):
        x = random.randint(1, 45)
        goto(2, x)
        sys.stdout.write(random.choice("✦✧✶★"))
        flush()
        time.sleep(0.1)
    goto(len(sprite_lines) + 4)
    print("\nYou discovered a treasure room!")
    reward = random.randint(20, 60)
    player["gold"] += reward
    print(f"You found {reward} gold!")
    if random.random() < 0.5:
        player["potions"] += 1
        print("You also found a health potion!")

# ==========================================
# DUNGEON EXPLORATION
# ==========================================
def explore():
    outcome = "lose"
    while player["hp"] > 0 and player["floor"] <= 5:
        clear()
        torch_flicker("       DEMON LORD'S CASTLE", cycles=4)
        print("        " + "=" * 25)
        show_status()

        print("\nYou are exploring the dungeon...")
        print("\n1. Explore the next room")
        print("2. Check your status")
        print("3. Rest (restore 15 HP)")
        print("4. Save game")
        print("5. Quit game")

        choice = input("\nChoose an action: ")

        if choice == "1":
            event = random.choice(["monster", "monster", "treasure", "empty"])
            if event == "monster":
                available = MONSTERS[:min(player["floor"], 4)]
                enemy = random.choice(available).copy()
                battle(enemy)
                if player["hp"] <= 0:
                    break
            elif event == "treasure":
                treasure_room()
            else:
                print("\nThe room is empty...")
                print("You hear strange noises nearby.")
                time.sleep(1.2)

            if player["hp"] <= 0:
                break

            press_any_key()
            player["floor"] += 1

        elif choice == "2":
            show_status(animate=True)
            press_any_key()

        elif choice == "3":
            old = player["hp"]
            player["hp"] = min(player["max_hp"], player["hp"] + 15)
            print("\nYou rest by a dim torch...")
            sys.stdout.write(" ")
            animate_hp_bar(old, player["hp"], player["max_hp"], width=20, delay=0.03)
            press_any_key()

        elif choice == "4":
            print("\nGame saved." if save_game() else "\nSave failed.")
            press_any_key()

        elif choice == "5":
            print("\nYou leave the castle and return to Ronoa.")
            return "quit"

        else:
            print("\nInvalid choice!")
            time.sleep(1)

    # FINAL BOSS
    if player["hp"] > 0:
        clear()
        line()
        slow_print("YOU HAVE REACHED THE THRONE CHAMBER!")
        slow_print("THE DEMON LORD IS WAITING...")
        line()

        press_any_key("\n[Press any key to face the final boss]")

        final_boss = BOSS.copy()
        battle(final_boss)

        if player["hp"] > 0 and final_boss["hp"] <= 0:
            clear()
            sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES["victory"], 55)
            draw_sprite_at(sprite_lines, 2)
            goto(len(sprite_lines) + 4)
            torch_flicker("           *** VICTORY! ***", cycles=10)
            print("""
    You defeated the Demon Lord!
    Ronoa is finally free.
    You are now a legendary hero!
""")
            print(f"Final Gold: {player['gold']}")
            time.sleep(2)
            
            print("\nThe Demon Lord drops a glowing, mysterious egg...")
            press_any_key("\n[Press any key to claim your prize]")
            
            hatched = egg_hatching_sequence()
            if hatched:
                print("\nThe egg begins to glow brightly...")
                time.sleep(1.5)
                
                # RARITY ROLLS
                roll = random.random()
                if roll < 0.15:
                    pet_type = "dragon"
                    print("\n🎉 MYTHIC EGG HATCHED! 🎉\nA BABY DRAGON emerges!")
                elif roll < 0.45:
                    pet_type = "whale"
                    print("\n✨ EPIC EGG HATCHED! ✨\nA BABY WHALE emerges!")
                else:
                    pet_type = "yeti"
                    print("\n🌟 RARE EGG HATCHED! 🌟\nA BABY YETI emerges!")
                
                time.sleep(2)
                launch_tamagotchi(pet_type)
            
            outcome = "win"
            if os.path.exists(SAVE_FILE):
                os.remove(SAVE_FILE)
        else:
            clear()
            sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES["game_over"], 55)
            draw_sprite_at(sprite_lines, 2)
            fade_to_black(rgb_grid, 2)
            goto(2)
            print("\n" * 30)
            goto(2)
            slow_print("           *** GAME OVER ***")
            print("\nYour adventure has ended.")
            print("The dungeon claims another victim...")
            if os.path.exists(SAVE_FILE):
                os.remove(SAVE_FILE)

    else:
        clear()
        sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES["game_over"], 55)
        draw_sprite_at(sprite_lines, 2)
        fade_to_black(rgb_grid, 2)
        goto(2)
        print("\n" * 30)
        goto(2)
        slow_print("           *** GAME OVER ***")
        print("\nYour adventure has ended.")
        print("The dungeon claims another victim...")
        if os.path.exists(SAVE_FILE):
            os.remove(SAVE_FILE)

    print("\nThe road back to Ronoa is open.")
    return outcome


def play(hero_name="Adventurer", difficulty="easy"):
    global player
    if player.get("name") != hero_name or player.get("hp", 0) <= 0:
        player = new_player()
        player["name"] = hero_name or "Adventurer"
        
    player["difficulty"] = difficulty.lower()
    
    hide_cursor()
    try:
        return explore()
    finally:
        show_cursor()


# ==========================================
# MAIN MENU (standalone mode)
# ==========================================
def main():
    hide_cursor()
    try:
        while True:
            clear()
            show_scene("menu", width=55)
            torch_flicker("          THE LOST DUNGEON", cycles=3)
            print("         A TERMINAL ADVENTURE GAME\n")
            print("              [1] NEW GAME")
            if has_save():
                print("              [2] CONTINUE")
            print("              [3] HOW TO PLAY")
            print("              [4] EXIT\n")

            choice = input("Select an option: ").strip()

            if choice == "1":
                global player
                player = new_player()
                clear()
                name = input("Enter your hero name: ").strip()
                player["name"] = name if name else "Adventurer"
                print(f"\nWelcome, {player['name']}!")
                slow_print(f"Your {player['difficulty'].upper()} adventure begins...")
                time.sleep(0.8)
                explore()
                press_any_key()

            elif choice == "2" and has_save():
                if load_game():
                    clear()
                    print(f"Welcome back, {player['name']}!")
                    time.sleep(1)
                    explore()
                    press_any_key()

            elif choice == "3":
                clear()
                print("""
    HOW TO PLAY:

    - Explore the dungeon room by room.
    - Fight monsters to earn gold.
    - Find treasures and health potions.
    - Use potions to restore your HP.
    - Defend to halve the next incoming hit.
    - Survive five floors.
    - Defeat the Demon Lord to save Ronoa!
    - Hatch the Demon Lord's egg to get a pet!

    Controls: number keys + Enter. Typewriter text
    can be skipped by pressing any key.
""")
                press_any_key()

            elif choice == "4":
                print("\nGoodbye, adventurer!")
                break

            else:
                print("\nInvalid option!")
                time.sleep(1)
    finally:
        show_cursor()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        show_cursor()
        print("\n\nGoodbye, adventurer!")
    print("\nThanks for playing THE LOST DUNGEON!") 