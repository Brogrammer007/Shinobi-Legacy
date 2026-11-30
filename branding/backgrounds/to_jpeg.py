"""Convert graded/*.png to graded/*.jpg (quality 0.88) using headless Chrome's canvas encoder.
Usage: python -I to_jpeg.py
"""
import base64
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
G, TMP = HERE / "graded", HERE / "_tmp"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def main():
    TMP.mkdir(exist_ok=True)
    for p in sorted(G.glob("*.png")):
        html = TMP / f"jpg_{p.stem}.html"
        html.write_text(f"""<html><body><img id=i src="{p.as_uri()}"><pre id=o></pre><script>
const i=document.getElementById('i');
function go(){{const c=document.createElement('canvas');c.width=i.naturalWidth;c.height=i.naturalHeight;
c.getContext('2d').drawImage(i,0,0);document.getElementById('o').textContent='DATA:'+c.toDataURL('image/jpeg',0.88)+':END';}}
if(i.complete) go(); else i.onload=go;
</script></body></html>""", encoding="utf-8")
        r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={TMP / 'chrome'}",
                            "--allow-file-access-from-files", "--virtual-time-budget=10000", "--dump-dom", html.as_uri()],
                           capture_output=True, text=True, timeout=180)
        m = re.search(r"DATA:data:image/jpeg;base64,([A-Za-z0-9+/=]+):END", r.stdout)
        if not m:
            print("FAILED", p.name)
            continue
        out = p.with_suffix(".jpg")
        out.write_bytes(base64.b64decode(m.group(1)))
        print(p.name, "->", out.name, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
