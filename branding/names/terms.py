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
# glyph texts whose embedded font lacks the letters of the normal replacement:
# the replacement used there instead (letters must exist in that font)
GLYPH_FALLBACK = {
    "Kage Guard": "Castle Guard",   # ArenaVillage, font 16 has no n/z
}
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
    return e


def text_sub(pairs=None):
    """Whole-word, longest-first replacement of old names inside text."""
    pairs = pairs if pairs is not None else free_pairs()
    if not pairs:
        return lambda s: s
    rx = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted(map(re.escape, pairs), key=len, reverse=True)) + r")(?![A-Za-z])")
    return lambda s: rx.sub(lambda m: pairs[m.group(1)], s)
