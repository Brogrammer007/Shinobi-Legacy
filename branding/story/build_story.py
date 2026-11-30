"""Shinobi Online story arc "The Ashen Veil": six Grade A missions that fill
the level 61-79 gap between the last Grade A (60) and the first Grade S (80)
missions. Idempotent: re-running replaces the arc's entries.

Writes public/game_data/mission.json + mission.bin and the `missions` DB table
(start/finish validation and rewards read the DB row), then clears Laravel's
cached mission map.

Usage: python -I branding/story/build_story.py
"""
import json
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LARAVEL = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage"
GD = LARAVEL / "public" / "game_data"
MYSQL = ROOT / "runtime" / "bin" / "mariadb" / "bin" / "mysql.exe"
PHP = ROOT / "runtime" / "bin" / "php" / "php.exe"

G, Y, B, S = "Genzu-Left", "Yudai-Left", "BlackOpsUnit-Left", "Shin-Left"

ARC = [
    dict(id="msn_118", level=62, xp=12000, gold=3500, bg="mission_26", enemies=["ene_144", "ene_145"],
         name="Ashen Veil I: Graves That Walk",
         description="Fresh graves outside the village were found empty. Find out who is taking the dead.",
         dialogs=[(G, "[character_name], the old cemetery by the river has been dug up overnight. Every grave is empty."),
                  (G, "The guards saw grey robes and puppets that move like the dead. Go there and stop whatever is walking."),
                  (B, "Careful. The puppets carry a sigil we have never seen before: a veil of ash over a closed eye.")]),
    dict(id="msn_119", level=65, xp=18000, gold=3800, bg="mission_32", enemies=["ene_184", "ene_186", "ene_187"],
         name="Ashen Veil II: The Puppeteer",
         description="A puppeteer of the Ashen Veil is hiding in the bamboo forest. Capture him.",
         dialogs=[(B, "We followed the ash trail to the bamboo forest. Their puppeteer, Genmaro, is hiding there."),
                  (B, "He made puppets with the faces of our teachers to break our will. Do not hesitate."),
                  (S, "Those are not really us, [character_name]. Show him what the Academy taught you!")]),
    dict(id="msn_120", level=68, xp=26000, gold=4100, bg="mission_05", enemies=["ene_99", "ene_100"],
         name="Ashen Veil III: Crystals of the Five",
         description="The Veil is stealing the elemental crystals that protect the village wells.",
         dialogs=[(G, "Genmaro talked. The Ashen Veil is stealing the five elemental crystals from the village wells."),
                  (G, "Wind, fire, lightning, earth and water: together they can open a gate to somewhere we cannot follow."),
                  (Y, "Two of their beasts are guarding the last crystal they took. Bring it back, [character_name].")]),
    dict(id="msn_121", level=71, xp=36000, gold=4400, bg="mission_86", enemies=["ene_345", "ene_346"],
         name="Ashen Veil IV: Pale Messenger",
         description="Intercept the Veil's messenger before the crystals reach their leader.",
         dialogs=[(Y, "A pale puppet is carrying a message and two crystals north. The hounds of shadow run with it."),
                  (Y, "If the message reaches their leader, the ritual begins tonight. Intercept it!")]),
    dict(id="msn_122", level=74, xp=48000, gold=4700, bg="mission_83", enemies=["ene_352", "ene_353", "ene_354"],
         name="Ashen Veil V: The Open Gate",
         description="The ritual has begun. Elemental beasts pour out of the gate. Hold the line.",
         dialogs=[(B, "Too late! The gate on Mount Hollow is open and elemental beasts are pouring out of it!"),
                  (G, "Fire, storm and tide... the crystals are feeding them. Hold the line until the gate weakens."),
                  (G, "Only someone who has mastered more than one element can stand in that storm. That is you, [character_name].")]),
    dict(id="msn_123", level=77, xp=65000, gold=5000, bg="mission_33", enemies=["ene_469"],
         name="Ashen Veil VI: The War Seraph",
         description="The leader of the Ashen Veil has taken the form of a War Seraph. End this.",
         dialogs=[(G, "The leader of the Ashen Veil fused with the five crystals and became a War Seraph."),
                  (S, "I taught you your first move at the Academy. Now go and finish this. The village is watching."),
                  (G, "Break the Seraph and the veil of ash will lift. Come home safe, [character_name].")]),
]


def main():
    missions = json.loads((GD / "mission.json").read_text(encoding="utf-8"))
    ids = {m["id"] for m in ARC}
    missions = [m for m in missions if m.get("id") not in ids]
    anchor = next(i for i, m in enumerate(missions) if m.get("id") == "msn_60") + 1
    entries = [{
        "enemies": m["enemies"], "bg": m["bg"], "id": m["id"], "grade": "a", "name": m["name"],
        "level": m["level"], "description": m["description"], "premium": False,
        "dialogs": [{"character": c, "dialog": t} for c, t in m["dialogs"]],
        "rewards": {"tp": 0, "ss": 0, "xp": m["xp"], "gold": m["gold"]}, "visible": True,
    } for m in ARC]
    missions[anchor:anchor] = entries
    text = json.dumps(missions, ensure_ascii=False, separators=(",", ":"))
    (GD / "mission.json").write_text(text, encoding="utf-8")
    (GD / "mission.bin").write_bytes(zlib.compress(text.encode("utf-8"), 6))

    values = ", ".join(f"('{m['id']}', {m['level']}, {m['xp']}, {m['gold']}, NOW(), NOW())" for m in ARC)
    sql = ("INSERT INTO missions (mission_id, req_lvl, xp, gold, created_at, updated_at) VALUES " + values +
           " ON DUPLICATE KEY UPDATE req_lvl=VALUES(req_lvl), xp=VALUES(xp), gold=VALUES(gold), updated_at=NOW();")
    r = subprocess.run([str(MYSQL), "-h127.0.0.1", "-P3307", "-uroot", "ninjasage", "-e", sql], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr)
    subprocess.run([str(PHP), "artisan", "cache:clear"], cwd=LARAVEL, capture_output=True)
    for m in ARC:
        print(f"  {m['id']}  L{m['level']}  {m['name']}")
    print(f"story missions: {len(ARC)}")


if __name__ == "__main__":
    main()
