"""Shinobi Legacy rename tool.

Builds one global "old name -> new name" map from branding/names/out/*.json and
applies it consistently to the game data that the client and server read.

Usage (from the project root):
    python -I branding/names/rename_tool.py build     # write names_map.json only
    python -I branding/names/rename_tool.py apply     # rewrite game_data json + bin
    python -I branding/names/rename_tool.py check     # report leftovers / bin sync

Sources are always read from branding/backup/game_data_v2 (pristine copies), so
running "apply" again is idempotent.
"""
import json
import re
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = ROOT / "branding" / "names"
OUT = NAMES / "out"
PRISTINE = ROOT / "branding" / "backup" / "game_data_v2"
GAME_DATA = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "public" / "game_data"
MAP_FILE = NAMES / "names_map.json"

FILES = ["library", "enemy", "npc", "pet", "skills", "senjutsu", "talents",
         "mission", "animation", "gamedata", "arena-effect", "skill-effect",
         "weapon-effect", "back_item-effect", "accessory-effect"]
NAME_KEYS = {"name", "talent_skill_name", "talent_name", "tab_name", "title"}
TEXT_KEYS = {"description", "desc", "talent_skill_description", "talent_description", "dialog",
             "effect_name", "rules"}
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def build_map():
    full = {}
    flavor = load(OUT / "1_naruto_flavor.json") if (OUT / "1_naruto_flavor.json").exists() else {}
    for k, v in flavor.get("full", {}).items():
        if isinstance(v, str) and v.strip():
            full[k] = v.strip()
    for f in ["0_overrides.json", "C.json", "B.json", "A.json", "D_full.json"]:
        p = OUT / f
        if p.exists():
            for k, v in load(p).items():
                if isinstance(v, str) and v.strip():
                    full.setdefault(k, v.strip())
    words = load(OUT / "D_words.json") if (OUT / "D_words.json").exists() else {}
    words.update(flavor.get("words", {}))
    words = {k: v for k, v in words.items() if isinstance(v, str) and v and k != v}
    word_re = (re.compile(r"\b(" + "|".join(sorted(map(re.escape, words), key=len, reverse=True)) + r")\b")
               if words else None)

    def subst_words(s):
        return word_re.sub(lambda m: words[m.group(1)], s) if word_re else s

    lib = load(PRISTINE / "library.json")
    for e in lib:
        n = e.get("name")
        if n and n not in full:
            new = subst_words(n)
            if new != n:
                full[n] = new
    full = {k: v for k, v in full.items() if k != v}
    MAP_FILE.write_text(json.dumps({"full": full, "words": words}, indent=1, ensure_ascii=False), encoding="utf-8")
    return full, words


def make_text_sub(full, words):
    # Replace old proper names inside free text (names map + ui terms + game
    # title). See branding/names/terms.py.
    sys.path.insert(0, str(NAMES))
    import terms
    return terms.text_sub(terms.free_pairs(generic=True))


def transform(obj, full, text_sub, stats):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(v, str) and k in NAME_KEYS:
                nv = full.get(v)
                if nv is None:
                    nv = text_sub(v)
                if nv != v:
                    stats["names"] += 1
                out[k] = nv
            elif isinstance(v, str) and k in TEXT_KEYS:
                nv = text_sub(v)
                if nv != v:
                    stats["texts"] += 1
                out[k] = nv
            else:
                out[k] = transform(v, full, text_sub, stats)
        return out
    if isinstance(obj, list):
        return [transform(x, full, text_sub, stats) for x in obj]
    return obj


def apply():
    full, words = build_map()
    text_sub = make_text_sub(full, words)
    for f in FILES:
        src = PRISTINE / f"{f}.json"
        if not src.exists():
            continue
        raw = src.read_text(encoding="utf-8")
        data = json.loads(raw)
        stats = {"names": 0, "texts": 0}
        new = transform(data, full, text_sub, stats)
        ascii_ = "\\u" in raw
        compact = json.dumps(new, separators=(",", ":"), ensure_ascii=ascii_)
        (GAME_DATA / f"{f}.json").write_text(compact, encoding="utf-8")
        (GAME_DATA / f"{f}.bin").write_bytes(zlib.compress(compact.encode("utf-8"), 9))
        print(f"{f:14s} names={stats['names']:5d} texts={stats['texts']:5d}")
    print(f"map entries: {len(full)} full, {len(words)} words")
    # re-add the custom Shinobi Legacy items, which live outside the pristine data
    items_tool = ROOT / "branding" / "items" / "make_items.py"
    import subprocess
    if items_tool.exists():
        subprocess.run([sys.executable, "-I", str(items_tool), "data"], check=False)
    skills_tool = ROOT / "branding" / "skills" / "make_skills.py"
    if skills_tool.exists():
        subprocess.run([sys.executable, "-I", str(skills_tool), "data"], check=False)
    # launch event / packs / gacha pools (edits gamedata + enemy json, DB rows)
    events_tool = ROOT / "branding" / "events" / "launch_content.py"
    if events_tool.exists():
        subprocess.run([sys.executable, "-I", str(events_tool), "apply"], check=False)
    # Shinobi Online content on top of the regenerated data (skills.json, academy,
    # mission.json): hybrid two-element skills and the "Ashen Veil" story arc
    for tool in (ROOT / "branding" / "hybrid" / "build_hybrids.py", ROOT / "branding" / "story" / "build_story.py"):
        if tool.exists():
            subprocess.run([sys.executable, "-I", str(tool)], check=False)


def check():
    m = load(MAP_FILE)
    full = m["full"]
    bad = 0
    for f in FILES:
        jp, bp = GAME_DATA / f"{f}.json", GAME_DATA / f"{f}.bin"
        if not jp.exists():
            continue
        j = jp.read_bytes()
        if zlib.decompress(bp.read_bytes()) != j:
            print("BIN OUT OF SYNC:", f)
            bad += 1
        data = json.loads(j)
        left = set()

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in NAME_KEYS and isinstance(v, str) and v in full:
                        left.add(v)
                    else:
                        walk(v)
            elif isinstance(o, list):
                for x in o:
                    walk(x)
        walk(data)
        if left:
            print(f"{f}: {len(left)} old names left, e.g. {sorted(left)[:8]}")
            bad += 1
    print("OK" if not bad else f"{bad} problem(s)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    {"build": build_map, "apply": apply, "check": check}[cmd]()
