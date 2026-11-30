"""Recolor UI vector shapes of the client to the "Night & Gold" palette.

Works on FFDec XML (ffdec-cli -swf2xml / -xml2swf). Only shapes reachable from
UI symbols (Panels.*, Popups.*, Managers.*, HUD, dialogs, popups) are touched,
and only colors in the warm beige/brown/tan band are remapped:
  * light parchment  -> cool moonlit parchment (lavender-grey), stays light
  * mid browns/tans  -> indigo / deep violet, same lightness
  * dark browns      -> midnight navy
Golds, oranges, reds, greens, greys, black and white are left alone, so text
contrast and icons keep working.

Usage: python -I recolor.py <in.xml> <out.xml> [--exclude id,id,...]
"""
import colorsys
import re
import sys

ROOT_RX = re.compile(r"^(Panels|Popups|Managers|Movieclips|Combat|Dialogue|id\.ninjasage\.(features|pvp))")
SPRITE_RX = re.compile(r'<item type="DefineSpriteTag"[^>]*spriteId="(\d+)"')
SHAPE_RX = re.compile(r'<item type="DefineShape\d?Tag"[^>]*shapeId="(\d+)"')
MORPH_RX = re.compile(r'<item type="DefineMorphShape\d?Tag"[^>]*characterId="(\d+)"')
PLACE_RX = re.compile(r'<item type="PlaceObject\d?Tag"[^>]*characterId="(\d+)"')
BUTTON_RX = re.compile(r'<item type="DefineButton2?Tag"[^>]*buttonId="(\d+)"')
BREC_RX = re.compile(r'<item type="BUTTONRECORD"[^>]*characterId="(\d+)"')
COLOR_RX = re.compile(r'(blue=")(\d+)(" green=")(\d+)(" red=")(\d+)(")')


def remap(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hd = h * 360
    if not (12 <= hd <= 52) or s < 0.10 or l < 0.06 or l > 0.97:
        return None
    # pure saturated golds/oranges (buttons, highlights, skin highlights) stay
    if s > 0.80 and l > 0.38:
        return None
    if l >= 0.70:            # parchment
        nh, ns, nl = 248 / 360, min(0.30, s * 0.6 + 0.08), min(0.95, l + 0.01)
    elif l >= 0.30:          # tan / mid brown
        nh, ns, nl = 258 / 360, min(0.55, s * 0.9 + 0.12), l * 0.92
    else:                    # dark brown
        nh, ns, nl = 236 / 360, min(0.55, s + 0.15), l * 0.95
    nr, ng, nb = colorsys.hls_to_rgb(nh, nl, ns)
    return round(nr * 255), round(ng * 255), round(nb * 255)


ACCENT_ROOTS = {5299}  # Managers.LoginManager: green buttons become gold
NIGHT_ROOTS = {176}    # Panels.Village: moonlit night grade, lights keep glowing


def night(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hd = h * 360
    # light sources: lanterns, windows, string lights, moon, fire
    if (30 <= hd <= 65 and s > 0.55 and l > 0.45) or (l > 0.55 and s > 0.85 and (hd < 20 or hd > 330)):
        return None
    if s < 0.15:                      # snow, stone, white walls -> moonlit blue
        nh, ns, nl = 226 / 360, 0.28, l * 0.70 + 0.04
    else:
        target = 240 / 360
        dh = ((target - h + 0.5) % 1.0) - 0.5
        nh, ns, nl = (h + dh * 0.22) % 1.0, s * 0.85, l * 0.68 + 0.03
    nr, ng, nb = colorsys.hls_to_rgb(nh, min(nl, 0.92), min(ns, 1.0))
    return round(nr * 255), round(ng * 255), round(nb * 255)


def accent(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hd = h * 360
    if not (75 <= hd <= 165) or s < 0.30:
        return None
    nr, ng, nb = colorsys.hls_to_rgb(42 / 360, min(0.62, l * 1.08 + 0.04), min(1.0, s * 0.95 + 0.05))
    return round(nr * 255), round(ng * 255), round(nb * 255)


def main(src, dst, exclude, all_shapes=False):
    # pass 1: graph + symbol names
    children, kind = {}, {}
    names = {}
    cur = None
    sym_tags, sym_names = [], []
    in_sym = False
    section = None
    with open(src, encoding="utf-8") as f:
        for line in f:
            m = SPRITE_RX.search(line) or BUTTON_RX.search(line)
            if m and line.startswith("    <item"):
                cur = int(m.group(1)); children[cur] = []
                continue
            if line.startswith("    <item"):
                cur = None
                if 'type="SymbolClassTag"' in line or 'type="ExportAssetsTag"' in line:
                    in_sym = True
            if cur is not None:
                for rx in (PLACE_RX, BREC_RX):
                    for mm in rx.finditer(line):
                        children[cur].append(int(mm.group(1)))
            if in_sym:
                s = line.strip()
                if s == "<tags>":
                    section = "tags"
                elif s == "<names>":
                    section = "names"
                else:
                    mm = re.match(r"<item[^>]*>([^<]*)</item>", s)
                    if mm and section == "tags":
                        sym_tags.append(int(mm.group(1)))
                    elif mm and section == "names":
                        sym_names.append(mm.group(1))
                if line.startswith("    </item>"):
                    in_sym = False
    for t, n in zip(sym_tags, sym_names):
        names[t] = n
    roots = [t for t, n in names.items() if ROOT_RX.match(n)]
    seen = set()
    stack = list(roots)
    while stack:
        c = stack.pop()
        if c in seen or c in exclude:
            continue
        seen.add(c)
        stack.extend(children.get(c, []))
    print(f"UI roots: {len(roots)}  reachable characters: {len(seen)}")
    def reach(rts):
        out, st = set(), list(rts)
        while st:
            c = st.pop()
            if c in out or c in exclude:
                continue
            out.add(c)
            st.extend(children.get(c, []))
        return out
    others = reach([r for r in roots if r not in NIGHT_ROOTS])
    night_set = set() if all_shapes else reach(NIGHT_ROOTS) - others
    print("night-graded characters:", len(night_set))
    accent_set = set()
    stack = [] if all_shapes else list(ACCENT_ROOTS)
    while stack:
        c = stack.pop()
        if c in accent_set or c in exclude:
            continue
        accent_set.add(c)
        stack.extend(children.get(c, []))

    # pass 2: rewrite colors in reachable shapes
    changed = 0
    active = False
    in_accent = False
    in_night = False
    with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8", newline="") as o:
        for line in f:
            if line.startswith("    <item"):
                m = SHAPE_RX.search(line) or MORPH_RX.search(line)
                active = bool(m) and (all_shapes or int(m.group(1)) in seen)
                in_accent = bool(m) and int(m.group(1)) in accent_set
                in_night = bool(m) and int(m.group(1)) in night_set
            elif line.startswith("    </item>"):
                o.write(line)
                active = False
                continue
            if active and "blue=" in line:
                def sub(mm):
                    nonlocal changed
                    b, g, r = int(mm.group(2)), int(mm.group(4)), int(mm.group(6))
                    n = remap(r, g, b) or (accent(r, g, b) if in_accent else None)
                    if in_night:
                        base = n or (r, g, b)
                        n = night(*base) or n
                    if not n:
                        return mm.group(0)
                    changed += 1
                    nr, ng, nb = n
                    return f"{mm.group(1)}{nb}{mm.group(3)}{ng}{mm.group(5)}{nr}{mm.group(7)}"
                line = COLOR_RX.sub(sub, line)
            o.write(line)
    print("colors changed:", changed)


if __name__ == "__main__":
    ex = set()
    if "--exclude" in sys.argv:
        ex = {int(x) for x in sys.argv[sys.argv.index("--exclude") + 1].split(",") if x}
    main(sys.argv[1], sys.argv[2], ex, "--all" in sys.argv)
