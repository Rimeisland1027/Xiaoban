"use strict";
// 知识树：学科 → 单元 → 小节（课文）→ 知识点，从左往右长的一棵横向树。
// 读图方法：枝条 = 从属；同一条浅色带里的知识点 = 并列（同一小节）；
// 右侧弧线 = 知识点之间的关系，实线箭头是「先学 → 后学」，虚线是「相关」。
// 目录与关系来自图谱接口里的 outline（server/knowledge_outline.py），没有时按分类兜底。

const $ = id => document.getElementById(id);
const SVGNS = "http://www.w3.org/2000/svg";
const params = new URLSearchParams(location.search);
const still = () => params.has("still") || matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
const lerp = (a, b, k) => a + (b - a) * k;
const ease = k => (k = clamp(k)) < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;

const SUBJECTS = {
  chinese: {name: "语文", tint: "#2f9d6a"},
  math: {name: "数学", tint: "#3c86c8"},
  english: {name: "英语", tint: "#d98a2b"},
};
const KINDS = {concept: "概念", fact: "事实", pronunciation: "认读发音", skill: "技能", application: "理解应用"};
const tintOf = subject => SUBJECTS[subject]?.tint || "#5d8a6e";

function el(tag, text, parent, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  if (parent) parent.append(node);
  return node;
}
function svg(tag, attrs, parent) {
  const node = document.createElementNS(SVGNS, tag);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
  if (parent) parent.append(node);
  return node;
}
function status(text) { $("status").textContent = text; }
function dayText(iso) {
  const date = new Date(iso);
  return isNaN(date) ? "" : (date.getMonth() + 1) + "月" + date.getDate() + "日";
}
// 量字宽：标签按真实宽度排，放不下的截短，全名在悬停提示和详情里。
const measureCtx = document.createElement("canvas").getContext("2d");
function textWidth(text, size, weight = 400) {
  measureCtx.font = `${weight} ${size}px "Microsoft YaHei","PingFang SC",sans-serif`;
  return measureCtx.measureText(text).width;
}
function fitText(text, max, size, weight) {
  if (textWidth(text, size, weight) <= max) return text;
  let lo = 0, hi = text.length;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (textWidth(text.slice(0, mid) + "…", size, weight) <= max) lo = mid; else hi = mid - 1;
  }
  return text.slice(0, lo) + "…";
}
// 题库自检留下的说明不是给家长看的。
const usefulSummary = s => s && !/题库|证据|覆盖|校验|①|QA/i.test(s) ? s : "";

// ---------- 接口 ----------
function onThisLan(host) {
  if (host === "localhost" || host === "127.0.0.1") return true;
  const parts = host.split(".").map(Number);
  if (parts.length !== 4 || parts.some(n => !Number.isInteger(n) || n < 0 || n > 255)) return false;
  const [a, b] = parts;
  return a === 10 || (a === 192 && b === 168) || (a === 172 && b >= 16 && b <= 31);
}
async function api(path) {
  const response = await fetch("./api/knowledge/v1/local" + path, {cache: "no-store", redirect: "error"});
  if (!response.ok) {
    const error = new Error("Request failed");
    error.status = response.status;
    throw error;
  }
  return response.json();
}
function errorMessage(error) {
  switch (error.status) {
    case 401: return "暂时无法打开知识树。";
    case 403: return "请在连接小伴的电脑上打开此页。";
    case 404: return "当前学生或知识点不可访问。";
    case 502:
    case 503: return "暂时读不到课程目录，请启动小伴后再试。";
    default: return "暂时看不到课程目录，请稍后再试。";
  }
}

// ---------- 模型 ----------
let model = null;

// 接口没带 outline（旧服务）时：学科 → 分类 → 知识点。
function fallbackOutline(nodes) {
  const subjects = new Map();
  for (const n of nodes) {
    if (n.node_type !== "knowledge") continue;
    if (!subjects.has(n.subject)) subjects.set(n.subject, new Map());
    const units = subjects.get(n.subject);
    const name = n.category || "其他";
    if (!units.has(name)) units.set(name, []);
    units.get(name).push(n.kp_id);
  }
  const order = Object.keys(SUBJECTS);
  return {
    book: "知识树",
    subjects: [...subjects].sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0])).map(([id, units]) => ({
      id, title: SUBJECTS[id]?.name || id,
      units: [...units].map(([name, ids], i) => ({id: `${id}.c${i}`, title: name, theme: "",
        groups: [{id: `${id}.c${i}.all`, title: name, points: ids}]})),
    })),
    titles: {}, relations: [], earlier: {},
  };
}

function buildModel(data) {
  const outline = data.outline?.subjects ? data.outline : fallbackOutline(data.nodes || []);
  const kps = new Map();
  for (const n of data.nodes || []) if (n.node_type === "knowledge") kps.set(n.kp_id, n);
  const byId = new Map();
  const where = new Map();              // 所有知识点（学过没学过）在目录里的位置
  const make = (type, id, title, parent, extra) => {
    const node = {type, id, title, parent, kids: [], ...extra};
    byId.set(id, node);
    if (parent) parent.kids.push(node);
    return node;
  };
  const root = make("root", "root", outline.book || "知识树", null, {subject: null, total: 0});
  const subjectNode = new Map();
  for (const s of outline.subjects) {
    const subject = make("subject", "s:" + s.id, SUBJECTS[s.id]?.name || s.title, root, {subject: s.id, total: 0});
    subjectNode.set(s.id, subject);
    for (const u of s.units) {
      const unit = make("unit", "u:" + u.id, u.title, subject, {subject: s.id, theme: u.theme || "", total: 0});
      for (const g of u.groups) {
        const group = make("group", "g:" + g.id, g.title, unit, {subject: s.id, note: g.note || "", total: 0, members: []});
        for (const kp of g.points) {
          if (where.has(kp)) continue;
          where.set(kp, {subject, unit, group});
          group.members.push(kp);
          group.total++; unit.total++; subject.total++; root.total++;
          const p = kps.get(kp);
          if (p) make("point", "p:" + kp, p.label || outline.titles?.[kp] || kp, group, {subject: s.id, kp, data: p});
        }
      }
    }
  }
  // 目录里没有的知识点：放进本学科的「其他」，不丢。
  for (const [kp, p] of kps) {
    if (where.has(kp)) continue;
    let subject = subjectNode.get(p.subject);
    if (!subject) {
      subject = make("subject", "s:" + p.subject, SUBJECTS[p.subject]?.name || p.subject, root, {subject: p.subject, total: 0});
      subjectNode.set(p.subject, subject);
    }
    const unitId = "u:" + p.subject + ".other";
    const unit = byId.get(unitId) || make("unit", unitId, "其他", subject, {subject: p.subject, theme: "目录外", total: 0});
    const groupId = "g:" + p.subject + ".other." + (p.category || "");
    const group = byId.get(groupId) || make("group", groupId, p.category || "未归类", unit, {subject: p.subject, note: "", total: 0, members: []});
    where.set(kp, {subject, unit, group});
    group.members.push(kp);
    group.total++; unit.total++; subject.total++; root.total++;
    make("point", "p:" + kp, p.label || kp, group, {subject: p.subject, kp, data: p});
  }

  // 关系：目录里审过的先修、相关，加上图谱里的非分类边。part_of 归到「相关」里画。
  const relations = [];
  const seen = new Set();
  const kpOf = id => String(id || "").replace(/^kp:/, "");
  const add = (source, target, type, note) => {
    if (!source || !target || source === target) return;
    if (type !== "prerequisite") type = "related";
    const key = type === "related" ? [source, target].sort().join("|") + "|r" : source + "|" + target + "|p";
    if (seen.has(key)) return;
    seen.add(key);
    relations.push({source, target, type, note: note || ""});
  };
  for (const r of outline.relations || []) add(r.source, r.target, r.relation, r.note);
  for (const e of data.edges || []) {
    const type = e.relation_type || e.relation;
    if (!type || type === "display_group") continue;
    if (String(e.source).startsWith("kp:") && String(e.target).startsWith("kp:")) add(kpOf(e.source), kpOf(e.target), type, "");
  }
  const relationsOf = new Map();
  for (const r of relations) {
    for (const kp of [r.source, r.target]) {
      if (!relationsOf.has(kp)) relationsOf.set(kp, []);
      relationsOf.get(kp).push(r);
    }
  }
  const points = [...byId.values()].filter(n => n.type === "point");
  return {outline, root, byId, where, kps, relations, relationsOf, points,
    titleOf: kp => kps.get(kp)?.label || outline.titles?.[kp] || kp};
}

const ancestors = node => { const list = []; for (let n = node.parent; n; n = n.parent) list.push(n); return list; };
const pointNode = kp => model?.byId.get("p:" + kp) || null;

// ---------- 状态 ----------
const open = new Set(["root"]);        // 展开着的结点
let selected = null;                   // 选中的知识点 kp_id
const relationOn = {prerequisite: true, related: true};
let depth = 1;

// ---------- 版式 ----------
// 每一层一列，从左到右：根 → 学科 → 单元 → 小节 → 知识点，关系弧线在最右边。
const WIDE = {
  col: {root: 0, subject: 128, unit: 334, group: 618, point: 870},
  w: {root: 88, subject: 156, unit: 238, group: 210, point: 0},
  h: {root: 96, subject: 60, unit: 56, group: 36, point: 28},
  gap: {root: 0, subject: 34, unit: 14, group: 10, point: 3},
  label: 270,
};
const NARROW = {
  col: {root: 0, subject: 104, unit: 272, group: 504, point: 726},
  w: {root: 80, subject: 132, unit: 206, group: 188, point: 0},
  h: {root: 88, subject: 58, unit: 54, group: 36, point: 30},
  gap: {root: 0, subject: 30, unit: 12, group: 10, point: 4},
  label: 210,
};
let G = WIDE;
const narrow = () => innerWidth < 720;

function countUp(node) {
  node.n = node.type === "point" ? 1 : node.kids.reduce((n, child) => n + countUp(child), 0);
  return node.n;
}
const shown = node => node.type === "root" || node.n > 0;
const shownKids = node => open.has(node.id) ? node.kids.filter(shown) : [];

function layout() {
  G = narrow() ? NARROW : WIDE;
  countUp(model.root);
  const rows = [];
  const place = (node, y) => {
    node.tx = G.col[node.type];
    node.w = node.type === "point" ? 0 : G.w[node.type];
    if (node.type === "point") {
      node.label = fitText(node.title, G.label, 13);
      node.w = 22 + textWidth(node.label, 13) + 8;
    }
    rows.push(node);
    const own = G.h[node.type];
    const kids = shownKids(node);
    if (!kids.length) { node.ty = y + own / 2; return own; }
    let cy = y;
    kids.forEach((kid, i) => { cy += place(kid, cy) + (i < kids.length - 1 ? G.gap[kid.type] : 0); });
    let block = cy - y;
    if (block < own) {
      const shift = (n, d) => { n.ty += d; for (const k of shownKids(n)) shift(k, d); };
      for (const kid of kids) shift(kid, (own - block) / 2);
      block = own;
    }
    node.ty = (kids[0].ty + kids[kids.length - 1].ty) / 2;
    return block;
  };
  place(model.root, 0);
  // 弧线从每一行最右边的东西后面出发：知识点是标签末尾，收起的单元 / 小节是那一串小圆点的末尾。
  for (const node of rows) {
    node.reach = node.type === "point" ? node.w + 4
      : node.w;
  }
  return rows;
}

// 知识点在当前展开状态下落在哪一行：自己显示着就是自己，不然是最近的收起的祖先。
function representative(kp) {
  const p = pointNode(kp);
  if (!p) return null;
  const chain = [p, ...ancestors(p)].reverse();       // 根 → … → 知识点
  for (const node of chain) if (node.type !== "root" && !open.has(node.id)) return node;
  return p;
}

function planArcs(rows) {
  const byKey = new Map();
  for (const r of model.relations) {
    if (!relationOn[r.type]) continue;
    let a = representative(r.source), b = representative(r.target);
    if (!a || !b || a === b) continue;
    if (r.type === "related" && a.ty > b.ty) [a, b] = [b, a];
    const key = a.id + ">" + b.id + ">" + r.type;
    if (!byKey.has(key)) byKey.set(key, {key, a, b, type: r.type, pairs: []});
    byKey.get(key).pairs.push(r);
  }
  const arcs = [...byKey.values()];
  // 短弧贴里，长弧在外，弧与弧之间错开一点，不缠在一起。
  arcs.sort((x, y) => Math.abs(x.a.ty - x.b.ty) - Math.abs(y.a.ty - y.b.ty));
  arcs.forEach((arc, i) => {
    const lo = Math.min(arc.a.ty, arc.b.ty) - 1, hi = Math.max(arc.a.ty, arc.b.ty) + 1;
    let wall = 0;
    for (const row of rows) if (row.ty >= lo && row.ty <= hi) wall = Math.max(wall, row.tx + row.reach);
    arc.gx = wall + 22 + Math.min((hi - lo) * .1, 150) + (i % 6) * 5;
  });
  return arcs;
}

// ---------- 视图 ----------
const world = $("world"), layers = {bands: $("bands"), links: $("links"), arcs: $("arcs"), nodes: $("nodes")};
const views = new Map();               // id → 一个结点画在屏幕上的样子和它的动画
let bands = new Map();
let arcs = [];
let rows = [];
let frame = 0;

function chevron(g, x) {
  svg("path", {class: "chev", d: "M-2.5,-4.5 L2.5,0 L-2.5,4.5", transform: `translate(${x},0)`}, g);
}
function leaf(g, p) {
  const level = {fill: SUBJECTS[p.subject].tint, line: SUBJECTS[p.subject].tint};
  const wrap = svg("g", {class: "leaf-wrap", transform: "translate(7,0)"}, g);
  svg("circle", {class: "pulse-ring", cx: 0, cy: 0, r: 7}, wrap);
  const shape = svg("g", {transform: "rotate(-28)"}, wrap);
  svg("path", {class: "leaf", d: "M-7.5,0 C-3,-6.2 3,-6.2 7.5,0 C3,6.2 -3,6.2 -7.5,0Z",
    fill: level.fill, stroke: level.line, "stroke-width": .9}, shape);
  svg("path", {class: "leaf-rib", d: "M-5,0 L5.2,0"}, shape);
}

// 画结点里面的东西。内容没变就不重画，展开收起只切换 class，箭头和小圆点才有过渡。
function paint(view) {
  const node = view.node, g = view.g;
  const sig = [node.title, node.n, node.total, G.label].join("|");
  if (sig === view.sig) return;
  view.sig = sig;
  g.replaceChildren();
  const t = node.type;
  if (t === "root") {
    svg("circle", {class: "root-ring", cx: 44, cy: 0, r: 48}, g);
    svg("circle", {class: "root-disc", cx: 44, cy: 0, r: 40}, g);
    svg("text", {class: "root-name", x: 44, y: -2, "text-anchor": "middle"}, g).textContent = node.title.replace("年级", "").replace("册", "") || "知识树";
    svg("text", {class: "root-count", x: 44, y: 16, "text-anchor": "middle"}, g).textContent = node.n + " 个知识点";
    return;
  }
  if (t === "point") {
    svg("rect", {class: "hit", x: -6, y: -13, width: node.w + 10, height: 26, rx: 13}, g);
    leaf(g, node);
    svg("text", {class: "label", x: 22, y: 4.5}, g).textContent = node.label;
    return;
  }
  const h = G.h[t];
  svg("rect", {class: "pill", x: 0, y: -h / 2, width: node.w, height: h, rx: t === "group" ? h / 2 : t === "subject" ? h / 2 : 15}, g);
  if (t === "subject") {
    svg("circle", {class: "dot", cx: 24, cy: 0, r: 8}, g);
    svg("text", {class: "t-title", x: 42, y: -4, "font-size": 17}, g).textContent = node.title;
    svg("text", {class: "t-sub", x: 42, y: 13}, g).textContent = `共 ${node.total} 个知识点`;
    chevron(g, node.w - 20);
  } else if (t === "unit") {
    const head = node.theme ? node.title + " · " + node.theme : node.title;
    svg("text", {class: "t-title", x: 16, y: -6, "font-size": 14}, g).textContent = fitText(head, node.w - 52, 14, 700);
    svg("text", {class: "t-sub", x: 16, y: 11}, g).textContent = `共 ${node.total} 个知识点`;
    chevron(g, node.w - 20);
  } else {
    const count = `${node.total} 个`;
    const room = node.w - 50 - textWidth(count, 12);
    svg("text", {class: "t-title", x: 16, y: 4.5, "font-size": 13}, g).textContent = fitText(node.title, room, 13, 700);
    svg("text", {class: "t-count", x: node.w - 32, y: 4.5, "text-anchor": "end"}, g).textContent = count;
    chevron(g, node.w - 17);
  }
}

function makeView(node) {
  const g = svg("g", {class: "node " + node.type, "data-id": node.id, tabindex: 0, role: "treeitem"}, layers.nodes);
  g.style.setProperty("--tint", tintOf(node.subject));
  const view = {node, g, x: 0, y: 0, o: 0, fx: 0, fy: 0, fo: 0, tx: 0, ty: 0, to: 1, t0: 0, dur: 1, sig: "", dead: false};
  if (node.type !== "root") {
    view.link = svg("path", {class: "link l-" + node.type}, layers.links);
    view.link.style.setProperty("--tint", tintOf(node.subject));
  }
  views.set(node.id, view);
  return view;
}
function aim(view, x, y, o, delay, dur) {
  view.fx = view.x; view.fy = view.y; view.fo = view.o;
  view.tx = x; view.ty = y; view.to = o;
  view.t0 = performance.now() + delay;
  view.dur = dur;
}

// 把模型摆到屏幕上。stagger：一层一层依次长出来（第一次打开时）。
function sync({animate = true, stagger = false, dur = 560} = {}) {
  if (!model) return;
  rows = layout();
  if (still()) animate = false;
  const live = new Set();
  rows.forEach((node, i) => {
    live.add(node.id);
    let view = views.get(node.id);
    const fresh = !view || view.dead;
    if (!view) {
      view = makeView(node);
      // 新长出来的从父结点现在的位置钻出来。
      const from = node.parent && views.get(node.parent.id);
      view.x = from ? from.x + (from.node.w || 0) * .5 : node.tx;
      view.y = from ? from.y : node.ty;
      view.o = 0;
    }
    view.node = node;
    view.dead = false;
    view.g.classList.toggle("open", open.has(node.id) && node.type !== "point");
    if (node.type !== "point" && node.type !== "root") view.g.setAttribute("aria-expanded", open.has(node.id));
    view.g.setAttribute("aria-label", label(node));
    paint(view);
    const delay = animate && stagger ? ({root: 0, subject: 140, unit: 380, group: 640, point: 860}[node.type] + i * 9) : 0;
    aim(view, node.tx, node.ty, 1, delay, animate ? (fresh ? dur + 80 : dur) : 0);
  });
  // 收起或消失的：退回最近的还在的祖先那里，淡掉后再删。
  for (const [id, view] of views) {
    if (live.has(id) || view.dead) continue;
    view.dead = true;
    let home = view.node.parent;
    while (home && !live.has(home.id)) home = home.parent;
    const target = home ? views.get(home.id) : view;
    aim(view, target.tx + (target.node.w || 0) * .4, target.ty, 0, 0, animate ? dur * .7 : 0);
  }
  syncBands();
  syncArcs();
  decorate();
  kick();
}

function label(node) {
  if (node.type === "point") return node.title;
  if (node.type === "root") return `${node.title}，共 ${node.n} 个知识点`;
  return `${node.title}${node.theme ? " " + node.theme : ""}，共 ${node.total} 个知识点`;
}

// 并列：同一小节里显示着的知识点，背后铺一条色带。
function syncBands() {
  const next = new Map();
  for (const node of rows) {
    if (node.type !== "group") continue;
    const kids = shownKids(node);
    if (!kids.length) continue;
    let band = bands.get(node.id);
    if (!band) {
      band = {rect: svg("rect", {class: "band", rx: 13}, layers.bands)};
      band.rect.style.setProperty("--tint", tintOf(node.subject));
    }
    band.group = node;
    band.kids = kids.map(k => k.id);
    band.width = Math.max(...kids.map(k => k.w)) + 20;
    next.set(node.id, band);
    bands.delete(node.id);
  }
  for (const band of bands.values()) band.rect.remove();
  bands = next;
}

const tip = $("tip");
function syncArcs() {
  layers.arcs.replaceChildren();
  arcs = planArcs(rows);
  for (const arc of arcs) {
    const many = arc.pairs.length > 1 || arc.a.type !== "point" || arc.b.type !== "point";
    arc.g = svg("g", {class: `arc ${arc.type}${many ? " many" : ""}`}, layers.arcs);
    arc.line = svg("path", {class: "line"}, arc.g);
    if (arc.type === "prerequisite") arc.line.setAttribute("marker-end", "url(#arrow)");
    arc.hit = svg("path", {class: "hit"}, arc.g);
    arc.hit.addEventListener("pointerenter", event => showTip(event, arcTip(arc)));
    arc.hit.addEventListener("pointermove", moveTip);
    arc.hit.addEventListener("pointerleave", hideTip);
  }
}
function arcTip(arc) {
  const word = arc.type === "prerequisite" ? "先学 → 后学" : "相关";
  const lines = arc.pairs.slice(0, 6).map(r => {
    const join = arc.type === "prerequisite" ? " → " : " ↔ ";
    return `${model.titleOf(r.source)}${join}${model.titleOf(r.target)}${r.note && !/题库|表标注/.test(r.note) ? `<span>　${r.note}</span>` : ""}`;
  });
  if (arc.pairs.length > 6) lines.push(`<span>还有 ${arc.pairs.length - 6} 条</span>`);
  return `<b>${word}${arc.pairs.length > 1 ? ` · ${arc.pairs.length} 条` : ""}</b>${lines.map(escapeHtml).join("<br>")}`;
}
function escapeHtml(s) {
  // 只放过自己拼的 <span>，知识点名称里的尖括号照常转义。
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/&lt;span&gt;/g, "<span>").replace(/&lt;\/span&gt;/g, "</span>");
}

// ---------- 动画 ----------
function kick() { if (!frame) frame = requestAnimationFrame(tick); }
function tick(now) {
  frame = 0;
  let busy = false;
  for (const [id, view] of views) {
    const k = view.dur ? ease((now - view.t0) / view.dur) : 1;
    if (now < view.t0 + view.dur) busy = true;
    view.x = lerp(view.fx, view.tx, k);
    view.y = lerp(view.fy, view.ty, k);
    view.o = lerp(view.fo, view.to, k);
    if (view.dead && k >= 1) {
      view.g.remove();
      view.link?.remove();
      views.delete(id);
      continue;
    }
    view.g.setAttribute("transform", `translate(${view.x.toFixed(1)},${view.y.toFixed(1)})`);
    view.g.style.opacity = view.o.toFixed(3);
  }
  for (const view of views.values()) {
    if (!view.link) continue;
    const parent = views.get(view.node.parent.id);
    if (!parent) { view.link.setAttribute("d", ""); continue; }
    const x1 = parent.x + (parent.node.type === "root" ? 92 : parent.node.w), y1 = parent.y;
    const x2 = view.x - 2, y2 = view.y, mx = (x1 + x2) / 2;
    view.link.setAttribute("d", `M${x1.toFixed(1)},${y1.toFixed(1)} C${mx.toFixed(1)},${y1.toFixed(1)} ${mx.toFixed(1)},${y2.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`);
    view.link.style.opacity = Math.min(view.o, parent.o).toFixed(3);
  }
  for (const band of bands.values()) {
    const kids = band.kids.map(id => views.get(id)).filter(Boolean);
    if (!kids.length) continue;
    const top = Math.min(...kids.map(v => v.y)), bottom = Math.max(...kids.map(v => v.y));
    const half = G.h.point / 2 + 1;
    band.rect.setAttribute("x", (kids[0].x - 12).toFixed(1));
    band.rect.setAttribute("y", (top - half).toFixed(1));
    band.rect.setAttribute("width", band.width.toFixed(1));
    band.rect.setAttribute("height", (bottom - top + half * 2).toFixed(1));
    band.rect.style.opacity = Math.min(...kids.map(v => v.o)).toFixed(3);
  }
  for (const arc of arcs) {
    const a = views.get(arc.a.id), b = views.get(arc.b.id);
    if (!a || !b) continue;
    const ax = a.x + arc.a.reach, bx = b.x + arc.b.reach + (arc.type === "prerequisite" ? 3 : 0);
    const cx = (arc.gx - (ax + bx) / 8) / .75;
    const d = `M${ax.toFixed(1)},${a.y.toFixed(1)} C${cx.toFixed(1)},${a.y.toFixed(1)} ${cx.toFixed(1)},${b.y.toFixed(1)} ${bx.toFixed(1)},${b.y.toFixed(1)}`;
    arc.line.setAttribute("d", d);
    arc.hit.setAttribute("d", d);
  }
  if (camTween) busy = stepCamera(now) || busy;
  if (busy) kick();
}

// ---------- 高亮 ----------
// 选中一个知识点时：它、它往上的枝条（从属）、同一小节的兄弟（并列）、有关系的知识点都亮着，其余淡下去。
function focusOf(kp) {
  const p = pointNode(kp);
  if (!p) return null;
  const path = new Set(ancestors(p).map(n => n.id));
  const sib = new Set(p.parent.kids.filter(k => k !== p).map(k => k.id));
  const near = new Set();
  for (const r of model.relationsOf.get(kp) || []) {
    if (!relationOn[r.type]) continue;
    const other = representative(r.source === kp ? r.target : r.source);
    if (other) near.add(other.id);
  }
  return {p, path, sib, near};
}
function decorate() {
  const focus = selected ? focusOf(selected) : null;
  for (const [id, view] of views) {
    const c = view.g.classList;
    const isSel = !!focus && id === focus.p.id;
    c.toggle("sel", isSel);
    c.toggle("path", !!focus && focus.path.has(id));
    c.toggle("sib", !!focus && focus.sib.has(id));
    c.toggle("near", !!focus && focus.near.has(id));
    let dim = !!focus && !isSel && !focus.path.has(id) && !focus.sib.has(id) && !focus.near.has(id);
    c.toggle("dim", dim);
    if (view.link) {
      const onPath = !!focus && (isSel || focus.path.has(id));
      view.link.classList.toggle("path", onPath);
      view.link.classList.toggle("dim", !!focus && !onPath && !focus.sib.has(id));
    }
  }
  for (const [id, band] of bands) {
    band.rect.classList.toggle("hl", !!focus && focus.p.parent.id === id);
    band.rect.classList.toggle("dim", !!focus && focus.p.parent.id !== id);
  }
  const rep = focus ? focus.p.id : null;
  for (const arc of arcs) {
    const touch = !!rep && (arc.a.id === rep || arc.b.id === rep);
    arc.g.classList.toggle("hl", touch);
    arc.g.classList.toggle("dim", !!focus && !touch);
  }
}
function pulse(ids) {
  for (const id of ids) {
    const g = views.get(id)?.g;
    if (!g) continue;
    g.classList.remove("pulse");
    void g.getBoundingClientRect();
    g.classList.add("pulse");
    setTimeout(() => g.classList.remove("pulse"), 3200);
  }
}

// ---------- 镜头 ----------
const scene = $("scene"), tree = $("tree");
const cam = {x: 0, y: 0, z: 1};
let camTween = null;
const Z_MIN = .28, Z_MAX = 2.6;
function applyCamera() {
  world.setAttribute("transform", `translate(${cam.x.toFixed(1)},${cam.y.toFixed(1)}) scale(${cam.z.toFixed(4)})`);
}
// 画布上被按钮、图例、详情挡住的边。
function safe() {
  const W = tree.clientWidth, H = tree.clientHeight;
  const pad = {l: 18, t: narrow() ? 62 : 70, r: 18, b: narrow() ? 150 : 104};
  const panel = $("panel");
  if (!panel.hidden) {
    const box = panel.getBoundingClientRect(), host = scene.getBoundingClientRect();
    if (narrow()) pad.b = Math.max(pad.b, host.bottom - box.top + 12);
    else pad.r = Math.max(pad.r, host.right - box.left + 16);
  }
  return {W, H, ...pad};
}
function bounds(list) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const n of list) {
    x0 = Math.min(x0, n.tx); x1 = Math.max(x1, n.tx + (n.type === "root" ? 92 : n.reach || n.w));
    y0 = Math.min(y0, n.ty - G.h[n.type] / 2); y1 = Math.max(y1, n.ty + G.h[n.type] / 2);
  }
  return {x0, y0, x1, y1};
}
function withArcs(box) {
  for (const arc of arcs) {
    const lo = Math.min(arc.a.ty, arc.b.ty), hi = Math.max(arc.a.ty, arc.b.ty);
    if (hi >= box.y0 && lo <= box.y1) box.x1 = Math.max(box.x1, arc.gx + 6);
  }
  return box;
}
// 把一块区域放进可见范围。太大放不下时不缩得太小，而是从左上角开始看。
function fitTarget(box, zMax = 1.15, zFloor = narrow() ? .5 : .6) {
  const s = safe();
  const bw = box.x1 - box.x0, bh = box.y1 - box.y0;
  const aw = s.W - s.l - s.r, ah = s.H - s.t - s.b;
  let z = Math.min(aw / bw, ah / bh, zMax);
  const target = {z: Math.max(z, zFloor)};
  target.x = bw * target.z <= aw ? s.l + (aw - bw * target.z) / 2 - box.x0 * target.z : s.l - box.x0 * target.z;
  target.y = bh * target.z <= ah ? s.t + (ah - bh * target.z) / 2 - box.y0 * target.z : s.t - box.y0 * target.z;
  return target;
}
// 只挪不缩：区域已经在视野里就不动，不然平移最少的距离把它请进来。
function panTarget(box) {
  const s = safe(), z = cam.z;
  let x = cam.x, y = cam.y;
  const left = box.x0 * z + x, right = box.x1 * z + x, top = box.y0 * z + y, bottom = box.y1 * z + y;
  if (right > s.W - s.r) x -= right - (s.W - s.r);
  if (left + (x - cam.x) < s.l) x += s.l - (left + (x - cam.x));
  if (bottom > s.H - s.b) y -= bottom - (s.H - s.b);
  if (top + (y - cam.y) < s.t) y += s.t - (top + (y - cam.y));
  return {x, y, z};
}
function flyTo(target, dur = 700) {
  if (still()) dur = 0;
  camTween = {from: {...cam}, to: target, t0: performance.now(), dur};
  kick();
}
function stepCamera(now) {
  const k = camTween.dur ? ease((now - camTween.t0) / camTween.dur) : 1;
  const {from, to} = camTween;
  // 缩放按对数插值，放大缩小时速度均匀。
  const z = Math.exp(lerp(Math.log(from.z), Math.log(to.z), k));
  const u = Math.abs(to.z - from.z) < 1e-6 ? k : (z - from.z) / (to.z - from.z);
  cam.x = lerp(from.x, to.x, u);
  cam.y = lerp(from.y, to.y, u);
  cam.z = z;
  applyCamera();
  if (k >= 1) { camTween = null; return false; }
  return true;
}
function stopCamera() { camTween = null; }
function zoomAt(factor, sx, sy) {
  stopCamera();
  const z = clamp(cam.z * factor, Z_MIN, Z_MAX);
  cam.x = sx - (sx - cam.x) * z / cam.z;
  cam.y = sy - (sy - cam.y) * z / cam.z;
  cam.z = z;
  applyCamera();
}
function fitAll() { flyTo(fitTarget(withArcs(bounds(rows)))); }
function subtree(node) {
  const list = [];
  const walk = n => { if (views.has(n.id) && !views.get(n.id).dead) list.push(n); for (const k of shownKids(n)) walk(k); };
  walk(node);
  return list;
}

// ---------- 展开、收起、选中 ----------
function openPath(node) { for (const a of ancestors(node)) open.add(a.id); }
function setDepth(d) {
  depth = d;
  open.clear();
  open.add("root");
  const walk = (n, level) => {
    if (level < d && n.type !== "point") { open.add(n.id); for (const k of n.kids) walk(k, level + 1); }
  };
  for (const s of model.root.kids) walk(s, 0);
  if (selected) { const p = pointNode(selected); if (p) openPath(p); }
  markDepth();
}
function markDepth() {
  for (const b of $("depth").querySelectorAll("button")) b.setAttribute("aria-pressed", String(+b.dataset.depth === depth));
}
function toggle(node) {
  if (node.type === "root") { fitAll(); return; }
  if (open.has(node.id)) {
    open.delete(node.id);
    if (selected && ancestors(pointNode(selected) || node).includes(node)) closePanel(false);
    depth = 0;
    markDepth();
    sync();
    return;
  }
  open.add(node.id);
  depth = 0;
  markDepth();
  sync();
  // 连同它的上一级一起请进视野，展开后还看得出它挂在哪。
  const list = [node.parent, ...subtree(node)].filter(n => n && n.type !== "root");
  const box = withArcs(bounds(list));
  const s = safe();
  // 展开后放得下就平移进来，放不下就把展开的这一块顶到上边。
  if ((box.y1 - box.y0) * cam.z > s.H - s.t - s.b) box.y1 = box.y0 + (s.H - s.t - s.b) / cam.z;
  flyTo(panTarget(box), 650);
}
function select(kp, {fly = true} = {}) {
  const p = pointNode(kp);
  if (!p) return;
  selected = kp;
  openPath(p);
  // 有关系的知识点也展开出来，关系线才能连到具体的那一个。
  for (const r of model.relationsOf.get(kp) || []) {
    const other = pointNode(r.source === kp ? r.target : r.source);
    if (other && relationOn[r.type]) openPath(other);
  }
  depth = 0;
  markDepth();
  showPanel(p);
  sync();
  if (fly) {
    const f = focusOf(kp);
    const list = [p, ...p.parent.kids, ...[...f.near].map(id => model.byId.get(id))].filter(n => n && views.has(n.id));
    const box = bounds(list);
    for (const arc of arcs) if (arc.a.id === p.id || arc.b.id === p.id) box.x1 = Math.max(box.x1, arc.gx + 6);
    const target = fitTarget(box, Math.max(cam.z, .95), .55);
    // 关系很远时（跨单元），不强行缩小到全装下，保证选中的这一行在视野里。
    const s = safe();
    if (target.z < .7) {
      target.z = Math.max(cam.z, .8);
      target.x = s.l + 40 - (p.parent.tx - 60) * target.z;
      target.y = s.t + (s.H - s.t - s.b) / 2 - p.ty * target.z;
    }
    flyTo(target, 760);
  }
  setTimeout(() => views.get(p.id)?.g.focus({preventScroll: true}), 30);
}
function closePanel(redraw = true) {
  selected = null;
  $("panel").hidden = true;
  if (redraw) decorate();
}

// ---------- 详情 ----------
const RELICON = {
  need: '<svg viewBox="0 0 18 13"><path d="M2,6.5 H12" stroke="#2f6f58" stroke-width="1.6" fill="none"/><path d="M11,2.5 L17,6.5 L11,10.5Z" fill="#2f6f58"/></svg>',
  next: '<svg viewBox="0 0 18 13"><circle cx="3" cy="6.5" r="2.4" fill="#2f6f58"/><path d="M5,6.5 H12" stroke="#2f6f58" stroke-width="1.6" fill="none"/><path d="M11,2.5 L17,6.5 L11,10.5Z" fill="#2f6f58"/></svg>',
  rel: '<svg viewBox="0 0 18 13"><path d="M1,6.5 H17" stroke="#b9853a" stroke-width="1.6" stroke-dasharray="3.5 3" fill="none"/></svg>',
  sib: '<svg viewBox="0 0 18 13"><rect x="1" y="1.5" width="16" height="10" rx="4" fill="#2f9d6a22"/><circle cx="6" cy="6.5" r="2" fill="#5cb84a"/><circle cx="12" cy="6.5" r="2" fill="#5cb84a"/></svg>',
};
function relRow(box, kp, icon, note) {
  const learned = pointNode(kp);
  const row = learned ? el("button", null, box, "rel") : el("div", null, box, "rel unlearned");
  if (learned) {
    row.type = "button";
    row.onclick = () => select(kp);
  }
  row.insertAdjacentHTML("afterbegin", RELICON[icon]);
  el("span", model.titleOf(kp), row);
  const w = model.where.get(kp);
  const place = w ? (w.unit === model.where.get(selected)?.unit ? w.group.title : `${w.unit.title} · ${w.group.title}`) : "";
  // 题库统一标的「先修内容」这类泛泛的说明不重复显示。
  if (/题库|表标注/.test(note || "")) note = "";
  el("small", [note, place].filter(Boolean).join(" · "), row);
}
function section(body, title, iconKey, count) {
  const h = el("h3", null, body);
  if (iconKey) h.insertAdjacentHTML("afterbegin", RELICON[iconKey].replace('viewBox="0 0 18 13"', 'viewBox="0 0 18 13" width="18"'));
  el("span", title, h);
  if (count != null) el("em", count, h);
  return el("div", null, body);
}
function showPanel(p) {
  const body = $("panel-body");
  body.replaceChildren();
  const d = p.data, w = model.where.get(p.kp);
  const crumb = el("div", null, body, "crumb");
  [SUBJECTS[p.subject]?.name || p.subject, w.unit.title + (w.unit.theme ? " · " + w.unit.theme : ""), w.group.title].forEach((part, i) => {
    if (i) el("i", "›", crumb);
    el("span", part, crumb);
  });
  el("h2", p.title, body);
  // 从属与并列，用一句话说清楚它在哪。
  const peers = w.group.members.length - 1;
  const where = el("p", null, body, "summary");
  where.textContent = `从属于「${w.unit.title}${w.unit.theme ? " · " + w.unit.theme : ""}」里的「${w.group.title}」` +
    (peers ? `，和同一小节的 ${peers} 个知识点并列。` : "。") + (KINDS[d.kind] ? ` 类型：${KINDS[d.kind]}。` : "");

  const rels = model.relationsOf.get(p.kp) || [];
  const need = rels.filter(r => r.type === "prerequisite" && r.target === p.kp);
  const next = rels.filter(r => r.type === "prerequisite" && r.source === p.kp);
  const related = rels.filter(r => r.type === "related");
  const earlier = model.outline.earlier?.[p.kp] || [];
  if (need.length || earlier.length) {
    const box = section(body, "要先学会", "need", need.length + earlier.length);
    for (const r of need) relRow(box, r.source, "need", r.note);
    if (earlier.length) {
      const chips = el("div", null, box, "chips");
      chips.style.margin = "6px 10px 0";
      for (const e of earlier) el("span", e, chips);
    }
  }
  if (next.length) {
    const box = section(body, "学会后接着学", "next", next.length);
    for (const r of next) relRow(box, r.target, "next", r.note);
  }
  if (related.length) {
    const box = section(body, "相关", "rel", related.length);
    for (const r of related) relRow(box, r.source === p.kp ? r.target : r.source, "rel", r.note);
  }
  if (peers) {
    const box = section(body, "同一小节并列", "sib", peers);
    for (const kp of w.group.members) if (kp !== p.kp) relRow(box, kp, "sib", "");
  }
  if (!need.length && !next.length && !related.length && !earlier.length) {
    el("p", "这个知识点和别的知识点之间还没有标出先后或相关关系。", body, "summary");
  }
  $("panel").hidden = false;
  body.scrollTop = 0;
}

// ---------- 提示 ----------
function showTip(event, html) {
  tip.innerHTML = html;
  tip.hidden = false;
  moveTip(event);
}
function moveTip(event) {
  const host = scene.getBoundingClientRect();
  const x = event.clientX - host.left, y = event.clientY - host.top;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = clamp(x + 16, 8, host.width - w - 8) + "px";
  tip.style.top = (y + h + 24 > host.height ? y - h - 14 : y + 18) + "px";
}
function hideTip() { tip.hidden = true; }
function nodeTip(node) {
  const head = node.title + (node.theme ? " · " + node.theme : "");
  return `<b>${escapeHtml(head)}</b>共 ${node.total} 个知识点`;
}

// ---------- 搜索 ----------
const dialog = $("search"), query = $("query"), matches = $("matches");
function searchItems() {
  const items = [];
  for (const s of model.root.kids) for (const u of s.kids) {
    items.push({kind: "unit", node: u, title: u.title + (u.theme ? " · " + u.theme : ""), sub: s.title});
    for (const g of u.kids) {
      items.push({kind: "group", node: g, title: g.title, sub: `${s.title} · ${u.title}`});
      for (const kp of g.members) items.push({kind: "point", kp, title: model.titleOf(kp), sub: `${s.title} · ${u.title} · ${g.title}`});
    }
  }
  return items;
}
function renderMatches() {
  const q = query.value.trim().toLowerCase();
  matches.replaceChildren();
  if (!q || !model) { el("p", "输入课文、单元或知识点的名字", matches); return; }
  const found = searchItems().filter(item => item.title.toLowerCase().includes(q) || item.sub.toLowerCase().includes(q)).slice(0, 40);
  if (!found.length) { el("p", "没有找到", matches); return; }
  for (const item of found) {
    const b = el("button", null, matches);
    b.type = "button";
    el("span", item.title, b);
    el("small", (item.kind === "unit" ? "单元 · " : item.kind === "group" ? "小节 · " : "") + item.sub, b);
    b.onclick = () => { dialog.close(); goTo(item); };
  }
}
function goTo(item) {
  if (item.kind === "point" && pointNode(item.kp)) { select(item.kp); return; }
  const node = item.kind === "point" ? model.where.get(item.kp).group : item.node;
  const target = shown(node) ? node : node.parent;
  openPath(target);
  if (target.type !== "point") open.add(target.id);
  depth = 0;
  markDepth();
  sync();
  const box = withArcs(bounds(subtree(target)));
  flyTo(fitTarget(box, Math.max(cam.z, 1), .55));
  setTimeout(() => pulse([target.id]), 400);
}

function intro() {
  open.clear();
  open.add("root");
  sync({animate: false});
  setDepth(1);
  rows = layout();
  const target = fitTarget(withArcs(bounds(rows)));
  // 镜头先就位，再让枝条长出来。
  Object.assign(cam, target);
  applyCamera();
  sync({stagger: true, dur: 640});
  syncArcs();
}

// ---------- 输入 ----------
const pointers = new Map();
let drag = null, moved = false;
tree.addEventListener("pointerdown", event => {
  pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
  moved = false;
  stopCamera();
  if (pointers.size === 1) drag = {x: event.clientX, y: event.clientY, cx: cam.x, cy: cam.y};
  else if (pointers.size === 2) {
    const [a, b] = [...pointers.values()];
    drag = {pinch: Math.hypot(a.x - b.x, a.y - b.y), z: cam.z};
  }
});
tree.addEventListener("pointermove", event => {
  if (!pointers.has(event.pointerId)) return;
  pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
  if (!drag) return;
  if (pointers.size >= 2 && drag.pinch) {
    const [a, b] = [...pointers.values()];
    const host = tree.getBoundingClientRect();
    zoomAt(drag.z * Math.hypot(a.x - b.x, a.y - b.y) / drag.pinch / cam.z, (a.x + b.x) / 2 - host.left, (a.y + b.y) / 2 - host.top);
    moved = true;
    return;
  }
  const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
  if (!moved && Math.hypot(dx, dy) < 5) return;
  if (!moved) { moved = true; tree.setPointerCapture(event.pointerId); tree.classList.add("dragging"); hideTip(); }
  cam.x = drag.cx + dx;
  cam.y = drag.cy + dy;
  applyCamera();
});
const endPointer = event => {
  pointers.delete(event.pointerId);
  if (!pointers.size) { drag = null; tree.classList.remove("dragging"); }
  else if (pointers.size === 1) { const [p] = pointers.values(); drag = {x: p.x, y: p.y, cx: cam.x, cy: cam.y}; }
};
tree.addEventListener("pointerup", endPointer);
tree.addEventListener("pointercancel", endPointer);
// 滚轮平移（树是竖长的），按住 Ctrl 或触控板双指捏合时缩放。
tree.addEventListener("wheel", event => {
  event.preventDefault();
  hideTip();
  const host = tree.getBoundingClientRect();
  if (event.ctrlKey || event.metaKey) {
    zoomAt(Math.exp(-event.deltaY * .0024), event.clientX - host.left, event.clientY - host.top);
  } else {
    stopCamera();
    const unit = event.deltaMode === 1 ? 32 : 1;
    cam.x -= (event.shiftKey ? event.deltaY : event.deltaX) * unit;
    cam.y -= (event.shiftKey ? 0 : event.deltaY) * unit;
    applyCamera();
  }
}, {passive: false});
function activate(node) {
  if (node.type === "point") { if (selected === node.kp) closePanel(); else select(node.kp); }
  else toggle(node);
}
tree.addEventListener("click", event => {
  if (moved) { moved = false; return; }
  const g = event.target.closest(".node");
  if (g) { const view = views.get(g.dataset.id); if (view && !view.dead) activate(view.node); return; }
  if (!event.target.closest(".arc") && selected) closePanel();
});
tree.addEventListener("keydown", event => {
  const g = event.target.closest?.(".node");
  if (g && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    const view = views.get(g.dataset.id);
    if (view) activate(view.node);
  }
});
tree.addEventListener("pointerover", event => {
  if (drag && moved) return;
  const g = event.target.closest(".node");
  const node = g && views.get(g.dataset.id)?.node;
  if (node && node.type !== "point" && node.type !== "root") showTip(event, nodeTip(node));
  else if (node && node.type === "point" && node.label !== node.title) showTip(event, `<b>${escapeHtml(node.title)}</b>`);
});
tree.addEventListener("pointermove", event => { if (!tip.hidden && event.target.closest(".node")) moveTip(event); });
tree.addEventListener("pointerout", event => { if (event.target.closest(".node")) hideTip(); });

$("depth").addEventListener("click", event => {
  const b = event.target.closest("button");
  if (!b || !model) return;
  setDepth(+b.dataset.depth);
  sync();
  fitAll();
});
for (const b of $("relations").querySelectorAll("button[data-relation]")) {
  b.onclick = () => {
    const type = b.dataset.relation;
    relationOn[type] = !relationOn[type];
    b.setAttribute("aria-pressed", String(relationOn[type]));
    if (model) { syncArcs(); decorate(); kick(); }
  };
}
$("panel-close").onclick = () => closePanel();
$("find").onclick = () => { if (!model) return; dialog.showModal(); query.select(); renderMatches(); };
query.oninput = renderMatches;
const centre = () => [tree.clientWidth / 2, tree.clientHeight / 2];
$("plus").onclick = () => zoomAt(1.25, ...centre());
$("minus").onclick = () => zoomAt(.8, ...centre());
$("reset").onclick = () => { if (model) fitAll(); };
document.addEventListener("keydown", event => {
  if (dialog.open || event.target.closest?.("input")) return;
  if (event.key === "Escape" && selected) closePanel();
  else if (event.key === "/" ) { event.preventDefault(); $("find").click(); }
  else if (event.key === "+" || event.key === "=") $("plus").click();
  else if (event.key === "-") $("minus").click();
  else if (event.key === "0") $("reset").click();
});

// 年级学期：知识树一次只画一册，g3s = 三年级上册，g6x = 六年级下册。
let book = /^g[1-6][sx]$/.test(window.XiaobanBook?.stored() || "") ? XiaobanBook.stored() : "";
let bookMounted = false;
const outlinePath = () => "/outline" + (book ? "?book=" + encodeURIComponent(book) : "");

// 目录独立于学生与答题记录。
async function load() {
  status("正在读取课程目录…");
  try {
    let outline = await api(outlinePath());
    if (!bookMounted && window.XiaobanBook && outline.books?.length) {
      bookMounted = true;
      const chosen = XiaobanBook.pick(outline.books, book);
      XiaobanBook.mount($("books"), outline.books, chosen, id => {
        book = id;
        if (selected) closePanel();
        load();
      });
      if (chosen !== book) {
        book = chosen;
        outline = await api(outlinePath());
      }
    }
    const nodes = Object.entries(outline.titles).map(([kp_id,label]) =>
      ({kp_id,label,node_type:"knowledge"}));
    model = buildModel({outline,nodes,edges:[]});
    countUp(model.root);
    intro();
    status("");
  } catch (error) {
    status(errorMessage(error));
  }
}
window.addEventListener("resize", () => {
  if (model) { sync({animate:false}); fitAll(); }
});
markDepth();
applyCamera();
load();
