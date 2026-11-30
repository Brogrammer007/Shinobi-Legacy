"""Replace the artwork of HUD buttons with the Shinobi Legacy medallion icons.

Works on FFDec XML. For every button in icons/final/meta.json:
  * inserts a DefineBitsJPEG2 (PNG data, keeps alpha) and a DefineShape with a
    clipped bitmap fill covering the button's original local bounds;
  * turns off the up/over/down visual states of the old records (hit-test
    records stay, so the clickable area is unchanged);
  * adds new records: the icon for up/down, and the icon with a gold glow for over.
Usage: python -I icons_inject.py <in.xml> <out.xml>
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ICONS = ROOT / "branding" / "icons"
FIRST_ID = 9100

BTN_RX = re.compile(r'^    <item type="DefineButton2Tag" buttonId="(\d+)"')
REC_START = '        <item type="BUTTONRECORD"'
REC_END = "        </item>"


def sbits(v):
    v = int(v)
    return (abs(v).bit_length() + 1) if v else 0


def shape_xml(sid, bid, x0, y0, w, h, iw, ih):
    x1, y1 = x0 + w, y0 + h
    nb = max(sbits(v) for v in (x0, y0, x1, y1))
    sx, sy = w / iw, h / ih
    nsb = max(sbits(round(sx * 65536)), sbits(round(sy * 65536)))
    ntb = max(sbits(x0), sbits(y0), 1)
    mb = max(sbits(x0), sbits(y0), 1)

    def edge(dx, dy):
        n = max(sbits(dx), sbits(dy), 2) - 2
        return (f'          <item type="StraightEdgeRecord" deltaX="{dx}" deltaY="{dy}" generalLineFlag="true" '
                f'numBits="{n}" vertLineFlag="false"/>\n')
    return (
        f'    <item type="DefineShapeTag" forceWriteAsLong="true" shapeId="{sid}">\n'
        f'      <shapeBounds type="RECT" Xmax="{x1}" Xmin="{x0}" Ymax="{y1}" Ymin="{y0}" nbits="{nb}"/>\n'
        f'      <shapes type="SHAPEWITHSTYLE" numFillBits="1" numLineBits="0">\n'
        f'        <fillStyles type="FILLSTYLEARRAY">\n          <fillStyles>\n'
        f'            <item type="FILLSTYLE" bitmapId="{bid}" fillStyleType="65">\n'
        f'              <bitmapMatrix type="MATRIX" hasRotate="false" hasScale="true" nRotateBits="0" nScaleBits="{nsb}" '
        f'nTranslateBits="{ntb}" rotateSkew0="0.0" rotateSkew1="0.0" scaleX="{sx:.6f}" scaleY="{sy:.6f}" '
        f'translateX="{x0}" translateY="{y0}"/>\n'
        f'            </item>\n          </fillStyles>\n        </fillStyles>\n'
        f'        <lineStyles type="LINESTYLEARRAY">\n          <lineStyles/>\n          <lineStyles2/>\n        </lineStyles>\n'
        f'        <shapeRecords>\n'
        f'          <item type="StyleChangeRecord" fillStyle0="1" fillStyle1="0" lineStyle="0" moveBits="{mb}" '
        f'moveDeltaX="{x0}" moveDeltaY="{y0}" numFillBits="0" numLineBits="0" stateFillStyle0="true" '
        f'stateFillStyle1="false" stateLineStyle="false" stateMoveTo="true" stateNewStyles="false"/>\n'
        + edge(w, 0) + edge(0, h) + edge(-w, 0) + edge(0, -h) +
        '          <item type="EndShapeRecord" endOfShape="0"/>\n'
        '        </shapeRecords>\n      </shapes>\n    </item>\n')


def record_xml(cid, depth, up, over, down, cx_line, glow):
    flt = "true" if glow else "false"
    s = (f'        <item type="BUTTONRECORD" blendMode="0" buttonHasBlendMode="false" buttonHasFilterList="{flt}" '
         f'buttonStateDown="{str(down).lower()}" buttonStateHitTest="false" buttonStateOver="{str(over).lower()}" '
         f'buttonStateUp="{str(up).lower()}" characterId="{cid}" placeDepth="{depth}" reserved="0">\n'
         '          <placeMatrix type="MATRIX" hasRotate="false" hasScale="false" nRotateBits="0" nScaleBits="0" '
         'nTranslateBits="0" rotateSkew0="0.0" rotateSkew1="0.0" scaleX="0.0" scaleY="0.0" translateX="0" translateY="0"/>\n'
         + cx_line)
    if glow:
        s += ('          <filterList>\n'
              '            <item type="GLOWFILTER" blurX="10.0" blurY="10.0" compositeSource="true" id="2" innerGlow="false" '
              'knockout="false" passes="2" strength="2.2">\n'
              '              <glowColor type="RGBA" alpha="255" blue="90" green="200" red="255"/>\n'
              '            </item>\n          </filterList>\n')
    return s + REC_END + "\n"


def main(src, dst):
    meta = json.loads((ICONS / "final" / "meta.json").read_text())
    bounds = json.loads((ICONS / "bounds.json").read_text())
    text = open(src, encoding="utf-8").read()
    if re.search(rf'(characterID|shapeId)="{FIRST_ID}"', text):
        raise SystemExit("id range already used")
    cx = re.search(r'^          <colorTransform type="CXFORMWITHALPHA"[^\n]*hasAddTerms="false" hasMultTerms="false"[^\n]*\n',
                   text, re.M).group(0)
    lines = text.splitlines(keepends=True)
    out, i, nid, done = [], 0, FIRST_ID, 0
    while i < len(lines):
        m = BTN_RX.match(lines[i])
        if not m or m.group(1) not in meta:
            out.append(lines[i]); i += 1
            continue
        bid = m.group(1)
        png = (ICONS / "final" / f"{bid}.png").read_bytes()
        b, mm = bounds[bid], meta[bid]
        x0, y0 = round(b["xmin"] * 20), round(b["ymin"] * 20)
        w, h = round(b["w"] * 20), round(b["h"] * 20)
        bmp_id, shp_id = nid, nid + 1
        nid += 2
        out.append(f'    <item type="DefineBitsJPEG2Tag" characterID="{bmp_id}" forceWriteAsLong="true" imageData="{png.hex()}"/>\n')
        out.append(shape_xml(shp_id, bmp_id, x0, y0, w, h, mm["px_w"], mm["px_h"]))
        # copy button, rewriting records
        out.append(lines[i]); i += 1
        max_depth = 0
        while not lines[i].startswith("    </item>"):
            ln = lines[i]
            if ln.startswith(REC_START):
                block = [ln]; i += 1
                while not lines[i].startswith(REC_END):
                    block.append(lines[i]); i += 1
                block.append(lines[i]); i += 1
                head = block[0]
                d = int(re.search(r'placeDepth="(\d+)"', head).group(1))
                max_depth = max(max_depth, d)
                if 'buttonStateHitTest="true"' in head:
                    head = (head.replace('buttonStateUp="true"', 'buttonStateUp="false"')
                                .replace('buttonStateOver="true"', 'buttonStateOver="false"')
                                .replace('buttonStateDown="true"', 'buttonStateDown="false"'))
                    out.append(head); out.extend(block[1:])
                # pure visual records are dropped
                continue
            if ln.strip() == "</characters>":
                out.append(record_xml(shp_id, max_depth + 1, True, False, True, cx, False))
                out.append(record_xml(shp_id, max_depth + 2, False, True, False, cx, True))
            out.append(ln); i += 1
        done += 1
    open(dst, "w", encoding="utf-8", newline="").write("".join(out))
    print("icons injected:", done)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
