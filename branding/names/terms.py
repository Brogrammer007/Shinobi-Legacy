"""Shared rename terms for every Shinobi Legacy build step.

One place that decides which original names get replaced, used by
rename_tool.py (game data), swf/abc_strings.py (ActionScript strings),
swf/static_texts.py (timeline texts) and build_missions.py.

  full / words   branding/names/names_map.json  (characters, enemies, items, skills)
  ui             branding/names/ui_terms.json   (ranks and system terms)
  BRAND          the original game title

free_pairs() is what may be replaced inside running text. In SWF code and
timeline texts (generic=False) common English words that happen to be keys of
the map (an item called "Test", a pet called "Tree") are left out, otherwise
"Written Test" turns into "Written Trial Art". Game data keeps them
(generic=True): there "Nemesis", "Leak" or "Tanuki" really are the pet/enemy.
"""
import json
import re
from pathlib import Path

NAMES = Path(__file__).resolve().parent
BRAND = {
    "Ninja Saga": "Shinobi Legacy",
    "NINJA SAGA": "SHINOBI LEGACY",
    "Ninja Sage": "Shinobi Legacy",
    "NINJA SAGE": "SHINOBI LEGACY",
}
# map keys that are ordinary English words: never replaced inside sentences
GENERIC = {
    "Alice", "Bobcat", "Davy", "Empty", "Fiend", "Giant", "Gin", "Gnome", "Goat",
    "Griffin", "Holocaust", "Jones", "Kong", "Leak", "Mantra", "Mimic", "Mimosa",
    "Nemesis", "Pangolin", "Pestilence", "Samurai", "Syrup", "Tanuki", "Test",
    "Thief", "Tree", "Twister", "Volga", "Wonderland", "Wyvern",
}
# single-word strings inside SWF code that are shown to the player as they are
# (effect names, hunting bosses, rank labels). Identifiers are otherwise skipped.
DISPLAY_EXACT = {
    "Byakko", "Ginkotsu", "Covid", "Hanyaoni", "Jyubi", "Genin", "Chunin",
    "Jounin", "Vadar...",
}
# Shadow War squads are the five villages (database/data/villages.json; squad
# index 0 assault, 1 ambush, 2 medic, 3 kage, 4 hq). Only whole labels are
# replaced, never inside sentences ("a powerful Kage Squad" stays a phrase).
EXACT_ONLY = {
    "Assault Squad": "Hidden Ember Village", "Assault SQ": "Hidden Ember Village",
    "Ambush Squad": "Hidden Gale Village", "Ambush SQ": "Hidden Gale Village",
    "Medic Squad": "Hidden Tide Village", "Medic Guard": "Hidden Tide Village",
    "Kage Squad": "Hidden Thunder Village", "Kazen Squad": "Hidden Thunder Village",
    "Kage Guard Squad": "Hidden Thunder Village", "Kazen Guard Squad": "Hidden Thunder Village",
    "Kage Guard": "Hidden Thunder Village",
    "HQ Squad": "Hidden Crag Village", "HQ Guard": "Hidden Crag Village",
    "No Squad": "No Village",
    "Winner Squad Rewards": "Winning Village Rewards", "Every Squad Rewards": "Every Village Rewards",
    # ArenaVillage card: "You are assigned to <village>" did not fit the field
    'You are assigned to <font color="#ffff00">': 'Village: <font color="#ffff00">',
    # premium accounts are gone (every account has the same rights): the account
    # label under the character list is blanked
    "Premium User": "", "Free User": "",
    # the old premium emblem must not show anywhere (the word is kept for a
    # future feature); badges/buttons are hidden by swf/hide_emblem.py
    "GET EMBLEM": "", "Ninja Emblem": "", "Permanent Emblem": "", "Trial Emblem ": "",
    "Emblem ": "", "(Emblem)" + chr(10) + "Emblem": "", "Must be Permanent Emblem User!": "",
    "Emblem Ninjas cost 2000 tokens while Free Ninjas cost 3000 tokens respectively for following class changes.":
        "Each following class change costs 2000 tokens.",
    "You can buy slot using token, friendship kunai or buy emblem to instantly unlock all room":
        "You can buy a slot using tokens or friendship kunai",
}
# glyph texts whose embedded font lacks the letters of the normal replacement:
# the replacement used there instead (letters must exist in that font). Texts
# without an entry are turned into edit texts with a font that has the letters.
GLYPH_FALLBACK = {}
# frame labels that game data uses as speaker keys (ConfrontingDeathDialogue
# panel <-> "npc" in gamedata dialogues); renamed on both sides
SPEAKERS = {
    "Fire Anbu": "Fire Anburo",
    "Kage": "Kazen",
    "Cerberus": "Underworld Tri-Hound",
    "Hades": "Morthane",
}


def _load(name):
    return json.loads((NAMES / name).read_text(encoding="utf-8"))


def maps():
    m = _load("names_map.json")
    ui = {k: v for k, v in _load("ui_terms.json").items() if not k.startswith("_")}
    return m["full"], m.get("words", {}), ui


def free_pairs(generic=False):
    full, words, ui = maps()
    pairs = {k: v for k, v in full.items() if len(k) >= 3}
    pairs.update({k: v for k, v in words.items() if len(k) >= 3})
    pairs.update(ui)
    pairs.update(BRAND)
    return {k: v for k, v in pairs.items() if (generic or k not in GENERIC) and k != v}


def exact():
    full, words, ui = maps()
    e = dict(words)
    e.update(full)
    e.update(ui)
    e.update(BRAND)
    e.update(EXACT_ONLY)
    return e


def text_sub(pairs=None):
    """Whole-word, longest-first replacement of old names inside text."""
    pairs = pairs if pairs is not None else free_pairs()
    if not pairs:
        return lambda s: s
    rx = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted(map(re.escape, pairs), key=len, reverse=True)) + r")(?![A-Za-z])")
    return lambda s: rx.sub(lambda m: pairs[m.group(1)], s)
