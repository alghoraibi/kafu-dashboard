// Kafu: Ahmad's day at a glance. What matters is at the top, his own entries at the bottom.
// Data comes from data.json, written on his PC by Kafu's scheduled task. The entries stay in this widget.
const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const DAY = 86400000;
const dayAt = (year, month, day) => Date.UTC(year, month - 1, day) / DAY;
const FORMATS = new Map(), formatOf = (locale, options) => { const key = locale + JSON.stringify(options); if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(locale, options)); return FORMATS.get(key); };
const dayOf = (when, zone) => {
  if (typeof when === "string" && /^\d{4}-\d{2}-\d{2}([T ][\d:.]+)?$/.test(when)) return dayAt(+when.slice(0, 4), +when.slice(5, 7), +when.slice(8, 10));
  if (typeof when === "number" && Math.abs(when) < 1e7) return when;
  const date = new Date(typeof when === "number" && when >= 1e9 && when < 4e9 ? when * 1000 : when ?? NaN), p = {};
  if (isNaN(date)) return NaN;
  for (const { type, value } of formatOf("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date)) p[type] = +value;
  return dayAt(p.year, p.month, p.day);
};
const daysUntil = (when, now, zone) => dayOf(when, zone) - dayOf(now, zone);

// The look of the hour: morning blue, noon sage, evening rose, night warm dark. Each with its dark-mode twin.
const P = (light, dark) => ({ light, dark });
const PHASES = {
  morning: { ground: P("#EAF5FF", "#12202E"), well: P("#CBE2F6", "#22384D"), ink: P("#1C2B3A", "#E6EEF6"), accent: P("#2B66A3", "#8CC2F5"), late: P("#A3402A", "#F2A38A") },
  noon: { ground: P("#EEF5EE", "#142019"), well: P("#CFE4D4", "#25392D"), ink: P("#1F2D25", "#E3EEE6"), accent: P("#336B4D", "#8FCFA9"), late: P("#A3402A", "#F2A38A") },
  evening: { ground: P("#FBEFEA", "#241B22"), well: P("#EFD3D4", "#3F303D"), ink: P("#3A2433", "#F1E4EC"), accent: P("#844A7E", "#D9A2D2"), late: P("#A3402A", "#F2A38A") },
  night: { ground: P("#2A2226", "#1F1A1C"), well: P("#463840", "#382C31"), ink: P("#EFE4DB", "#EFE4DB"), accent: P("#E6B077", "#E6B077"), late: P("#F2A38A", "#F2A38A") },
};
const hourOf = (now, zone) => +formatOf("en-US", { timeZone: zone, hour: "numeric", hourCycle: "h23" }).format(new Date(now));
const phaseOf = h => (h >= 5 && h < 12 ? "morning" : h >= 12 && h < 17 ? "noon" : h >= 17 && h < 21 ? "evening" : "night");
const fade = (c, a) => ({ color: c, opacity: a });

const text = v => (typeof v === "string" ? v.trim() : "");
const list = (d, k, n) => (d && Array.isArray(d[k]) ? d[k] : []).filter(x => x && typeof x === "object").slice(0, n);
const lateBy = (due, ctx) => (due ? daysUntil(due, ctx.now, ctx.timeZone) : NaN);
const dueWord = (x, ctx) => {
  const n = lateBy(x.due, ctx);
  return isNaN(n) ? "بدون موعد" : n < 0 ? "متأخر " + -n + " يوم" : n === 0 ? "اليوم" + (x.at ? " " + x.at : "") : n === 1 ? "بكرة" : "بعد " + n + " يوم";
};
// Today first (with an hour before without), then late by days, the coming days, weeks late, no date.
const rank = (x, ctx) => { const n = lateBy(x.due, ctx); return isNaN(n) ? 1e6 : n === 0 ? (x.at ? -200 : -100) : n < -13 ? 1e5 - n : n; };

// Sleep windows, in Riyadh time.
const at = (d, t) => Date.parse(d + "T" + t + ":00+03:00");
const clock = t => { const [h, m] = t.split(":"); return (+h % 12 || 12) + ":" + m + " " + (+h < 12 ? "ص" : "م"); };
const WEEK = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"];
const today = ctx => String(dayOf(ctx.now, ctx.timeZone));
const entry = ctx => { const e = (ctx.state.log || {})[today(ctx)] || {}; return { t: Array.isArray(e.t) ? e.t : [], w: e.w || 0 }; };
const write = (ctx, e) => { const log = { ...(ctx.state.log || {}), [today(ctx)]: e }; for (const k of Object.keys(log).sort((a, b) => a - b).slice(0, -45)) delete log[k]; ctx.state.log = log; };

widget = {
  layout: 2,
  initialState: { at: 0, next: "", note: "", tasks: [], follow: [], streak: 0, steps: -1, dash: "", plan: [], avg: 0, log: {} },
  refreshMinutes: 60,
  leftOut: { small: ["tick", "water", "less"], medium: ["less"], large: ["less"] },
  async load(ctx) {
    const d = storage.get("data", null), s = ctx.state, when = d && typeof d.at === "string" ? Date.parse(d.at) : NaN;
    s.at = isNaN(when) ? 0 : when;
    s.next = d ? text(d.next) : "";
    s.note = d ? text(d.note) : "";
    s.tasks = list(d, "tasks", 12).filter(x => text(x.t)).map(x => ({ t: text(x.t), due: text(x.due), at: text(x.at) }));
    s.follow = list(d, "follow", 4).filter(x => text(x.t)).map(x => ({ t: text(x.t), due: text(x.due) }));
    s.plan = list(d, "plan", 7).filter(x => [x.d, x.a, x.b].every(v => typeof v === "string") && !isNaN(at(x.d, x.b))).map(x => ({ d: x.d, a: x.a, b: x.b }));
    s.avg = d && Number.isFinite(d.avg) ? d.avg : 0;
    s.streak = d && Number.isFinite(d.streak) ? Math.max(0, Math.round(d.streak)) : 0;
    s.steps = d && Number.isFinite(d.steps) ? Math.round(d.steps) : -1;
    s.dash = d && typeof d.dash === "string" && /^https:\/\//.test(d.dash) ? d.dash : "";
  },
  actions: {
    async tick(ctx, args) { const e = entry(ctx), i = args?.i ?? 0; write(ctx, { ...e, t: e.t.includes(i) ? e.t.filter(x => x !== i) : [...e.t, i] }); },
    async water(ctx) { const e = entry(ctx); write(ctx, { ...e, w: e.w >= 12 ? 0 : e.w + 1 }); },
    async less(ctx) { const e = entry(ctx); write(ctx, { ...e, w: Math.max(0, e.w - 1) }); },
  },
  timeline(ctx) {
    const out = [], hour = 3600000, start = Math.floor(ctx.now / hour) * hour;
    for (let i = 1; i <= 48 && out.length < 10; i++) { const t = start + i * hour, h = hourOf(t, ctx.timeZone); if ([0, 5, 12, 17, 21].includes(h)) out.push({ at: t + 1000, state: {} }); }
    return out;
  },
  render(ctx) {
    const s = ctx.state, f = ctx.family, C = PHASES[phaseOf(hourOf(ctx.now, ctx.timeZone))];
    const small = f === "small", medium = f === "medium", wide = f === "extraWide", xl = f === "extraLarge";
    const LEFT = { textAlign: "leading", maxWidth: "infinity", frameAlign: "leading" };
    const t = (v, font, weight, o = {}) => Text(String(v), { font, weight, color: C.ink, lineLimit: 1, ...o });
    const gray = (v, font, o = {}) => t(v, font, "regular", { color: fade(C.ink, 0.72), ...o });
    const root = { containerBackground: { linear: [C.ground, C.ground] }, tint: C.accent, color: C.ink, design: "rounded", lineGap: 3, padding: 4, ...FULL };
    const items = [...s.tasks.map(x => ({ ...x, kind: "task" })), ...s.follow.map(x => ({ ...x, kind: "follow" }))].sort((a, b) => rank(a, ctx) - rank(b, ctx));
    const late = items.filter(x => lateBy(x.due, ctx) < 0).length;
    const old = s.at > 0 && ctx.now - s.at > 2 * DAY;

    const when = (x, o) => t((x.kind === "follow" && !small ? "متابعة · " : "") + dueWord(x, ctx), 13, "regular", { color: lateBy(x.due, ctx) < 0 ? C.late : fade(C.ink, 0.72), ...o });
    const row = (x, h, lines) => medium
      ? HStack({ spacing: 12, height: h, maxWidth: "infinity" }, t(x.t, 13, "semibold", { lineLimit: 2, ...LEFT, privacy: true }), when(x, { fixedSize: true }))
      : VStack({ align: "leading", spacing: 4, height: h, maxWidth: "infinity", frameAlign: "leading" },
        t(x.t, 13, "semibold", { lineLimit: lines, ...LEFT, privacy: true }), small ? Spacer({ minLength: 6 }) : null, when(x, LEFT));
    const empty = () => VStack({ ...FULL, spacing: 6 }, Icon("check-circle", { font: 28, style: "duotone", color: C.accent, fill: C.well, label: "ما فيه مهام" }), gray("ما فيه مهام مفتوحة", 15, { lineLimit: 2, textAlign: "center" }));
    const rows = (h, lines, label) => items.length
      ? List({ id: "items", spacing: 0 }, Header({ height: 32 }, t(label, 15, "semibold", { minScale: 0.8, ...LEFT })), items.map(x => row(x, h, lines))) : empty();
    const label = late ? late + " متأخرة من " + items.length : items.length + " مهام مفتوحة";

    // His entries: 4 ticks before sleep and the cups of water. They start again each day.
    const e = entry(ctx), keyH = medium ? 40 : 48;
    const key = (action, args, icon, word, on, say) => Button({ action, args }, VStack({ spacing: 0, height: keyH, maxWidth: "infinity", background: on ? C.accent : C.well, cornerRadius: 12 },
      Icon(icon, { font: 17, weight: "semibold", color: on ? C.ground : C.ink, label: say }), t(word, 13, "semibold", { color: on ? C.ground : C.ink, contentTransition: "numericText" })));
    const on = i => e.t.includes(i), mark = (i, icon) => (on(i) ? "check" : icon);
    const inputs = () => HStack({ spacing: 8, height: keyH, maxWidth: "infinity", margin: wide ? 0 : { leading: -4, trailing: -4 } },
      key("tick", { i: 0 }, mark(0, "phone"), "جوال", on(0), on(0) ? "تم" : "لسه"),
      key("tick", { i: 1 }, mark(1, "moon-stars"), "ظلام", on(1), on(1) ? "تم" : "لسه"),
      key("tick", { i: 2 }, mark(2, "users"), "أهل", on(2), on(2) ? "تم" : "لسه"),
      key("tick", { i: 3 }, mark(3, "person-simple-walk"), "مشي", on(3), on(3) ? "تم" : "لسه"),
      key("water", {}, "drop", e.w, false, "زيد كوب موية"));
    const waterRow = () => HStack({ spacing: 8, height: 32, maxWidth: "infinity" }, t("موية اليوم: " + e.w + " من 8", 15, "semibold", { ...LEFT, contentTransition: "numericText" }),
      Button({ action: "less", hidden: !e.w }, Icon("minus", { font: 17, color: C.ink, width: 44, height: 32, background: C.well, cornerRadius: 10, label: "نقص كوب موية" })));

    if (small) return VStack({ ...root, align: "leading", spacing: 0 }, rows(ctx.height - 40 - 32, 3, late ? late + " متأخرة" : "مهامي"));
    if (medium) return VStack({ ...root, align: "leading", spacing: 8 }, rows(ctx.height - 40 - 32 - 48, 2, label), inputs());

    // Large and up: the thing that matters now, the next sleep, the list, and the entries at the bottom.
    const first = items.find(x => lateBy(x.due, ctx) === 0);
    const nextText = first ? (s.next.startsWith(first.t) ? s.next : first.t) : s.next || (s.at ? "ما عليك شي مستعجل" : "يوصل أول تحديث قريب");
    const lines = wide ? 3 : 2, heroH = 18 + 4 + lines * 24;
    const body = VStack({ align: "leading", spacing: 4, height: heroH, maxWidth: "infinity", frameAlign: "topLeading" },
      HStack({ spacing: 6, height: 18, maxWidth: "infinity" },
        old ? HStack({ spacing: 4, ...LEFT }, gray("آخر تحديث", 15), Text({ date: s.at, style: "relative", font: 15, color: fade(C.ink, 0.72), lineLimit: 1 }))
          : gray(first ? "الأهم: " + dueWord(first, ctx) : "خطوتك الجاية", 15, LEFT),
        Icon("fire", { font: 17, style: "fill", color: C.accent, label: "أيام متتالية" }), t(s.streak, 15, "semibold", { fixedSize: true })),
      t(nextText, 17, "bold", { lineLimit: lines, ...LEFT, accentable: true, privacy: true }));
    const hero = s.dash ? Link(s.dash, body) : body;
    const nights = s.plan.filter(x => at(x.d, x.b) > ctx.now), now = nights[0];
    const sleep = HStack({ spacing: 6, height: 20, maxWidth: "infinity" }, Icon("moon", { font: 17, style: "fill", color: C.accent, label: "النوم" }),
      t(!now ? "جدول النوم ما وصل" : ctx.now >= at(now.d, now.a) ? "وقت نومك لين " + clock(now.b) : "نومك " + clock(now.a) + " – " + clock(now.b), 15, "semibold", { ...LEFT, privacy: true }),
      s.avg ? gray("متوسطك " + s.avg, 13, { fixedSize: true, privacy: true }) : null);
    const more = n => VStack({ spacing: 4, maxWidth: "infinity" }, nights.slice(1, n + 1).map(x => HStack({ spacing: 8, height: 18, maxWidth: "infinity" },
      gray(WEEK[new Date(x.d + "T12:00:00Z").getUTCDay()], 13, LEFT), t(clock(x.a) + " – " + clock(x.b), 13, "regular", { fixedSize: true, privacy: true }))));
    const fitRows = room => room / Math.max(1, Math.floor(room / 48));
    if (wide) return HStack({ ...root, spacing: 32, align: "top" },
      VStack({ align: "leading", spacing: 8, ...FULL }, hero, sleep, more(3), Spacer({ minLength: 0 }), waterRow(), inputs()),
      VStack({ ...FULL }, rows(fitRows(ctx.height - 40 - 32), 1, label)));
    const extra = xl ? Math.min(3, Math.max(0, nights.length - 1)) : 0, extraH = extra ? extra * 22 - 4 + 8 : 0;
    const room = ctx.height - 40 - heroH - 20 - 48 - 32 - 24 - 4 - extraH - (xl ? 40 : 0);
    return VStack({ ...root, align: "leading", spacing: 8 }, hero, sleep, extra ? more(3) : null, rows(fitRows(room), 1, label), xl ? waterRow() : null, inputs());
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => VStack({ spacing: 0 }, Icon("warning-circle", { font: 17, color: "secondary", label: "متأخرة" }),
      Text(String(ctx.state.tasks.filter(x => lateBy(x.due, ctx) < 0).length), { font: 20, weight: "bold", lineLimit: 1, minScale: 0.6 })),
    rectangular: ctx => VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" },
      Text("خطوتك الجاية", { font: 15, weight: "semibold", lineLimit: 1 }),
      Text(ctx.state.next || "يوصل أول تحديث قريب", { font: 15, lineLimit: 2, minScale: 0.7, privacy: true })),
    inline: ctx => { const n = ctx.state.tasks.filter(x => lateBy(x.due, ctx) < 0).length; return Text(n ? "كفو: " + n + " مهام متأخرة" : "كفو: ما فيه متأخر"); },
  },
};
