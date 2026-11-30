"""Night-grade the large background bitmaps inside every panel SWF.

Exports images from branding/backup/swfpanels/<Panel>.swf, grades every bitmap of
at least 480x300 px with the Night & Gold look (canvas filters in headless Chrome)
and writes branding/backgrounds/panels/<Panel>_<bitmapId>.jpg, which build_panels.py
then swaps in. Files that already exist (e.g. hand-made AI art) are kept.
Usage: python -I grade_panels.py [PanelName ...]
"""
import base64
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACKUP = ROOT / "branding" / "backup" / "swfpanels"
OUT = HERE / "panels"
TMP = HERE / "_tmp" / "panels"
FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
MIN_W, MIN_H = 480, 300


def size(p):
    b = p.read_bytes()
    if b[:4] == b"\x89PNG":
        return struct.unpack(">II", b[16:24])
    i = 2
    while i < len(b) - 9:
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return 0, 0


def grade(images):
    """images: list of (src Path, out Path). Grades all in one Chrome run."""
    jobs = [{"src": s.as_uri(), "out": str(o)} for s, o in images]
    html = TMP / "grade.html"
    html.write_text(f"""<html><body><pre id=o></pre><script>
const jobs={json.dumps(jobs)};
function load(u){{return new Promise(r=>{{const i=new Image();i.onload=()=>r(i);i.onerror=()=>r(null);i.src=u;}});}}
(async()=>{{const res={{}};
for(const j of jobs){{const im=await load(j.src);if(!im)continue;const w=im.naturalWidth,h=im.naturalHeight;
 const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');
 x.filter='brightness(0.66) saturate(0.88) contrast(1.05)';x.drawImage(im,0,0);x.filter='none';
 x.globalCompositeOperation='multiply';let g=x.createLinearGradient(0,0,0,h);g.addColorStop(0,'#1b1d52');g.addColorStop(1,'#2a1747');
 x.globalAlpha=0.40;x.fillStyle=g;x.fillRect(0,0,w,h);
 x.globalCompositeOperation='color';x.globalAlpha=0.20;g=x.createLinearGradient(0,0,0,h);g.addColorStop(0,'#3b3f9e');g.addColorStop(1,'#5b2d86');x.fillStyle=g;x.fillRect(0,0,w,h);
 x.globalCompositeOperation='screen';x.globalAlpha=0.45;g=x.createRadialGradient(w/2,h*0.18,0,w/2,h*0.18,Math.max(w,h)*0.5);
 g.addColorStop(0,'rgba(255,196,92,0.6)');g.addColorStop(1,'rgba(255,196,92,0)');x.fillStyle=g;x.fillRect(0,0,w,h);
 x.globalCompositeOperation='source-over';x.globalAlpha=0.7;g=x.createRadialGradient(w/2,h/2,Math.min(w,h)*0.45,w/2,h/2,Math.max(w,h)*0.75);
 g.addColorStop(0,'rgba(5,6,20,0)');g.addColorStop(1,'rgba(5,6,20,0.65)');x.fillStyle=g;x.fillRect(0,0,w,h);
 res[j.out]=c.toDataURL('image/jpeg',0.86);}}
document.getElementById('o').textContent='JSON:'+JSON.stringify(res)+':END';}})();
</script></body></html>""", encoding="utf-8")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={TMP / 'chrome'}",
                        "--allow-file-access-from-files", "--virtual-time-budget=60000", "--dump-dom", html.as_uri()],
                       capture_output=True, text=True, timeout=600)
    m = re.search(r"JSON:(\{.*\}):END", r.stdout, re.S)
    if not m:
        return 0
    data = json.loads(m.group(1))
    for out, url in data.items():
        Path(out).write_bytes(base64.b64decode(url.split(",", 1)[1]))
    return len(data)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or sorted(p.stem for p in BACKUP.glob("*.swf"))
    todo = []
    for n in names:
        ex = TMP / n
        if ex.exists():
            shutil.rmtree(ex)
        subprocess.run([FFDEC, "-export", "image", ex, BACKUP / f"{n}.swf"], capture_output=True)
        folder = ex / "images" if (ex / "images").exists() else ex
        for img in sorted(folder.glob("*")) if folder.exists() else []:
            w, h = size(img)
            bid = img.stem.split("_")[0]
            if w >= MIN_W and h >= MIN_H and bid.isdigit():
                o = OUT / f"{n}_{bid}.jpg"
                if not o.exists():
                    todo.append((img, o))
    print("backgrounds to grade:", len(todo))
    done = 0
    for k in range(0, len(todo), 12):
        done += grade(todo[k:k + 12])
    print("graded:", done)


if __name__ == "__main__":
    main()
