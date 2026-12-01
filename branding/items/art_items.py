"""Brand-new artwork for weapons / back items / accessories.

1. `python -I art_items.py cut`  cuts the AI sheets in art/sheets/*.png (magenta
   background) into transparent PNGs art/parts/<name>.png and builds shop icons
   art/icons/<name>.png (weapons are shown diagonally, like the original icons).
   Weapons are fitted by weapon_fit.py: blade length and guard position of the
   base weapon (the hand holds the handle right under the guard).
2. make_items.py `build` calls make_art_swf() for every spec entry with an "art"
   block: the base item SWF is cloned and its worn part sprite ("weapon" /
   "back_item" / "accessory") and its "icon" sprite are replaced by bitmap shapes
   fitted into the ORIGINAL sprites' bounds, so the grip / attach point and the
   scale of the base item are kept.

Spec example (new_items.json):
  {"id": "wpn_9201", "base": "wpn_49", "theme": "none",
   "art": {"part": "dragonfang_odachi", "icon": "dragonfang_odachi"}, ...}
"""
import base64
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_items as mi  # noqa: E402

ART = HERE / "art"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
import weapon_fit  # noqa: E402  (weapon art is fitted on the base weapon's measured blade)
PART_NAME = {"wpn": "weapon", "back": "back_item", "accessory": "accessory", "hair": "hair"}

# sheet -> (cols, rows, [names in reading order], kind)
SHEETS = {
    "weapons_1": (5, 1, ["dragonfang_odachi", "stormcaller_kunai", "lotus_moon_naginata",
                         "ember_wolf_katana", "void_fang_kunai"], "weapon"),
    "backs_1": (2, 2, ["celestial_moth_wings", "phoenix_flame_wings",
                       "twin_moon_blades", "crimson_sage_scroll"], "back"),
    "swords_2": (6, 1, ["sharkscale_greatblade", "headsplitter_cleaver", "serpent_grass_chokuto",
                        "twin_thunder_fang", "hollow_needle_blade", "ethereal_seal_blade"], "weapon"),
    "masks_1": (3, 1, ["wolf_shadow_mask", "hawk_shadow_mask", "cat_shadow_mask"], "back"),
    "items_3": (4, 1, ["trident_seal_kunai", "desert_sand_gourd", "tempest_battle_fan", "grand_summoning_scroll"], "back"),
    "eyes_1": (3, 2, ["crimson_triad_eye", "kaleido_bloom_eye", "ripple_star_eye",
                      "pale_moon_eye", "serpent_gold_eye", "starfall_eye"], "back"),
}


# ------------------------------------------------------------------ cutting ---
def cut():
    (ART / "parts").mkdir(parents=True, exist_ok=True)
    (ART / "icons").mkdir(parents=True, exist_ok=True)
    tmp = ART / "_tmp"
    tmp.mkdir(exist_ok=True)
    jobs = []
    for sheet, (cols, rows, names, kind) in SHEETS.items():
        p = ART / "sheets" / f"{sheet}.png"
        if p.exists():
            jobs.append({"src": p.as_uri(), "cols": cols, "rows": rows, "names": names, "kind": kind})
    html = tmp / "cut.html"
    html.write_text(f"""<html><body><pre id=o></pre><script>
const jobs={json.dumps(jobs)};
function load(u){{return new Promise(r=>{{const i=new Image();i.onload=()=>r(i);i.src=u;}});}}
function key(d,i){{const r=d[i],g=d[i+1],b=d[i+2];const m=Math.min(r,b)-g;return m>120?0:(m>40?Math.round(255*(120-m)/80):255);}}
(async()=>{{const out={{}};
for(const j of jobs){{const im=await load(j.src),W=im.naturalWidth,H=im.naturalHeight;
 const c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d');x.drawImage(im,0,0);
 const d=x.getImageData(0,0,W,H).data;
 for(let k=0;k<j.names.length;k++){{const col=k%j.cols,row=Math.floor(k/j.cols);
  const x0=Math.floor(W*col/j.cols),x1=Math.floor(W*(col+1)/j.cols),y0=Math.floor(H*row/j.rows),y1=Math.floor(H*(row+1)/j.rows);
  // keep only the main object: the run of occupied columns/rows around the busiest column
  const occC=new Array(x1-x0).fill(0);
  for(let y=y0;y<y1;y++)for(let xx=x0;xx<x1;xx++){{if(key(d,(y*W+xx)*4)>40){{occC[xx-x0]++;}}}}
  const run=(arr)=>{{let best=0;for(let i=1;i<arr.length;i++)if(arr[i]>arr[best])best=i;let lo=best,hi=best;
    while(lo>0&&arr[lo-1]>0)lo--;while(hi<arr.length-1&&arr[hi+1]>0)hi++;return [lo,hi];}};
  const [cl,ch]=run(occC);const row2=new Array(y1-y0).fill(0);
  for(let y=y0;y<y1;y++)for(let xx=x0+cl;xx<=x0+ch;xx++){{if(key(d,(y*W+xx)*4)>40)row2[y-y0]++;}}
  const [rl,rh]=run(row2);
  let a=x0+cl,e=x0+ch,b=y0+rl,f=y0+rh;
  const w=e-a+1,h=f-b+1,o=document.createElement('canvas');o.width=w;o.height=h;const ox=o.getContext('2d'),id=ox.createImageData(w,h);
  for(let y=0;y<h;y++)for(let xx=0;xx<w;xx++){{const si=((y+b)*W+(xx+a))*4,di=(y*w+xx)*4,al=key(d,si);
   let r=d[si],g=d[si+1],bl=d[si+2];if(al<255&&al>0){{const s=Math.min(r,bl)-g;r-=s*0.5;bl-=s*0.5;}}
   id.data[di]=r;id.data[di+1]=g;id.data[di+2]=bl;id.data[di+3]=al;}}
  ox.putImageData(id,0,0);
  // shop icon 200x200: weapons diagonal, others fitted
  const ic=document.createElement('canvas');ic.width=200;ic.height=200;const ix=ic.getContext('2d');
  if(j.kind==='weapon'){{ix.translate(100,100);ix.rotate(Math.PI/4);const s=Math.min(250/h,60/w);ix.drawImage(o,-w*s/2,-h*s/2,w*s,h*s);}}
  else{{const s=Math.min(184/w,184/h);ix.drawImage(o,(200-w*s)/2,(200-h*s)/2,w*s,h*s);}}
  out[j.names[k]]=[o.toDataURL('image/png'),ic.toDataURL('image/png')];}}}}
document.getElementById('o').textContent='JSON:'+JSON.stringify(out)+':END';}})();
</script></body></html>""", encoding="utf-8")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp / 'chrome'}",
                        "--allow-file-access-from-files", "--virtual-time-budget=30000", "--dump-dom", html.as_uri()],
                       capture_output=True, text=True, timeout=300)
    m = re.search(r"JSON:(\{.*\}):END", r.stdout, re.S)
    if not m:
        raise SystemExit("cut failed")
    for name, (part, icon) in json.loads(m.group(1)).items():
        (ART / "parts" / f"{name}.png").write_bytes(base64.b64decode(part.split(",", 1)[1]))
        (ART / "icons" / f"{name}.png").write_bytes(base64.b64decode(icon.split(",", 1)[1]))
        print("cut", name)


# --------------------------------------------------------------- swf build ---
def png_size(p):
    b = p.read_bytes()
    return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")


def sprite_bounds(swf, cid, tmp):
    """Local bounds (x, y, w, h in px) of a sprite via FFDec SVG export."""
    out = tmp / f"svg_{cid}"
    if out.exists():
        shutil.rmtree(out)
    mi.ffdec("-format", "sprite:svg", "-selectid", cid, "-export", "sprite", out, swf)
    svg = next(out.rglob("*.svg")).read_text(encoding="utf-8")[:3000]
    w = float(re.search(r'width="([\d.]+)px"', svg).group(1))
    h = float(re.search(r'height="([\d.]+)px"', svg).group(1))
    m = re.search(r'matrix\(1\.0, 0\.0, 0\.0, 1\.0, (-?[\d.]+), (-?[\d.]+)\)', svg)
    tx, ty = (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)
    return -tx, -ty, w, h


def sbits(v):
    v = int(v)
    return (abs(v).bit_length() + 1) if v else 0


def shape_tags(bmp_id, shp_id, png, box, fit="contain", anchor="center", flip=False, rot90=False):
    """DefineBitsJPEG2 (PNG data) + DefineShape filling `box` (px) with the image."""
    iw, ih = png_size(png)
    if rot90:                      # image is turned 90 degrees clockwise inside the box
        iw, ih = ih, iw
    bx, by, bw, bh = box
    if fit == "height":
        s = bh / ih
    elif fit == "width":
        s = bw / iw
    else:
        s = min(bw / iw, bh / ih) if fit == "contain" else max(bw / iw, bh / ih)
    w, h = iw * s, ih * s
    x = bx + (bw - w) / 2
    y = by + (bh - h) if anchor == "bottom" else by + (bh - h) / 2
    X0, Y0, W, H = round(x * 20), round(y * 20), round(w * 20), round(h * 20)
    X1, Y1 = X0 + W, Y0 + H
    sx, sy = W / iw, H / ih
    nb = max(sbits(v) for v in (X0, Y0, X1, Y1))
    nsb = max(sbits(round(sx * 65536)), sbits(round(sy * 65536)))
    ntb = max(sbits(X0), sbits(Y0), 1)
    mx, my, tx, ty = sx, sy, X0, Y0
    r0 = r1 = 0.0
    if flip:  # rotate the bitmap 180 degrees inside the same rectangle
        mx, my, tx, ty = -sx, -sy, X1, Y1
    if rot90:  # x' = -s*y + tx, y' = s*x + ty  (s = twips per source pixel)
        k = W / iw                 # iw here is the rotated width = source height
        mx, my, r0, r1, tx, ty = 0.0, 0.0, k, -k, X1, Y0
    ntm = max(sbits(tx), sbits(ty), 1)
    nrb = max(sbits(round(r0 * 65536)), sbits(round(r1 * 65536))) if rot90 else 0

    def edge(dx, dy):
        n = max(sbits(dx), sbits(dy), 2) - 2
        return (f'          <item type="StraightEdgeRecord" deltaX="{dx}" deltaY="{dy}" generalLineFlag="true" '
                f'numBits="{n}" vertLineFlag="false"/>\n')
    return (f'    <item type="DefineBitsJPEG2Tag" characterID="{bmp_id}" forceWriteAsLong="true" imageData="{png.read_bytes().hex()}"/>\n'
            f'    <item type="DefineShapeTag" forceWriteAsLong="true" shapeId="{shp_id}">\n'
            f'      <shapeBounds type="RECT" Xmax="{X1}" Xmin="{X0}" Ymax="{Y1}" Ymin="{Y0}" nbits="{nb}"/>\n'
            f'      <shapes type="SHAPEWITHSTYLE" numFillBits="1" numLineBits="0">\n'
            f'        <fillStyles type="FILLSTYLEARRAY">\n          <fillStyles>\n'
            f'            <item type="FILLSTYLE" bitmapId="{bmp_id}" fillStyleType="65">\n'
            f'              <bitmapMatrix type="MATRIX" hasRotate="{str(rot90).lower()}" hasScale="true" nRotateBits="{nrb}" nScaleBits="{max(nsb, 1)}" '
            f'nTranslateBits="{ntm}" rotateSkew0="{r0:.6f}" rotateSkew1="{r1:.6f}" scaleX="{mx:.6f}" scaleY="{my:.6f}" translateX="{tx}" translateY="{ty}"/>\n'
            f'            </item>\n          </fillStyles>\n        </fillStyles>\n'
            f'        <lineStyles type="LINESTYLEARRAY">\n          <lineStyles/>\n          <lineStyles2/>\n        </lineStyles>\n'
            f'        <shapeRecords>\n'
            f'          <item type="StyleChangeRecord" fillStyle0="1" fillStyle1="0" lineStyle="0" moveBits="{ntb}" moveDeltaX="{X0}" '
            f'moveDeltaY="{Y0}" numFillBits="0" numLineBits="0" stateFillStyle0="true" stateFillStyle1="false" '
            f'stateLineStyle="false" stateMoveTo="true" stateNewStyles="false"/>\n'
            + edge(W, 0) + edge(0, H) + edge(-W, 0) + edge(0, -H) +
            '          <item type="EndShapeRecord" endOfShape="0"/>\n        </shapeRecords>\n      </shapes>\n    </item>\n')


def replace_sprite(lines, sprite_id, shp_id, pre_tags):
    """Insert pre_tags before DefineSprite sprite_id and make the sprite show only shp_id."""
    out, i, n = [], 0, len(lines)
    rx = re.compile(rf'^    <item type="DefineSpriteTag"[^>]*spriteId="{sprite_id}"')
    while i < n:
        if rx.match(lines[i]):
            out.append(pre_tags)
            out.append(re.sub(r'frameCount="\d+"', 'frameCount="1"', lines[i]))
            out.append("      <subTags>\n")
            out.append(f'        <item type="PlaceObject2Tag" characterId="{shp_id}" clipDepth="0" depth="1" forceWriteAsLong="false" '
                       'placeFlagHasCharacter="true" placeFlagHasClipActions="false" placeFlagHasClipDepth="false" '
                       'placeFlagHasColorTransform="false" placeFlagHasMatrix="true" placeFlagHasName="false" placeFlagHasRatio="false" '
                       'placeFlagMove="false" ratio="0">\n'
                       '          <matrix type="MATRIX" hasRotate="false" hasScale="false" nRotateBits="0" nScaleBits="0" nTranslateBits="0" '
                       'rotateSkew0="0.0" rotateSkew1="0.0" scaleX="0.0" scaleY="0.0" translateX="0" translateY="0"/>\n'
                       '        </item>\n        <item type="ShowFrameTag" forceWriteAsLong="false"/>\n      </subTags>\n')
            i += 1
            depth = 0
            while i < n:  # skip the old sprite body up to its closing tag
                if lines[i].startswith("    </item>"):
                    out.append(lines[i])
                    i += 1
                    break
                i += 1
            continue
        out.append(lines[i])
        i += 1
    return out


def icon_ref_box(text, icon_id):
    """Bounds (px) of the square reference shape placed first in the icon sprite."""
    m = re.search(rf'<item type="DefineSpriteTag"[^>]*spriteId="{icon_id}">(.*?)\n    </item>', text, re.S)
    if not m:
        return None
    for pm in re.finditer(r'<item type="PlaceObject\d?Tag"[^>]*characterId="(\d+)"[^>]*>\s*<matrix[^>]*?'
                          r'hasRotate="false" hasScale="false"[^>]*translateX="(-?\d+)" translateY="(-?\d+)"', m.group(1)):
        cid, tx, ty = int(pm.group(1)), int(pm.group(2)), int(pm.group(3))
        sm = re.search(rf'<item type="DefineShape\d?Tag"[^>]*shapeId="{cid}">\s*<shapeBounds type="RECT" '
                       r'Xmax="(-?\d+)" Xmin="(-?\d+)" Ymax="(-?\d+)" Ymin="(-?\d+)"', text)
        if not sm:
            continue
        xmax, xmin, ymax, ymin = map(int, sm.groups())
        w, h = (xmax - xmin) / 20, (ymax - ymin) / 20
        if 80 <= w <= 130 and 80 <= h <= 130 and abs(w - h) < 15:
            return ((xmin + tx) / 20, (ymin + ty) / 20, w, h)
    return None


def cx_add(alpha, r, g, b):
    am = int(round(max(0.0, min(1.0, alpha)) * 256))
    return (f'<colorTransform type="CXFORMWITHALPHA" alphaAddTerm="0" alphaMultTerm="{am}" blueAddTerm="{b}" '
            f'blueMultTerm="256" greenAddTerm="{g}" greenMultTerm="256" hasAddTerms="true" hasMultTerms="true" '
            f'nbits="10" redAddTerm="{r}" redMultTerm="256"/>')


def replace_sprite_fx(lines, sprite_id, shp_id, pre_tags, fx):
    """Like replace_sprite, but the sprite loops a short animation: the art stays still and a
    tinted copy on top flickers (fire), flashes (lightning) or pulses (aura)."""
    import math
    import random
    rnd = random.Random(sprite_id * 7 + len(fx))
    frames = 16
    seq = []
    for f in range(frames):
        if fx == "fire":
            a = 0.25 + 0.35 * abs(math.sin(f * 0.9)) + rnd.uniform(0, 0.15)
            seq.append((a, 120, 45, -40, rnd.uniform(-20, 20), rnd.uniform(-30, 0), 1.0 + rnd.uniform(0, 0.03)))
        elif fx == "lightning":
            flash = f in (1, 2, 7, 11, 12)
            seq.append(((0.75 if flash else 0.08), 60, 110, 160, rnd.uniform(-25, 25) if flash else 0, 0, 1.0))
        elif fx == "shine":  # short bright glint that travels up the blade, then rests
            k = f - 3
            a = max(0.0, 0.55 - 0.18 * abs(k)) if 0 <= f <= 7 else 0.0
            seq.append((a, 140, 140, 150, 0, -6 * k if 0 <= f <= 7 else 0, 1.0))
        else:  # aura / pulse
            a = 0.15 + 0.3 * (0.5 + 0.5 * math.sin(f * 2 * math.pi / frames))
            seq.append((a, 70, 0, 120, 0, 0, 1.0 + 0.02 * math.sin(f * 2 * math.pi / frames)))
    ident = ('<matrix type="MATRIX" hasRotate="false" hasScale="false" nRotateBits="0" nScaleBits="0" nTranslateBits="0" '
             'rotateSkew0="0.0" rotateSkew1="0.0" scaleX="0.0" scaleY="0.0" translateX="0" translateY="0"/>')

    def mtx(tx, ty, s):
        tx, ty = int(round(tx)), int(round(ty))
        nt = max(sbits(tx), sbits(ty), 1)
        ns = sbits(round(s * 65536))
        return (f'<matrix type="MATRIX" hasRotate="false" hasScale="true" nRotateBits="0" nScaleBits="{ns}" nTranslateBits="{nt}" '
                f'rotateSkew0="0.0" rotateSkew1="0.0" scaleX="{s:.5f}" scaleY="{s:.5f}" translateX="{tx}" translateY="{ty}"/>')
    body = [f'<item type="PlaceObject2Tag" characterId="{shp_id}" clipDepth="0" depth="1" forceWriteAsLong="false" '
            'placeFlagHasCharacter="true" placeFlagHasClipActions="false" placeFlagHasClipDepth="false" '
            'placeFlagHasColorTransform="false" placeFlagHasMatrix="true" placeFlagHasName="false" placeFlagHasRatio="false" '
            f'placeFlagMove="false" ratio="0">{ident}</item>']
    for f, (a, r, g, b, tx, ty, s) in enumerate(seq):
        first = f == 0
        body.append(f'<item type="PlaceObject2Tag" characterId="{shp_id if first else 0}" clipDepth="0" depth="2" '
                    f'forceWriteAsLong="false" placeFlagHasCharacter="{str(first).lower()}" placeFlagHasClipActions="false" '
                    'placeFlagHasClipDepth="false" placeFlagHasColorTransform="true" placeFlagHasMatrix="true" '
                    f'placeFlagHasName="false" placeFlagHasRatio="false" placeFlagMove="{str(not first).lower()}" ratio="0">'
                    f'{mtx(tx, ty, s)}{cx_add(a, r, g, b)}</item>')
        body.append('<item type="ShowFrameTag" forceWriteAsLong="false"/>')
    out, i, n = [], 0, len(lines)
    rx = re.compile(rf'^    <item type="DefineSpriteTag"[^>]*spriteId="{sprite_id}"')
    while i < n:
        if rx.match(lines[i]):
            out.append(pre_tags)
            out.append(re.sub(r'frameCount="\d+"', f'frameCount="{frames}"', lines[i]))
            out.append("      <subTags>" + "".join(body) + "</subTags>\n")
            i += 1
            while i < n and not lines[i].startswith("    </item>"):
                i += 1
            out.append(lines[i])
            i += 1
            continue
        out.append(lines[i])
        i += 1
    return out


def base_render(base_id):
    """The base weapon's "weapon" sprite rendered at zoom 2 (covers its sprite bounds)."""
    png = mi.WORK / "render" / base_id / "weapon.png"
    if not png.exists():
        swf = mi.PUB / "items" / f"{base_id}.swf"
        xml = mi.WORK / f"{base_id}.render.xml"
        mi.ffdec("-swf2xml", swf, xml)
        pid = mi.root_parts(xml.read_text(encoding="utf-8"))["weapon"]
        dst = mi.WORK / "render" / base_id
        mi.ffdec("-format", "sprite:png", "-zoom", "2", "-selectid", pid, "-export", "sprite", dst, swf)
        shutil.copyfile(dst / f"DefineSprite_{pid}" / "1.png", png)
        xml.unlink()
    return png


def make_art_swf(base_id, new_id, art, itype):
    src = mi.PUB / "items" / f"{base_id}.swf"
    work = mi.WORK / "art" / new_id
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    x_in, x_out, s_out = work / "base.xml", work / "new.xml", work / f"{new_id}.swf"
    mi.ffdec("-swf2xml", src, x_in)
    text = x_in.read_text(encoding="utf-8")
    parts = mi.root_parts(text)
    part_id, icon_id = parts[PART_NAME[itype]], parts["icon"]
    part_box = sprite_bounds(src, part_id, work)
    # the shop aligns icons on the ~100x100 reference square inside the icon sprite,
    # not on the icon's full bounds (which include parts sticking out)
    icon_box = icon_ref_box(text, icon_id) or sprite_bounds(src, icon_id, work)
    part_png = ART / "parts" / f"{art['part']}.png"
    icon_png = ART / "icons" / f"{art.get('icon', art['part'])}.png"
    used = {int(x) for x in re.findall(r'(?:characterID|characterId|shapeId|spriteId|fontId|buttonId)="(\d+)"', text)}
    nid = max(used | {0}) + 1
    lines = text.splitlines(keepends=True)
    anchor = art.get("anchor", "bottom" if itype == "wpn" else "center")
    box = part_box
    if itype == "wpn":
        # measured fit (weapon_fit.py): the new blade gets the base blade's length and its
        # guard sits on the base guard, so the hand closes on the handle right under it.
        # The old bounds-based fit made blades too long and put the hand on the pommel.
        base_png = base_render(base_id)
        box, bm, am = weapon_fit.fit_box(base_png, part_box, part_png, zoom=2.0, size=art.get("size", 1.0))
        anchor = "center"
    tags = shape_tags(nid, nid + 1, part_png, box, anchor=anchor, flip=art.get("flip", False),
                      fit=art.get("fit", "contain"), rot90=art.get("rot90", False))
    if art.get("fx"):
        lines = replace_sprite_fx(lines, part_id, nid + 1, tags, art["fx"])
    else:
        lines = replace_sprite(lines, part_id, nid + 1, tags)
    lines = replace_sprite(lines, icon_id, nid + 3, shape_tags(nid + 2, nid + 3, icon_png, icon_box))
    new = "".join(lines).replace(f"{base_id}_fla", f"{new_id}_fla")
    x_out.write_text(new, encoding="utf-8", newline="")
    mi.ffdec("-xml2swf", x_out, s_out)
    mi.compress_swf(s_out)
    for d in mi.ITEM_DIRS:
        if d.exists():
            shutil.copyfile(s_out, d / f"{new_id}.swf")
    print(f"  {base_id}.swf -> {new_id}.swf  (new art: {art['part']}, part box {part_box}, {s_out.stat().st_size} bytes)")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "cut":
        cut()
    else:
        print(__doc__)
