// Ops HQ widget for Scriptable. Long-press the widget > Edit Widget > Parameter:
//   apps | github | problems | deadlines | tokens   (empty = all activity combined)
// Works in small / medium / large. Best: a Smart Stack of medium widgets, one per parameter.
const URL_ = "__URL__";
const mode = ((args.widgetParameter || "") + "").trim().toLowerCase();
const fam = config.widgetFamily || "medium";

const C = { txt: new Color("#ededed"), mut: new Color("#8a8a8f"), dim: new Color("#5b5b60"),
  up: new Color("#34d399"), warn: new Color("#fbbf24"), down: new Color("#f87171") };
// 5-step palettes (empty → brightest), GitHub-style.
const PAL = {
  apps: ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
  github: ["#161b22", "#0c2d6b", "#1158c7", "#388bfd", "#79c0ff"],
  problems: ["#161b22", "#2b2a6b", "#3f3dbd", "#6e6cf0", "#a5a4ff"],
  "": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
};
// Usable content size per widget family (points), after padding.
const SIZE = { small: [134, 104], medium: [306, 104], large: [306, 150] }[fam] || [306, 104];

const W = new ListWidget();
const bg = new LinearGradient();
bg.colors = [new Color("#1c1c1e"), new Color("#0f0f10")];
bg.locations = [0, 1];
W.backgroundGradient = bg;
W.setPadding(12, 12, 12, 12);

const iso = (d) => d.toISOString().slice(0, 10);
const urg = (n) => (n <= 3 ? C.down : n <= 14 ? C.warn : C.up);
function txt(stack, s, size, color, weight) {
  const t = stack.addText(s);
  t.font = weight === "b" ? Font.semiboldSystemFont(size) : weight === "m" ? Font.mediumSystemFont(size) : Font.systemFont(size);
  t.textColor = color || C.txt; t.lineLimit = 1; return t;
}
function streak(days) {
  let n = 0; const d = new Date(); d.setHours(12);
  if (!days[iso(d)]) d.setDate(d.getDate() - 1);
  while (days[iso(d)]) { n++; d.setDate(d.getDate() - 1); }
  return n;
}

// Full-bleed grid of rounded squares that fills the widget width, newest week on the right.
function grid(days, pal) {
  const [w, h] = SIZE, gap = fam === "large" ? 5 : 4;
  const cell = (h - 6 * gap) / 7;
  const weeks = Math.floor((w + gap) / (cell + gap));
  const ox = (w - (weeks * cell + (weeks - 1) * gap)) / 2;
  const ctx = new DrawContext(); ctx.size = new Size(w, h); ctx.opaque = false; ctx.respectScreenScale = true;
  const today = new Date(); today.setHours(12);
  const end = new Date(today); end.setDate(end.getDate() + (6 - end.getDay()));
  const start = new Date(end); start.setDate(end.getDate() - weeks * 7 + 1);
  for (let x = 0; x < weeks; x++) for (let y = 0; y < 7; y++) {
    const day = new Date(start); day.setDate(start.getDate() + x * 7 + y);
    if (day > today) continue;
    const v = days[iso(day)] || 0, lvl = v <= 0 ? 0 : v == 1 ? 1 : v <= 3 ? 2 : v <= 6 ? 3 : 4;
    const r = new Rect(ox + x * (cell + gap), y * (cell + gap), cell, cell);
    const p = new Path(); p.addRoundedRect(r, cell * 0.22, cell * 0.22);
    ctx.addPath(p); ctx.setFillColor(new Color(pal[lvl])); ctx.fillPath();
    if (lvl) {   // soft top sheen so lit cells look slightly glossy
      const s = new Path(); s.addRoundedRect(new Rect(r.x, r.y, cell, cell * 0.45), cell * 0.22, cell * 0.22);
      ctx.addPath(s); ctx.setFillColor(new Color("#ffffff", 0.06 + lvl * 0.02)); ctx.fillPath();
    }
  }
  return ctx.getImage();
}
function deadlines(d, n) {
  for (const x of d.deadlines.slice(0, n)) {
    const r = W.addStack(); r.centerAlignContent();
    txt(r, x.what.slice(0, fam === "small" ? 15 : 36), 11.5, C.mut);
    r.addSpacer(6);
    const b = r.addStack(); b.setPadding(1, 7, 1, 7); b.cornerRadius = 8;
    b.borderWidth = 1; b.borderColor = new Color(urg(x.days).hex, 0.6); b.backgroundColor = new Color(urg(x.days).hex, 0.1);
    txt(b, x.days == 0 ? "today" : x.days + "d", 10.5, urg(x.days), "m");
    W.addSpacer(5);
  }
}
// One slim header row: status dot · title · count ......... 🔥 streak
function header(title, right, ok, rightColor) {
  const h = W.addStack(); h.centerAlignContent();
  const dot = h.addStack(); dot.size = new Size(6, 6); dot.cornerRadius = 3; dot.backgroundColor = ok ? C.up : C.down;
  h.addSpacer(6);
  txt(h, title, 12, C.txt, "b");
  h.addSpacer();
  if (right) txt(h, right, 11.5, rightColor || C.warn, "m");
  W.addSpacer(8);
}

// Claude usage ring: faint track, coloured arc = what's left, % in the middle.
function ringImage(w, size) {
  const ctx = new DrawContext(); ctx.size = new Size(size, size); ctx.opaque = false; ctx.respectScreenScale = true;
  const c = size / 2, R = size / 2 - 7, lw = 7;
  const left = w && w.used != null ? Math.max(0, Math.min(100, 100 - w.used)) : null;
  const col = left == null ? C.dim : left > 50 ? C.up : left > 20 ? C.warn : C.down;
  const arc = (from, to, color, width) => {
    const p = new Path(), pts = [];
    for (let i = 0; i <= 90; i++) { const a = -Math.PI / 2 + (from + (to - from) * i / 90) * 2 * Math.PI; pts.push(new Point(c + R * Math.cos(a), c + R * Math.sin(a))); }
    p.addLines(pts); ctx.addPath(p); ctx.setStrokeColor(color); ctx.setLineWidth(width); ctx.strokePath();
  };
  ctx.setFillColor(new Color("#ffffff", 0.03)); ctx.fillEllipse(new Rect(2, 2, size - 4, size - 4));
  arc(0, 1, new Color("#ffffff", 0.08), lw);
  if (left) { arc(0, left / 100, new Color(col.hex, 0.25), lw + 5); arc(0, left / 100, col, lw); }
  ctx.setTextAlignedCenter(); ctx.setFont(Font.semiboldSystemFont(size * 0.2)); ctx.setTextColor(C.txt);
  ctx.drawTextInRect(left == null ? "–" : Math.round(left) + "%", new Rect(0, c - size * 0.16, size, size * 0.26));
  ctx.setFont(Font.systemFont(size * 0.1)); ctx.setTextColor(C.mut);
  ctx.drawTextInRect("left", new Rect(0, c + size * 0.09, size, size * 0.14));
  return ctx.getImage();
}
function until(t) {
  if (!t) return "";
  const m = Math.max(0, Math.round((new Date(t) - new Date()) / 60000)), dd = Math.floor(m / 1440), hh = Math.floor((m % 1440) / 60);
  return dd ? `${dd}d ${hh}h` : hh ? `${hh}h ${m % 60}m` : `${m}m`;
}

let d = null;
try { d = await new Request(URL_).loadJSON(); } catch (e) {}
if (!d) {
  txt(W, "__TITLE__", 14, C.txt, "b"); W.addSpacer(4);
  txt(W, "Laptop not reachable. Is Tailscale on?", 11, C.mut);
} else {
  const ok = d.agents.gateway === "running";
  const sum = (o) => Object.values(o).reduce((a, b) => a + b, 0);
  const merged = {};
  for (const s of [d.applications, d.github, d.problems]) for (const k in s) merged[k] = (merged[k] || 0) + s[k];
  const views = {
    apps: ["Applications", `${d.applied_total} sent`, d.applications],
    github: ["GitHub", `${sum(d.github)} commits`, d.github],
    problems: ["Problems", `${sum(d.problems)} days`, d.problems],
    "": ["Activity", `${sum(merged)} actions`, merged],
  };
  if (mode === "tokens") {
    header("Claude usage", "", ok);
    const u = d.usage || {}, size = fam === "small" ? 56 : fam === "large" ? 120 : 82;
    const row = W.addStack(); row.centerAlignContent(); row.addSpacer();
    for (const [label, w] of [["Session", u.session], ["Week", u.week]]) {
      const col = row.addStack(); col.layoutVertically(); col.centerAlignContent();
      const im = col.addImage(ringImage(w, size)); im.imageSize = new Size(size, size);
      if (fam !== "small") {
        const l = col.addStack(); l.addSpacer(); txt(l, label, 11, C.txt, "m"); l.addSpacer();
        const r = col.addStack(); r.addSpacer(); txt(r, w && w.resets_at ? "resets " + until(w.resets_at) : "", 9.5, C.dim); r.addSpacer();
      }
      row.addSpacer();
    }
  } else if (mode === "deadlines") {
    header("Deadlines", `${d.deadlines.length} open`, ok, C.mut);
    deadlines(d, fam === "large" ? 12 : 4);
  } else {
    const key = views[mode] ? mode : "";
    const [title, count, days] = views[key];
    const s = streak(days);
    header(fam === "small" ? title : `${title} · ${count}`, s ? `🔥 ${s}d` : "", ok);
    const img = W.addImage(grid(days, PAL[key])); img.centerAlignImage();
    if (fam === "large") {
      W.addSpacer(12); txt(W, "Next deadlines", 12, C.mut, "m"); W.addSpacer(6); deadlines(d, 5);
    }
  }
  W.addSpacer();
}
W.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);
if (config.runsInWidget) Script.setWidget(W); else await W.presentMedium();
Script.complete();
