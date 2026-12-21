"""Build Kafu's life dashboard (stdlib only).

Run:  python scripts/build_dashboard.py   -> writes dashboard.html
The desktop app (scripts/kafu_app.pyw) imports build() and serves it live.

Reads trackers/*.csv, trackers/tasks.md, me/growth-plan.md, briefings/*.md,
trackers/health_tarin.json (sleep, heart, steps and shifts, drawn by health_view.py),
trackers/health.csv (manual entries) and OneDrive/Kafu/health/* (iPhone Shortcut exports).
build(public=True) is the GitHub Pages copy: it leaves out tasks about passwords and the private notes.
The page itself is scripts/page/app.css + app.js (five pages: today, tasks, jobs, week, health).
What Ahmad ticks or adds on the page is kept apart from the trackers: trackers/kafu_state.json on this PC,
the private Claude page's own database, or the browser's storage on GitHub Pages.
"""
import csv
import hashlib
import html
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health_view as hv  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "trackers"
PHONE_HEALTH = Path(os.environ.get("OneDrive") or (Path.home() / "OneDrive")) / "Kafu" / "health"
esc = html.escape
DASH_URL = "https://claude.ai/artifact/7yECJAU4wVh41k1bvJk7fZ"  # private copy of this dashboard, for the phone
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")


def read_csv(name):
    p = T / name
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]


def to_date(s):
    try:
        return datetime.strptime((s or "").strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def num(s):
    s = (s or "").translate(AR_DIGITS).replace(",", "").replace("٬", "").strip()
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


# ---------------------------------------------------------------- data
def read_open_tasks():
    p = T / "tasks.md"
    if not p.exists():
        return []
    text = p.read_text(encoding="utf-8-sig")
    m = re.search(r"## مفتوحة(.*?)(\n## |\Z)", text, re.S)
    rows = []
    for line in (m.group(1) if m else "").splitlines():
        c = re.match(r"- \[ \] (?:(\d{4}-\d{2}-\d{2})|\(([^)]*)\))?\s*(?:—\s*)?(.+)", line.strip())
        if c:
            rows.append({"task": c.group(3), "due": c.group(1) or "", "prio": c.group(2) or "", "status": ""})
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or cells[0] in ("#", "") or set(cells[0]) <= set("-"):
            continue
        rows.append({"task": cells[1], "due": cells[2], "prio": cells[3], "status": cells[4]})
    for t in rows:
        t["task"] = t["task"].replace("**", "")
    return rows


def read_health():
    """Merge manual entries (trackers/health.csv) with iPhone exports (OneDrive/Kafu/health/*)."""
    days = {}
    for r in read_csv("health.csv"):
        d = to_date(r.get("date"))
        if d:
            days.setdefault(d, {}).update({k: num(r.get(k)) for k in ("steps", "sleep", "water", "mood") if num(r.get(k)) is not None})
    if PHONE_HEALTH.exists():
        for f in sorted(PHONE_HEALTH.glob("*")):
            if f.suffix.lower() not in (".csv", ".txt"):
                continue
            try:
                lines = f.read_text(encoding="utf-8-sig").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for line in lines:
                parts = [x.strip() for x in line.translate(AR_DIGITS).split(";" if ";" in line else ",")]
                d = to_date(parts[0]) if parts else None
                if not d:
                    continue
                rec = days.setdefault(d, {})
                if len(parts) > 1 and num(parts[1]) is not None:
                    rec["steps"] = num(parts[1])
                if len(parts) > 2 and num(parts[2]) is not None:
                    s = num(parts[2])
                    rec["sleep"] = round(s / 3600, 1) if s > 1440 else round(s / 60, 1) if s > 24 else s  # sec/min -> hours
    return days


def load_state():
    p = T / "kafu_state.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, ValueError):
        return {}


def key(*parts):
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:10]


# Tasks that must never reach the public page.
SECRET = re.compile(r"كلم(?:ة|ه|ات)\s+(?:ال)?(?:سر|مرور)|(?<!\w)(?:و|ب|لل|ل|ال)*سري(?:ة|ه)?(?!\w)|باس\s?و+رد|(?<!\w)(?:ال)?باس(?!\w)"
                    r"|رمز\s+(?:ال)?(?:تحقق|دخول|مرور)|pass\s?(?:word|code|phrase|key)|\b(?:pass|otp|pin)\b", re.I)


def override(st, field, tracker):
    """What he set on the page, unless the tracker changed that value afterwards (same rule as over() in app.js)."""
    if field not in st or (st.get("b") or {}).get(field, tracker) != tracker:
        return tracker
    return st[field]


def task_view(t):
    """A tracker line as title, note, link, time and area, so a row on the page stays short."""
    text = re.sub(r"\s+", " ", t["task"].replace("🔴", "")).strip()
    tm = ""
    if m := re.match(r"الساعة (\d{1,2}):(\d{2}) ([صم]):?\s*(.+)", text):
        tm = f"{int(m[1]) % 12 + (12 if m[3] == 'م' else 0):02d}:{m[2]}"
        text = m[4]
    link = ""
    if m := re.search(r"\(?(https?://[^\s)]+)\)?", text):
        link = m[1]
        text = re.sub(r"\s+", " ", text.replace(m[0], "")).strip()
    notes = []
    text = text.replace(" — ", ": ")
    if m := re.search(r"(?<!\bأ)\.\s+|،\s*آخر موعد", text):
        notes.append(text[m.start():].strip(" .،—"))
        text = text[:m.start()]
    for m in re.findall(r"\(([^()]{6,})\)", text):
        notes.insert(0, m)
        text = text.replace(f"({m})", "")
    text = re.sub(r"\s+([:،])", r"\1", re.sub(r"\s+", " ", text)).strip(" :،")
    study = re.search(r"SHRM|PMP|IELTS|جلسة|سبرنت|داشبورد الأهلي", t["task"])
    job = re.search(r"وظايف|وظيفة|\bطلب|\bالطلب|سيرة|CV|BAE|أرامكو|MBRF|Petro", t["task"])
    # The id is the short title, so a new date or note keeps his ticks. "old" is the id used before 2026-12-21.
    return {"id": key("task", text), "old": key(t["task"], t["due"]), "t": text, "n": " · ".join(notes), "u": link, "due": t["due"] if to_date(t["due"]) else "",
            "tm": tm, "hot": 1 if "🔴" in t["task"] + t["prio"] else 0, "a": "study" if study else "job" if job else "life"}


def app_view(a):
    name = re.sub(r"\s+—\s+(LinkedIn Easy Apply|iCIMS)$", "", (a.get("job") or "").strip())
    co, _, role = name.partition(" — ")
    role = re.sub(r",?\s*(LinkedIn|Bayt) Easy Apply", "", role).replace("()", "").strip(" ()") if role.startswith("(") else \
        re.sub(r"\s*\(\)", "", re.sub(r",?\s*(LinkedIn|Bayt) Easy Apply", "", role)).strip()
    st = (a.get("status") or "").lower()
    stage = ("rejected" if "rejected" in st else "offer" if "offer" in st or "عرض وظيفي" in st
             else "interview" if "مقابلة" in st + name else "review" if "review" in st else "applied")
    if co.startswith("BAE"):
        role = "بعد المقابلة والفحص الطبي"
    sent = to_date(a.get("date"))
    fu = to_date(a.get("next_followup"))
    return {"id": key(a.get("job") or "", a.get("date") or ""), "co": "شركة غير معلنة" if co == "Confidential" else co, "role": role, "st": stage,
            "sent": sent.isoformat() if sent else "", "fu": fu.isoformat() if fu else ""}


def job_view(j, public):
    st = j.get("status") or ""
    b = "ready" if "قيد التقديم" in st or "معتمدة" in st else "new" if re.match(r"مقترحة|بانتظار|تحتاج قرار|HR لكن", st) else ""
    if not b:
        return None
    city = j.get("city") or ""
    c = next((ar for en, ar in (("Jeddah", "جدة"), ("Riyadh", "الرياض"), ("UAE", "الخليج"), ("Qatar", "الخليج"), ("Kuwait", "الخليج")) if en in city), "مدن ثانية")
    note = re.sub(r"^(مقترحة|بانتظار|قيد التقديم)\s*[–—·-]*\s*", "", st)
    link = (j.get("link") or "").strip()
    co = (j.get("company") or "").replace("Confidential", "شركة غير معلنة").replace("(Bayt)", "إعلان في Bayt")
    return {"id": key(j.get("title") or "", j.get("company") or "", link), "t": j.get("title") or "", "co": co, "city": city, "c": c,
            "u": link if link.startswith("http") else "", "m": int(num(j.get("match_pct")) or 0), "b": b, "d": j.get("date") or "", "n": "" if public else note}


def build(public=False):
    today = date.today()
    now = datetime.now()

    def days_left(d):
        return (d - today).days if d else None

    tasks = read_open_tasks()
    if public:
        tasks = [t for t in tasks if not SECRET.search(" ".join((t["task"], t["prio"], t["status"])))]
    state = load_state()
    seen = set()
    for t in tasks:
        v = t["view"] = task_view(t)
        if v["id"] in seen:  # two tasks with one title
            v["id"] = v["old"]
        seen.add(v["id"])
        t["st"] = state.get("task_" + v["id"]) or state.get("task_" + v["old"]) or {}
        t["when"] = override(t["st"], "due", v["due"])
        t["d"] = days_left(to_date(t["when"]))
    if public:
        tasks = [t for t in tasks if not t["st"].get("done") and not t["st"].get("gone")]
    tasks.sort(key=lambda t: (t["d"] is None, t["d"] if t["d"] is not None else 0))
    jobs = read_csv("jobs.csv")
    apps = read_csv("applications.csv")
    subs = read_csv("subscriptions.csv")
    briefs = sorted((ROOT / "briefings").glob("*.md")) if (ROOT / "briefings").exists() else []

    # growth
    plan = []
    gp = ROOT / "me" / "growth-plan.md"
    if gp.exists():
        for line in gp.read_text(encoding="utf-8-sig").splitlines():
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) >= 6 and re.fullmatch(r"S\d+", c[0]):
                plan.append({"id": c[0], "skill": c[1], "task": c[2], "start": c[3], "mini": c[4], "link": c[5]})
    done_rows = [g for g in read_csv("growth.csv") if (g.get("done") or "").strip().lower() in ("yes", "y", "1", "true", "نعم")]
    done_ids = {(g.get("session") or "").strip() for g in done_rows}
    done_days = {to_date(g.get("date")) for g in done_rows} - {None}
    streak, d = 0, today if today in done_days else today - timedelta(days=1)
    while d in done_days:
        streak += 1
        d -= timedelta(days=1)
    next_s = next((p for p in plan if p["id"] not in done_ids), None)
    did_today = today in done_days

    health = read_health()
    h_today = health.get(today, {})
    tarin = hv.load()

    # ------------------------------------------------------------ what matters now
    def red(t):
        return "🔴" in t["task"] + t["prio"]

    def split_time(text):
        """'🔴 الساعة 8:05 ص: أرسل ...' -> ('أرسل ...', '8:05 ص')"""
        text = text.replace("🔴", "").strip()
        m = re.match(r"الساعة (\d{1,2}:\d{2} [صم]):?\s*(.+)", text)
        return (m.group(2), m.group(1)) if m else (text, "")

    tasks_open = [t for t in tasks if not t["st"].get("done") and not t["st"].get("gone")]
    urgent = sorted([t for t in tasks_open if t["d"] == 0 or (t["d"] is not None and t["d"] < 0 and red(t) and "جلسة تطوير" not in t["task"])],
                    key=lambda t: (t["d"] != 0, not red(t), t["d"]))

    tasks_open.sort(key=lambda t: urgent.index(t) if t in urgent else 99)  # what matters now leads the list

    # ---- data for the iPhone widget (kafu-widget/data.json), facts only
    def cut(s, n):
        """A short, whole title: the first clause, then whole words up to n letters (no dots)."""
        s = re.sub(r"\s+", " ", (s or "").replace("**", "")).strip()
        s = re.sub(r"^Confidential\s*[—-]\s*", "", s)
        s = re.split(r"\s\(|\s—\s|\s·\s|،\s", s)[0].strip(" :،,")
        if len(s) <= n:
            return s
        words, out = s.split(" "), ""
        for w in words:
            if len(out) + len(w) + 1 > n:
                break
            out = (out + " " + w).strip()
        parts = out.split(" ")
        while len(parts) > 1 and parts[-1] in ("في", "من", "على", "عن", "إلى", "و", "لو", "مع", "of", "and", "the", "–", "-"):
            parts.pop()
        return " ".join(parts).strip(" :،,") or s[:n]
    if urgent:
        nx, at = split_time(urgent[0]["task"])
        nn = "اليوم" + (f" {at}" if at else "") if urgent[0]["d"] == 0 else f'متأخرة {-urgent[0]["d"]} يوم'
    elif next_s and not did_today:
        nx, nn = f'{next_s["skill"]}: {next_s["start"]}', f'النسخة القصيرة: {next_s["mini"]}'
    elif tasks_open:
        nx, nn = tasks_open[0]["task"], ""
    else:
        nx, nn = "ما عليك شي مستعجل", ""
    fol = sorted([a for a in apps if (n := days_left(to_date(a.get("next_followup")))) is not None and n <= 14],
                 key=lambda a: a.get("next_followup"))
    wdata = {
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "next": cut(nx, 36), "note": cut(nn, 50),
        "tasks": [{"t": cut(split_time(t["task"])[0], 34), "due": t["when"], "at": split_time(t["task"])[1]}
                  for t in tasks_open[:8]],
        "follow": [{"t": cut(a.get("job"), 30), "due": a.get("next_followup")} for a in fol[:4]],
        "streak": streak, "steps": int(h_today["steps"]) if h_today.get("steps") is not None else -1,
        "dash": DASH_URL,
        "plan": [{"d": x[0], "a": x[2], "b": x[3]} for x in (tarin or {}).get("plan", []) if x[0] >= today.isoformat()][:7],
        "avg": round(hv.avg_hours(tarin), 1) if tarin else 0,
    }
    wdir = ROOT / "kafu-widget"
    if wdir.exists() and not public:
        (wdir / "data.json").write_text(json.dumps(wdata, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- the page: facts as JSON, drawn by page/app.js
    data = {
        "tasks": [t["view"] for t in tasks], "apps": [app_view(a) for a in apps],
        "jobs": [v for j in jobs if (v := job_view(j, public))], "grow": plan,
        "growDone": {g["session"].strip(): g["date"].strip()[:10] for g in done_rows if g.get("session")},
        "plan": (tarin or {}).get("plan", []), "habits": HABITS,
    }
    sleep = ""
    if tarin:
        sleep = (f'<section class="card" id="health"><h2>صحتي <small>آخر سحب {hv.fd(tarin["pulled"])}</small></h2>{hv.tiles(tarin)}</section>'
                 f'<section class="card"><h2>نومي كل يوم</h2>{hv.sleep_card(tarin)}</section>'
                 f'<div class="cols"><section class="card"><h2>متى أنام <small>حسب الشفتات الجاية</small></h2>{hv.plan_card(tarin, today)}</section>'
                 f'<section class="card"><h2>دقايق التمرين كل أسبوع</h2>{hv.move_card(tarin)}</section></div>')
    extra = ""
    if subs:
        extra += '<section class="card"><h2>الاشتراكات</h2><ul>' + "".join(
            f'<li class="row"><span class="bd">{esc(x.get("name", ""))}<small>{esc(x.get("cost", ""))} / {esc(x.get("cycle", ""))}</small></span>'
            f'<span class="tg">{esc(x.get("renewal_date", ""))}</span></li>' for x in subs) + '</ul></section>'
    if briefs:
        extra += f'<section class="card"><h2>آخر موجز <small>{esc(briefs[-1].stem)}</small></h2><pre>{esc(briefs[-1].read_text(encoding="utf-8-sig")[:2500])}</pre></section>'
    nav = "".join(f'<button type="button" data-a="view" data-k="{k}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{d}"/></svg><span>{l}</span>{e}</button>'
                  for k, l, d, e in NAV)
    body = f"""
<div class="blob x"></div><div class="blob y"></div>
<div class="app"><nav class="nav" aria-label="الصفحات"><div class="brand">كفو</div>{nav}<p class="sync"><span data-sync>أحمل تسجيلك…</span><br>البيانات من {now.strftime('%H:%M')}</p></nav>
<main>
<div data-view="today"><header class="top"><div><h1 id="hi">هلا أحمد</h1><p class="mut" id="date"></p></div></header>
<section class="card focus" id="focus"></section>
<section class="card" id="day"></section>
<div class="cols"><section class="card"><h2>اليوم <small id="tcount"></small></h2><form class="quick" data-due="today"><input aria-label="أضف مهمة لليوم" placeholder="أضف مهمة لليوم"><button class="btn pri">أضف</button></form><ul id="tlist"></ul></section>
<section class="card" id="pulse"></section></div>
<section class="card" id="inputs"></section></div>
<div data-view="tasks" hidden><header class="top"><h1>المهام</h1></header>
<section class="card"><form class="quick"><input aria-label="مهمة جديدة" placeholder="مهمة جديدة، واختمها بـ «بكرة»"><button class="btn pri">أضف</button></form><div class="chips" id="tchips"></div><div id="tall"></div></section>
<section class="card" id="tdone"></section></div>
<div data-view="jobs" hidden><header class="top"><h1>الوظايف</h1><button type="button" class="btn pri" data-a="newapp">+ تقديم</button></header>
<section class="card"><h2>تقديماتي</h2><div class="pipe" id="pipe"></div><p class="mut" id="rate"></p><ul id="alist"></ul></section>
<section class="card"><h2>وظايف مقترحة <small id="jcount"></small></h2><div class="tools"><input id="jq" type="search" aria-label="بحث" placeholder="شركة أو مسمى"><select id="jcity" aria-label="المدينة"></select><select id="jsort" aria-label="الترتيب"><option value="m">الأنسب لي</option><option value="d">الأجدد</option></select></div><ul id="jlist"></ul><div id="jmore"></div></section></div>
<div data-view="week" hidden><header class="top"><h1>أسبوعي</h1><button type="button" class="btn" data-a="habits">عدّل العادات</button></header>
<section class="card"><h2>عاداتي <small>الهدف بالأسبوع. يوم يفوت ما يخرب شي</small></h2><div id="wgrid"></div></section>
<div class="cols"><section class="card" id="grow"></section><section class="card"><h2>آخر 5 أسابيع</h2><div id="heat"></div></section></div>
<section class="card"><h2>مراجعة الأسبوع <small>3 أسطر تكفي</small></h2><div id="rev"></div>
<label class="lab">وش ضبط معك؟<textarea data-rev="good"></textarea></label><label class="lab">وش عطّلك؟<textarea data-rev="block"></textarea></label><label class="lab">أهم شي الأسبوع الجاي<textarea data-rev="next"></textarea></label></section></div>
<div data-view="health" hidden><header class="top"><h1>صحتي ونومي</h1></header>{sleep}
<section class="card"><h2>مزاجي ومويتي <small>آخر أسبوعين</small></h2><div id="hlog"></div></section>{extra}</div>
</main></div>
<dialog id="dlg"></dialog><div id="toast" role="status"></div>"""
    css = hv.CSS + (PAGE / "app.css").read_text(encoding="utf-8")
    js = (PAGE / "app.js").read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return ('<!DOCTYPE html>\n<html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="color-scheme" content="light dark"><title>كفو — لوحة حياتي</title>'
            '<meta name="claude:search" content="A personal life tracker in Arabic: the one thing to do now, the day as a timeline, tasks, a job application pipeline with follow-ups, weekly habits, a weekly review, sleep and health. Also called a life dashboard or planner.">'
            '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600&display=swap" rel="stylesheet">'
            f'<style>{css}</style></head><body data-t="morning">{body}<script type="application/json" id="data">{blob}</script><script>{js}</script></body></html>')


PAGE = Path(__file__).resolve().parent / "page"
# id, text, days a week that are enough. Ahmad changes them on the page.
HABITS = [{"id": "dev", "t": "جلسة تطوير 15 د", "g": 5}, {"id": "eng", "t": "إنجليزي", "g": 5}, {"id": "walk", "t": "مشي 20 دقيقة", "g": 4},
          {"id": "baq", "t": "سورة البقرة", "g": 3}, {"id": "phone", "t": "الجوال بعيد قبل النوم", "g": 5},
          {"id": "dark", "t": "الغرفة ظلام وهدوء", "g": 5}, {"id": "family", "t": "الأهل عارفين وقت نومي", "g": 5}]
NAV = [("today", "اليوم", "M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8", '<em id="nT" hidden></em>'),
       ("tasks", "المهام", "M9 6h11M9 12h11M9 18h11M4 6l1 1 1.5-2M4 12l1 1 1.5-2M4 18l1 1 1.5-2", ""),
       ("jobs", "الوظايف", "M4 8h16v11H4zM9 8V5h6v3M4 13h16", '<em id="nJ" hidden></em>'),
       ("week", "أسبوعي", "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4M9 15l2 2 4-4", ""),
       ("health", "صحتي", "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z", "")]


if __name__ == "__main__":
    page = build()
    (ROOT / "dashboard.html").write_text(page, encoding="utf-8")
    print("dashboard.html written:", len(page), "bytes")
