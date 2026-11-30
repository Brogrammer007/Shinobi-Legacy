"""Make text on village building popups (Popups.Scroll_*) readable.

The original info band behind the title/description is a 40% white shape
(1259). On the snowy night village the white text disappears into it. This
step turns the band into a near-opaque midnight panel with a gold outline and
slightly deepens the shared full-screen dimmer (1169) behind panels.

Works on FFDec XML. Usage: python -I contrast_fix.py <in.xml> <out.xml>
"""
import re
import sys

# shapeId -> list of (old RGBA, new RGBA) replacements inside that shape
EDITS = {
    1259: [((255, 255, 255, 102), (18, 20, 46, 228)),   # band fill: midnight navy
           ((0, 0, 0, 255), (214, 172, 78, 255))],       # band outline: gold
    1169: [((0, 0, 0, 76), (0, 0, 0, 120))],              # panel dimmer: 30% -> 47%
}
# sprites holding the band (2984: building popups, 1260: clan shop popup); the
# popups place them with a 42% alpha multiplier, which is reset to 100%
BAND_SPRITES = {2984, 1260}
SHAPE_RX = re.compile(r'^    <item type="DefineShape\d?Tag"[^>]*shapeId="(\d+)"')
PLACE_RX = re.compile(r'<item type="PlaceObject\d?Tag"[^>]*characterId="(\d+)"')
COLOR_RX = re.compile(r'<color type="RGBA" alpha="(\d+)" blue="(\d+)" green="(\d+)" red="(\d+)"/>')


def main(src, dst):
    done = {k: 0 for k in EDITS}
    cur = None
    in_band_place = False
    alpha_fixed = 0
    with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8", newline="") as o:
        for line in f:
            pm = PLACE_RX.search(line)
            if pm:
                in_band_place = int(pm.group(1)) in BAND_SPRITES and not line.rstrip().endswith("/>")
            elif in_band_place:
                if "<colorTransform" in line and 'alphaMultTerm="256"' not in line:
                    line = re.sub(r'alphaMultTerm="\d+"', 'alphaMultTerm="256"', line)
                    alpha_fixed += 1
                if line.strip() == "</item>":
                    in_band_place = False
            if line.startswith("    <item"):
                m = SHAPE_RX.match(line)
                cur = int(m.group(1)) if m and int(m.group(1)) in EDITS else None
            elif cur is not None and "<color " in line:
                def sub(mm):
                    a, b, g, r = map(int, mm.groups())
                    for old, new in EDITS[cur]:
                        if (r, g, b, a) == old:
                            done[cur] += 1
                            nr, ng, nb, na = new
                            return f'<color type="RGBA" alpha="{na}" blue="{nb}" green="{ng}" red="{nr}"/>'
                    return mm.group(0)
                line = COLOR_RX.sub(sub, line)
            o.write(line)
    for k, n in done.items():
        print(f"shape {k}: {n} color(s) changed")
        if n == 0:
            raise SystemExit(f"shape {k} not found or already changed")
    print(f"band placements made opaque: {alpha_fixed}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
