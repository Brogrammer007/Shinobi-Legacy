"""Light boss icons for the Hunting Lodge panel.

The panel showed each boss head by loading the boss' whole battle SWF
(enemy/<id>.swf, 0.3-1 MB of animations each, ~4.4 MB for the 8 bosses), which
Ruffle has to parse on every open. This keeps only the two named instances the
panel uses (`enemy_head` for the world map, `StatichuntingHouse` for the boss
details) plus the shapes/sprites/bitmaps they depend on, and writes
enemy/hh/<id>.swf. The client's HuntingHouse class loads from "enemy/hh"
(swf/flow_patch.py). Battles still load the full enemy/<id>.swf.

Bosses are read from DataService.php (every 'ene_..' id in it). Idempotent.
Usage: python -I branding/hunting/make_heads.py
"""
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENEMY = ROOT / "ns-server" / "Custom Client" / "NS Custom Client V1" / "enemy"
OUT = ENEMY / "hh"
DATA = ROOT / "ns-server/Database/Laragon/ninjasage/app/Services/Amf/HuntingHouseService/DataService.php"
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
NAMES = {"enemy_head", "StatichuntingHouse"}
DEF_ATTRS = ("shapeId", "spriteId", "characterID", "characterId", "fontId", "soundId", "buttonId", "fontID")
REF_ATTRS = {"characterId", "characterID", "bitmapId", "fontId", "fontID", "soundId", "buttonId"}
KEEP_ALWAYS = {"FileAttributesTag", "SetBackgroundColorTag", "MetadataTag", "EnableDebugger2Tag",
               "ScriptLimitsTag"}


def defined_id(tag):
    t = tag.get("type", "")
    if not t.startswith("Define") or t in ("DefineSceneAndFrameLabelDataTag",):
        return None
    for a in DEF_ATTRS:
        if tag.get(a) is not None:
            return int(tag.get(a))
    return None


def refs(tag):
    out = set()
    for el in tag.iter():
        if el is tag:
            continue
        for a, v in el.attrib.items():
            if a in REF_ATTRS and v.lstrip("-").isdigit():
                n = int(v)
                if 0 < n < 65535:
                    out.add(n)
    if tag.get("type", "").startswith("DefineFontAlignZones") or tag.get("type", "") == "DefineFontNameTag":
        out.add(int(tag.get("fontID") or tag.get("fontId") or 0))
    return out


def trim(src, dst):
    with tempfile.TemporaryDirectory() as tmp:
        x1, x2, s = Path(tmp) / "a.xml", Path(tmp) / "b.xml", Path(tmp) / "out.swf"
        subprocess.run([FFDEC, "-swf2xml", src, x1], capture_output=True, check=True)
        tree = ET.parse(x1)
        tags = tree.getroot().find("tags")
        items = list(tags)
        defs = {}
        for t in items:
            i = defined_id(t)
            if i is not None:
                defs[i] = t
        roots = [t for t in items if t.get("type", "").startswith("PlaceObject") and t.get("name") in NAMES]
        found = {t.get("name") for t in roots}
        need, todo = set(), set()
        for t in roots:
            todo.add(int(t.get("characterId")))
        while todo:
            i = todo.pop()
            if i in need or i not in defs:
                continue
            need.add(i)
            todo |= refs(defs[i]) - need
        # font helper tags (alignment zones, names) follow their font
        keep = []
        for t in items:
            ty = t.get("type", "")
            i = defined_id(t)
            if ty in KEEP_ALWAYS or (i is not None and i in need) or t in roots:
                keep.append(t)
            elif ty in ("DefineFontAlignZonesTag", "DefineFontNameTag") and int(t.get("fontID") or t.get("fontId") or 0) in need:
                keep.append(t)
        for t in items:
            tags.remove(t)
        for t in keep:
            tags.append(t)
        frame = ET.SubElement(tags, "item", {"type": "ShowFrameTag", "forceWriteAsLong": "false"})
        frame.tail = "\n"
        ET.SubElement(tags, "item", {"type": "EndTag", "forceWriteAsLong": "false"})
        root = tree.getroot()
        if root.get("frameCount") is not None:
            root.set("frameCount", "1")
        tree.write(x2, encoding="utf-8", xml_declaration=True)
        subprocess.run([FFDEC, "-xml2swf", x2, s], capture_output=True, check=True)
        dst.write_bytes(s.read_bytes())
    return found


def main():
    ids = sorted(set(re.findall(r"'(ene_\d+)'", DATA.read_text(encoding="utf-8"))), key=lambda s: int(s[4:]))
    OUT.mkdir(exist_ok=True)
    total_in = total_out = 0
    for e in ids:
        src, dst = ENEMY / f"{e}.swf", OUT / f"{e}.swf"
        if not src.exists():
            print(f"  {e}: missing enemy SWF, skipped")
            continue
        found = trim(src, dst)
        total_in += src.stat().st_size
        total_out += dst.stat().st_size
        miss = NAMES - found
        print(f"  {e}: {src.stat().st_size // 1024} KB -> {dst.stat().st_size // 1024} KB"
              + (f"  (missing {', '.join(sorted(miss))})" if miss else ""))
    print(f"hunting icons: {total_in // 1024} KB -> {total_out // 1024} KB")


if __name__ == "__main__":
    sys.exit(main())
