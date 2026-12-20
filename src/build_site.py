"""Build the public, installable (PWA) copy of Kafu's dashboard into kafu-site/.

Run:  python scripts/build_site.py          -> writes kafu-site/ (index.html, manifest, sw.js, icons)
      python scripts/build_site.py --push   -> also commits and pushes kafu-site to GitHub (Pages)

kafu-site/ is its own git repo. ONLY the files written here go to GitHub: never trackers/, me/, applications/.
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / "kafu-site"
sys.path.insert(0, str(HERE))
import build_dashboard  # noqa: E402

HEAD = """
<meta name="robots" content="noindex, nofollow">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icon-192.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="theme-color" content="#eaf5ff">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="كفو">
"""

TAIL = """<script>
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(function(){});
(function(){var t=Date.now();document.addEventListener("visibilitychange",function(){
 if(!document.hidden&&Date.now()-t>10*60*1000&&!(window.kafuBusy&&kafuBusy()))location.reload();});
 setInterval(function(){if(!document.hidden&&!(window.kafuBusy&&kafuBusy()))location.reload()},30*60*1000);})();
</script>"""

MANIFEST = {
    "name": "كفو — لوحة حياتي", "short_name": "كفو", "lang": "ar", "dir": "rtl",
    "start_url": "./", "scope": "./", "display": "standalone",
    "background_color": "#eaf5ff", "theme_color": "#eaf5ff",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}

# Network first (always the newest data), the last copy when offline.
SW = """const C="kafu-v1";
self.addEventListener("install",e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(["./","manifest.webmanifest","icon-192.png"])))});
self.addEventListener("activate",e=>e.waitUntil(self.clients.claim()));
self.addEventListener("fetch",e=>{if(e.request.method!=="GET")return;
 e.respondWith(fetch(e.request,{cache:"no-store"}).then(r=>{const k=r.clone();caches.open(C).then(c=>c.put(e.request,k));return r})
 .catch(()=>caches.match(e.request).then(r=>r||caches.match("./"))))});
"""


README = """# كفو — لوحة حياتي

لوحة شخصية من 5 صفحات: اليوم، المهام، الوظايف، أسبوعي (عادات ومراجعة)، وصحتي.
تصميم زجاجي، وألوانها تتغير حسب الوقت (صبح، ظهر، مغرب، ليل). تشتغل على الكمبيوتر والآيباد والجوال، وتنزل كتطبيق (PWA).

- `index.html`: اللوحة نفسها. ينبنيها `src/build_dashboard.py` من ملفات أحمد على جهازه، والملفات هذي ما ترتفع هنا.
- `manifest.webmanifest` + `sw.js` + الأيقونات: عشان تنزل كتطبيق وتشتغل بدون نت.
- `src/`: كود البناء، وتطبيق الكمبيوتر (`kafu_app.pyw`)، وويدجت الآيفون.

التحديث تلقائي من جهاز أحمد عن طريق `python scripts/build_site.py --push`.
"""


def make_icons():
    if (SITE / "icon-512.png").exists():
        return
    from PIL import Image, ImageDraw, ImageFont
    S = 1024
    img = Image.new("RGB", (S, S))
    top, bot = (61, 127, 193), (126, 205, 170)  # morning blue -> mint
    px = img.load()
    for y in range(S):
        for x in range(S):
            k = (x + y) / (2 * S)
            px[x, y] = tuple(int(top[i] + (bot[i] - top[i]) * k) for i in range(3))
    d = ImageDraw.Draw(img)
    d.ellipse((S * 0.62, -S * 0.15, S * 1.2, S * 0.45), fill=(170, 215, 250))
    d.ellipse((-S * 0.2, S * 0.62, S * 0.42, S * 1.2), fill=(150, 225, 195))
    font = None
    for f in (r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\tahomabd.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        try:
            font = ImageFont.truetype(f, int(S * 0.56))
            break
        except OSError:
            pass
    d.text((S / 2, S / 2), "ك", fill="white", font=font, anchor="mm")
    for name, size in (("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180)):
        img.resize((size, size), Image.LANCZOS).save(SITE / name, optimize=True)


def build_site():
    SITE.mkdir(exist_ok=True)
    page = build_dashboard.build(public=True)
    page = page.replace("</title>", "</title>" + HEAD, 1).replace("</body>", TAIL + "</body>", 1)
    # Write only when the content changed (not just the clock), so GitHub gets a commit only for real changes.
    old = SITE / "index.html"
    strip = lambda s: re.sub(r"البيانات من \d{1,2}:\d{2}", "", s)
    if not old.exists() or strip(old.read_text(encoding="utf-8")) != strip(page):
        old.write_text(page, encoding="utf-8")
    (SITE / "manifest.webmanifest").write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=1), encoding="utf-8")
    (SITE / "sw.js").write_text(SW, encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    make_icons()
    # The code that builds the dashboard, so it can be edited later. Code only: no tracker data.
    src = SITE / "src"
    src.mkdir(exist_ok=True)
    for name in ("build_dashboard.py", "health_view.py", "build_site.py", "kafu_app.pyw"):
        (src / name).write_text((HERE / name).read_text(encoding="utf-8"), encoding="utf-8")
    (src / "page").mkdir(exist_ok=True)
    for name in ("app.css", "app.js"):
        (src / "page" / name).write_text((HERE / "page" / name).read_text(encoding="utf-8"), encoding="utf-8")
    wsrc = src / "iphone-widget"
    wsrc.mkdir(exist_ok=True)
    for name in ("widget.js", "widget.json"):
        p = ROOT / "kafu-widget" / name
        if p.exists():
            (wsrc / name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    (SITE / "README.md").write_text(README, encoding="utf-8")


def push():
    def git(*a):
        return subprocess.run(["git", "-C", str(SITE), *a], capture_output=True, text=True, encoding="utf-8")
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("no changes")
        return
    git("commit", "-m", f"تحديث اللوحة {datetime.now():%Y-%m-%d %H:%M}")
    r = git("push", "-q", "origin", "HEAD")
    msg = "pushed" if r.returncode == 0 else "push failed: " + (r.stderr or r.stdout).strip()
    print(msg)
    try:
        with (ROOT / "logs" / "kafu_app.log").open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M} site {msg}\n")
    except OSError:
        pass


if __name__ == "__main__":
    build_site()
    print("kafu-site built")
    if "--push" in sys.argv:
        push()
