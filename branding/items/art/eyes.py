"""Draw the six special-eye medallions (SVG -> transparent PNG via headless Chrome).

Writes art/parts/<name>.png and art/icons/<name>.png (same image, 200x200).
Usage: python -I eyes.py
"""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

FRAME = """
<defs>
 <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff2c4"/><stop offset=".5" stop-color="#e2a93a"/><stop offset="1" stop-color="#8a5a12"/></linearGradient>
 <radialGradient id="shine" cx=".35" cy=".3" r=".7"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
 <radialGradient id="bg" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="#2b2156"/><stop offset="1" stop-color="#0d0a24"/></radialGradient>
 <clipPath id="eyeclip"><path d="M18,100 Q100,30 182,100 Q100,170 18,100 Z"/></clipPath>
</defs>
<circle cx="100" cy="100" r="96" fill="#140a05"/>
<circle cx="100" cy="100" r="92" fill="url(#gold)"/>
<circle cx="100" cy="100" r="78" fill="#140a05"/>
<circle cx="100" cy="100" r="75" fill="url(#bg)"/>
"""
EYE_SHAPE = '<path d="M18,100 Q100,30 182,100 Q100,170 18,100 Z" fill="#f4f1ff" stroke="#0b0614" stroke-width="5"/>'
LASHES = ('<path d="M18,100 Q100,30 182,100" fill="none" stroke="#0b0614" stroke-width="9" stroke-linecap="round"/>'
          '<path d="M30,86 l-10,-8 M52,70 l-6,-11 M78,61 l-2,-12" stroke="#0b0614" stroke-width="5" stroke-linecap="round"/>')
TOP = '<circle cx="100" cy="100" r="92" fill="url(#shine)"/>'


def iris(fill, inner):
    return f'<g clip-path="url(#eyeclip)"><circle cx="100" cy="100" r="38" fill="{fill}" stroke="#1a0606" stroke-width="3"/>{inner}</g>'


def blade3():
    # three curved shuriken blades around the pupil (not tomoe commas)
    b = '<path d="M100,72 Q114,80 108,94 L100,88 Z" fill="#0b0606"/>'
    return "".join(f'<g transform="rotate({a} 100 100)">{b}</g>' for a in (0, 120, 240)) + \
        '<circle cx="100" cy="100" r="9" fill="#0b0606"/><circle cx="100" cy="100" r="27" fill="none" stroke="#3a0505" stroke-width="2"/>'


def bloom4():
    petal = '<path d="M100,100 Q90,80 100,66 Q110,80 100,100 Z" fill="#0b0606"/>'
    return "".join(f'<g transform="rotate({a} 100 100)">{petal}</g>' for a in (45, 135, 225, 315)) + \
        '<circle cx="100" cy="100" r="7" fill="#ff5a3c"/>'


def ripple():
    rings = "".join(f'<circle cx="100" cy="100" r="{r}" fill="none" stroke="#3b2266" stroke-width="2.4"/>' for r in (10, 17, 24, 31))
    dots = "".join(f'<circle cx="{100 + 24 * c}" cy="{100 + 24 * s}" r="2.6" fill="#ffd25a"/>'
                   for c, s in ((1, 0), (-1, 0), (0, 1), (0, -1), (.707, .707), (-.707, -.707)))
    return rings + dots + '<circle cx="100" cy="100" r="5" fill="#2a1450"/>'


def pale():
    veins = ('<path d="M30,96 q14,-6 22,4 M34,108 q12,4 18,-6 M170,96 q-14,-6 -22,4 M166,108 q-12,4 -18,-6" '
             'fill="none" stroke="#b9a4e8" stroke-width="2.4"/>')
    veins = veins.replace('stroke-width="2.4"', 'stroke-width="3.4"').replace("#b9a4e8", "#8f6fd6")
    return veins, ('<g clip-path="url(#eyeclip)"><circle cx="100" cy="100" r="34" fill="#dcd4ff" stroke="#7d64c8" stroke-width="3"/>'
                   '<circle cx="100" cy="100" r="22" fill="#f6f3ff" stroke="#a894e6" stroke-width="2"/>'
                   '<circle cx="100" cy="100" r="34" fill="none" stroke="#ffffff" stroke-width="1" opacity=".8"/></g>')


def serpent():
    marks = ('<path d="M22,92 q10,-26 30,-30 M178,92 q-10,-26 -30,-30" fill="none" stroke="#ff8a1e" stroke-width="6" stroke-linecap="round"/>')
    return marks, '<ellipse cx="100" cy="100" rx="5" ry="26" fill="#130703"/>'


def star():
    pts = []
    import math
    for k in range(16):
        r = 20 if k % 2 == 0 else 8
        a = math.pi * k / 8 - math.pi / 2
        pts.append(f"{100 + r * math.cos(a):.1f},{100 + r * math.sin(a):.1f}")
    sparks = "".join(f'<circle cx="{x}" cy="{y}" r="1.8" fill="#fff"/>' for x, y in ((80, 84), (122, 90), (112, 120), (86, 116)))
    return f'<polygon points="{" ".join(pts)}" fill="#e8ecff" stroke="#9aa6d8" stroke-width="1.5"/>' + sparks


EYES = {
    "crimson_triad_eye": ("", iris("#d0141c", blade3())),
    "kaleido_bloom_eye": ("", iris("#b8101a", bloom4())),
    "ripple_star_eye": ("", iris("#b79ae6", ripple())),
    "pale_moon_eye": pale(),
    "serpent_gold_eye": (serpent()[0], iris("#f2b21c", serpent()[1])),
    "starfall_eye": ("", iris("#1c3ea8", star())),
}


def main():
    (HERE / "parts").mkdir(exist_ok=True)
    (HERE / "icons").mkdir(exist_ok=True)
    tmp = HERE / "_tmp"
    tmp.mkdir(exist_ok=True)
    for name, (outer, inner) in EYES.items():
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 200 200">{FRAME}'
               f'{EYE_SHAPE}{outer}{inner}{LASHES}{TOP}</svg>')
        f = tmp / f"{name}.svg"
        f.write_text(svg, encoding="utf-8")
        out = HERE / "parts" / f"{name}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp / 'chrome'}",
                        "--default-background-color=00000000", "--window-size=400,400", f"--screenshot={out}", f.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        (HERE / "icons" / f"{name}.png").write_bytes(out.read_bytes())
        print(name, out.exists())


if __name__ == "__main__":
    main()
