"""Make skill icons from a frame of each new skill's own animation and put them
into the SWF's root "icon" sprite.  Run after `make_skills.py build`.
Usage: python -I branding/skills/skill_icons.py
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "items"))
sys.path.insert(0, str(HERE))
import art_items as ai  # noqa: E402  (sprite_bounds, shape_tags, replace_sprite)
import make_skills as ms  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
# skill id -> (frame to sample, crop box as fractions x0,y0,x1,y1 of the frame)
PICK = {
    "skill_9401": (60, (0.0, 0.15, 0.80, 1.0)),
    "skill_9402": (46, (0.12, 0.0, 0.62, 1.0)),
    "skill_9403": (41, (0.12, 0.25, 0.72, 1.0)),
}


def frame_png(sid, frame):
    src = next(d / f"{sid}.swf" for d in ms.SKILL_DIRS if (d / f"{sid}.swf").exists())
    xml = (ms.WORK / f"{sid}.xml").read_text(encoding="utf-8")
    anim = re.search(rf'characterId="(\d+)"[^>]*name="{sid}"', xml).group(1)
    out = ms.WORK / f"icon_frames_{sid}"
    if out.exists():
        shutil.rmtree(out)
    ms.ffdec("-format", "sprite:png", "-selectid", anim, "-export", "sprite", out, src)
    return next(out.rglob(f"{frame}.png")), src


def compose(jobs):
    html = ms.WORK / "icons.html"
    html.write_text(f"""<html><body><pre id=o></pre><script>
const jobs={json.dumps(jobs)};
function load(u){{return new Promise(r=>{{const i=new Image();i.onload=()=>r(i);i.src=u;}});}}
(async()=>{{const out={{}};
for(const j of jobs){{const im=await load(j.src),W=im.naturalWidth,H=im.naturalHeight;
 const [a,b,c,d]=j.crop, sx=a*W, sy=b*H, sw=(c-a)*W, sh=(d-b)*H;
 const k=document.createElement('canvas');k.width=200;k.height=200;const x=k.getContext('2d');
 const g=x.createRadialGradient(100,90,10,100,100,140);g.addColorStop(0,'#3a2f7a');g.addColorStop(1,'#0e0b26');
 x.fillStyle='#1a0f05';x.beginPath();x.roundRect(0,0,200,200,26);x.fill();
 x.fillStyle='#e2a93a';x.beginPath();x.roundRect(5,5,190,190,22);x.fill();
 x.fillStyle=g;x.beginPath();x.roundRect(13,13,174,174,16);x.fill();
 x.save();x.beginPath();x.roundRect(13,13,174,174,16);x.clip();
 const s=Math.min(170/sw,170/sh)*1.15;x.drawImage(im,sx,sy,sw,sh,100-sw*s/2,100-sh*s/2,sw*s,sh*s);x.restore();
 out[j.id]=k.toDataURL('image/png');}}
document.getElementById('o').textContent='JSON:'+JSON.stringify(out)+':END';}})();
</script></body></html>""", encoding="utf-8")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={ms.WORK / 'chrome'}",
                        "--allow-file-access-from-files", "--virtual-time-budget=20000", "--dump-dom", html.as_uri()],
                       capture_output=True, text=True, timeout=300)
    return json.loads(re.search(r"JSON:(\{.*\}):END", r.stdout, re.S).group(1))


def main():
    jobs, srcs = [], {}
    for sid, (frame, crop) in PICK.items():
        png, src = frame_png(sid, frame)
        srcs[sid] = src
        jobs.append({"id": sid, "src": png.as_uri(), "crop": crop})
    icons = compose(jobs)
    for sid, url in icons.items():
        ip = ms.WORK / f"{sid}_icon.png"
        ip.write_bytes(base64.b64decode(url.split(",", 1)[1]))
        work = ms.WORK / f"iconbuild_{sid}"
        work.mkdir(exist_ok=True)
        x_in, x_out, s_out = work / "in.xml", work / "out.xml", work / f"{sid}.swf"
        ms.ffdec("-swf2xml", srcs[sid], x_in)
        t = x_in.read_text(encoding="utf-8")
        icon_id = int(re.search(r'characterId="(\d+)"[^>]*name="icon"', t).group(1))
        box = ai.sprite_bounds(srcs[sid], icon_id, work)
        used = [int(v) for v in re.findall(r'(?:characterID|characterId|shapeId|spriteId|fontId|buttonId)="(\d+)"', t)]
        nid = max(used) + 1
        lines = ai.replace_sprite(t.splitlines(keepends=True), icon_id, nid + 1, ai.shape_tags(nid, nid + 1, ip, box))
        x_out.write_text("".join(lines), encoding="utf-8", newline="")
        ms.ffdec("-xml2swf", x_out, s_out)
        b = s_out.read_bytes()
        if b[:3] == b"FWS":
            s_out.write_bytes(b"CWS" + b[3:8] + zlib.compress(b[8:], 9))
        for d in ms.SKILL_DIRS:
            if d.exists():
                shutil.copyfile(s_out, d / f"{sid}.swf")
        print(sid, "icon", box)


if __name__ == "__main__":
    main()
