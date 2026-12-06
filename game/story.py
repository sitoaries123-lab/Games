"""
story.py - every story scene of the main game.

  opening(name)          the three opening scenes (past, aftermath, present)
  seer_intro(name)       the old seer explains the two armies
  seer_north_open(name)  the seer tells you the north road is open
  egg_and_ending(name)   the dragon egg drops, minigames unlock, epilogue

Every scene = one picture + centered dialogue + a key prompt.
Press ENTER (or SPACE) to move on.
"""
import helpers

# ==========================================
# Existing town images reused for story scenes (inside assets/).
# name -> (description, suggested size)
# ==========================================

ASSETS = {
    "oldtown.jpg": ("Peaceful Ronoa before the first invasion (16:9)", (640, 360)),
    "destroyedtown.jpg": ("Ronoa after the Demon Lord's invasion (16:9)", (640, 360)),
    "town.jpg": ("Present-day Ronoa and the peaceful ending (16:9)", (640, 360)),
    "egg.png.jfif": ("The dragon egg resting in the throne room (16:9)", (640, 360)),
}

PROMPT = "[ ENTER ] continue"


def _page(image, lines, number, total):
    """Show one picture with its dialogue, then wait for ENTER / SPACE."""
    text = "\n".join(lines) + f"\n\n{PROMPT}   ({number}/{total})"
    helpers.clear()
    helpers.show_screen(image, text)
    helpers.wait_enter()


def _scene(image, pages, name):
    total = len(pages)
    for number, lines in enumerate(pages, start=1):
        _page(image, [line.format(name=name) for line in lines], number, total)


# ==========================================
# 1. OPENING SCENES
# ==========================================

def opening(name):
    # --- Scene 1: Ronoa before the first invasion ---
    _scene("oldtown.jpg", [
        ["RONOA - ELEVEN YEARS AGO",
         "In the town of Ronoa, mornings smelled of warm bread and woodsmoke.",
         "Everyone knew everyone, and every door was open."],
        ["{name} was a happy child, treasured by both parents.",
         "Mother sang while she worked and saved the best crust of every loaf.",
         "Father, a quiet swordsman, guarded the town gate - and never missed supper."],
        ["MOTHER: \"Breakfast, {name}! Your father promised to take you to the river.\"",
         "FATHER: \"Last one to the bridge carries the fishing nets!\"",
         "{name} laughed and ran. Nothing in the world felt broken."],
    ], name)

    # --- Scene 2: Ronoa after the invasion ---
    _scene("destroyedtown.jpg", [
        ["RONOA - THE DAY THE SKY TURNED RED",
         "When {name} was eleven, the Demon Lord came to Ronoa.",
         "Fire swallowed the rooftops. Many neighbours never saw the sunset."],
        ["Father stood alone in the burning gate.",
         "FATHER: \"Stay behind me, {name}. He will take no one else.\"",
         "He fought the Demon Lord through the smoke, blade against black flame."],
        ["The Demon Lord was badly wounded and forced to retreat.",
         "But before he vanished, he cursed the hero with a hissing laugh:",
         "DEMON LORD: \"You will wither, little hero. Day by day. Until nothing is left.\""],
        ["The villagers called Father a hero, and rebuilt what the fire had taken.",
         "But the curse stayed. Year after year, his strength slipped away.",
         "{name} watched, and held his hand, and could do nothing."],
    ], name)

    # --- Scene 3: Ronoa in the present ---
    _scene("town.jpg", [
        ["RONOA - TODAY",
         "{name} is eighteen now. Father died this spring, still smiling,",
         "still telling Mother and {name} that he was proud of them."],
        ["At his grave, {name} made a promise:",
         "\"I will protect Ronoa, as you did.\""],
        ["Then, one dawn, bells began to ring.",
         "{name} woke to screaming and the smell of smoke.",
         "Ronoa was under attack again."],
        ["From the EAST, glowing spirits drift toward the houses.",
         "From the WEST, a goblin army marches under a ragged war flag.",
         "The Demon Lord has regained his strength. He is taking the town back."],
    ], name)


# ==========================================
# 2. THE SEER
# ==========================================

def seer_intro(name):
    _scene("town.jpg", [
        ["THE OLD SEER",
         "An old man waves {name} into his hut, calm amid the chaos.",
         "SEER: \"Breathe, child. I saw this in the embers three nights ago.\""],
        ["SEER: \"The Demon Lord is preparing another attack on Ronoa.",
         "He sends two armies ahead of him to bleed the town dry.\""],
        ["SEER: \"In the EAST, spirits haunt the old maze. They feed on glowing orbs.",
         "Gather every orb and the spirits will starve and fade away.\""],
        ["SEER: \"In the WEST, goblins march along the river.",
         "Run their road, and take the flag from the end of it.\""],
        ["SEER: \"Break both armies and the road NORTH will open,",
         "the road to the Demon Lord's castle.",
         "Which way will you go first, {name}? East, or west?\""],
    ], name)


def seer_north_open(name):
    _scene("town.jpg", [
        ["THE OLD SEER",
         "SEER: \"The spirits are gone. The goblin flag is yours.",
         "Both armies are broken, {name}.\""],
        ["SEER: \"The road NORTH is open now - the road to the Demon Lord's castle.",
         "Grow stronger on the way. He will not fall easily.\"",
         "SEER: \"And {name}... your father would be proud.\""],
    ], name)


# ==========================================
# 3. THE EGG AND THE ENDING
# ==========================================

def egg_and_ending(name):
    _scene("egg.png.jfif", [
        ["THE DEMON LORD FALLS",
         "With a last cry, the Demon Lord crumbles into ash and smoke.",
         "The curse that took Father lifts from Ronoa like a held breath."],
        ["Something rolls across the throne room floor.",
         "A dragon egg - the one he was raising to burn Ronoa.",
         "It is warm, and something inside it is moving."],
        ["{name} lifts the egg carefully.",
         "A new dragon will not be born into hatred. Not if {name} has a say.",
         "MINIGAMES UNLOCKED!"],
    ], name)

    _scene("town.jpg", [
        ["RONOA - A NEW MORNING",
         "The bells ring again, this time for joy.",
         "The townsfolk gather in the square, cheering {name}'s name."],
        ["{name} visits Father's grave and tells him it is over.",
         "\"I kept my promise. Ronoa is safe.\"",
         "THE END - thank you for playing!"],
    ], name)