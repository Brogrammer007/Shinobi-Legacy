"""Gear rarity, premium removal and boss loot tables for Shinobi Legacy.

Idempotent: safe to re-run after other builders touched game_data.

  1. Premium is gone. Every premium flag in game data and in the DB is cleared
     (items, skills, pets, NPCs, missions, talents). Items and skills that were
     sold only for tokens get a gold price (based on similar gold items), so
     everything can be bought or earned in the game. Tokens stay as a currency.
  2. Every piece of gear (weapon, outfit, back item, accessory) gets a rarity:
     common / uncommon / rare / epic / legendary. It is stored as "rarity" in
     library.json and the description starts with the tag, e.g. "[Epic] ...".
     Rules are in database/data/loot_rules.json ("rarity_overrides" wins).
  3. Boss loot tables (WoW style: every entry is rolled on its own, at most
     "max_drops" items per kill) for grade A/S missions and Hunting House zones,
     written to database/data/boss_loot.json. Hand edits survive: an existing
     table marked "locked": true is kept as it is.

Usage: python -I branding/loot/build_loot.py
"""
import json
import os
import random
import re
import shutil
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LARAVEL = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage"
GD = LARAVEL / "public" / "game_data"
DATA = LARAVEL / "database" / "data"
ITEMS_DIR = LARAVEL / "public" / "items"
MYSQL = ROOT / "runtime" / "bin" / "mariadb" / "bin" / "mysql.exe"

RARITIES = ["common", "uncommon", "rare", "epic", "legendary"]
LABEL = {r: r.capitalize() for r in RARITIES}
TAG_RX = re.compile(r"^\[(Common|Uncommon|Rare|Epic|Legendary)\]\s*")
GEAR = ("wpn", "set", "back", "accessory")

DEFAULT_RULES = {
    "_comment": "Edit and re-run branding/loot/build_loot.py. Chances are percent per kill, rolled per entry.",
    "chance": {"common": 25, "uncommon": 18, "rare": 8, "epic": 3, "legendary": 1},
    "max_drops": 2,
    "table": {"common": 1, "uncommon": 1, "rare": 2, "epic": 1, "legendary": 1},
    "hunting_zone_levels": {"1": 20, "2": 35, "3": 50, "4": 65, "5": 80},
    "rarity_overrides": {},
}


def load(name):
    return json.loads((GD / f"{name}.json").read_text(encoding="utf-8"))


def save(name, data):
    text = json.dumps(data, indent=4, ensure_ascii=False)
    (GD / f"{name}.json").write_text(text, encoding="utf-8")
    (GD / f"{name}.bin").write_bytes(zlib.compress(text.encode("utf-8"), 6))


def has_asset(item_id, files):
    return f"{item_id}.swf" in files or f"{item_id}_0.swf" in files or f"{item_id}_1.swf" in files


def gold_price_like(entry, pool, key_type):
    """Gold price for a token-only entry: the priciest gold entry of the same
    type within 5 levels, plus 50%. Falls back to tokens x 400."""
    lvl = int(entry.get("level", 1))
    near = [int(x["price_gold"]) for x in pool
            if x.get(key_type) == entry.get(key_type) and int(x.get("price_gold") or 0) > 0
            and not x.get("price_tokens") and abs(int(x.get("level", 1)) - lvl) <= 5]
    if near:
        return min(int(round(max(near) * 1.5, -1)), 2_000_000_000)
    return min(int(entry.get("price_tokens", 1)) * 400, 2_000_000_000)


def sql(statements):
    if not MYSQL.exists():
        print("! mysql not found, DB not updated")
        return
    subprocess.run([str(MYSQL), "-h127.0.0.1", "-P3307", "-uroot", "ninjasage", "-e", ";\n".join(statements) + ";"],
                   check=True)


def main():
    rules_path = DATA / "loot_rules.json"
    if not rules_path.exists():
        rules_path.write_text(json.dumps(DEFAULT_RULES, indent=2), encoding="utf-8")
    rules = {**DEFAULT_RULES, **json.loads(rules_path.read_text(encoding="utf-8"))}
    admin_only = set(json.loads((DATA / "admin_only.json").read_text(encoding="utf-8")).get("items", []))
    files = set(os.listdir(ITEMS_DIR))

    # ---------- 1. library: premium off, token prices -> gold, rarity ----------
    lib = load("library")
    # premium / token-only items are remembered, so a re-run (when they already
    # cost gold) still ranks them as premium-grade gear
    former_path = DATA / "former_premium.json"
    former = set(json.loads(former_path.read_text(encoding="utf-8"))) if former_path.exists() else set()
    converted = []
    snapshot = json.loads(json.dumps(lib))  # prices are derived from the untouched data
    for it in lib:
        if it.get("premium") or int(it.get("price_tokens") or 0) > 0:
            former.add(it["id"])
        it["premium"] = False
        if int(it.get("price_tokens") or 0) > 0:
            it["price_gold"] = gold_price_like(it, snapshot, "type")
            it["price_tokens"] = 0
            it["buyable"] = True
            converted.append((it["id"], it["price_gold"]))
        if it["id"] in former:
            it["_was_premium"] = True
    former_path.write_text(json.dumps(sorted(former), indent=0), encoding="utf-8")

    gear = [it for it in lib if it.get("type") in GEAR]

    def gold_shop(x):
        return bool(x.get("buyable")) and int(x.get("price_gold") or 0) > 0 and not x.get("_was_premium")

    # Special (not sold for gold) gear is ranked per type by level, then damage,
    # and split by percentile: 35% common, 30% uncommon, 22% rare, 10% epic,
    # 3% legendary. Gold shop gear is common/uncommon; former premium gear is
    # epic, or legendary from level 60.
    split = rules.get("percentiles", {"common": 35, "uncommon": 30, "rare": 22, "epic": 10, "legendary": 3})
    computed = {}
    for t in GEAR:
        special = sorted((x for x in gear if x["type"] == t and not gold_shop(x) and not x.get("_was_premium")),
                         key=lambda x: (int(x.get("level") or 0), int(x.get("damage") or 0)))
        edge, acc = [], 0
        for r in RARITIES:
            acc += split[r]
            edge.append(acc / 100 * len(special))
        for i, x in enumerate(special):
            computed[x["id"]] = next(RARITIES[k] for k, e in enumerate(edge) if i < e or k == 4)
    for x in gear:
        if x.get("_was_premium"):
            computed[x["id"]] = "legendary" if int(x.get("level") or 0) >= 60 else "epic"
        elif gold_shop(x):
            computed[x["id"]] = "uncommon" if int(x.get("level") or 0) >= 40 else "common"
    overrides = rules.get("rarity_overrides", {})
    counts = {r: 0 for r in RARITIES}
    rarity = {}
    for it in gear:
        r = overrides.get(it["id"]) or computed[it["id"]]
        it["rarity"] = r
        rarity[it["id"]] = r
        counts[r] += 1
        desc = TAG_RX.sub("", it.get("description") or "")
        it["description"] = f"[{LABEL[r]}] {desc}".strip()
    season_prize = re.compile(r"^S\d+\s+(Clan|Crew)\b", re.I)  # clan/crew season rewards stay exclusive
    exclusive = {"clan", "crew", "shadowwar", "leaderboard"}  # ranked/season rewards are not boss loot
    pool = [it for it in gear if it["id"] not in admin_only and has_asset(it["id"], files) and not gold_shop(it)
            and not season_prize.match(it.get("name") or "") and it.get("category") not in exclusive]
    # pool = gear you cannot buy for plain gold (event/special gear) + former premium gear
    for it in lib:
        it.pop("_was_premium", None)
    save("library", lib)
    static_lib = LARAVEL / "public" / "static" / "lib"
    if static_lib.is_dir():
        shutil.copy2(GD / "library.bin", static_lib / "library.bin")
    (DATA / "item_rarity.json").write_text(json.dumps(rarity, indent=0, sort_keys=True), encoding="utf-8")
    print(f"library: {len(converted)} token items now cost gold; rarity {counts}")

    # ---------- skills ----------
    skills = load("skills")
    skill_snapshot = json.loads(json.dumps(skills))
    skill_rows = []
    for s in skills:
        s["premium"] = False
        if int(s.get("price_tokens") or 0) > 0:
            s["price_gold"] = gold_price_like(s, skill_snapshot, "type")
            s["price_tokens"] = 0
            s["buyable"] = True
            skill_rows.append((s["id"], s["price_gold"]))
    save("skills", skills)
    print(f"skills: {len(skill_rows)} token skills now cost gold")

    # ---------- missions, pets, NPCs, gamedata, talents ----------
    for name in ("mission", "pet", "npc"):
        d = load(name)
        seq = d if isinstance(d, list) else list(d.values())
        for e in seq:
            if isinstance(e, dict) and "premium" in e:
                e["premium"] = False
        save(name, d)

    def clear(o):
        if isinstance(o, dict):
            if "premium" in o and o["premium"] in (True, 1):
                o["premium"] = False
            if o.get("is_emblem") in (True, 1):
                o["is_emblem"] = False
            for v in o.values():
                clear(v)
        elif isinstance(o, list):
            for v in o:
                clear(v)
    for name in ("gamedata", "talents"):
        d = load(name)
        clear(d)
        save(name, d)
    if static_lib.is_dir():
        shutil.copy2(GD / "gamedata.bin", static_lib / "gamedata.bin")

    # ---------- 3. boss loot tables ----------
    loot_path = DATA / "boss_loot.json"
    old = json.loads(loot_path.read_text(encoding="utf-8")) if loot_path.exists() else {}
    sources = {}
    for m in load("mission"):
        if m.get("grade") in ("a", "s"):
            sources[f"mission:{m['id']}"] = (int(m["level"]), m["name"])
    for zone, lvl in rules["hunting_zone_levels"].items():
        sources[f"hunting:{zone}"] = (int(lvl), f"Hunting Lodge zone {zone}")

    used = set()
    tables = {"_comment": "Generated by branding/loot/build_loot.py. Set \"locked\": true on a table to keep hand edits.",
              "max_drops": rules["max_drops"]}
    for key, (lvl, label) in sources.items():
        if isinstance(old.get(key), dict) and old[key].get("locked"):
            tables[key] = old[key]
            used.update(e["item"] for e in old[key].get("loot", []))
            continue
        rng = random.Random(key)
        entries = []
        for r, n in rules["table"].items():
            lo, hi = (lvl - 15, lvl + 5) if r in ("epic", "legendary") else (lvl - 8, lvl + 3)
            cands = [it for it in pool if it["rarity"] == r and lo <= int(it.get("level", 1)) <= min(hi, 90)]
            fresh = [it for it in cands if it["id"] not in used] or cands
            rng.shuffle(fresh)
            # mix weapons and outfits
            fresh.sort(key=lambda it: (sum(1 for e in entries if e["type"] == it["type"]), ))
            for it in fresh[:n]:
                used.add(it["id"])
                entries.append({"item": it["id"], "name": it["name"], "type": it["type"], "rarity": r,
                                "level": int(it.get("level", 1)), "chance": rules["chance"][r]})
        tables[key] = {"name": label, "level": lvl, "loot": entries}
    loot_path.write_text(json.dumps(tables, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"boss loot: {len(sources)} sources, {sum(len(t['loot']) for k, t in tables.items() if isinstance(t, dict))} entries")

    # ---------- DB sync ----------
    stm = ["UPDATE items SET premium = 0", "UPDATE skills SET premium = 0", "UPDATE pets SET premium = 0",
           "UPDATE npcs SET premium = 0", "UPDATE talents SET is_emblem = 0"]
    for iid, g in converted:
        stm.append(f"UPDATE items SET price_gold = {int(g)}, price_tokens = 0 WHERE item_id = '{iid}'")
    for sid, g in skill_rows:
        stm.append(f"UPDATE skills SET price_gold = {int(g)}, price_tokens = 0 WHERE skill_id = '{sid}'")
    # rows only the DB knows about (no library entry): same fallback ratio
    stm.append("UPDATE items SET price_gold = IF(price_gold = 0, price_tokens * 400, price_gold), price_tokens = 0 WHERE price_tokens > 0")
    stm.append("UPDATE skills SET price_gold = IF(price_gold = 0, price_tokens * 400, price_gold), price_tokens = 0 WHERE price_tokens > 0")
    sql(stm)
    print("DB synced")


if __name__ == "__main__":
    main()
