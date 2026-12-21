"""Kafu desktop app: opens the life dashboard full-window and keeps it fresh.

Double-click (or the desktop shortcut "كفو") -> starts a tiny server on 127.0.0.1:8765
(this computer only), then opens Chrome/Edge in app mode, maximized.
Every page load rebuilds the dashboard from the files, and the page reloads every 5 minutes.
GET/POST /state keeps what is ticked or added on the page in trackers/kafu_state.json.
"""
import csv
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import traceback
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import build_dashboard  # noqa: E402

HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}/"
LOG = ROOT / "logs" / "kafu_app.log"
HEALTH = ROOT / "trackers" / "health.csv"
STATE = ROOT / "trackers" / "kafu_state.json"
LOCK = threading.Lock()
FIELDS = ["date", "steps", "sleep", "water", "mood"]


def log(msg):
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M} {msg}\n")
    except OSError:
        pass


def save_health(form):
    d = (form.get("date") or [""])[0][:10]
    try:
        datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        return
    new = {k: (form.get(k) or [""])[0].strip()[:12] for k in FIELDS[1:]}
    rows = []
    if HEALTH.exists():
        with HEALTH.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    row = next((r for r in rows if r.get("date") == d), None)
    if row is None:
        row = {"date": d}
        rows.append(row)
    for k, v in new.items():
        if k in form:  # an empty value clears it (water back to 0)
            row[k] = v
    with HEALTH.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(k, v):
    """One record. The file is swapped in whole, so a crash can't leave half of it."""
    if not (isinstance(k, str) and re.fullmatch(r"[a-z]+_[\w-]{1,40}", k) and isinstance(v, dict)):
        return False
    with LOCK:
        s = read_state()
        s[k] = v
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, STATE)
    if k.startswith("day_"):
        save_health({"date": [k[4:]], **{n: [str(v[f] or "")] for n, f in (("water", "w"), ("mood", "m")) if f in v}})
    return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="text/html; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _mine(self):
        return self.headers.get("Host") == f"{HOST}:{PORT}"

    def do_GET(self):
        if not self._mine():
            return self._send(403, b"forbidden", "text/plain")
        if self.path == "/state":
            try:
                return self._send(200, json.dumps(read_state(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            except (OSError, ValueError):
                log(traceback.format_exc())
                return self._send(500, b"{}", "application/json")
        if self.path.startswith("/ping"):
            return self._send(200, b"kafu", "text/plain")
        if self.path not in ("/", "/index.html") and not self.path.startswith("/?"):
            return self._send(404, b"not found", "text/plain")
        try:
            importlib.reload(build_dashboard.hv)
            importlib.reload(build_dashboard)
            page = build_dashboard.build()
            (ROOT / "dashboard.html").write_text(page, encoding="utf-8")
            self._send(200, page.encode("utf-8"))
        except Exception:
            log(traceback.format_exc())
            self._send(500, "<p dir=rtl>صار خطأ في بناء اللوحة. شوف logs/kafu_app.log</p>".encode("utf-8"))

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self._mine() or (origin and origin.rstrip("/") != URL.rstrip("/")) or "json" not in (self.headers.get("Content-Type") or ""):
            return self._send(403, b"forbidden", "text/plain")
        if self.path != "/state":
            return self._send(404, b"not found", "text/plain")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20000:
            return self._send(413, b"too big", "text/plain")
        try:
            d = json.loads(self.rfile.read(n))
            ok = isinstance(d, dict) and save_state(d.get("k"), d.get("v"))
            self._send(200 if ok else 400, b"ok" if ok else b"bad", "text/plain")
        except (OSError, ValueError):
            log(traceback.format_exc())
            self._send(500, b"error", "text/plain")


def running():
    try:
        return urllib.request.urlopen(URL + "ping", timeout=1).read() == b"kafu"
    except Exception:
        return False


def open_window():
    for exe in (shutil.which("chrome"), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if exe and Path(exe).exists():
            subprocess.Popen([exe, f"--app={URL}", "--start-maximized"])
            return
    webbrowser.open(URL)


def sync_loop():
    """Every 30 minutes: rebuild the public site and push it to GitHub Pages if the content changed."""
    import time
    while True:
        try:
            import build_site
            importlib.reload(build_dashboard)
            importlib.reload(build_site)
            build_site.build_site()
            build_site.push()
        except Exception:
            log("sync: " + traceback.format_exc().splitlines()[-1])
        time.sleep(1800)


def main():
    if running():
        open_window()
        return
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    log("server started")
    threading.Thread(target=sync_loop, daemon=True).start()
    if "--no-window" not in sys.argv:
        threading.Timer(0.6, open_window).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
