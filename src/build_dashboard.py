"""Build Kafu's life dashboard (stdlib only).

Run:  python scripts/build_dashboard.py   -> writes dashboard.html
The desktop app (scripts/kafu_app.pyw) imports build() and serves it live.

Reads trackers/*.csv, trackers/tasks.md, me/growth-plan.md, briefings/*.md,
trackers/health_tarin.json (sleep, heart, steps and shifts, drawn by health_view.py),
trackers/health.csv (manual entries) and OneDrive/Kafu/health/* (iPhone Shortcut exports).
build(public=True) is the GitHub Pages copy: it leaves out tasks about passwords.
Design: glass, colors follow the time of day (see design-previews/dashboard-glass-v2.html).
"""
import csv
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


def build(public=False):
    today = date.today()
    now = datetime.now()

    def days_left(d):
        return (d - today).days if d else None

    def badge(n):
        if n is None:
            return '<span class="tg calm">بدون موعد</span>'
        if n < 0:
            return f'<span class="tg hot">متأخر {-n} يوم</span>'
        if n == 0:
            return '<span class="tg soon">اليوم</span>'
        if n <= 7:
            return f'<span class="tg soon">بعد {n} يوم</span>'
        return f'<span class="tg ok">بعد {n} يوم</span>'

    tasks = read_open_tasks()
    if public:
        tasks = [t for t in tasks if not re.search(r"سري|كلمة السر|password", t["task"], re.I)]
    for t in tasks:
        t["d"] = days_left(to_date(t["due"]))
    tasks.sort(key=lambda t: (t["d"] is None, t["d"] if t["d"] is not None else 0))
    jobs = read_csv("jobs.csv")
    apps = read_csv("applications.csv")
    subs = read_csv("subscriptions.csv")
    briefs = sorted((ROOT / "briefings").glob("*.md")) if (ROOT / "briefings").exists() else []

    def bucket(s):
        s = s or ""
        if "تم التقديم" in s:
            return "تم التقديم"
        if "قيد التقديم" in s or "معتمدة" in s:
            return "قيد التقديم"
        if "مقترحة" in s:
            return "مقترحة"
        return "أخرى / مقيّمة سابقًا"

    order = ["مقترحة", "قيد التقديم", "تم التقديم", "أخرى / مقيّمة سابقًا"]
    counts = {k: 0 for k in order}
    for j in jobs:
        counts[bucket(j.get("status"))] += 1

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
    week_start = today - timedelta(days=(today.weekday() + 1) % 7)  # week starts Sunday
    week_sessions = sum(1 for g in done_rows if (dd := to_date(g.get("date"))) and dd >= week_start)
    week_minutes = sum(num(g.get("minutes")) or 0 for g in done_rows if (dd := to_date(g.get("date"))) and dd >= week_start)
    next_s = next((p for p in plan if p["id"] not in done_ids), None)
    did_today = today in done_days

    due_follow = [a for a in apps if (n := days_left(to_date(a.get("next_followup")))) is not None and n <= 7]
    due_tasks = [t for t in tasks if t["d"] is not None and t["d"] <= 7]
    renewals = [s for s in subs if (n := days_left(to_date(s.get("renewal_date")))) is not None and 0 <= n <= 7]

    health = read_health()
    h_today = health.get(today, {})
    tarin = hv.load()

    # ------------------------------------------------------------ blocks
    def red(t):
        return "🔴" in t["task"] + t["prio"]

    def split_time(text):
        """'🔴 الساعة 8:05 ص: أرسل ...' -> ('أرسل ...', '8:05 ص')"""
        text = text.replace("🔴", "").strip()
        m = re.match(r"الساعة (\d{1,2}:\d{2} [صم]):?\s*(.+)", text)
        return (m.group(2), m.group(1)) if m else (text, "")

    urgent = sorted([t for t in tasks if t["d"] == 0 or (t["d"] is not None and t["d"] < 0 and red(t) and "جلسة تطوير" not in t["task"])],
                    key=lambda t: (t["d"] != 0, not red(t), t["d"]))

    tasks.sort(key=lambda t: urgent.index(t) if t in urgent else 99)  # what matters now leads the list

    def next_block():
        if urgent:
            text, at = split_time(urgent[0]["task"])
            when = "اليوم" + (f" {at}" if at else "") if urgent[0]["d"] == 0 else f'متأخرة {-urgent[0]["d"]} يوم'
            return f'<div class="next glass"><div><small>الأهم الحين · {when}</small><b>{esc(text)}</b></div></div>'
        if next_s and not did_today:
            n = next_s
            go = f'<a class="go" href="{esc(n["link"])}" target="_blank" rel="noopener">ابدأ</a>' if n["link"].startswith("http") else ""
            return (f'<div class="next glass"><div><small>خطوتك الجاية · 15 دقيقة</small><b>{esc(n["skill"])}: {esc(n["start"])}</b>'
                    f'<p class="calm">ما عندك خلق؟ النسخة الـ5 دقايق: {esc(n["mini"])}</p></div>{go}</div>')
        if tasks:
            return f'<div class="next glass"><div><small>خطوتك الجاية</small><b>{esc(split_time(tasks[0]["task"])[0])}</b></div></div>'
        return '<div class="next glass"><div><small>خطوتك الجاية</small><b>ما عليك شي مستعجل. استانس 🌿</b></div></div>'

    def task_rows():
        if not tasks:
            return '<p class="empty">ما فيه مهام مفتوحة.</p>'
        rows = "".join(f'<li><span>{esc(t["task"])}</span>{badge(t["d"])}</li>' for t in tasks[:8])
        more = (f'<details><summary>الباقي ({len(tasks) - 8})</summary><ul>'
                + "".join(f'<li><span>{esc(t["task"])}</span>{badge(t["d"])}</li>' for t in tasks[8:]) + '</ul></details>') if len(tasks) > 8 else ""
        return f'<ul>{rows}</ul>{more}'

    def app_rows():
        if not apps:
            return '<p class="empty">ما فيه تقديمات مسجلة.</p>'
        srt = sorted(apps, key=lambda a: (days_left(to_date(a.get("next_followup"))) is None, days_left(to_date(a.get("next_followup"))) or 0))
        def row(a):
            st = (a.get("status") or "").split("—")[0].strip()
            return (f'<li><span>{esc(a.get("job", ""))}<small>{esc(st)} · متابعة {esc(a.get("next_followup", "") or "—")}</small></span>'
                    f'{badge(days_left(to_date(a.get("next_followup"))))}</li>')
        rows = "".join(row(a) for a in srt[:6])
        more = (f'<details><summary>الباقي ({len(srt) - 6})</summary><ul>' + "".join(row(a) for a in srt[6:]) + '</ul></details>') if len(srt) > 6 else ""
        return f'<ul>{rows}</ul>{more}'

    def job_rows():
        def mp(j):
            return num(j.get("match_pct")) or 0
        top = sorted([j for j in jobs if bucket(j.get("status")) in ("مقترحة", "قيد التقديم")], key=mp, reverse=True)
        def row(j):
            link = (j.get("link") or "").strip()
            title = esc(j.get("title", ""))
            title = f'<a href="{esc(link)}" target="_blank" rel="noopener">{title}</a>' if link.startswith("http") else title
            pct = mp(j)
            return (f'<div class="job"><div class="jt">{title}<small> · {esc(j.get("company", ""))} · {esc(j.get("city", ""))}</small>'
                    f'<em>{pct:.0f}%</em></div><div class="bar"><i style="width:{min(pct, 100):.0f}%"></i></div></div>')
        pills = "".join(f'<span class="pill">{esc(k)} <b>{v}</b></span>' for k, v in counts.items())
        body = "".join(row(j) for j in top[:6]) or '<p class="empty">ما فيه وظايف مقترحة الحين.</p>'
        more = (f'<details><summary>كل الوظايف ({len(jobs)})</summary>'
                + "".join(row(j) for j in sorted(jobs, key=mp, reverse=True)) + '</details>')
        return f'<div class="pills">{pills}</div>{body}{more}'

    def subs_block():
        if not subs:
            return '<p class="empty">ما فيه اشتراكات مسجلة.</p>'
        return '<ul>' + "".join(
            f'<li><span>{esc(s.get("name", ""))}<small>{esc(s.get("cost", ""))} / {esc(s.get("cycle", ""))}</small></span>'
            f'{badge(days_left(to_date(s.get("renewal_date"))))}</li>' for s in subs) + '</ul>'

    def growth_block():
        if not plan:
            return '<p class="empty">ما فيه خطة تطوير (me/growth-plan.md).</p>'
        done_n = len(done_ids & {p["id"] for p in plan})
        pct = round(100 * done_n / len(plan)) if plan else 0
        head = (f'<div class="pills"><span class="pill">متتالية <b>{streak}</b></span>'
                f'<span class="pill">هالأسبوع <b>{week_sessions}</b>/5</span><span class="pill">دقايق <b>{week_minutes:.0f}</b></span>'
                f'<span class="pill">اليوم <b>{"✅" if did_today else "لسه"}</b></span></div>'
                f'<div class="calm">المنجز {done_n} من {len(plan)}</div><div class="bar"><i style="width:{pct}%"></i></div>')
        if not next_s:
            return head + '<p class="calm">خلصت السبرنت 🎉 قل لكفو نبدأ الجاي.</p>'
        return head + f'<p class="calm" style="margin-top:10px">الجاية {esc(next_s["id"])}: {esc(next_s["task"])}</p>'

    def brief_block():
        if not briefs:
            return '<p class="empty">ما فيه موجز بعد.</p>'
        b = briefs[-1]
        return f'<details><summary>{esc(b.stem)}</summary><pre>{esc(b.read_text(encoding="utf-8-sig")[:2500])}</pre></details>'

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
    elif tasks:
        nx, nn = tasks[0]["task"], ""
    else:
        nx, nn = "ما عليك شي مستعجل", ""
    fol = sorted([a for a in apps if (n := days_left(to_date(a.get("next_followup")))) is not None and n <= 14],
                 key=lambda a: a.get("next_followup"))
    wdata = {
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "next": cut(nx, 36), "note": cut(nn, 50),
        "tasks": [{"t": cut(split_time(t["task"])[0], 34), "due": t["due"] if to_date(t["due"]) else "", "at": split_time(t["task"])[1]}
                  for t in tasks[:8]],
        "follow": [{"t": cut(a.get("job"), 30), "due": a.get("next_followup")} for a in fol[:4]],
        "streak": streak, "steps": int(h_today["steps"]) if h_today.get("steps") is not None else -1,
        "dash": DASH_URL,
        "plan": [{"d": x[0], "a": x[2], "b": x[3]} for x in (tarin or {}).get("plan", []) if x[0] >= today.isoformat()][:7],
        "avg": round(hv.avg_hours(tarin), 1) if tarin else 0,
    }
    wdir = ROOT / "kafu-widget"
    if wdir.exists() and not public:
        (wdir / "data.json").write_text(json.dumps(wdata, ensure_ascii=False, indent=1), encoding="utf-8")

    kpis = [("مهام خلال 7 أيام", len(due_tasks)), ("متابعات خلال 7 أيام", len(due_follow)),
            ("تقديمات مرسلة", len(apps)), ("أيام متتالية", streak)]

    growth = f'<section class="glass" id="growth"><h2>تطوري</h2>{growth_block()}</section>'
    health_sections, inputs_section = growth, ""
    if tarin:
        health_sections = (f'<section class="glass wide" id="health"><h2>صحتي <small>آخر سحب {hv.fd(tarin["pulled"])}</small></h2>{hv.tiles(tarin)}</section>'
                           f'<section class="glass wide" id="sleep"><h2>نومي كل يوم</h2>{hv.sleep_card(tarin)}</section>'
                           f'<section class="glass"><h2>متى أنام <small>حسب الشفتات الجاية</small></h2>{hv.plan_card(tarin, today)}</section>'
                           f'<div class="stack"><section class="glass"><h2>دقايق التمرين كل أسبوع</h2>{hv.move_card(tarin)}</section>{growth}</div>')
        inputs_section = f'<section class="glass wide" id="inputs"><h2>إدخالاتك اليوم</h2>{hv.inputs_card(tarin)}</section>'

    body = f"""
<div class="blob x"></div><div class="blob y"></div><div class="blob z"></div>
<main>
<header class="hello"><div><h1 data-greet>هلا أحمد</h1><p><span data-date></span> · آخر تحديث {now.strftime('%H:%M')}</p></div>
<span class="mood" data-mood></span></header>
<div class="top2" id="today">{next_block()}{hv.now_card(tarin) if tarin else ""}</div>
<div class="kpis">{''.join(f'<div class="kpi glass"><b>{n}</b><span>{esc(l)}</span></div>' for l, n in kpis)}</div>
<div class="grid">
<section class="glass" id="tasks"><h2>المهام</h2>{task_rows()}</section>
<section class="glass" id="apps"><h2>التقديمات والمتابعة</h2>{app_rows()}</section>
{health_sections}
<section class="glass wide" id="jobs"><h2>مسار الوظايف</h2>{job_rows()}</section>
<section class="glass"><h2>الاشتراكات <small>(تجديد خلال 7 أيام: {len(renewals)})</small></h2>{subs_block()}</section>
<section class="glass"><h2>آخر موجز</h2>{brief_block()}</section>
{inputs_section}
</div>
<footer>كفو · يتحدث لحاله كل 5 دقايق وانت فاتح التطبيق</footer>
</main>
<nav class="tabbar glass"><a href="#today">اليوم</a><a href="#tasks">المهام</a><a href="#health">صحتي</a><a href="#jobs">الوظايف</a><a href="#inputs">إدخالات</a></nav>"""

    return ('<!DOCTYPE html>\n<html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="color-scheme" content="light dark"><title>كفو — لوحة حياتي</title>'
            '<meta name="claude:search" content="A personal life dashboard in Arabic: next step, open tasks, job applications and follow-ups, growth streak and daily health. Glass cards whose colors follow the time of day. Also called a life planner or personal home page.">'
            '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600&display=swap" rel="stylesheet">'
            f'<style>{CSS}{hv.CSS}</style></head><body data-t="morning">{body}<script>{JS}{hv.JS}</script></body></html>')


# ---------------------------------------------------------------- style
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{--ink:#26303d;--mut:#6a7383;--g:rgba(255,255,255,.55);--gb:rgba(255,255,255,.85);--sh:rgba(40,60,90,.10);
 --hot:#c9734f;--hotbg:rgba(232,140,100,.15);--soon:#9a7a2c;--soonbg:rgba(222,184,90,.2);--ok:#3f8a6b;--okbg:rgba(80,170,130,.15);
 font-family:"IBM Plex Sans Arabic","Segoe UI",Tahoma,sans-serif;color:var(--ink);background:var(--bg);background-attachment:fixed;
 min-height:100vh;line-height:1.55;transition:background .8s,color .8s;overflow-x:hidden}
body[data-t="morning"]{--bg:linear-gradient(150deg,#eaf5ff 0%,#eefcf6 55%,#f6fbff 100%);--acc:#3d7fc1;--pill:rgba(61,127,193,.09);--line:rgba(61,127,193,.12);--b1:#bfe0ff;--b2:#c6f1de;--b3:#dbeaff}
body[data-t="noon"]{--bg:linear-gradient(150deg,#f4f7f1 0%,#fbfaf6 50%,#eef5ef 100%);--acc:#4d8a6a;--pill:rgba(77,138,106,.1);--line:rgba(77,138,106,.13);--b1:#d3ead9;--b2:#efe9d8;--b3:#dcefe3}
body[data-t="evening"]{--bg:linear-gradient(150deg,#fff3ec 0%,#f7f0fb 55%,#fdf6ef 100%);--acc:#a0659a;--pill:rgba(160,101,154,.09);--line:rgba(160,101,154,.13);--b1:#fdd9c6;--b2:#e7d6f5;--b3:#fbe6d3}
body[data-t="night"]{--bg:linear-gradient(150deg,#221c1f 0%,#2a2226 55%,#1f1a1c 100%);--ink:#eadfd6;--mut:#a8998e;--g:rgba(60,48,50,.45);--gb:rgba(255,230,210,.08);--sh:rgba(0,0,0,.3);
 --acc:#e0a96d;--pill:rgba(224,169,109,.12);--line:rgba(255,230,210,.08);--b1:#5a3b2e;--b2:#43303e;--b3:#4a3a2a;
 --hot:#e8a07f;--hotbg:rgba(232,160,127,.14);--soon:#e0c07a;--soonbg:rgba(224,192,122,.14);--ok:#9cc7a4;--okbg:rgba(156,199,164,.13)}
.blob{position:fixed;border-radius:50%;filter:blur(70px);z-index:-1;opacity:.9;transition:background .8s}
.blob.x{width:420px;height:420px;background:var(--b1);top:-120px;right:-90px}
.blob.y{width:380px;height:380px;background:var(--b2);bottom:-140px;left:-80px}
.blob.z{width:260px;height:260px;background:var(--b3);top:42%;left:40%}
main{max-width:1240px;margin:0 auto;padding:28px 28px 40px}
.glass{background:var(--g);border:1px solid var(--gb);backdrop-filter:blur(18px) saturate(140%);-webkit-backdrop-filter:blur(18px) saturate(140%);border-radius:20px;box-shadow:0 8px 28px var(--sh)}
.hello{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;margin-bottom:16px}
.hello h1{font-size:26px;font-weight:600}.hello p{font-size:13px;color:var(--mut);margin-top:2px}
.mood{font-size:12px;padding:6px 12px;border-radius:999px;background:var(--pill);color:var(--acc);white-space:nowrap}
.next{padding:18px 22px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center;gap:16px}
.next small{display:block;color:var(--mut);font-size:12px;margin-bottom:4px}.next b{font-size:18px;font-weight:600}
.go{background:var(--acc);color:#fff;border-radius:14px;padding:11px 20px;font-size:15px;white-space:nowrap;text-decoration:none}
body[data-t="night"] .go{color:#2a2226}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px;scroll-margin-top:20px}
.kpi{padding:14px 18px}.kpi b{display:block;font-size:28px;font-weight:600;color:var(--acc);line-height:1.2;font-variant-numeric:tabular-nums}
.kpi span{font-size:12.5px;color:var(--mut)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.stack{display:flex;flex-direction:column;gap:14px;min-width:0}section{padding:18px 20px;scroll-margin-top:20px;min-width:0}section.wide{grid-column:1/-1}
h2{font-size:15px;font-weight:600;margin-bottom:10px}h2 small{font-weight:400;color:var(--mut);font-size:12px}
ul{list-style:none}
li{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-size:14px}
li>span:first-child{overflow-wrap:anywhere;min-width:0}li:last-child{border:0}li small{display:block;color:var(--mut);font-size:12px}
.tg{font-size:11.5px;padding:3px 10px;border-radius:999px;white-space:nowrap;flex-shrink:0}
.hot{background:var(--hotbg);color:var(--hot)}.soon{background:var(--soonbg);color:var(--soon)}.ok{background:var(--okbg);color:var(--ok)}.tg.calm{background:var(--pill);color:var(--mut)}
.pills{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.pill{padding:5px 11px;border-radius:999px;background:var(--pill);font-size:12.5px}.pill b{color:var(--acc)}
.calm{font-size:13px;color:var(--mut)}
.empty{color:var(--mut);font-size:14px}
.bar{height:7px;border-radius:99px;background:var(--pill);overflow:hidden;margin-top:6px}
.bar i{display:block;height:100%;border-radius:99px;background:var(--acc)}
.job{padding:9px 0;border-bottom:1px solid var(--line);font-size:14px}.job:last-child{border:0}
.jt{display:flex;gap:6px;align-items:baseline}.jt small{color:var(--mut);font-size:12px;flex:1}.jt em{font-style:normal;color:var(--acc);font-size:13px}
a{color:var(--acc)}
details{margin-top:8px}summary{cursor:pointer;color:var(--acc);font-size:13px;padding:6px 0}
pre{white-space:pre-wrap;font-family:inherit;font-size:13px;color:var(--ink);margin-top:6px}
.htiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.ht{background:var(--pill);border-radius:14px;padding:10px 12px}.ht b{display:block;font-size:20px;font-weight:600;color:var(--acc)}.ht span{font-size:12px;color:var(--mut)}
footer{color:var(--mut);font-size:12px;margin-top:18px;text-align:center}
.tabbar{display:none}
@media (max-width:900px){
 main{padding:22px 20px 36px}.grid{grid-template-columns:1fr}section.wide{grid-column:auto}
 li,.job{padding:12px 0}
}
@media (max-width:620px){
 main{padding:16px 14px calc(96px + env(safe-area-inset-bottom))}
 .hello h1{font-size:21px}.mood{display:none}
 .next{flex-direction:column;align-items:stretch}.go{text-align:center;padding:13px}
 .kpis{display:flex;overflow-x:auto;scrollbar-width:none;margin-inline:-14px;padding-inline:14px}.kpi{min-width:124px}
 .grid{grid-template-columns:1fr}section.wide{grid-column:auto}
 .htiles{grid-template-columns:repeat(2,1fr)}
 li{padding:13px 0}
 .tabbar{display:flex;position:fixed;bottom:calc(12px + env(safe-area-inset-bottom));left:12px;right:12px;justify-content:space-around;padding:11px 6px;font-size:12px;z-index:5}
 .tabbar a{color:var(--mut);text-decoration:none}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""

JS = r"""
(function(){
 var moods={morning:"صباح منعش · أزرق ونعناعي للتركيز",noon:"وقت الشغل · أخضر هادي للتركيز الطويل",evening:"مغرب دافي · ألوان هادية للمراجعة",night:"ليل مريح · ألوان دافية وإضاءة أخف"};
 var greet={morning:"صباح الخير يا أحمد",noon:"هلا أحمد",evening:"مساء الخير يا أحمد",night:"مساء النور يا أحمد"};
 function t(h){return h>=5&&h<12?"morning":h>=12&&h<17?"noon":h>=17&&h<21?"evening":"night"}
 function paint(){var n=new Date(),k=t(n.getHours());document.body.dataset.t=k;
  document.querySelector("[data-mood]").textContent=moods[k];document.querySelector("[data-greet]").textContent=greet[k];
  try{var g=n.toLocaleDateString("ar-SA-u-ca-gregory-nu-latn",{weekday:"long",day:"numeric",month:"long"});
   var hj=n.toLocaleDateString("ar-SA-u-ca-islamic-umalqura-nu-latn",{day:"numeric",month:"long"});
   document.querySelector("[data-date]").textContent=g+" · "+hj;}catch(e){}}
 paint();setInterval(paint,60000);
 var live=location.hostname==="127.0.0.1";if(live)document.body.classList.add("live");
 function busy(){var a=document.activeElement;return a&&(a.tagName==="INPUT"||a.tagName==="TEXTAREA")}
 if(live)setInterval(function(){if(!document.hidden&&!busy())location.reload()},300000);
})();
"""


if __name__ == "__main__":
    page = build()
    (ROOT / "dashboard.html").write_text(page, encoding="utf-8")
    print("dashboard.html written:", len(page), "bytes")
