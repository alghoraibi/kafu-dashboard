// Kafu: Ahmad's day at a glance. Data comes from data.json, written on his PC by Kafu's scheduled task.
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
  morning: { ground: P("#EAF5FF", "#12202E"), well: P("#D3E8FA", "#1C2F42"), ink: P("#1C2B3A", "#E6EEF6"), accent: P("#2B66A3", "#8CC2F5"), late: P("#A3402A", "#F2A38A") },
  noon: { ground: P("#EEF5EE", "#142019"), well: P("#D9EADC", "#1E2E24"), ink: P("#1F2D25", "#E3EEE6"), accent: P("#336B4D", "#8FCFA9"), late: P("#A3402A", "#F2A38A") },
  evening: { ground: P("#FBEFEA", "#241B22"), well: P("#F2DCDC", "#352834"), ink: P("#3A2433", "#F1E4EC"), accent: P("#844A7E", "#D9A2D2"), late: P("#A3402A", "#F2A38A") },
  night: { ground: P("#2A2226", "#1F1A1C"), well: P("#3B2F34", "#2E2428"), ink: P("#EFE4DB", "#EFE4DB"), accent: P("#E6B077", "#E6B077"), late: P("#F2A38A", "#F2A38A") },
};
const hourOf = (now, zone) => +formatOf("en-US", { timeZone: zone, hour: "numeric", hourCycle: "h23" }).format(new Date(now));
const phaseOf = h => (h >= 5 && h < 12 ? "morning" : h >= 12 && h < 17 ? "noon" : h >= 17 && h < 21 ? "evening" : "night");
const fade = (c, a) => ({ color: c, opacity: a });

const text = v => (typeof v === "string" ? v.trim() : "");
const lateBy = (due, ctx) => (due ? daysUntil(due, ctx.now, ctx.timeZone) : NaN);
const dueWord = (due, ctx) => {
  const n = lateBy(due, ctx);
  return isNaN(n) ? "بدون موعد" : n < 0 ? "متأخر " + -n + " يوم" : n === 0 ? "اليوم" : n === 1 ? "بكرة" : "بعد " + n + " يوم";
};
// Late by days first, then today and the coming days, then what is weeks late, then no date.
const rank = (due, ctx) => { const n = lateBy(due, ctx); return isNaN(n) ? 1e6 : n < -13 ? 1e5 - n : n; };

widget = {
  layout: 2,
  initialState: { at: 0, next: "", note: "", tasks: [], follow: [], streak: 0, steps: -1, dash: "" },
  refreshMinutes: 60,
  async load(ctx) {
    const d = storage.get("data", null), s = ctx.state, at = d && typeof d.at === "string" ? Date.parse(d.at) : NaN;
    s.at = isNaN(at) ? 0 : at;
    s.next = d ? text(d.next) : "";
    s.note = d ? text(d.note) : "";
    s.tasks = (d && Array.isArray(d.tasks) ? d.tasks : []).filter(x => x && text(x.t)).slice(0, 12).map(x => ({ t: text(x.t), due: text(x.due) }));
    s.follow = (d && Array.isArray(d.follow) ? d.follow : []).filter(x => x && text(x.t)).slice(0, 4).map(x => ({ t: text(x.t), due: text(x.due) }));
    s.streak = d && Number.isFinite(d.streak) ? Math.max(0, Math.round(d.streak)) : 0;
    s.steps = d && Number.isFinite(d.steps) ? Math.round(d.steps) : -1;
    s.dash = d && typeof d.dash === "string" && /^https:\/\//.test(d.dash) ? d.dash : "";
  },
  timeline(ctx) {
    const out = [], hour = 3600000, start = Math.floor(ctx.now / hour) * hour;
    for (let i = 1; i <= 48 && out.length < 8; i++) { const at = start + i * hour, h = hourOf(at, ctx.timeZone); if ([5, 12, 17, 21].includes(h)) out.push({ at: at + 1000, state: {} }); }
    return out;
  },
  render(ctx) {
    const s = ctx.state, f = ctx.family, C = PHASES[phaseOf(hourOf(ctx.now, ctx.timeZone))];
    const small = f === "small", medium = f === "medium", wide = f === "extraWide", xl = f === "extraLarge";
    const LEFT = { textAlign: "leading", maxWidth: "infinity", frameAlign: "leading" };
    const t = (v, font, weight, o = {}) => Text(String(v), { font, weight, color: C.ink, lineLimit: 1, ...o });
    const gray = (v, font, o = {}) => t(v, font, "regular", { color: fade(C.ink, 0.72), ...o });
    const root = { containerBackground: { linear: [C.ground, C.ground] }, tint: C.accent, color: C.ink, design: "rounded", lineGap: 3, padding: 4, ...FULL };
    // One run of items: the tasks, then the job follow-ups.
    const items = [...s.tasks.map(x => ({ ...x, kind: "task" })), ...s.follow.map(x => ({ ...x, kind: "follow" }))]
      .sort((a, b) => rank(a.due, ctx) - rank(b.due, ctx));
    const late = items.filter(x => lateBy(x.due, ctx) < 0).length;
    const old = s.at > 0 && ctx.now - s.at > 2 * DAY;
    const nextText = s.next || (s.at ? "ما عليك شي مستعجل" : "يوصل أول تحديث قريب");

    // A row: the item, and how late it is. 1 size in a row.
    const when = (x, o) => t((x.kind === "follow" && !small ? "متابعة · " : "") + dueWord(x.due, ctx), 13, "regular", { color: lateBy(x.due, ctx) < 0 ? C.late : fade(C.ink, 0.72), ...o });
    const row = (x, h, z, lines) => medium
      ? HStack({ spacing: 12, height: h, maxWidth: "infinity" }, t(x.t, z, "semibold", { lineLimit: 2, ...LEFT, privacy: true }), when(x, { fixedSize: true }))
      : VStack({ align: "leading", spacing: 4, height: h, maxWidth: "infinity", frameAlign: "leading" },
        t(x.t, z, "semibold", { lineLimit: lines, ...LEFT, privacy: true }), small ? Spacer({ minLength: 6 }) : null,
        when(x, LEFT));
    const head = (z, label) => Header({ height: 32 }, t(label, z, "semibold", { minScale: 0.8, ...LEFT }));
    const empty = () => VStack({ ...FULL, spacing: 6 }, Icon("check-circle", { font: 28, style: "duotone", color: C.accent, fill: C.well, label: "ما فيه مهام" }), gray("ما فيه مهام مفتوحة", 15, { lineLimit: 2, textAlign: "center" }));
    const list = (h, z, lines, label) => items.length ? List({ id: "items", spacing: 0 }, head(z === 13 ? 15 : 17, label), items.map(x => row(x, h, z, lines))) : empty();

    // Small: 1 item a page, the late ones first.
    if (small) return VStack({ ...root, align: "leading", spacing: 0 }, list(ctx.height - 40 - 32, 13, 3, late ? late + " متأخرة" : "مهامي"));
    // Medium: 2 items a page under the count.
    if (medium) return VStack({ ...root, align: "leading", spacing: 0 }, list((ctx.height - 40 - 32) / 2, 13, 1, late ? items.length + " مهام · " + late + " متأخرة" : items.length + " مهام مفتوحة"));

    // Large and up: the next step, with streak and steps, then the list.
    const meta = HStack({ spacing: 6, height: 18, maxWidth: "infinity" },
      old ? HStack({ spacing: 4, ...LEFT }, gray("آخر تحديث", 15), Text({ date: s.at, style: "relative", font: 15, color: fade(C.ink, 0.72), lineLimit: 1 })) : gray("خطوتك الجاية", 15, LEFT),
      Icon("fire", { font: 17, style: "fill", color: C.accent, label: "أيام متتالية" }), t(s.streak, 15, "semibold", { fixedSize: true }),
      Icon("person-simple-walk", { font: 17, color: C.accent, label: "خطوات اليوم" }), t(s.steps >= 0 ? s.steps.toLocaleString("en-US") : "—", 15, "semibold", { fixedSize: true, privacy: true }));
    const heroLines = wide || xl ? 3 : 2;
    const heroBody = VStack({ align: "leading", spacing: 4, maxWidth: "infinity" }, meta,
      t(nextText, 17, "bold", { lineLimit: heroLines, ...LEFT, accentable: true, privacy: true }),
      xl || wide ? gray(s.note, 15, { lineLimit: 2, ...LEFT, padding: { top: 4 }, hidden: !s.note }) : null);
    const hero = s.dash ? Link(s.dash, heroBody) : heroBody;
    const heroH = 18 + 4 + heroLines * 24 + (xl || wide ? 4 + 42 : 0);
    const label = late ? late + " متأخرة من " + items.length : items.length + " مهام مفتوحة";
    const fitRows = room => room / Math.max(1, Math.floor(room / 50));
    if (wide) {
      const h = fitRows(ctx.height - 40 - 32);
      return HStack({ ...root, spacing: 32, align: "top" },
        VStack({ spacing: 0, maxWidth: "infinity", maxHeight: "infinity", frameAlign: "topLeading" }, hero, Spacer({ minLength: 0 })),
        VStack({ maxWidth: "infinity", maxHeight: "infinity" }, list(h, 13, 1, label)));
    }
    const h = fitRows(ctx.height - 40 - heroH - 16 - 32);
    return VStack({ ...root, align: "leading", spacing: 16 }, VStack({ height: heroH, maxWidth: "infinity", frameAlign: "top" }, hero), list(h, 13, 1, label));
  },
  extraWide: ctx => widget.render(ctx),
  lockScreen: {
    circular: ctx => VStack({ spacing: 0 }, Icon("warning-circle", { font: 17, color: "secondary", label: "متأخرة" }),
      Text(String(ctx.state.tasks.filter(x => lateBy(x.due, ctx) < 0).length), { font: 20, weight: "bold", lineLimit: 1, minScale: 0.6 })),
    rectangular: ctx => VStack({ align: "leading", spacing: 0, maxWidth: "infinity", frameAlign: "leading" },
      Text("خطوتك الجاية", { font: 15, weight: "semibold", lineLimit: 1 }),
      Text(ctx.state.next || "يوصل أول تحديث قريب", { font: 15, lineLimit: 2, privacy: true })),
    inline: ctx => { const n = ctx.state.tasks.filter(x => lateBy(x.due, ctx) < 0).length; return Text(n ? "كفو: " + n + " مهام متأخرة" : "كفو: ما فيه متأخر"); },
  },
};
