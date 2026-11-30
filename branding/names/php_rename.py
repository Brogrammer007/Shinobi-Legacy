"""Apply the rename map to display strings hardcoded in PHP (services, seeders, migrations).

Only single/double-quoted string literals are touched, and inside them only whole
names from names_map.json ("full" plus "words"). Keys such as ids never contain
those display names, so code logic is unaffected. Originals are backed up once to
branding/backup/php/.

Usage: python -I php_rename.py [--dry]
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage"
BACKUP = ROOT / "branding" / "backup" / "php"
TARGETS = [
    "app/Services/Amf",
    "app/Http/Controllers",
    "app/Filament",
    "database/seeders",
    "database/migrations",
]
LIT = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")


def main(dry):
    m = json.loads((ROOT / "branding" / "names" / "names_map.json").read_text(encoding="utf-8"))
    pairs = {k: v for k, v in m["full"].items() if len(k) >= 4}
    pairs.update({k: v for k, v in m.get("words", {}).items() if len(k) >= 4})
    rx = re.compile(r"(?<![A-Za-z_])(" + "|".join(sorted(map(re.escape, pairs), key=len, reverse=True)) + r")(?![A-Za-z_])")
    total = 0
    for t in TARGETS:
        for p in sorted((APP / t).rglob("*.php")):
            src = p.read_bytes().decode("utf-8")
            count = 0

            def lit(mm):
                nonlocal count
                s = mm.group(0)
                body = s[1:-1]
                # skip identifiers/paths/class names
                if re.fullmatch(r"[\w.\\/:$-]*", body) and " " not in body and body not in pairs:
                    return s
                nb = rx.sub(lambda x: pairs[x.group(1)], body)
                if nb != body:
                    count += 1
                return s[0] + nb + s[-1]
            new = LIT.sub(lit, src)
            if count:
                rel = p.relative_to(APP)
                print(f"{count:4d}  {rel}")
                total += count
                if not dry:
                    b = BACKUP / rel
                    if not b.exists():
                        b.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(p, b)
                    p.write_bytes(new.encode("utf-8"))
    print("literals changed:", total, "(dry run)" if dry else "")


if __name__ == "__main__":
    main("--dry" in sys.argv)
