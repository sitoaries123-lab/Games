import random
import time
import sys

import imagepro
from imagepro import (
    RESET,
    center_padding as _center_padding,
    centered_print as print,
    clear,
    draw_sprite_at,
    flush,
    get_sprite,
    goto,
    hide_cursor,
    rgb_grid_to_ansi as _rgb_to_ansi,
    show_cursor,
    sprite_column as _sprite_column,
)


def centered_input(prompt):
    """Show an input prompt centered before reading the player's choice."""
    print(prompt, end="", flush=True)
    return input()


# ==========================================
# SCENE IMAGES
# ==========================================
SCENE_IMAGES = {
    "Goblin": "goblin.png",
    "Skeleton": "skeleton.png",
    "Orc": "goblin.png",
    "Dark Knight": "dark_knight.png",
    "potion": "potion.png",
    "treasure": "treasure.png",
    "boss": "boss.png",
    "victory": "victory.png",
    "game_over": "game_over.png",
}


def show_scene(scene_name, width=50):
    filename = SCENE_IMAGES.get(scene_name)
    if filename:
        imagepro.show_image(filename, width)


# ==========================================
# ANIMATIONS
# ==========================================
def slow_print(text, delay=0.02):
    try:
        import msvcrt
        for row in str(text).splitlines() or [""]:
            sys.stdout.write(_center_padding(row))
            for i, char in enumerate(row):
                if msvcrt.kbhit():
                    msvcrt.getwch()
                    sys.stdout.write(row[i:] + "\n")
                    break
                sys.stdout.write(char)
                flush()
                time.sleep(delay)
            else:
                sys.stdout.write("\n")
    except ImportError:
        for row in str(text).splitlines() or [""]:
            sys.stdout.write(_center_padding(row) + row + "\n")

def line():
    print("=" * 45)

def press_any_key(prompt="\n[Press any key to continue]"):
    print(prompt, end="", flush=True)
    imagepro.wait_for_key()
    print()

def torch_flicker(text, cycles=8):
    colors = ["\033[38;5;214m", "\033[38;5;208m", "\033[38;5;202m", "\033[38;5;220m"]
    padding = _center_padding(text)
    for _ in range(cycles):
        c = random.choice(colors)
        sys.stdout.write(f"\r{padding}{c}{text}{RESET}")
        flush()
        time.sleep(random.uniform(0.05, 0.12))
    sys.stdout.write(f"\r{padding}{text}\n")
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
    text = f"HP: [{bar}] {hp}/{max_hp}"
    sys.stdout.write("\r" + _center_padding(text) + text)

def floating_damage(dmg, crit=False):
    color = "\033[1;31m" if crit else "\033[33m"
    prefix = "★ CRIT! " if crit else ""
    for i in range(3):
        text = f"{prefix}{color}{dmg} dmg{RESET}"
        sys.stdout.write("\r" + _center_padding(text) + text + " " * (i * 2))
        flush()
        time.sleep(0.07)
    sys.stdout.write("\n")

def idle_bob(sprite_lines, row, col=None, cycles=2):
    for _ in range(cycles):
        draw_sprite_at(sprite_lines, row, col, y_offset=0)
        time.sleep(0.15)
        draw_sprite_at(sprite_lines, row, col, y_offset=1)
        time.sleep(0.15)
    draw_sprite_at(sprite_lines, row, col, y_offset=0)

def dissolve_sprite(sprite_lines, rgb_grid, row, col=None, steps=12):
    if rgb_grid is None:
        return
    if col is None:
        col = _sprite_column(sprite_lines)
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

def fade_to_black(rgb_grid, row, col=None, steps=10):
    if rgb_grid is None:
        return
    if col is None:
        col = _sprite_column(_rgb_to_ansi(rgb_grid))
    for step in range(steps, -1, -1):
        faded = _rgb_to_ansi(rgb_grid, step / steps)
        for i, line_ in enumerate(faded):
            goto(row + i, col)
            sys.stdout.write(line_)
        flush()
        time.sleep(0.08)

def flash_sprite(sprite_lines, rgb_grid, row, col=None, flashes=2):
    if col is None:
        col = _sprite_column(sprite_lines)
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
        "floor": 1,
        "rest_used": False,
        "difficulty": "easy"
    }

player = new_player()

MONSTERS = [
    {"name": "Goblin", "hp": 30, "attack": 8},
    {"name": "Skeleton", "hp": 40, "attack": 10},
    {"name": "Orc", "hp": 60, "attack": 14},
    {"name": "Dark Knight", "hp": 80, "attack": 18},
]
BOSS = {
    "name": "THE DEMON LORD",
    "hp": 180,
    "attack": 25,
}
# ==========================================
#  status
# ==========================================
def show_status(animate=False):
    line()
    print(f" HERO: {player['name']}  [{player.get('difficulty', 'easy').upper()}]")
    if animate:
        animate_hp_bar(0, player["hp"], player["max_hp"])
    else:
        _draw_hp_line(player["hp"], player["max_hp"])
        print()
    print(f" ATTACK: {player['attack']}")
    print(f" POTIONS: {player['potions']}")
    print(f" CASTLE WING: {player['floor']} / 5")
    line()


# ==========================================
#   combat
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
        
    scene_key = "boss" if enemy["name"] == BOSS["name"] else enemy["name"]
    width = 55 if scene_key == "boss" else 45
    sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES.get(scene_key, ""), width)

    sprite_row = 4
    while enemy["hp"] > 0 and player["hp"] > 0:
        # Rebuild the whole battle screen each round so the Demon Lord's
        # large sprite and combat choices never scroll down over themselves.
        clear()
        clear()
        print(f"A castle enemy blocks your way: {enemy['name']}!\n")
        draw_sprite_at(sprite_lines, sprite_row)

        print()
        line()
        print(f"{enemy['name']} HP: {enemy['hp']}")
        _draw_hp_line(player["hp"], player["max_hp"])
        print()
        line()
        print("1. Attack")
        print("2. Use Health Potion")
        print("3. Run Away")

        choice = centered_input("\nChoose your action: ")

        if choice == "1":
            _, crit = attack_enemy(enemy)
            if crit:
                flash_sprite(sprite_lines, rgb_grid, sprite_row)
            if enemy["hp"] <= 0:
                dissolve_sprite(sprite_lines, rgb_grid, sprite_row)
                # The action menu and damage text are below the sprite; clear
                # them before showing the result so no old combat UI remains.
                clear()
                clear()
                print(f"\nYou defeated {enemy['name']}!")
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
            animate_hp_bar(old_hp, player["hp"], player["max_hp"], width=20, delay=0.03)

        elif choice == "3":
            if enemy["name"] == BOSS["name"]:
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

        if enemy["hp"] > 0 and player["hp"] > 0:
            enemy_attack(enemy)
    return player["hp"] > 0

# ==========================================
#   treasure
# ==========================================
def treasure_room():
    sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES["treasure"], 45)
    clear()
    draw_sprite_at(sprite_lines, 2)
    sprite_col = _sprite_column(sprite_lines)
    for _ in range(6):
        x = random.randint(0, 44)
        goto(2, sprite_col + x)
        sys.stdout.write(random.choice("✦✧✶★"))
        flush()
        time.sleep(0.1)
    goto(len(sprite_lines) + 4)
    print("\nYou open the treasure chest!")
    player["potions"] += 1
    print("You found one health potion and added it to your pack.")

# ==========================================
# RONOA - THE DEMON LORD'S CASTLE
# ==========================================
def explore():
    outcome = "lose"
    castle_areas = (
        "Outer Courtyard", "Guarded Gallery", "Armory Hall",
        "Inner Keep", "Throne Approach",
    )

    while player["hp"] > 0 and player["floor"] <= len(castle_areas):
        clear()
        area = castle_areas[player["floor"] - 1]
        torch_flicker(f"DEMON LORD'S CASTLE - {area.upper()}", cycles=3)
        line()
        show_status()
        print("\nThe castle's defenders block the passage ahead.")
        print("\n1. Advance through the castle")
        print("2. Check your status")
        rest_label = "used" if player["rest_used"] else "available"
        print(f"3. Rest (restore 15 HP) - {rest_label}")
        print("4. Retreat to Ronoa")
        choice = centered_input("\nChoose an action: ").strip()

        if choice == "1":
            event = random.choice(("enemy", "enemy", "treasure", "quiet"))
            if event == "enemy":
                available = MONSTERS[:min(player["floor"], len(MONSTERS))]
                enemy = random.choice(available).copy()
                battle(enemy)
            elif event == "treasure":
                treasure_room()
            else:
                print("\nThe corridor is quiet for a moment.")
                print("You hear the Demon Lord's guards deeper in the keep.")
                time.sleep(1.2)

            if player["hp"] <= 0:
                break
            press_any_key()
            player["floor"] += 1

        elif choice == "2":
            show_status(animate=True)
            press_any_key()

        elif choice == "3":
            if player["rest_used"]:
                print("\nYou have already rested once on this adventure.")
            else:
                old = player["hp"]
                player["hp"] = min(player["max_hp"], player["hp"] + 15)
                player["rest_used"] = True
                print("\nYou rest beside a torch in the castle wall...")
                animate_hp_bar(old, player["hp"], player["max_hp"], width=20, delay=0.03)
            press_any_key()

        elif choice == "4":
            print("\nYou retreat north to Ronoa and regroup.")
            return "quit"

        else:
            print("\nChoose 1, 2, 3, or 4.")
            time.sleep(1)

    if player["hp"] > 0:
        clear()
        line()
        slow_print("YOU HAVE FOUGHT THROUGH THE DEMON LORD'S CASTLE.")
        slow_print("THE THRONE CHAMBER LIES AHEAD.")
        line()
        press_any_key("\n[Press any key to confront the Demon Lord]")

        final_boss = BOSS.copy()
        battle(final_boss)
        if player["hp"] > 0 and final_boss["hp"] <= 0:
            clear()
            sprite_lines, _ = get_sprite(SCENE_IMAGES["victory"], 55)
            draw_sprite_at(sprite_lines, 2)
            goto(len(sprite_lines) + 4)
            torch_flicker("           *** VICTORY! ***", cycles=8)
            print("\nThe Demon Lord's renewed invasion is over.")
            print("The curse he laid upon your father is broken.")
            print("A dragon egg lies beside the throne, still unhatched.")
            press_any_key("\n[Press any key to return to Ronoa]")
            outcome = "win"
        else:
            outcome = "lose"
    else:
        outcome = "lose"

    if outcome == "lose":
        clear()
        sprite_lines, rgb_grid = get_sprite(SCENE_IMAGES["game_over"], 55)
        draw_sprite_at(sprite_lines, 2)
        if rgb_grid:
            fade_to_black(rgb_grid, 2)
        goto(2)
        print("\n" * 8)
        torch_flicker("           *** DEFEATED ***", cycles=3)
        print("\nRonoa's defenders carry you home to recover.")
        press_any_key()
    return outcome

def play(hero_name="Adventurer", difficulty="easy"):
    """Run the castle chapter as part of the Ronoa story campaign."""
    global player
    if player.get("name") != hero_name or player.get("hp", 0) <= 0:
        player = new_player()
        player["name"] = hero_name or "Adventurer"

    player["difficulty"] = difficulty.lower()
    if not player.get("castle_intro_seen"):
        clear()
        torch_flicker("THE DEMON LORD'S CASTLE", cycles=3)
        line()
        slow_print("The northern road ends at the fortress of black stone.")
        slow_print("The Demon Lord has regained his strength behind its gates.")
        slow_print("Fight through the keep and stop him before he attacks Ronoa again.")
        press_any_key()
        player["castle_intro_seen"] = True
    hide_cursor()
    try:
        return explore()
    finally:
        show_cursor()

def showcase_boss(hero_name="Adventurer"):
    """Fight the Demon Lord briefly without changing campaign progress."""
    global player
    saved_player = player
    player = new_player()
    player["name"] = hero_name or "Adventurer"
    hide_cursor()
    try:
        battle(BOSS.copy())
    finally:
        player = saved_player
        show_cursor()