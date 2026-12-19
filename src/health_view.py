"""Sleep and health blocks for Kafu's dashboard, from trackers/health_tarin.json (Tarin + work calendar)."""
import html
import json
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median

FILE = Path(__file__).resolve().parent.parent / "trackers" / "health_tarin.json"
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
SHIFT = {"n": ("الليل", "12–8 ص"), "e": ("العصر", "4–12 م"), "m": ("الصبح", "8 ص–4 م"), "o": ("بدون دوام", "بدون دوام")}
SRC = '<p class="src">Apple Health عن طريق Tarin</p>'
esc = html.escape


def load():
    return json.loads(FILE.read_text(encoding="utf-8-sig")) if FILE.exists() else None


def fd(s):
    d = date.fromisoformat(s)
    return f"{d.day} {MONTHS[d.month - 1]}"


def hm(t):
    h, m = map(int, t.split(":"))
    return f"{h % 12 or 12}:{m:02d}\u00a0{'ص' if h < 12 else 'م'}"


def hrs(sec):
    m = round(sec / 60)
    return f"{m // 60} س" + (f" {m % 60} د" if m % 60 else "")


def n_days(n):
    return "يوم واحد" if n == 1 else "يومين" if n == 2 else f"{n} أيام" if n < 11 else f"{n} يوم"


def bar(pct, label, tip, cls=""):
    return f'<div class="b {cls}" tabindex="0" data-tip="{esc(tip)}"><i style="height:{pct:.1f}%"></i><span>{label}</span></div>'


def good(h):
    return [x for x in h["sleep"] if len(x) < 5]


def avg_hours(h):
    return mean(x[1] for x in good(h)) / 3600


def now_card(h):
    """The next sleep window. The script on the page keeps it right as time passes."""
    data = json.dumps([x[:4] for x in h["plan"]]).replace("<", "\\u003c")
    return ('<div class="next glass" id="sleepnow"><div><small>نومتك الجاية</small><b data-sw>لحظة…</b>'
            f'<p class="calm" data-sn></p></div></div><script type="application/json" id="plan">{data}</script>')


def plan_card(h, today):
    rows = "".join(
        f'<li><span>{DAYS[date.fromisoformat(x[0]).weekday()]} {int(x[0][8:])}<small>{SHIFT[x[1]][1]}</small></span>'
        f'<span class="t">{hm(x[2])} – {hm(x[3])}{f"<small>{esc(x[4])}</small>" if len(x) > 4 else ""}</span></li>'
        for x in h["plan"] if x[0] >= today.isoformat())
    return (f"<ul>{rows}</ul>" if rows else '<p class="empty">الجدول الجاي ما وصل. قل لكفو: حدّث لوحة نومي.</p>') + \
        '<p class="src">الشفتات من تقويم دوامك، وأوقات النوم اقتراح من كفو</p>'


def sleep_card(h):
    g, goal = good(h), h["goal_h"]
    top = 11 * 3600
    bars = "".join(bar(x[1] / top * 86, int(x[0][8:]),
                       f"{fd(x[0])}: {hrs(x[1])} · {SHIFT[x[3]][0]}" + (f" · ما انحسبت: {x[4]}" if len(x) > 4 else ""),
                       f"s-{x[3]}" + (" bad" if len(x) > 4 else "")) for x in h["sleep"])
    key = "".join(f'<span><i class="s-{k}"></i>{SHIFT[k][0]}</span>' for k in "nemo")
    by = ""
    for k in "nmeo":
        v = [x[1] for x in g if x[3] == k]
        if v:
            by += (f'<div class="hb s-{k}"><div><span>{SHIFT[k][0]} <small>({n_days(len(v))})</small></span><b class="t">{mean(v) / 3600:.1f} س</b></div>'
                   f'<p><i style="width:{mean(v) / 3600 / 9 * 100:.0f}%"></i></p></div>')
    return (f'<div class="two"><div><div class="bars"><div class="goal" style="bottom:calc(25px + (100% - 25px)*{goal / 11:.3f})"></div>{bars}</div>'
            f'<div class="key">{key}<span><i class="x"></i>قراءة مشكوك فيها، ما تنحسب</span><span>الخط المتقطع: {goal} ساعات</span></div></div>'
            f'<div><p class="calm">متوسط النوم حسب الشفت (الأيام قليلة)</p>{by}</div></div>{SRC}')


def tiles(h):
    g = good(h)
    last = date.fromisoformat(h["from"]) + timedelta(days=len(h["rhr"]) - 1)
    hrv = [x for x in h["hrv"] if x is not None]
    steps = [x for x in h["steps"] if x is not None]

    def t(v, label, sub):
        return f'<div class="ht"><b>{v}</b><span>{label}<br>{sub}</span></div>'
    return ('<div class="htiles">'
            + t(f"{avg_hours(h):.1f}", "ساعة متوسط نومك", f"من {len(g)} ليلة")
            + t(f'{sum(x[1] < h["goal_h"] * 3600 for x in g)} / {len(g)}', f'ليالي تحت {h["goal_h"]} ساعات', "ديسمبر")
            + t(sum(x[2] > 3600 for x in g), "ليالي صحيت فيها فوق الساعة", f"من {len(g)} ليلة")
            + t(h["rhr"][-1], "نبض الراحة", f"{fd(last.isoformat())} · معتادك {median(h['rhr']):g}")
            + t(f"{hrv[-1]:g}", "HRV ملي ثانية", f"معتادك {median(hrv):.0f}")
            + t(f"{median(steps):,.0f}", "خطواتك المعتادة", "باليوم") + f'</div>{SRC}')


def move_card(h):
    w = h["weeks"]
    mx = max(x[1] for x in w) or 1
    return ('<div class="bars low">' + "".join(
        bar(x[1] / mx * 80, f"{int(x[0][8:])}/{int(x[0][5:7])}", f"أسبوع {fd(x[0])}: {x[1]} دقيقة") for x in w)
        + f'</div><p class="calm">آخر أسبوع {w[-1][1]} دقيقة: مشي وكورة وراكيت.</p>{SRC}')


def inputs_card(h):
    ticks = "".join(f'<label class="ck"><input type="checkbox" id="ck{i}" data-ck="{i}"><span>{esc(c)}</span></label>' for i, c in enumerate(h["checks"]))
    moods = "".join(f'<button type="button" data-mo="{i}" aria-pressed="false" aria-label="{n}">{i}</button>'
                    for i, n in enumerate(("تعبان مرة", "تعبان", "عادي", "زين", "ممتاز"), 1))
    return (f'<div class="two"><div>{ticks}</div><div><p class="inl">موية (كوب)</p><div class="step"><button type="button" data-wa="-1" aria-label="نقص كوب">−</button>'
            f'<b id="wa" class="t">0</b><button type="button" data-wa="1" aria-label="زيد كوب">+</button></div>'
            f'<p class="inl">مزاجك، 1 تعبان و5 ممتاز</p><div class="step">{moods}</div></div></div>'
            '<p class="src">تنحفظ على هالجهاز بس، وتبدأ من جديد كل يوم</p>')


CSS = """
body{--night:#5b62b5;--eve:#b0683a;--morn:#2f7fae;--off:#3c8a68}
body[data-t="night"]{--night:#a3a8ea;--eve:#e8a377;--morn:#82bfe3;--off:#8fcbaa;--tick:#2a2226}
.s-n{--c:var(--night)}.s-e{--c:var(--eve)}.s-m{--c:var(--morn)}.s-o{--c:var(--off)}
.top2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}.top2 .next b{display:block}
.two{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:28px}#inputs .two{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
.t{font-variant-numeric:tabular-nums}.src{margin-top:12px;font-size:12.5px;color:var(--mut)}
.bars{display:flex;align-items:flex-end;gap:5px;height:190px;position:relative}.bars.low{height:150px;margin-bottom:8px}
.b{flex:1;min-width:0;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:5px}
.b i{width:100%;max-width:34px;border-radius:7px 7px 3px 3px;background:var(--c,var(--acc))}.b span{font-size:12.5px;height:20px;color:var(--mut)}
.b.bad i,.key .x{background:repeating-linear-gradient(45deg,var(--mut) 0 2px,transparent 2px 7px)!important;opacity:.7}
.goal{position:absolute;inset-inline:0;border-top:2px dashed var(--mut);opacity:.6;pointer-events:none}
.key{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:var(--mut);margin-top:8px}.key i{display:inline-block;width:11px;height:11px;border-radius:4px;margin-inline-end:6px;background:var(--c)}
.hb{margin:10px 0}.hb div{display:flex;justify-content:space-between;font-size:14px}.hb small{color:var(--mut)}.hb p{height:9px;border-radius:9px;background:var(--pill);overflow:hidden;margin-top:4px}.hb p i{display:block;height:100%;border-radius:9px;background:var(--c)}
.ck{display:flex;align-items:center;gap:12px;min-height:48px;border-bottom:1px solid var(--line);cursor:pointer;font-size:15px}.ck:last-child{border:0}
.ck input{appearance:none;flex:none;width:25px;height:25px;border:2px solid var(--acc);border-radius:8px;display:grid;place-items:center;cursor:pointer}
.ck input:checked{background:var(--acc)}.ck input:checked::after{content:"";width:11px;height:6px;border:solid var(--tick,#fff);border-width:0 0 2.5px 2.5px;transform:rotate(-45deg) translate(1px,-1px)}
.inl{font-size:14px;color:var(--mut);margin:6px 0}.step{display:flex;align-items:center;gap:8px;margin-bottom:12px}.step b{min-width:54px;text-align:center;font-size:26px;font-weight:600;color:var(--acc)}
.step button{font:inherit;font-size:18px;min-width:44px;height:44px;border:0;border-radius:12px;background:var(--pill);color:var(--ink);cursor:pointer}.step button[aria-pressed="true"]{background:var(--acc);color:var(--tick,#fff)}
.step button:focus-visible,.ck input:focus-visible,.b:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
#health .htiles{grid-template-columns:repeat(6,minmax(0,1fr));margin-bottom:6px}
#tip{position:fixed;z-index:9;pointer-events:none;display:none;max-width:240px;padding:7px 12px;border-radius:10px;font-size:13.5px;background:var(--ink);color:#fff}body[data-t="night"] #tip{color:#221c1f}
@media (max-width:1100px){#health .htiles{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:900px){.two,#inputs .two{grid-template-columns:minmax(0,1fr);gap:16px}}
@media (max-width:620px){.top2{grid-template-columns:minmax(0,1fr);gap:0}#health .htiles{grid-template-columns:repeat(2,minmax(0,1fr))}.bars{gap:3px}.bars:not(.low) .b:nth-child(even) span{visibility:hidden}.step button{flex:1;max-width:60px}}
"""

JS = r"""
(function(){
 var $=function(s){return document.querySelector(s)},P=$("#plan");if(!P)return;P=JSON.parse(P.textContent);
 function hm(t){var a=t.split(":"),h=+a[0];return (h%12||12)+":"+a[1]+"\u00a0"+(h<12?"ص":"م")}
 function left(ms){var m=Math.max(0,Math.round(ms/6e4)),h=Math.floor(m/60);return (h?h+" س ":"")+(m%60||!h?m%60+" د":"")}
 function at(d,t){return new Date(d+"T"+t+":00+03:00")}
 function sleep(){var n=new Date(),p=P.filter(function(x){return at(x[0],x[3])>n})[0];
  if(!p){$("[data-sw]").textContent="الجدول الجاي ما وصل";$("[data-sn]").textContent="قل لكفو: حدّث لوحة نومي";return}
  var on=n>=at(p[0],p[2]);$("[data-sw]").textContent=on?"هذا وقت نومك، لين "+hm(p[3]):hm(p[2])+" – "+hm(p[3]);
  $("[data-sn]").textContent=on?"باقي "+left(at(p[0],p[3])-n):"باقي "+left(at(p[0],p[2])-n)+" · اقتراح حسب شفتك"}
 sleep();setInterval(sleep,60000);
 function key(){return "kafu_in_"+new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Riyadh"})}
 function get(){try{return JSON.parse(localStorage.getItem(key()))||{}}catch(e){return {}}}
 function draw(){var s=get();document.querySelectorAll("[data-ck]").forEach(function(c){c.checked=(s.c||[]).indexOf(+c.dataset.ck)>=0});$("#wa").textContent=s.w||0;
  document.querySelectorAll("[data-mo]").forEach(function(b){b.setAttribute("aria-pressed",+b.dataset.mo===s.m)})}
 function put(f){var s=get();f(s);try{localStorage.setItem(key(),JSON.stringify(s))}catch(e){}draw();
  if(location.hostname==="127.0.0.1")fetch("/health",{method:"POST",body:new URLSearchParams({date:key().slice(8),water:s.w==null?"":s.w,mood:s.m||""})}).catch(function(){})}
 $("#inputs").addEventListener("change",function(e){if(e.target.dataset.ck)put(function(s){s.c=[].map.call(document.querySelectorAll("[data-ck]:checked"),function(c){return +c.dataset.ck})})});
 $("#inputs").addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;if(b.dataset.wa)put(function(s){s.w=Math.max(0,Math.min(30,(s.w||0)+ +b.dataset.wa))});if(b.dataset.mo)put(function(s){s.m=s.m===+b.dataset.mo?0:+b.dataset.mo})});
 draw();document.addEventListener("visibilitychange",function(){if(!document.hidden){draw();sleep()}});
 var T=document.createElement("div");T.id="tip";document.body.appendChild(T);function hide(){T.style.display="none"}
 function tip(e){var b=e.target.closest&&e.target.closest("[data-tip]");if(!b)return hide();T.textContent=b.dataset.tip;T.style.display="block";var r=b.getBoundingClientRect(),i=b.querySelector("i").getBoundingClientRect(),w=T.offsetWidth;
  T.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left+r.width/2-w/2))+"px";T.style.top=Math.max(8,i.top-T.offsetHeight-8)+"px"}
 document.addEventListener("pointerover",tip);document.addEventListener("focusin",tip);addEventListener("scroll",hide,{passive:true});
})();
"""
