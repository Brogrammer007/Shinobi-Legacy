"""Cut the AI icon sheets, key out the magenta background and compose one PNG per
HUD button (medallion + label), sized to the button's local bounds.

Inputs : icons/ai/sheet_a.png, sheet_b.png, icons/bounds.json
Output : icons/final/<buttonId>.png  (+ icons/final/meta.json with pixel sizes)
Usage  : python -I make_icons.py
"""
import base64
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT, TMP = HERE / "final", HERE / "_tmp"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
# Build-time only (labels are baked into the icon PNGs). The Microsoft font no
# longer ships with the game; it is kept locally in branding/backup.
FONT = ROOT / "branding" / "backup" / "fonts-microsoft" / "runtime" / "FranklinGothicDemi.ttf"

# (sheet, cell index 0..8) -> button id, label
ICONS = {
    5501: ("a", 0, "Welcome Event"), 5504: ("a", 1, "Recharge"), 5507: ("a", 2, "Special Deals"),
    5510: ("a", 3, "Ninja Exams"), 5523: ("a", 4, "Prodigy|Veteran"), 5535: ("a", 5, "Prodigy|Special Veteran"),
    5540: ("a", 6, "Senior|Mentor"), 5518: ("a", 7, ""), 5554: ("a", 8, "Events"),
    5562: ("b", 0, "Scratch"), 5568: ("b", 1, "Daily|Rewards"), 5572: ("b", 2, "Roulette"),
    5577: ("b", 3, "Stamp"), 5581: ("b", 4, "Chat"), 5593: ("b", 5, "Limited Store"),
    5600: ("b", 6, "Design|Contest"), 5608: ("b", 7, "Adept|Packages"), 5654: ("b", 8, "Package"),
    5438: ("c", 0, "Profile"), 5515: ("c", 1, "Social"), 5460: ("c", 2, "Pets"),
    5442: ("c", 3, "Gear"), 5446: ("c", 4, "Skills"), 5464: ("c", 5, "Talent"),
    5456: ("c", 6, "Spirit Arts"), 5450: ("c", 7, "Options"), 5473: ("c", 8, "Notification"),
}
ADJUST = {5507: 0.70, 5562: 0.70, 5504: 0.80, 5654: 0.86, 5510: 0.86, 5523: 0.86, 5535: 0.86, 5540: 0.86, 5568: 0.74,
          5518: 0.78, 5577: 0.74, 5572: 0.78,
          5438: 0.80, 5515: 0.80, 5460: 0.80, 5442: 0.80, 5446: 0.80, 5464: 0.80, 5456: 0.72, 5450: 0.80}
# bottom-bar buttons: keep the shrunken icon at the TOP of its box so the label stays on screen
TOP = {5518, 5577, 5572, 5562, 5568, 5438, 5515, 5460, 5442, 5446, 5464, 5456, 5450}  # shrink icons whose button bounds are larger than their art
SCALE = 3  # render at 3x the button's pixel size for crisp scaling


def main():
    OUT.mkdir(exist_ok=True)
    TMP.mkdir(exist_ok=True)
    bounds = json.loads((HERE / "bounds.json").read_text())
    jobs = []
    for bid, (sheet, idx, label) in ICONS.items():
        b = bounds[str(bid)]
        jobs.append({"id": bid, "sheet": sheet, "idx": idx, "label": label, "adj": ADJUST.get(bid, 1.0), "top": bid in TOP,
                     "w": round(b["w"] * min(SCALE, 360 / max(b["w"], b["h"]))),
                     "h": round(b["h"] * min(SCALE, 360 / max(b["w"], b["h"])))})
    html = TMP / "icons.html"
    html.write_text(f"""<html><head><style>@font-face{{font-family:FG;src:url('{FONT.as_uri()}')}}</style></head><body>
<img id=a src="{(HERE / 'ai' / 'sheet_a.png').as_uri()}"><img id=b src="{(HERE / 'ai' / 'sheet_b.png').as_uri()}"><img id=c src="{(HERE / 'ai' / 'sheet_c.png').as_uri()}"><pre id=o></pre>
<script>
const jobs={json.dumps(jobs)};
function cell(img, idx){{
  const W=img.naturalWidth,H=img.naturalHeight, c=document.createElement('canvas');c.width=W;c.height=H;
  const x=c.getContext('2d');x.drawImage(img,0,0);const d=x.getImageData(0,0,W,H).data;
  const col=idx%3,row=Math.floor(idx/3);
  const xs=[0,W*0.383,W*0.617,W],ys=[0,H*0.32,H*0.655,H];
  const x0=Math.floor(xs[col]),x1=Math.floor(xs[col+1]),y0=Math.floor(ys[row]),y1=Math.floor(ys[row+1]);
  let minx=1e9,miny=1e9,maxx=-1,maxy=-1;
  const isBg=(i)=>{{const r=d[i],g=d[i+1],b=d[i+2];return r>170&&b>170&&g<110&&Math.abs(r-b)<90;}};
  for(let y=y0;y<y1;y++)for(let xx=x0;xx<x1;xx++){{const i=(y*W+xx)*4;if(!isBg(i)){{if(xx<minx)minx=xx;if(xx>maxx)maxx=xx;if(y<miny)miny=y;if(y>maxy)maxy=y;}}}}
  const cw=maxx-minx+1,ch=maxy-miny+1,o=document.createElement('canvas');o.width=cw;o.height=ch;
  const ox=o.getContext('2d'),id=ox.createImageData(cw,ch);
  for(let y=0;y<ch;y++)for(let xx=0;xx<cw;xx++){{const si=((y+miny)*W+(xx+minx))*4,di=(y*cw+xx)*4;
    const r=d[si],g=d[si+1],b=d[si+2];
    // soft chroma key: magenta-ness = min(r,b)-g
    const m=Math.min(r,b)-g; let a=255;
    if(m>120)a=0;else if(m>40)a=Math.round(255*(120-m)/80);
    // despill magenta on edges
    let nr=r,nb=b; if(a<255&&a>0){{const s=Math.min(r,b)-g; nr=r-s*0.5; nb=b-s*0.5;}}
    id.data[di]=nr;id.data[di+1]=g;id.data[di+2]=nb;id.data[di+3]=a;}}
  ox.putImageData(id,0,0);return o;
}}
function go(){{
  const out={{}};
  for(const j of jobs){{
    const src=cell(document.getElementById(j.sheet),j.idx);
    const c=document.createElement('canvas');c.width=j.w;c.height=j.h;const x=c.getContext('2d');
    x.translate(j.w*(1-j.adj)/2,j.top?0:j.h*(1-j.adj)/2);x.scale(j.adj,j.adj);
    const lines=j.label?j.label.split('|'):[];
    const fs=Math.max(10,Math.round(Math.min(j.w*0.2,j.h*0.17)));
    const textH=lines.length?lines.length*fs*1.02+fs*0.15:0;
    const avail=j.h-textH*0.62, size=Math.min(j.w*0.92,avail*0.98);
    const k=size/Math.max(src.width,src.height),dw=src.width*k,dh=src.height*k;
    const top=Math.max(0,(avail-dh)/2);
    x.drawImage(src,(j.w-dw)/2,top,dw,dh);
    if(lines.length){{
      x.font=`${{fs}}px FG, "Arial Black", sans-serif`;x.textAlign='center';x.textBaseline='alphabetic';
      x.lineJoin='round';
      let y=j.h-textH+fs*0.95;
      for(const ln of lines){{
        x.lineWidth=fs*0.28;x.strokeStyle='#14081f';x.strokeText(ln,j.w/2,y);
        const gr=x.createLinearGradient(0,y-fs,0,y);gr.addColorStop(0,'#fff6d8');gr.addColorStop(1,'#f3c35a');
        x.fillStyle=gr;x.fillText(ln,j.w/2,y);y+=fs*1.02;
      }}
    }}
    out[j.id]=c.toDataURL('image/png');
  }}
  document.getElementById('o').textContent='JSON:'+JSON.stringify(out)+':END';
}}
Promise.all([document.fonts.load('20px FG')].concat([...document.images].map(i=>i.complete?1:new Promise(r=>i.onload=r)))).then(go);
</script></body></html>""", encoding="utf-8")
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={TMP / 'chrome'}",
                        "--allow-file-access-from-files", "--virtual-time-budget=20000", "--dump-dom", html.as_uri()],
                       capture_output=True, text=True, timeout=300)
    m = re.search(r"JSON:(\{.*\}):END", r.stdout, re.S)
    if not m:
        raise SystemExit("render failed: " + r.stderr[-400:])
    data = json.loads(m.group(1).replace("&amp;", "&"))
    meta = {}
    for bid, url in data.items():
        png = base64.b64decode(url.split(",", 1)[1])
        (OUT / f"{bid}.png").write_bytes(png)
        j = next(x for x in jobs if str(x["id"]) == bid)
        meta[bid] = {"px_w": j["w"], "px_h": j["h"]}
        print(bid, j["w"], "x", j["h"], len(png) // 1024, "KB")
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
