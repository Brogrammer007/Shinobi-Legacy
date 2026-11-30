"""Build the hybrid (two-element) skills defined in
ns-server/Database/Laragon/ninjasage/database/data/hybrid_skills.json.

For every hybrid skill (idempotent, safe to re-run after editing the JSON):
  1. skills/<id>.swf  - a copy of the base skill's animation whose clip
     instance is renamed to the new id (the client looks up content[<id>]),
     with our own sound effects (branding/sfx/sounds/hybrid/)
  2. game_data/skills.json + skills.bin      - the skill entry
  3. game_data/skill-effect.json + .bin      - its effects
  4. gamedata.json academy list of the primary element (+ gamedata.bin, also
     copied to public/static/lib/ which the client loads at start)
  5. the `skills` DB table (via the MariaDB client on 127.0.0.1:3307)
Buying is gated server-side: ShopService::buySkill requires all `requires`
elements on the character.

Usage: python -I branding/hybrid/build_hybrids.py
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LARAVEL = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage"
GD = LARAVEL / "public" / "game_data"
SKILL_SWF = ROOT / "ns-server" / "Custom Client" / "NS Custom Client V1" / "skills"
DEF = LARAVEL / "database" / "data" / "hybrid_skills.json"
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
MYSQL = ROOT / "runtime" / "bin" / "mariadb" / "bin" / "mysql.exe"
SFX = ROOT / "branding" / "sfx" / "sounds" / "hybrid"
sys.path.insert(0, str(ROOT / "branding" / "sfx"))
import swf_sound as S  # noqa: E402
ACADEMY_KEY = {1: "wind", 2: "fire", 3: "thunder", 4: "earth", 5: "water"}


def load(name):
    return json.loads((GD / f"{name}.json").read_text(encoding="utf-8"))


def save(name, data, indent=4):
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    (GD / f"{name}.json").write_text(text, encoding="utf-8")
    (GD / f"{name}.bin").write_bytes(zlib.compress(text.encode("utf-8"), 6))


def run(args):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stdout + r.stderr).strip()[-400:])
    return r.stdout


def clone_swf(base, new_id):
    out = SKILL_SWF / f"{new_id}.swf"
    with tempfile.TemporaryDirectory() as tmp:
        x1 = Path(tmp) / "a.xml"
        run([FFDEC, "-swf2xml", SKILL_SWF / f"{base}.swf", x1])
        xml = x1.read_text(encoding="utf-8")
        new, n = re.subn(rf'name="{re.escape(base)}"', f'name="{new_id}"', xml)
        if n != 1:
            raise RuntimeError(f"{base}.swf: expected 1 clip named {base}, found {n}")
        x2 = Path(tmp) / "b.xml"
        x2.write_text(new, encoding="utf-8")
        tmp_swf = Path(tmp) / "out.swf"
        run([FFDEC, "-xml2swf", x2, tmp_swf])
        shutil.copy2(tmp_swf, out)
    # own sound effects: branding/sfx/sounds/hybrid/<id>_<n>.mp3 (made by branding/sfx/build_sfx.py)
    sounds = S.extract(out)
    new = {}
    for n, snd in enumerate(sounds):
        mp3 = SFX / f"{new_id}_{n}.mp3"
        if mp3.exists():
            frames = S.mp3_frames(mp3.read_bytes())
            new[snd["key"]] = (b"".join(f for f, _ in frames), 44100, 0, sum(k for _, k in frames))
    if new:
        S.replace(out, out, new)
    return out


def sql_str(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "''") + "'"


def main():
    defs = json.loads(DEF.read_text(encoding="utf-8"))["skills"]
    skills = load("skills")
    by_id = {s["id"]: s for s in skills}
    effects = [e for e in load("skill-effect") if e.get("skill_id") not in {d["id"] for d in defs}]
    gamedata = load("gamedata")
    academy = next(n for n in gamedata if n.get("id") == "academy")["data"]
    rows = []

    for d in defs:
        base = by_id[d["base"]]
        clone_swf(d["base"], d["id"])
        entry = {
            "id": d["id"], "name": d["name"], "description": d["description"],
            "type": d["type"], "level": d["level"], "damage": d["damage"],
            "cp_cost": d["cp_cost"], "cooldown": d["cooldown"], "target": d["target"],
            "hit_chance": 0, "buyable": True, "premium": False,
            "price_gold": d["price_gold"], "price_tokens": 0,
            "attack_hit_position": base.get("attack_hit_position", "range_3"),
            "anims": base.get("anims", {}), "multi_hit": d["target"] == "All",
        }
        if d["id"] in by_id:
            skills[skills.index(by_id[d["id"]])] = entry
        else:
            skills.append(entry)
        effects.append({"skill_id": d["id"], "skill_effect": d["effects"]})
        lst = academy.setdefault(ACADEMY_KEY[int(d["type"])], [])
        if d["id"] not in lst:
            lst.append(d["id"])
        rows.append("(" + ", ".join([sql_str(d["id"]), sql_str(d["name"]), str(d["level"]), str(int(d["type"])),
                                      str(d["price_gold"]), "0", "0", "NULL", "NOW()", "NOW()"]) + ")")
        print(f"  {d['id']}  {d['name']:<24} elements {d['requires']}  base {d['base']}")

    save("skills", skills)
    save("skill-effect", effects)
    save("gamedata", gamedata)
    lib = LARAVEL / "public" / "static" / "lib"
    if lib.is_dir():
        shutil.copy2(GD / "gamedata.bin", lib / "gamedata.bin")

    sql = ("INSERT INTO skills (skill_id, name, level, element, price_gold, price_tokens, premium, swf, created_at, updated_at) VALUES "
           + ", ".join(rows)
           + " ON DUPLICATE KEY UPDATE name=VALUES(name), level=VALUES(level), element=VALUES(element), "
             "price_gold=VALUES(price_gold), updated_at=NOW();")
    run([MYSQL, "-h127.0.0.1", "-P3307", "-uroot", "ninjasage", "-e", sql])
    print(f"hybrid skills built: {len(defs)}")


if __name__ == "__main__":
    main()
