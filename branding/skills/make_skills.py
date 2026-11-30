"""Shinobi Legacy - new skills with new animations.

Each skill is cloned from a base skill SWF (keeps the character motion, timing and
hit frame) and gets either a recolored effect ("recolor") or a procedurally drawn
effect that replaces the base's `effectMc` sprite ("blade_rain", "ripple_seal").
Then skills.json / skill-effect.json / gamedata academy / DB `skills` are updated.

Usage (project root):
  python -I branding/skills/make_skills.py build   # SWFs + data
  python -I branding/skills/make_skills.py data    # data only (run after rename_tool)
"""
import colorsys
import json
import math
import random
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PUB = ROOT / "ns-server" / "Database" / "Laragon" / "ninjasage" / "public"
GAME_DATA = PUB / "game_data"
SKILL_DIRS = [ROOT / "ns-server" / "Custom Client" / "NS Custom Client V1" / "skills", PUB / "skills"]
WORK = HERE / "_work"
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
MARIADB = ROOT / "runtime" / "bin" / "mariadb" / "bin" / "mariadb.exe"
ELEMENT = {"wind": 1, "fire": 2, "thunder": 3, "earth": 4, "water": 5, "taijutsu": 6, "genjutsu": 7}

SKILLS = [
    {"id": "skill_9401", "base": "skill_11", "effect": "recolor", "element": "fire",
     "name": "Shadow Flame Dragon", "level": 30, "damage": 260, "cp_cost": 220, "cooldown": 4, "price_gold": 45000,
     "description": "Breathes a torrent of black-violet flame that keeps burning the target. 40% chance to inflict Burn (3% HP for 3 turns).",
     "effects": [{"target": "enemy", "type": "Debuff", "effect": "burn", "effect_name": "Burn", "duration": 3,
                  "calc_type": "percent", "amount": 3, "chance": 40}]},
    {"id": "skill_9402", "base": "skill_167", "effect": "blade_rain", "element": "wind",
     "name": "Thousand Blade Rain", "level": 40, "damage": 330, "cp_cost": 280, "cooldown": 5, "price_gold": 70000,
     "description": "Summons a storm of wind-forged blades that rains down on the enemy. 35% chance to inflict Bleeding (2% HP for 3 turns).",
     "effects": [{"target": "enemy", "type": "Debuff", "effect": "bleeding", "effect_name": "Bleeding", "duration": 3,
                  "calc_type": "percent", "amount": 2, "chance": 35}]},
    {"id": "skill_9403", "base": "skill_28", "effect": "ripple_seal", "element": "water",
     "name": "Seal of Ripples", "level": 35, "damage": 290, "cp_cost": 240, "cooldown": 5, "price_gold": 55000,
     "description": "Draws a sealing circle under the enemy that bursts into crashing ripples. 30% chance to Stun for 1 turn.",
     "effects": [{"target": "enemy", "type": "Debuff", "effect": "stun", "effect_name": "Stun", "duration": 1,
                  "calc_type": "", "amount": 0, "chance": 30}]},
]


# ------------------------------------------------------------------ helpers ---
def ffdec(*a):
    p = subprocess.run([FFDEC, *map(str, a)], capture_output=True, text=True, errors="replace")
    if p.returncode:
        raise RuntimeError(p.stdout[-500:] + p.stderr[-500:])


def sb(v):
    v = int(round(v))
    return abs(v).bit_length() + 1 if v else 0


def matrix(tx=0, ty=0, sx=1.0, sy=1.0, rot=0.0, tag="matrix"):
    c, s = math.cos(rot), math.sin(rot)
    a, d, b, cc = sx * c, sy * c, sx * s, -sy * s   # scaleX, scaleY, rotateSkew0, rotateSkew1
    tx, ty = int(round(tx)), int(round(ty))
    has_r = abs(b) > 1e-6 or abs(cc) > 1e-6
    has_s = has_r or abs(a - 1) > 1e-6 or abs(d - 1) > 1e-6
    ns = max(sb(a * 65536), sb(d * 65536)) if has_s else 0
    nr = max(sb(b * 65536), sb(cc * 65536)) if has_r else 0
    nt = max(sb(tx), sb(ty))
    return (f'<{tag} type="MATRIX" hasRotate="{str(has_r).lower()}" hasScale="{str(has_s).lower()}" nRotateBits="{nr}" '
            f'nScaleBits="{ns}" nTranslateBits="{nt}" rotateSkew0="{b if has_r else 0.0:.6f}" rotateSkew1="{cc if has_r else 0.0:.6f}" '
            f'scaleX="{a if has_s else 0.0:.6f}" scaleY="{d if has_s else 0.0:.6f}" translateX="{tx}" translateY="{ty}"/>')


def cxform(alpha=1.0):
    am = int(round(max(0, min(1, alpha)) * 256))
    return (f'<colorTransform type="CXFORMWITHALPHA" alphaAddTerm="0" alphaMultTerm="{am}" blueAddTerm="0" blueMultTerm="256" '
            f'greenAddTerm="0" greenMultTerm="256" hasAddTerms="false" hasMultTerms="true" nbits="10" redAddTerm="0" '
            f'redMultTerm="256"/>')


def rgba(c, a=255, tag="color"):
    c = c.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return f'<{tag} type="RGBA" alpha="{a}" blue="{b}" green="{g}" red="{r}"/>'


def shape(sid, contours, fill=None, line=None, radial=None):
    """contours: list of point lists (twips). fill=(hex, alpha); line=(width, hex, alpha);
    radial=(radius, [(ratio, hex, alpha), ...]) for a radial gradient disc fill."""
    xs = [x for c in contours for x, _ in c]
    ys = [y for c in contours for _, y in c]
    pad = (line[0] if line else 0) + 20
    x0, x1, y0, y1 = int(min(xs) - pad), int(max(xs) + pad), int(min(ys) - pad), int(max(ys) + pad)
    nb = max(sb(v) for v in (x0, x1, y0, y1))
    fills, fidx = "", 0
    if radial:
        r, stops = radial
        recs = "".join(f'<item type="GRADRECORD" ratio="{ra}">{rgba(h, al)}</item>' for ra, h, al in stops)
        fills = (f'<item type="FILLSTYLE" bitmapId="0" fillStyleType="18">{matrix(0, 0, r / 16384, r / 16384, tag="gradientMatrix")}'
                 f'<gradient type="GRADIENT" interpolationMode="0" spreadMode="0"><gradientRecords>{recs}</gradientRecords></gradient></item>')
        fidx = 1
    elif fill:
        fills = f'<item type="FILLSTYLE" bitmapId="0" fillStyleType="0">{rgba(*fill)}</item>'
        fidx = 1
    lines = f'<item type="LINESTYLE" width="{line[0]}">{rgba(line[1], line[2])}</item>' if line else ""
    recs = []
    for c in contours:
        px, py = int(round(c[0][0])), int(round(c[0][1]))
        recs.append(f'<item type="StyleChangeRecord" fillStyle0="{fidx}" fillStyle1="0" lineStyle="{1 if line else 0}" '
                    f'moveBits="{max(sb(px), sb(py), 1)}" moveDeltaX="{px}" moveDeltaY="{py}" numFillBits="0" numLineBits="0" '
                    f'stateFillStyle0="true" stateFillStyle1="false" stateLineStyle="true" stateMoveTo="true" stateNewStyles="false"/>')
        for x, y in list(c[1:]) + [c[0]]:
            x, y = int(round(x)), int(round(y))
            dx, dy = x - px, y - py
            if dx == 0 and dy == 0:
                continue
            n = max(sb(dx), sb(dy), 2) - 2
            recs.append(f'<item type="StraightEdgeRecord" deltaX="{dx}" deltaY="{dy}" generalLineFlag="true" numBits="{n}" vertLineFlag="false"/>')
            px, py = x, y
    recs.append('<item type="EndShapeRecord" endOfShape="0"/>')
    return (f'    <item type="DefineShape3Tag" forceWriteAsLong="true" shapeId="{sid}">\n'
            f'      <shapeBounds type="RECT" Xmax="{x1}" Xmin="{x0}" Ymax="{y1}" Ymin="{y0}" nbits="{nb}"/>\n'
            f'      <shapes type="SHAPEWITHSTYLE" numFillBits="1" numLineBits="1">'
            f'<fillStyles type="FILLSTYLEARRAY"><fillStyles>{fills}</fillStyles></fillStyles>'
            f'<lineStyles type="LINESTYLEARRAY"><lineStyles>{lines}</lineStyles><lineStyles2/></lineStyles>'
            f'<shapeRecords>{"".join(recs)}</shapeRecords></shapes>\n    </item>\n')


def circle(r, n=48, cx=0, cy=0):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def star(r1, r2, n, rot=0.0):
    return [((r1 if k % 2 == 0 else r2) * math.cos(rot + math.pi * k / n), (r1 if k % 2 == 0 else r2) * math.sin(rot + math.pi * k / n))
            for k in range(2 * n)]


class Timeline:
    """Builds DefineSprite subTags from per-frame object states."""

    def __init__(self, frames):
        self.frames = frames
        self.objs = []  # (char, depth, {frame: (tx, ty, sx, sy, rot, alpha)})

    def add(self, char, states):
        self.objs.append((char, len(self.objs) + 1, states))

    def xml(self):
        out = []
        for f in range(self.frames):
            for char, depth, st in self.objs:
                if f in st:
                    tx, ty, sx, sy, rot, a = st[f]
                    first = (f - 1) not in st
                    out.append(f'<item type="PlaceObject2Tag" characterId="{char if first else 0}" clipDepth="0" depth="{depth}" '
                               f'forceWriteAsLong="false" placeFlagHasCharacter="{str(first).lower()}" placeFlagHasClipActions="false" '
                               f'placeFlagHasClipDepth="false" placeFlagHasColorTransform="true" placeFlagHasMatrix="true" '
                               f'placeFlagHasName="false" placeFlagHasRatio="false" placeFlagMove="{str(not first).lower()}" ratio="0">'
                               f'{matrix(tx, ty, sx, sy, rot)}{cxform(a)}</item>')
                elif (f - 1) in st:
                    out.append(f'<item type="RemoveObject2Tag" depth="{depth}" forceWriteAsLong="false"/>')
            out.append('<item type="ShowFrameTag" forceWriteAsLong="false"/>')
        return "".join(out)


# ------------------------------------------------------------- effects ---
def fx_blade_rain(nid):
    """Returns (shape_xml, timeline_xml, frames). Origin = impact point on the ground."""
    rnd = random.Random(9402)
    S = {}
    xml = []
    BS = 2.6
    blade = [(x * BS, y * BS) for x, y in [(0, 620), (95, 150), (34, 70), (28, -250), (-28, -250), (-34, 70), (-95, 150)]]
    S["blade"] = nid; xml.append(shape(nid, [blade], fill=("#d9e2f2", 255), line=(28, "#1b1533", 255)))
    S["edge"] = nid + 1; xml.append(shape(nid + 1, [[(0, 600 * BS), (60 * BS, 160 * BS), (0, 120 * BS)]], fill=("#ffffff", 230)))
    S["ring"] = nid + 2; xml.append(shape(nid + 2, [circle(70 * BS, 16, 0, -320 * BS)], line=(60, "#2a2140", 255)))
    S["trail"] = nid + 3; xml.append(shape(nid + 3, [[(-70 * BS, -250 * BS), (70 * BS, -250 * BS), (25 * BS, -1500 * BS), (-25 * BS, -1500 * BS)]], fill=("#8fe3ff", 120)))
    S["spark"] = nid + 4; xml.append(shape(nid + 4, [star(520, 120, 4)], fill=("#fff0a8", 255)))
    S["slash"] = nid + 5; xml.append(shape(nid + 5, [[(-600, 0), (0, -90), (600, 0), (0, 90)]], fill=("#3b1c66", 170)))
    S["flash"] = nid + 6; xml.append(shape(nid + 6, [circle(1600, 40)], radial=(1600, [(0, "#ffffff", 230), (110, "#bff0ff", 140), (255, "#7cc8ff", 0)])))
    frames = 42
    tl = Timeline(frames)
    for i in range(34):
        s = rnd.randint(0, 24)
        gx, gy = rnd.uniform(-170, 170) * 20, rnd.uniform(-15, 25) * 20
        tilt = math.radians(rnd.uniform(-14, 14))
        h0 = rnd.uniform(800, 1000) * 20
        fall = 5
        blade_states, trail_states = {}, {}
        for k in range(fall + 7):
            f = s + k
            if f >= frames:
                break
            if k < fall:
                t = (k + 1) / fall
                y = gy - h0 * (1 - t) ** 1.6
                x = gx - math.sin(tilt) * (gy - y)
                blade_states[f] = (x, y - 600 * BS, 1.6, 1.6, tilt, 1.0)
                trail_states[f] = (x, y - 600 * BS, 1.6, 1.0 + 1.5 * (1 - t), tilt, 0.85)
            else:
                a = 1.0 - (k - fall) / 7
                blade_states[f] = (gx, gy - 430 * BS, 1.6, 1.6, tilt, max(a, 0.05))
        for part in ("blade", "edge", "ring"):
            tl.add(S[part], blade_states)
        tl.add(S["trail"], trail_states)
        land = s + fall
        sp = {land + k: (gx, gy - 60, 0.5 + 0.35 * k, 0.5 + 0.35 * k, k * 0.4, 1 - k / 4) for k in range(4) if land + k < frames}
        tl.add(S["spark"], sp)
        sl = {land + k: (gx, gy + 20, 1.0, 1.0, 0, 0.9 - k / 12) for k in range(10) if land + k < frames}
        tl.add(S["slash"], sl)
    fl = {f: (0, -300, 0.4 + 0.12 * (f - 28), 0.25 + 0.06 * (f - 28), 0, max(0.0, 1 - (f - 28) / 12)) for f in range(28, 40)}
    tl.add(S["flash"], fl)
    return "".join(xml), tl.xml(), frames, nid + 7


def fx_ripple_seal(nid, cx=-497 * 20, gy=0):
    S, xml = {}, []
    ring = [circle(3000, 64), circle(2650, 64)]
    S["ring"] = nid; xml.append(shape(nid, ring, line=(70, "#9ef0ff", 255)))
    S["ringglow"] = nid + 1; xml.append(shape(nid + 1, [circle(2830, 64)], line=(420, "#3fb6ff", 90)))
    tri1 = [(2400 * math.cos(a), 2400 * math.sin(a)) for a in (math.pi / 2, math.pi / 2 + 2 * math.pi / 3, math.pi / 2 + 4 * math.pi / 3)]
    tri2 = [(-x, -y) for x, y in tri1]
    S["star"] = nid + 2; xml.append(shape(nid + 2, [tri1, tri2], line=(60, "#f3c35a", 255)))
    ticks = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        ticks.append([(2700 * math.cos(a), 2700 * math.sin(a)), (2950 * math.cos(a), 2950 * math.sin(a)),
                      (2950 * math.cos(a + 0.06), 2950 * math.sin(a + 0.06))])
    S["ticks"] = nid + 3; xml.append(shape(nid + 3, ticks, fill=("#c8f6ff", 255)))
    S["glow"] = nid + 4; xml.append(shape(nid + 4, [circle(3600, 48)], radial=(3600, [(0, "#e8fbff", 200), (120, "#59c7ff", 120), (255, "#2a6bff", 0)])))
    S["ripple"] = nid + 5; xml.append(shape(nid + 5, [circle(1000, 56)], line=(140, "#8fe0ff", 255)))
    spike = [(0, -1800), (220, 0), (-220, 0)]
    S["spike"] = nid + 6; xml.append(shape(nid + 6, [spike], fill=("#4aa8ff", 235), line=(30, "#0f2c6b", 255)))
    S["spikehl"] = nid + 7; xml.append(shape(nid + 7, [[(0, -1700), (90, -200), (20, -200)]], fill=("#e9f8ff", 220)))
    frames = 20
    rid = nid + 8
    for name, rot_speed in (("ring", 0.08), ("ticks", -0.12), ("star", 0.15)):
        rot_tl = Timeline(frames)
        rot_tl.add(S[name], {f: (0, 0, 1, 1, f * rot_speed, 1.0) for f in range(frames)})
        xml.append(f'    <item type="DefineSpriteTag" forceWriteAsLong="true" frameCount="{frames}" hasEndTag="true" spriteId="{rid}">\n'
                   f'      <subTags>{rot_tl.xml()}</subTags>\n    </item>\n')
        S[name + "_rot"] = rid
        rid += 1
    tl = Timeline(frames)
    flat = 0.38
    for name in ("ringglow", "ring_rot", "ticks_rot", "star_rot"):
        st = {}
        for f in range(frames):
            grow = min(1.0, (f + 1) / 5)
            a = 1.0 if f < 15 else max(0.0, 1 - (f - 14) / 5)
            st[f] = (cx, gy, grow, grow * flat, 0, a)
        tl.add(S[name], st)
    tl.add(S["glow"], {f: (cx, gy - 400, 0.6 + 0.06 * f, (0.6 + 0.06 * f) * 0.55, 0, (0.9 if f < 12 else max(0, 0.9 - (f - 11) / 8))) for f in range(4, frames)})
    for k, start in enumerate((5, 8, 11)):
        st = {}
        for f in range(start, frames):
            t = (f - start) / (frames - start)
            sc = 1.0 + 6.0 * t
            st[f] = (cx, gy, sc, sc * flat, 0, max(0.0, 1 - t * 1.1))
        tl.add(S["ripple"], st)
    rnd = random.Random(9403)
    for k in range(9):
        ang = 2 * math.pi * k / 9 + rnd.uniform(-0.2, 0.2)
        r = rnd.uniform(900, 2500)
        x, y = cx + r * math.cos(ang), gy + r * math.sin(ang) * flat
        start = rnd.randint(6, 10)
        st = {}
        for f in range(start, min(frames, start + 9)):
            t = (f - start) / 8
            h = math.sin(min(1, t * 1.6) * math.pi / 2) * (1 - max(0, t - 0.6) * 2)
            st[f] = (x, y, 0.8, max(0.05, h * rnd.uniform(0.7, 1.2)), 0, 1.0 if t < 0.7 else max(0, 1 - (t - 0.7) * 3))
        tl.add(S["spike"], st)
        tl.add(S["spikehl"], st)
    return "".join(xml), tl.xml(), frames, rid


# --------------------------------------------------------------- recolor ---
CRX = re.compile(r'(<(\w+) type="RGBA?"(?: alpha="\d+")? blue=")(\d+)(" green=")(\d+)(" red=")(\d+)(")')


def shadow_flame(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hd = h * 360
    if l < 0.06:
        return r, g, b
    if s < 0.18:                                 # smoke / white core
        nh, ns, nl = 270 / 360, 0.22 if l < 0.85 else 0.35, l * (0.75 if l < 0.85 else 0.97)
    elif hd <= 75 or hd >= 330:                  # fire hues
        if l > 0.72:
            nh, ns, nl = 290 / 360, 0.75, min(0.9, l)
        elif l > 0.4:
            nh, ns, nl = 282 / 360, 0.85, l * 0.78
        else:
            nh, ns, nl = 268 / 360, 0.7, l * 0.6
    else:
        return r, g, b
    nr, ng, nb = colorsys.hls_to_rgb(nh, nl, ns)
    return round(nr * 255), round(ng * 255), round(nb * 255)


# ------------------------------------------------------------------ build ---
def skill_src(sid):
    for d in SKILL_DIRS:
        p = d / f"{sid}.swf"
        if p.exists():
            return p
    raise FileNotFoundError(sid)


def build_swf(sk):
    WORK.mkdir(exist_ok=True)
    src = skill_src(sk["base"])
    x_in, x_out, s_out = WORK / f"{sk['base']}.xml", WORK / f"{sk['id']}.xml", WORK / f"{sk['id']}.swf"
    ffdec("-swf2xml", src, x_in)
    t = x_in.read_text(encoding="utf-8")
    # the animation instance on the root timeline is named after the skill id
    t = t.replace(f'name="{sk["base"]}"', f'name="{sk["id"]}"')
    if sk["effect"] == "blade_rain":
        def wind(m):
            if m.group(2) == "backgroundColor":
                return m.group(0)
            b, g, r = int(m.group(3)), int(m.group(5)), int(m.group(7))
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if s > 0.3 and (h * 360 <= 70 or h * 360 >= 330):
                nr, ng, nb = colorsys.hls_to_rgb(190 / 360, min(0.92, l * 1.05), s * 0.75)
                r, g, b = round(nr * 255), round(ng * 255), round(nb * 255)
            return f"{m.group(1)}{b}{m.group(4)}{g}{m.group(6)}{r}{m.group(8)}"
        t = CRX.sub(wind, t)
    if sk["effect"] == "recolor":
        def sub(m):
            if m.group(2) == "backgroundColor":
                return m.group(0)
            b, g, r = int(m.group(3)), int(m.group(5)), int(m.group(7))
            nr, ng, nb = shadow_flame(r, g, b)
            return f"{m.group(1)}{nb}{m.group(4)}{ng}{m.group(6)}{nr}{m.group(8)}"
        t = CRX.sub(sub, t)
    else:
        m = re.search(r'characterId="(\d+)"[^>]*name="effectMc"', t)
        eff_id = int(m.group(1))
        used = [int(x) for x in re.findall(r'(?:shapeId|spriteId|characterID|characterId|fontId|buttonId)="(\d+)"', t)]
        nid = max(used) + 1
        gen = fx_blade_rain if sk["effect"] == "blade_rain" else fx_ripple_seal
        shapes_xml, tl_xml, frames, _ = gen(nid)
        rx = re.compile(rf'(    <item type="DefineSpriteTag"[^>]*?)frameCount="\d+"([^>]*spriteId="{eff_id}">)\n      <subTags>.*?\n      </subTags>', re.S)
        if not rx.search(t):
            raise RuntimeError("effectMc sprite not found")
        t = rx.sub(lambda mm: shapes_xml + mm.group(1) + f'frameCount="{frames}"' + mm.group(2) +
                   "\n      <subTags>" + tl_xml + "\n      </subTags>", t, count=1)
    # icon: tint the base icon to the new theme
    x_out.write_text(t, encoding="utf-8", newline="")
    ffdec("-xml2swf", x_out, s_out)
    b = s_out.read_bytes()
    if b[:3] == b"FWS":
        s_out.write_bytes(b"CWS" + b[3:8] + zlib.compress(b[8:], 9))
    for d in SKILL_DIRS:
        if d.exists():
            shutil.copyfile(s_out, d / f"{sk['id']}.swf")
    print(f"{sk['id']}  {sk['name']:24s} <- {sk['base']} ({sk['effect']}, {s_out.stat().st_size} bytes)")


# ------------------------------------------------------------------- data ---
def rw(name, fn):
    p = GAME_DATA / f"{name}.json"
    raw = p.read_text(encoding="utf-8")
    data = fn(json.loads(raw))
    compact = json.dumps(data, separators=(",", ":"), ensure_ascii="\\u" in raw)
    p.write_text(compact, encoding="utf-8")
    (GAME_DATA / f"{name}.bin").write_bytes(zlib.compress(compact.encode("utf-8"), 9))


def data():
    ids = {s["id"] for s in SKILLS}

    def skills_fn(lst):
        base = {e["id"]: e for e in lst}
        lst = [e for e in lst if e["id"] not in ids]
        for s in SKILLS:
            e = dict(base[s["base"]])
            e.update({k: s[k] for k in ("name", "description", "level", "damage", "cp_cost", "cooldown", "price_gold")})
            e.update({"id": s["id"], "type": str(ELEMENT[s["element"]]), "price_tokens": 0, "premium": False, "buyable": True})
            lst.append(e)
        return lst

    def effect_fn(lst):
        lst = [e for e in lst if e.get("skill_id") not in ids]
        lst += [{"skill_id": s["id"], "skill_effect": s["effects"]} for s in SKILLS]
        return lst

    def gamedata_fn(lst):
        for sec in lst:
            if sec["id"] == "academy":
                for el, arr in sec["data"].items():
                    arr[:] = [x for x in arr if x not in ids]
                for s in SKILLS:
                    sec["data"][s["element"]].append(s["id"])
        return lst
    rw("skills", skills_fn)
    rw("skill-effect", effect_fn)
    rw("gamedata", gamedata_fn)
    sql = []
    for s in SKILLS:
        nm = s["name"].replace("'", "''")
        sql.append(f"INSERT INTO skills (skill_id,name,level,element,price_gold,price_tokens,premium,created_at,updated_at) "
                   f"VALUES ('{s['id']}','{nm}',{s['level']},{ELEMENT[s['element']]},{s['price_gold']},0,0,NOW(),NOW()) "
                   f"ON DUPLICATE KEY UPDATE name=VALUES(name),level=VALUES(level),element=VALUES(element),"
                   f"price_gold=VALUES(price_gold),updated_at=NOW();")
    g = json.loads((GAME_DATA / "gamedata.json").read_text(encoding="utf-8"))
    acad = json.dumps([x for x in g if x["id"] == "academy"][0]["data"]).replace("\\", "\\\\").replace("'", "''")
    sql.append(f"UPDATE game_configs SET value='{acad}', updated_at=NOW() WHERE `key`='academy';")
    p = subprocess.run([str(MARIADB), "--skip-ssl", "-h127.0.0.1", "-P3307", "-uroot", "--default-character-set=utf8mb4", "ninjasage"],
                       input="\n".join(sql), capture_output=True, text=True)
    print("DB:", "ok" if p.returncode == 0 else p.stderr[-300:])
    print("data: skills, skill-effect, academy updated for", ", ".join(sorted(ids)))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "data"
    if cmd == "build":
        for s in SKILLS:
            build_swf(s)
    data()
