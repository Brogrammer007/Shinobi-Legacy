"""Apply only the system/rank terms from ui_terms.json to PHP display strings.

Unlike php_rename.py (which re-applies the whole names map and is not safe to
run twice), this touches only the terms in ui_terms.json, so it is idempotent:
none of the new values contains an old term. Same literal rules as
php_rename.py: only quoted strings, identifiers/paths are skipped, and values
containing the literal's own quote character are refused.

Usage: python -I branding/names/php_terms.py [--dry]
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage"
BACKUP = ROOT / "branding" / "backup" / "php"
TARGETS = ["app/Services/Amf", "app/Http/Controllers", "app/Filament", "database/seeders", "database/migrations"]
LIT = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")


def load_terms():
    t = json.loads((Path(__file__).parent / "ui_terms.json").read_text(encoding="utf-8"))
    return {k: v for k, v in t.items() if not k.startswith("_")}


def main(dry):
    pairs = load_terms()
    rx = re.compile(r"(?<![A-Za-z_])(" + "|".join(sorted(map(re.escape, pairs), key=len, reverse=True)) + r")(?![A-Za-z_])")
    total = 0
    for t in TARGETS:
        for p in sorted((APP / t).rglob("*.php")):
            src = p.read_bytes().decode("utf-8")  # keep CRLF/LF exactly as is
            changes = []

            def lit(mm):
                s = mm.group(0)
                q, body = s[0], s[1:-1]
                if re.fullmatch(r"[\w.\\/:$-]*", body) and " " not in body and body not in pairs:
                    return s
                nb = rx.sub(lambda x: pairs[x.group(1)], body)
                if nb == body:
                    return s
                if q in nb.replace("\\" + q, ""):
                    raise SystemExit(f"{p}: replacement would break the {q} quoted literal: {nb!r}")
                changes.append((body, nb))
                return q + nb + q
            new = LIT.sub(lit, src)
            if changes:
                rel = p.relative_to(APP)
                print(f"{len(changes):4d}  {rel}")
                for a, b in changes:
                    print(f"        {a[:70]!r} -> {b[:70]!r}")
                total += len(changes)
                if not dry:
                    b = BACKUP / rel
                    if not b.exists():
                        b.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(p, b)
                    p.write_bytes(new.encode("utf-8"))
    print("literals changed:", total, "(dry run)" if dry else "")


if __name__ == "__main__":
    main("--dry" in sys.argv)
