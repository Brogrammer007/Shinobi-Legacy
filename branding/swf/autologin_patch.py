"""Patch Managers.LoginManager so a login made on the HTML page is used directly.

The page stores the credentials plus a one-shot flag `sl_autologin` in the
client's SharedObject ("ninja_sage"). The patched init() clears the flag and fires
the existing Quick Login handler, so the in-game login screen is skipped. Logging
out later still shows the normal in-game screen (the flag is gone by then).

Usage: python -I autologin_patch.py <in.swf> <out.swf>
"""
import shutil
import subprocess
import sys
from pathlib import Path

FFDEC = r"C:\Program Files (x86)\FFDec\ffdec-cli.exe"
MARK = "sl_autologin"
INJECT = """         if(this.quickLogin && this.ns_so.data.sl_autologin == true)
         {
            this.ns_so.data.sl_autologin = null;
            try
            {
               this.ns_so.flush();
            }
            catch(e:Error)
            {
            }
            this.ui_login.visible = false;
            this.ui_login.btn_quicklogin.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
         }
"""


def main(src, dst):
    work = Path(dst).parent / "as3_login"
    if work.exists():
        shutil.rmtree(work)
    subprocess.run([FFDEC, "-selectclass", "Managers.LoginManager", "-export", "script", str(work), src],
                   capture_output=True, check=True)
    f = next(work.rglob("LoginManager.as"))
    code = f.read_text(encoding="utf-8")
    if MARK in code:
        shutil.copyfile(src, dst)
        print("already patched")
        return
    anchor = "         this.ui_continue.visible = false;\n      }\n"
    i = code.find("internal function init()")
    j = code.find(anchor, i)
    if i < 0 or j < 0:
        raise SystemExit("init() anchor not found")
    code = code[:j] + "         this.ui_continue.visible = false;\n" + INJECT + "      }\n" + code[j + len(anchor):]
    f.write_text(code, encoding="utf-8")
    r = subprocess.run([FFDEC, "-replace", src, dst, "Managers.LoginManager", str(f)], capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0 or not Path(dst).exists():
        tail = [l for l in out.splitlines() if "WARNING" not in l][-6:]
        raise SystemExit("ffdec replace failed: " + " | ".join(tail))
    print("LoginManager patched (auto Quick Login after web sign-in)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
