"use strict";

const $ = id => document.getElementById(id);
const subjects = {chinese: "语文", math: "数学", english: "英语"};
const kinds = {concept: "概念", fact: "事实", pronunciation: "认读发音", skill: "技能", application: "理解应用"};
const levels = {weak: "薄弱", consolidating: "巩固中", proficient: "熟练", high: "掌握较好"};
const colors = {weak: "#c89e79", consolidating: "#93b5a7", proficient: "#b1d9be", high: "#f5f2e6"};
const relations = {related: "相关", part_of: "组成", prerequisite: "先修"};
const filterKeys = ["subject", "kind", "level"];
const dateFormat = new Intl.DateTimeFormat("zh-CN", {month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"});
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
let cameraFrame = 0;

const subjectColors = {chinese: "#7ed9b0", math: "#6eb4e8", english: "#e0b56a"};
const subjectNebula = {chinese: "#1d4a3c", math: "#1a3558", english: "#4a3218"};
let yaw = -.16, pitch = .22;
let personalGraph = null;
let activeStudent = "";
let space = [], extent = 1, orbits = new Map();
const canvas = $("canvas");
const ctx = canvas.getContext("2d");
const pointers = new Map();
let graphRequest, detailRequest, graph = null, selected = null;
let layout = new Map(), gesture;
let view = {x: 0, y: 0, scale: 1}, size = {width: 1, height: 1};
let narrowMap = false;
let scopeLoading = false;
// Semantic zoom: galaxy cores → planets → satellites.
const expandedCategories = new Set();
const EXPAND_LEAF_CAP = 18;
const LOD_LABELS = {galaxy: "星系", constellation: "行星", detail: "卫星"};
let lastLod = "";
let lodFade = 1, lodFadeFrame = 0;
let inertiaFrame = 0, velocity = {x: 0, y: 0};
let lastTapAt = 0, lastTapPoint = null, holdTimer = 0;
let pulseT = 0, pulseFrame = 0;

function haptic(ms = 12) {
  try { navigator.vibrate?.(ms); } catch {}
}

function bumpLodFade() {
  if (reduceMotion.matches) {
    lodFade = 1;
    return;
  }
  cancelAnimationFrame(lodFadeFrame);
  lodFade = 0.18;
  const began = performance.now();
  function step(now) {
    lodFade = Math.min(1, 0.18 + (now - began) / 260);
    draw();
    if (lodFade < 1) lodFadeFrame = requestAnimationFrame(step);
  }
  lodFadeFrame = requestAnimationFrame(step);
}

function startPulse() {
  if (pulseFrame || reduceMotion.matches) return;
  const tick = now => {
    pulseT = now;
    if (!document.hidden && graph) draw();
    pulseFrame = requestAnimationFrame(tick);
  };
  pulseFrame = requestAnimationFrame(tick);
}

function stopInertia() {
  cancelAnimationFrame(inertiaFrame);
  inertiaFrame = 0;
  velocity = {x: 0, y: 0};
}

function fling(vx, vy) {
  stopInertia();
  if (reduceMotion.matches || Math.hypot(vx, vy) < 0.35) return;
  velocity = {x: vx, y: vy};
  const step = () => {
    view.x += velocity.x;
    view.y += velocity.y;
    velocity.x *= 0.92;
    velocity.y *= 0.92;
    syncLodFromCamera();
    draw();
    if (Math.hypot(velocity.x, velocity.y) < 0.08) {
      inertiaFrame = 0;
      return;
    }
    inertiaFrame = requestAnimationFrame(step);
  };
  inertiaFrame = requestAnimationFrame(step);
}

function el(tag, text, parent) {
  const item = document.createElement(tag);
  item.textContent = text;
  parent.append(item);
  return item;
}

function status(message) {
  $("status").textContent = message;
}

async function api(path, signal) {
  const response = await fetch("./api/knowledge/v1/local" + path, {
    cache: "no-store", redirect: "error", signal,
  });
  if (!response.ok) {
    const error = new Error("Request failed");
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function message(error) {
  switch (error.status) {
    case 401: return "暂时无法打开知识星图。";
    case 403: return "请在连接小伴的电脑上打开此页。";
    case 404: return "当前学生或知识点不可访问。";
    case 502:
    case 503: return "暂时读不到学习记录，请启动小伴后再试。";
    default: return "暂时看不到学习记录，请稍后再试。";
  }
}

// 年级学期：星图、今日复习都只看这一册。g3s = 三年级上册，g6x = 六年级下册。
let book = /^g[1-6][sx]$/.test(window.XiaobanBook?.stored() || "") ? XiaobanBook.stored() : "";
let bookMounted = false;
const bookQuery = () => book ? "?book=" + encodeURIComponent(book) : "";
function mountBooks(books) {
  if (bookMounted || !window.XiaobanBook || !books?.length) return false;
  bookMounted = true;
  const chosen = XiaobanBook.pick(books, book);
  XiaobanBook.mount($("books"), books, chosen, id => {
    book = id;
    clearMemory();
    loadGraph({reset: true});
  });
  if (chosen === book) return false;
  book = chosen;
  return true;
}

let memory = new Map(), memoryUpdated = 0;
function clearMemory() {
  memory.clear();
  memoryUpdated = 0;
  $("daily").hidden = true;
  $("daily").open = false;
  $("daily-body").replaceChildren();
}
async function loadMemory(student, signal) {
  try {
    const data = await api(pathForStudent()+"/memory"+bookQuery(),signal);
    if (signal.aborted || student!==activeStudent || data.student_id!==student) return;
    memory = new Map(data.items.map(row=>[row.kp_id,row]));
    memoryUpdated = Date.now();
    const body = $("daily-body");
    const scroll = body.scrollTop;
    body.replaceChildren();
    $("daily").hidden = false;
    $("daily-count").textContent = "今日复习 · "+data.due_count+" 个到期";
    el("h2",data.queue.length ? "这一轮练 "+data.queue.length+" 道题" : "暂时没有到期任务",body);
    el("p", data.items.length ? "对小伴说「开始今日复习」。琥珀色光圈标出到期知识点，优先换题练习。" : "先选一课练习。有了正式答题记录，小伴就会安排复习。",body);
    const last={good:"独立答对",wrong:"答错",assisted:"提示后完成",partial:"部分答对"};
    for (const row of data.items.slice(0,8)) {
      const line=el("section","",body);
      el(row.ready?"strong":"b",row.subject+" · "+row.title,line);
      el("small",(row.ready?"已到期":dateFormat.format(new Date(row.due)))+" · 上次"+(last[row.last]||"已练习")+" · "+row.qid,line);
    }
    if(data.items.length>8) el("small","按复习时间显示前 8 个知识点。",body);
    if(data.history.length) el("h3","最近完成的复习",body);
    for(const item of data.history) {
      const line=el("section",dateFormat.format(new Date(item.at)),body);
      el("small","独立答对 "+item.good+" · 提示后完成 "+item.assisted+" · 待巩固 "+item.review,line);
    }
    el("small","时间由 FSRS 根据练习记录估算。每轮最多 5 题。",body);
    body.scrollTop=scroll;
    draw();
  } catch(error) {
    if (!signal.aborted && student===activeStudent) {
      clearMemory();
      $("daily").hidden=false;
      $("daily-count").textContent="复习计划暂不可用";
    }
  }
}
$("daily").addEventListener("keydown",e=>{if(e.key==="Escape") $("daily").open=false;});
function clearGraph() {
  clearMemory();
  detailRequest?.abort();
  graph = null;
  personalGraph = null;
  selected = null;
  layout.clear();
  $("details").hidden = true;
  $("empty").hidden = true;
  draw();
}

function signout(text = "") {
  graphRequest?.abort();
  clearGraph();
  $("workspace").hidden = true;
  activeStudent = "";
  status(text);
}

function decorateCategories(data) {
  const leaves = new Map();
  for (const node of data.nodes) {
    if (node.node_type !== "knowledge" || !node.parent) continue;
    if (!leaves.has(node.parent)) leaves.set(node.parent, []);
    leaves.get(node.parent).push(node);
  }
  return {
    ...data,
    nodes: data.nodes.map(node => {
      if (node.node_type !== "category" || !node.parent) return node;
      const kids = leaves.get(node.id) || [];
      const practiced = kids.filter(item => !item.unpracticed && item.mastery_score != null);
      if (!practiced.length) {
        return {...node, leafCount: kids.length, aggregate: true, unpracticed: true};
      }
      const mastery = practiced.reduce((sum, item) => sum + item.mastery_score, 0) / practiced.length;
      const level = mastery < 50 ? "weak" : mastery < 75 ? "consolidating"
        : mastery < 90 ? "proficient" : "high";
      return {...node, leafCount: kids.length, mastery_score: mastery, level, aggregate: true};
    }),
  };
}

function lodTier(scale = view.scale) {
  if (scale < 0.42) return "galaxy";
  if (scale < 1.08) return "constellation";
  return "detail";
}

function displayLabel(node) {
  if (node.node_type === "category" && node.parent && node.leafCount) {
    const open = expandedCategories.has(node.id) || lodTier() === "detail";
    const shown = open && node.leafCount > EXPAND_LEAF_CAP
      ? `${EXPAND_LEAF_CAP}/${node.leafCount}`
      : String(node.leafCount);
    return node.label + " · " + shown;
  }
  if (node.node_type === "knowledge" && node.label.length > 12) {
    return node.label.slice(0, 11) + "…";
  }
  return node.label;
}

function updateLodBadge(tier = lodTier()) {
  const badge = $("lod-badge");
  if (badge) badge.textContent = LOD_LABELS[tier];
}

function leafPriority(node) {
  if (node.unpracticed) return 1;
  if (node.level === "weak") return 5;
  if (node.level === "consolidating") return 4;
  if (node.level === "proficient") return 3;
  return 2;
}

function pickExpandedLeaves(leaves, {forceAll = false} = {}) {
  if (forceAll || leaves.length <= EXPAND_LEAF_CAP) return leaves;
  return [...leaves].sort((a, b) => leafPriority(b) - leafPriority(a)
    || a.label.localeCompare(b.label, "zh")).slice(0, EXPAND_LEAF_CAP);
}

function toggleCategory(categoryId) {
  if (expandedCategories.has(categoryId)) {
    expandedCategories.delete(categoryId);
    status("");
  } else {
    expandedCategories.add(categoryId);
    const hubMeta = personalGraph?.nodes.find(node => node.id === categoryId);
    if (hubMeta?.leafCount > EXPAND_LEAF_CAP) {
      status(`${hubMeta.label} 较大，先展开薄弱优先的 ${EXPAND_LEAF_CAP} 项；搜索可看全部。`);
    } else {
      status("");
    }
  }
  applyFilters({reset: false});
  const hub = layout.get(categoryId);
  if (hub) {
    const scale = Math.min(2.1, Math.max(view.scale, 1.15));
    moveCamera({
      scale,
      x: size.width / 2 - hub.x * scale,
      y: size.height / 2 - hub.y * scale,
    }, 320);
  } else {
    fit(280);
  }
}

function toggleSubject(subjectId) {
  const groups = (personalGraph?.nodes || []).filter(
    node => node.node_type === "category" && node.parent === subjectId);
  const open = groups.some(node => expandedCategories.has(node.id));
  for (const node of groups) {
    if (open) expandedCategories.delete(node.id);
    else expandedCategories.add(node.id);
  }
  applyFilters({reset: false});
  fit(320);
}
function pathForStudent() {
  return "/students/" + encodeURIComponent(activeStudent);
}

async function loadGraph({reset = false, fromPoll = false} = {}) {

  graphRequest?.abort();
  if (!fromPoll) detailRequest?.abort();
  const request = graphRequest = new AbortController();
  const student = activeStudent;
  if (reset) {
    clearGraph();
  }
  scopeLoading = true;
  if (!fromPoll) status("正在读取学习记录…");
  try {
    const asked = book;
    const personal = student ? await api(pathForStudent() + "/graph" + bookQuery(), request.signal)
      : {student_id: "", nodes: [], edges: [], stats: {}};
    if (request.signal.aborted || student !== activeStudent || personal.student_id !== student) return;
    // 第一次读到可选的年级学期后，按本机记录或第一册重新读取，避免各册混在一张图里。
    if (mountBooks(personal.books) || asked !== book) {
      scopeLoading = false;
      return loadGraph({reset: true});
    }
    if (student && (!fromPoll || Date.now()-memoryUpdated>30000 ||
        personalGraph?.stats?.attempt_count !== personal.stats?.attempt_count ||
        personalGraph?.stats?.last_reviewed_at !== personal.stats?.last_reviewed_at)) {
      void loadMemory(student, request.signal);
    }
    if (fromPoll && personalGraph?.stats && personal.stats &&
        personalGraph.stats.attempt_count === personal.stats.attempt_count &&
        personalGraph.stats.last_reviewed_at === personal.stats.last_reviewed_at) {
      status("");
      return;
    }
    personalGraph = decorateCategories(personal);
    applyFilters({reset, fromPoll});
    status("");
  } catch (error) {
    if (request.signal.aborted) return;
    if ([401, 403].includes(error.status)) signout(message(error));
    else status(message(error));
  } finally {
    if (graphRequest === request) scopeLoading = false;
  }
}

function filterValue(key) {
  return $("filter-form").elements.namedItem(key).value;
}

function renderChoices(group, name, entries, initial = "") {
  const choices = $(group).querySelector(".choices");
  choices.replaceChildren();
  for (const [value, text] of entries) {
    const label = el("label", "", choices);
    const input = el("input", "", label);
    input.type = "radio";
    input.name = name;
    input.value = value;
    input.checked = value === initial;
    el("span", text, label);
  }
}

function categoryInView(nodeId) {
  const spot = layout.get(nodeId);
  if (!spot) return false;
  const sx = spot.x * view.scale + view.x;
  const sy = spot.y * view.scale + view.y;
  const margin = Math.min(size.width, size.height) * 0.16;
  return sx > margin && sy > margin && sx < size.width - margin && sy < size.height - margin;
}

function applyFilters({reset = true, fromPoll = false, lodOnly = false} = {}) {
  if (!personalGraph) return;
  const query = $("search").value.trim().toLowerCase();
  const [subject, kind, mastery] = filterKeys.map(filterValue);
  const drilling = Boolean(query || kind || mastery);
  const tier = drilling ? "detail" : lodTier();
  lastLod = tier;
  updateLodBadge(tier);
  const matched = [];
  for (const node of personalGraph.nodes) {
    if (node.node_type !== "knowledge") continue;
    const level = node.unpracticed ? "unpracticed" : node.level;
    if (mastery && mastery !== level) continue;
    if ((subject && subject !== node.subject) || (kind && kind !== node.kind)) continue;
    if (query && ![node.label, node.category, subjects[node.subject]].some(text => text?.toLowerCase().includes(query))) continue;
    matched.push(node);
  }
  // Semantic zoom: galaxy=subjects, constellation=+categories, detail=+leaves.
  const reveal = new Set(expandedCategories);
  if (tier === "detail" || drilling) {
    for (const node of matched) {
      if (drilling || categoryInView(node.parent)) reveal.add(node.parent);
    }
  }
  const visible = new Set();
  const matchedByParent = new Map();
  for (const node of matched) {
    visible.add("subject:" + node.subject);
    if (tier !== "galaxy") visible.add(node.parent);
    if (!matchedByParent.has(node.parent)) matchedByParent.set(node.parent, []);
    matchedByParent.get(node.parent).push(node);
  }
  for (const [parent, leaves] of matchedByParent) {
    if (!reveal.has(parent)) continue;
    for (const node of pickExpandedLeaves(leaves, {forceAll: drilling})) visible.add(node.id);
  }
  const previous = layout.get(selected)?.node;
  graph = {
    nodes: personalGraph.nodes.filter(node => visible.has(node.id)),
    edges: personalGraph.edges.filter(edge => visible.has(edge.source) && visible.has(edge.target)),
  };
  $("empty").hidden = matched.length > 0;
  $("empty-copy").textContent = personalGraph.nodes.length ? "没有符合条件的知识点" : "完成一次可判分的练习后，知识点会出现在这里";
  $("filters").querySelector("summary").textContent = query || filterKeys.some(key => filterValue(key)) ? "已筛选" : "筛选";
  arrange();
  if (reset) fit();
  const current = layout.get(selected)?.node;
  if (selected && !current) {
    detailRequest?.abort();
    selected = null;
    $("details").hidden = true;
  } else if (current && fromPoll && previous?.attempt_count !== current.attempt_count) {
    selectPoint(current);
  }
  draw();
}

function syncLodFromCamera() {
  const tier = lodTier();
  if (tier === lastLod) return;
  bumpLodFade();
  applyFilters({reset: false, lodOnly: true});
}

function focusWorld(x, y, scale, duration = 360) {
  moveCamera({
    scale,
    x: size.width / 2 - x * scale,
    y: size.height / 2 - y * scale,
  }, duration);
}

function diveInto(node, point) {
  haptic(10);
  if (!node) {
    zoom(1.55, point, 320);
    syncLodFromCamera();
    return;
  }
  const spot = layout.get(node.id);
  if (!spot) return;
  if (!node.parent) {
    expandedCategories.clear();
    for (const item of personalGraph?.nodes || []) {
      if (item.node_type === "category" && item.parent === node.id) expandedCategories.add(item.id);
    }
    applyFilters({reset: false});
    const next = layout.get(node.id) || spot;
    focusWorld(next.x, next.y, Math.max(1.15, view.scale), 380);
    return;
  }
  if (node.node_type === "category") {
    expandedCategories.add(node.id);
    applyFilters({reset: false});
    const next = layout.get(node.id) || spot;
    focusWorld(next.x, next.y, Math.max(1.35, view.scale), 380);
    return;
  }
  selectPoint(node);
  focusWorld(spot.x, spot.y, Math.max(1.55, view.scale), 320);
}

function jumpSubject(subject) {
  const node = personalGraph?.nodes.find(item => item.id === "subject:" + subject);
  if (!node) return;
  haptic(8);
  expandedCategories.clear();
  for (const item of personalGraph.nodes) {
    if (item.node_type === "category" && item.parent === node.id) expandedCategories.add(item.id);
  }
  applyFilters({reset: false});
  const spot = layout.get(node.id);
  if (spot) focusWorld(spot.x, spot.y, 1.25, 420);
}

function showSubjectDock(show) {
  const dock = $("subject-dock");
  if (!dock) return;
  dock.hidden = !show;
}

function dismissDetail() {
  detailRequest?.abort();
  selected = null;
  $("details").hidden = true;
  canvas.focus({preventScroll: true});
  draw();
}
$("dismiss").onclick = dismissDetail;
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && selected) dismissDetail();
});
canvas.addEventListener("keydown", event => {
  if (["+", "=", "-", "Home"].includes(event.key)) {
    event.preventDefault();
    if (event.key === "Home") resetView();
    else zoom(event.key === "-" ? .8 : 1.25, undefined, 260);
    return;
  }
  if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
  const nodes = graph?.nodes.filter(node => node.node_type === "knowledge") || [];
  if (!nodes.length) return;
  event.preventDefault();
  const index = nodes.findIndex(node => node.id === selected);
  selectPoint(nodes[(index + (event.key === "ArrowLeft" ? -1 : 1) + nodes.length) % nodes.length]);
});

async function selectPoint(node) {
  detailRequest?.abort();
  const request = detailRequest = new AbortController();
  const student = activeStudent;
  selected = node.id;
  $("details").hidden = false;
  $("detail").textContent = "正在读取详情…";
  draw();
  if (node.unpracticed) {
    const detail = $("detail");
    detail.replaceChildren();
    el("h2", node.label, detail);
    if (node.summary) el("p", node.summary, detail);
    el("p", [subjects[node.subject], node.category, kinds[node.kind]].filter(Boolean).join(" · "), detail);
    if (student) el("p", "尚未练习", detail);
    return;
  }
  try {
    const data = await api(pathForStudent() + "/points/" + encodeURIComponent(node.kp_id), request.signal);
    if (request.signal.aborted || data.student_id !== student || student !== activeStudent) return;
    const point = data.point, detail = $("detail");
    detail.replaceChildren();
    el("h2", point.label, detail).className = "k-fresh";
    if (point.summary) el("p", point.summary, detail);
    const info = el("dl", "", detail);
    for (const [label, value] of [
      ["分类", [subjects[point.subject], point.category, kinds[point.kind]].filter(Boolean).join(" · ")],
      ["估计掌握度", Math.round(point.mastery_score) + " / 100 · " + levels[point.level]],
      ["练习记录", (point.evidence_sufficient ? "已有记录" : "练习较少 · 初步判断") + " · " + point.attempt_count + " 次"],
      ["最近复习", dateFormat.format(new Date(point.last_reviewed_at))],
    ]) {
      el("dt", label, info);
      el("dd", value, info);
    }
    const card=memory.get(node.kp_id);
    if (card) {
      el("dt","下次复习",info);
      el("dd",(card.ready?"已到期 · ":"")+dateFormat.format(new Date(card.due)),info);
      el("dt","预计回忆率",info);
      el("dd",Math.round(card.recall*100)+"% · 模型估计",info);
    }
    const outcomes = {good:"独立答对", wrong:"答错", assisted:"提示后完成", partial:"部分答对"};
    for (const item of data.recent || []) {
      el("dt", outcomes[item.verdict] || "已记录", info);
      el("dd", dateFormat.format(new Date(item.at)) + " · " + item.qid, info);
    }
    if (data.related.length) el("p", "相关知识点 · " + data.related.map(r => r.label + "（" + relations[r.relation_type] + "）").join("、"), detail);
  } catch (error) {
    if (!request.signal.aborted) {
      if ([401, 403].includes(error.status)) signout(message(error));
      else $("detail").textContent = message(error);
    }
  }
}

function arrange() {
  const children = new Map();
  for (const node of graph.nodes) {
    const key = node.parent || "__root__";
    if (!children.has(key)) children.set(key, []);
    children.get(key).push(node);
  }
  space = [];
  orbits = new Map();
  const narrow = size.width < 640;
  const tier = lodTier();

  function add(node, x, y, z) {
    const leafWeight = Math.min(1, Math.sqrt((node.leafCount || 0) / 18));
    const radius = !node.parent
      ? (tier === "galaxy" ? 92 : 78)
      : node.node_type === "category"
      ? 11 + leafWeight * 3.5
      : 6.2;
    space.push({ node, x, y, z, radius });
  }

  const roots = children.get("__root__") || [];
  roots.forEach((root, sIdx) => {
    let cx = 0, cy = 0, cz = 0;
    if (roots.length === 2) {
      const offset = (sIdx - 0.5) * (narrow ? 520 : 640);
      cx = narrow ? 0 : offset;
      cy = narrow ? offset * 0.78 : 0;
    } else if (roots.length >= 3 && narrow) {
      cy = (sIdx - (roots.length - 1) / 2) * (tier === "galaxy" ? 420 : 520);
    } else if (roots.length >= 3) {
      const a = sIdx * (Math.PI * 2 / roots.length) - Math.PI / 2;
      const dist = tier === "galaxy" ? 500 : 660;
      cx = Math.cos(a) * dist;
      cy = Math.sin(a) * dist * 0.78;
      cz = Math.sin(a) * 48;
    }
    add(root, cx, cy, cz);

    const groups = children.get(root.id) || [];
    const openCount = groups.filter(group => (children.get(group.id) || []).length).length;
    groups.forEach((group, gIdx) => {
      const angle = gIdx * (2 * Math.PI / Math.max(1, groups.length)) - 0.45;
      const orbitR = (openCount ? 228 : 172) + Math.max(0, groups.length - 3) * 28;
      const gx = cx + orbitR * Math.cos(angle);
      const gy = cy + orbitR * 0.74 * Math.sin(angle);
      const gz = cz + 28 * Math.sin(angle);
      add(group, gx, gy, gz);

      const leaves = children.get(group.id) || [];
      const shellCount = leaves.length > 10 ? 2 : 1;
      const shells = [];
      for (let shell = 0; shell < shellCount; shell++) {
        const members = shellCount === 1 ? leaves : leaves.filter((_, i) => i % 2 === shell);
        if (!members.length) continue;
        const base = 96 + shell * 50 + Math.min(36, leaves.length * 1.2);
        const spec = {
          cx: gx, cy: gy, cz: gz,
          rx: base * (1.08 + shell * 0.06),
          ry: base * 0.52,
          yMul: 0.9,
          zMul: 0.5,
          yOff: shell * 8,
          phase: angle + 0.4 + shell * 0.35,
        };
        shells.push(spec);
        members.forEach((leaf, local) => {
          const theta = spec.phase + (local / members.length) * Math.PI * 2;
          add(
            leaf,
            gx + spec.rx * Math.cos(theta),
            gy + spec.ry * Math.sin(theta) * spec.yMul + spec.yOff,
            gz + spec.rx * Math.sin(theta) * spec.zMul
          );
        });
      }
      if (shells.length) orbits.set(group.id, shells);
    });
  });

  extent = Math.max(320, ...space.map(p => Math.hypot(p.x, p.y, p.z)));
  project();
}

function projectPoint(x, y, z) {
  const focal = extent * 2.7;
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const rx = x * cy + z * sy;
  const rz = z * cy - x * sy;
  const ry = y * cp - rz * sp;
  const depth = rz * cp + y * sp;
  const pScale = focal / Math.max(120, focal - depth);
  return { x: rx * pScale, y: ry * pScale, z: depth, pScale };
}

function project() {
  const projected = space.map(p => {
    const pr = projectPoint(p.x, p.y, p.z);
    return {
      node: p.node,
      rawX: p.x, rawY: p.y, rawZ: p.z,
      x: pr.x,
      y: pr.y,
      z: pr.z,
      pScale: pr.pScale,
      radius: p.radius * pr.pScale,
    };
  });
  projected.sort((a, b) => a.z - b.z);
  layout = new Map(projected.map(p => [p.node.id, p]));
}

function moveCamera(target, duration) {
  cancelAnimationFrame(cameraFrame);
  if (reduceMotion.matches || !duration) {
    view = target;
    syncLodFromCamera();
    draw();
    return;
  }
  const start = {...view};
  const began = performance.now();
  function step(now) {
    const progress = Math.min(1, (now - began) / duration);
    const t = 1 - (1 - progress) ** 3;
    view = {
      x: start.x + (target.x - start.x) * t,
      y: start.y + (target.y - start.y) * t,
      scale: start.scale + (target.scale - start.scale) * t,
    };
    syncLodFromCamera();
    draw();
    if (progress < 1) cameraFrame = requestAnimationFrame(step);
  }
  cameraFrame = requestAnimationFrame(step);
}

function fit(duration = 0) {
  if (!layout.size) return;
  const nodes = [...layout.values()];
  const left = Math.min(...nodes.map(n => n.x)) - 90, right = Math.max(...nodes.map(n => n.x)) + 90;
  const top = Math.min(...nodes.map(n => n.y)) - 60, bottom = Math.max(...nodes.map(n => n.y)) + 60;
  const availableHeight = Math.max(90, size.height - (narrowMap ? 168 : 120));
  const scale = Math.min(0.96, Math.max(0.5,
    Math.min((size.width - 72) / (right - left), availableHeight / (bottom - top))));
  moveCamera({scale, x: (size.width - (right + left) * scale) / 2, y: (size.height + (narrowMap ? 48 : 28) - (bottom + top) * scale) / 2}, duration);
}

function hexAlpha(hex, a) {
  const n = hex.replace("#", "");
  const r = parseInt(n.slice(0, 2), 16), g = parseInt(n.slice(2, 4), 16), b = parseInt(n.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}

function shade(hex, amount) {
  const n = hex.replace("#", "");
  const ch = [0, 2, 4].map(i => {
    const v = parseInt(n.slice(i, i + 2), 16);
    const next = amount >= 0 ? v + (255 - v) * amount : v * (1 + amount);
    return Math.max(0, Math.min(255, Math.round(next)));
  });
  return `#${ch.map(v => v.toString(16).padStart(2, "0")).join("")}`;
}

const sky = Array.from({length: 72}, (_, i) => ({
  u: ((i * 47 + 13) % 1000) / 1000,
  v: ((i * 83 + 29) % 1000) / 1000,
  s: i % 23 === 0 ? 1.45 : i % 6 === 0 ? 1 : 0.55,
  a: i % 23 === 0 ? 0.72 : 0.16 + (i % 5) * 0.05,
  warm: i % 11 === 0,
}));

function drawNebula(x, y, r, tint, deep) {
  const paint = (ox, oy, radius, color, alpha) => {
    const g = ctx.createRadialGradient(x + ox, y + oy, 0, x + ox, y + oy, radius);
    g.addColorStop(0, hexAlpha(color, alpha));
    g.addColorStop(0.42, hexAlpha(color, alpha * 0.35));
    g.addColorStop(1, hexAlpha(color, 0));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x + ox, y + oy, radius, 0, Math.PI * 2);
    ctx.fill();
  };
  ctx.save();
  paint(-r * 0.22, r * 0.08, r * 1.15, deep || tint, 0.22);
  paint(r * 0.18, -r * 0.06, r * 0.85, tint, 0.14);
  paint(0, 0, r, tint, 0.2);
  ctx.restore();
}

const planetKinds = ["earth", "mars", "jupiter", "saturn", "neptune", "mercury", "moon"];
const sprites = new Map();

function sprite(name) {
  let img = sprites.get(name);
  if (!img) {
    img = new Image();
    img.onload = () => { if (graph) draw(); };
    img.src = "./bodies/" + name + ".png";
    sprites.set(name, img);
  }
  return img.complete && img.naturalWidth ? img : null;
}

function pickPlanet(id) {
  let hash = 2166136261;
  for (let i = 0; i < id.length; i++) hash = Math.imul(hash ^ id.charCodeAt(i), 16777619);
  return planetKinds[(hash >>> 0) % planetKinds.length];
}

function paintDisc(img, x, y, r) {
  ctx.drawImage(img, x - r, y - r, r * 2, r * 2);
}

function drawGalaxyCore(x, y, r, tint, subject) {
  const deep = subjectNebula[subject] || "#1a2a28";
  drawNebula(x, y, r * 3.6, tint, deep);
  const halo = ctx.createRadialGradient(x, y, r * 0.2, x, y, r * 2.15);
  halo.addColorStop(0, hexAlpha(tint, 0.45));
  halo.addColorStop(0.35, hexAlpha(tint, 0.14));
  halo.addColorStop(1, hexAlpha(tint, 0));
  ctx.fillStyle = halo;
  ctx.beginPath();
  ctx.arc(x, y, r * 2.15, 0, Math.PI * 2);
  ctx.fill();
  const face = sprite("sun-" + (subject || "english"));
  if (face) {
    paintDisc(face, x, y, r);
    return;
  }
  const core = ctx.createRadialGradient(x - r * 0.28, y - r * 0.32, r * 0.04, x + r * 0.08, y + r * 0.1, r);
  core.addColorStop(0, shade(tint, 0.72));
  core.addColorStop(0.22, shade(tint, 0.28));
  core.addColorStop(0.7, tint);
  core.addColorStop(1, shade(deep, -0.35));
  ctx.fillStyle = core;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
}

function drawPlanet(x, y, r, tint, id) {
  const face = sprite(pickPlanet(id || tint));
  if (face) {
    paintDisc(face, x, y, r);
    return;
  }
  const body = ctx.createRadialGradient(x - r * 0.34, y - r * 0.38, r * 0.02, x + r * 0.1, y + r * 0.12, r);
  body.addColorStop(0, shade(tint, 0.62));
  body.addColorStop(0.38, tint);
  body.addColorStop(0.78, shade(tint, -0.28));
  body.addColorStop(1, shade(tint, -0.62));
  ctx.fillStyle = body;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
}

function strokeOrbit(spec, tint) {
  const steps = 72;
  ctx.beginPath();
  for (let i = 0; i <= steps; i++) {
    const theta = (i / steps) * Math.PI * 2;
    const p = projectPoint(
      spec.cx + spec.rx * Math.cos(theta),
      spec.cy + spec.ry * Math.sin(theta) * spec.yMul + spec.yOff,
      spec.cz + spec.rx * Math.sin(theta) * spec.zMul
    );
    if (i === 0) ctx.moveTo(p.x, p.y);
    else ctx.lineTo(p.x, p.y);
  }
  ctx.strokeStyle = tint;
  ctx.globalAlpha = 0.16 * lodFade;
  ctx.lineWidth = 0.8 / view.scale;
  ctx.stroke();
}

function drawSatellite(x, y, r, level, pulse) {
  const rr = Math.max(2.4 / view.scale, r * pulse);
  const face = sprite("sat-" + (level || "none"));
  if (face) {
    paintDisc(face, x, y, rr);
    return;
  }
  ctx.fillStyle = colors[level] || "#b7c4be";
  ctx.beginPath();
  ctx.arc(x, y, rr, 0, Math.PI * 2);
  ctx.fill();
}

function draw() {
  const dpr = window.devicePixelRatio || 1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, size.width, size.height);
  if (!graph?.nodes.length) return;
  for (const star of sky) {
    ctx.globalAlpha = star.a;
    ctx.fillStyle = star.warm ? "#f3ead2" : "#d5e4f2";
    ctx.beginPath();
    ctx.arc(star.u * size.width, star.v * size.height, star.s, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  ctx.save();
  ctx.translate(view.x, view.y);
  ctx.scale(view.scale, view.scale);

  const neighbors = new Set([selected]);
  const fade = lodFade;
  const tier = lodTier();
  const knowledgeIds = new Set(graph.nodes.filter(node => node.node_type === "knowledge").map(node => node.id));

  for (const [i, edge] of graph.edges.entries()) {
    const a = layout.get(edge.source), b = layout.get(edge.target);
    if (!a || !b) continue;
    const active = selected === edge.source || selected === edge.target;
    if (active) { neighbors.add(edge.source); neighbors.add(edge.target); }
    const structural = edge.relation_type === "display_group";
    const leafLink = knowledgeIds.has(edge.source) || knowledgeIds.has(edge.target);
    if (structural) {
      if (!leafLink || tier !== "detail") continue;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = subjectColors[a.node.subject] || "#9eb8aa";
      ctx.globalAlpha = (active ? 0.55 : 0.22) * fade;
      ctx.lineWidth = (active ? 1.2 : 0.7) / view.scale;
      ctx.stroke();
      continue;
    }
    if (!active) continue;
    ctx.setLineDash([5 / view.scale, 6 / view.scale]);
    const bend = (i % 2 ? 1 : -1) * (structural ? .06 : .16);
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.quadraticCurveTo((a.x + b.x) / 2 - (b.y - a.y) * bend,
      (a.y + b.y) / 2 + (b.x - a.x) * bend, b.x, b.y);
    const tint = subjectColors[a.node?.subject || b.node?.subject] || "#7aa896";
    ctx.strokeStyle = active ? "#d7ffe8" : structural ? tint : "#8eb8d4";
    ctx.globalAlpha = (active ? .5 : selected ? .08 : structural ? .16 : .28) * fade;
    ctx.lineWidth = (active ? 1.3 : 0.8) / view.scale;
    ctx.stroke();
    ctx.setLineDash([]);
  }

  for (const [id, shells] of orbits) {
    const hub = layout.get(id);
    if (!hub) continue;
    const tint = subjectColors[hub.node.subject] || "#9eb8aa";
    for (const spec of shells) strokeOrbit(spec, tint);
  }

  const labels = [];
  for (const {node, x, y, z, radius} of layout.values()) {
    const root = !node.parent, point = node.node_type === "knowledge", active = node.id === selected;
    const openHub = node.node_type === "category" && expandedCategories.has(node.id);
    const pulse = point && node.level === "high"
      ? 1 + 0.07 * Math.sin(pulseT / 420 + x * 0.01)
      : 1;
    const alpha = (selected && !neighbors.has(node.id) ? .26 : Math.min(1, .86 + z / extent * .16))
      * (root ? 1 : fade);
    ctx.globalAlpha = active ? 1 : alpha;
    const galaxy = tier === "galaxy";
    const r = Math.max(
      (root ? (galaxy ? 18 : 12) : point ? 2.8 : 7) / view.scale,
      radius * (root ? (galaxy ? 0.92 : 0.82) : point ? 0.8 : 0.78)
    );
    const subjectTint = subjectColors[node.subject] || "#a8dabf";
    const tint = point
      ? (colors[node.level] || subjectTint)
      : node.level === "weak" ? shade(subjectTint, -0.12) : subjectTint;

    if (root) drawGalaxyCore(x, y, r, tint, node.subject);
    else if (point) drawSatellite(x, y, r, node.unpracticed ? "none" : node.level, pulse);
    else drawPlanet(x, y, r, tint, node.id);

    if (point && memory.get(node.kp_id)?.ready) {
      ctx.save();
      ctx.strokeStyle="#ffc17b";ctx.lineWidth=1.6;
      ctx.beginPath();ctx.arc(x,y,r+4,0,Math.PI*2);ctx.stroke();
      ctx.restore();
    }
    // Keep the sky readable: satellites only label when focused / nearby / very close.
    const showLabel = root || (!point && !galaxy)
      || (point && (active || neighbors.has(node.id) || view.scale >= 1.85));
    if (showLabel) {
      labels.push({
        text: displayLabel(node), node,
        anchorX: x, anchorY: y + r + (root ? 16 : 11) / view.scale,
        alpha,
        size: root ? (galaxy ? 20 : 16) : point ? 11 : 13,
        priority: active ? 6 : root ? 5 : openHub ? 4.5 : neighbors.has(node.id) ? 4
          : !point ? 3.5 : node.level === "weak" ? 2.4 : node.unpracticed ? 1 : 2,
      });
    }
  }

  const placed = [];
  for (const label of labels.sort((a, b) => b.priority - a.priority)) {
    const {text, alpha, size: fontSize} = label;
    const cut = text.lastIndexOf(" · ");
    const name = cut < 0 ? text : text.slice(0, cut);
    const meta = cut < 0 ? "" : text.slice(cut + 3);
    ctx.font = (label.priority >= 5 ? "500 " : "400 ") + fontSize / view.scale + 'px "Microsoft YaHei",sans-serif';
    const nameW = ctx.measureText(name).width;
    ctx.font = "400 " + (fontSize * 0.78) / view.scale + 'px "Microsoft YaHei",sans-serif';
    const metaW = meta ? ctx.measureText(meta).width : 0;
    const gap = meta ? 6 / view.scale : 0;
    const width = nameW + gap + metaW;
    const h = (fontSize + 4) / view.scale;
    const textX = label.anchorX - width / 2;
    const y = label.anchorY;
    if (placed.some(box => textX < box.right && textX + width > box.left && Math.abs(box.y - y) < (h + box.h) / 2)) continue;
    placed.push({left: textX, right: textX + width, y, h});
    ctx.globalAlpha = alpha;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.lineWidth = 3 / view.scale;
    ctx.strokeStyle = "#05080c";
    ctx.font = (label.priority >= 5 ? "500 " : "400 ") + fontSize / view.scale + 'px "Microsoft YaHei",sans-serif';
    ctx.strokeText(name, textX, y);
    ctx.fillStyle = label.priority >= 5 ? "#f4f1e8" : "#d5ddd6";
    ctx.fillText(name, textX, y);
    if (meta) {
      ctx.font = "400 " + (fontSize * 0.78) / view.scale + 'px "Microsoft YaHei",sans-serif';
      ctx.globalAlpha = alpha * 0.55;
      ctx.strokeText(meta, textX + nameW + gap, y);
      ctx.fillStyle = "#9eb0a6";
      ctx.fillText(meta, textX + nameW + gap, y);
    }
  }
  ctx.restore();
}

function local(event) {
  const rect = canvas.getBoundingClientRect();
  return {x: event.clientX - rect.left, y: event.clientY - rect.top};
}
function zoom(factor, p = {x: size.width / 2, y: size.height / 2}, duration = 0) {
  const scale = Math.min(4, Math.max(.12, view.scale * factor));
  const ratio = scale / view.scale;
  moveCamera({scale, x: p.x - (p.x - view.x) * ratio, y: p.y - (p.y - view.y) * ratio}, duration);
}
function pinch() {
  const [a, b] = [...pointers.values()];
  return {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, distance: Math.hypot(a.x - b.x, a.y - b.y),
    angle: Math.atan2(b.y - a.y, b.x - a.x)};
}
canvas.addEventListener("contextmenu", event => event.preventDefault());
canvas.addEventListener("pointerdown", event => {
  if (!graph || ![0, 2].includes(event.button)) return;
  cancelAnimationFrame(cameraFrame);
  stopInertia();
  clearTimeout(holdTimer);
  const p = local(event);
  canvas.setPointerCapture(event.pointerId);
  pointers.set(event.pointerId, p);
  if (pointers.size > 1) {
    gesture = {pinch: pinch()};
    return;
  }
  const hit = [...layout.values()].reverse().find(n =>
    Math.hypot(n.x * view.scale + view.x - p.x, n.y * view.scale + view.y - p.y)
      < Math.max(16, (n.radius + (n.node.node_type === "knowledge" ? 5 : 8)) * view.scale));
  gesture = {hit, start: p, moved: false, held: false, vx: 0, vy: 0, lastAt: performance.now()};
  canvas.classList.add("dragging");
  holdTimer = setTimeout(() => {
    if (!gesture || gesture.moved || gesture.held || pointers.size !== 1) return;
    const node = gesture.hit?.node;
    if (!node) return;
    gesture.held = true;
    haptic(16);
    if (node.node_type === "knowledge") selectPoint(node);
    else diveInto(node, gesture.start);
  }, 460);
});
canvas.addEventListener("pointermove", event => {
  if (!gesture || !pointers.has(event.pointerId)) return;
  const old = pointers.get(event.pointerId), p = local(event);
  const now = performance.now();
  pointers.set(event.pointerId, p);
  if (pointers.size > 1) {
    clearTimeout(holdTimer);
    const next = pinch(), last = gesture.pinch;
    if (last.distance > 0) zoom(next.distance / last.distance, last);
    if (last.distance > 24 && next.distance > 24) {
      const turn = next.angle - last.angle;
      yaw += Math.atan2(Math.sin(turn), Math.cos(turn));
      project();
    }
    view.x += next.x - last.x; view.y += next.y - last.y;
    gesture.pinch = next;
  } else if (gesture.start) {
    gesture.moved ||= Math.hypot(p.x - gesture.start.x, p.y - gesture.start.y) > 4;
    if (!gesture.moved) return;
    clearTimeout(holdTimer);
    const dx = p.x - old.x, dy = p.y - old.y;
    const dt = Math.max(8, now - (gesture.lastAt || now));
    if (event.shiftKey || event.buttons === 2) {
      yaw += dx * .007;
      pitch = Math.max(-1.4, Math.min(1.4, pitch - dy * .007));
      project();
      gesture.vx = 0;
      gesture.vy = 0;
    } else {
      view.x += dx;
      view.y += dy;
      gesture.vx = dx * (16 / dt);
      gesture.vy = dy * (16 / dt);
    }
    gesture.lastAt = now;
  }
  syncLodFromCamera();
  draw();
});
function end(event) {
  if (!pointers.delete(event.pointerId)) return;
  clearTimeout(holdTimer);
  if (pointers.size) {
    gesture = pointers.size > 1 ? {pinch: pinch()} : {start: [...pointers.values()][0], moved: true, vx: 0, vy: 0};
    return;
  }
  if (event.type === "pointerup" && gesture && !gesture.held) {
    if (gesture.hit && !gesture.moved) {
      const p = local(event);
      const now = performance.now();
      const doubleTap = lastTapAt && now - lastTapAt < 320 && lastTapPoint
        && Math.hypot(p.x - lastTapPoint.x, p.y - lastTapPoint.y) < 40;
      if (doubleTap) {
        lastTapAt = 0;
        lastTapPoint = null;
        diveInto(gesture.hit.node, p);
      } else {
        lastTapAt = now;
        lastTapPoint = p;
        const node = gesture.hit.node;
        if (node.node_type === "knowledge") selectPoint(node);
        else if (node.node_type === "category" && node.parent) toggleCategory(node.id);
        else if (!node.parent) toggleSubject(node.id);
      }
    } else if (gesture.moved && !(event.button === 2)) {
      fling(gesture.vx || 0, gesture.vy || 0);
    }
  }
  gesture = null;
  canvas.classList.remove("dragging");
}
for (const action of ["pointerup", "pointercancel", "lostpointercapture"]) canvas.addEventListener(action, end);
canvas.addEventListener("wheel", event => {
  if (!graph?.nodes.length) return;
  event.preventDefault();
  zoom(Math.exp(-event.deltaY * .0015), local(event));
  syncLodFromCamera();
  draw();
}, {passive: false});

new ResizeObserver(() => {
  const {width, height} = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const first = size.width === 1;
  const reflow = narrowMap !== (width < 640);
  narrowMap = width < 640;
  cancelAnimationFrame(cameraFrame);
  view.x += (width - size.width) / 2;
  view.y += (height - size.height) / 2;
  size = {width, height};
  canvas.width = Math.round(width * devicePixelRatio); canvas.height = Math.round(height * devicePixelRatio);
  if (reflow && graph) {
    arrange();
  }
  if (first || reflow) fit(); else draw();
}).observe(canvas);

$("demo").hidden = new URLSearchParams(location.search).get("demo") !== "1";
function onThisLan(host) {
  if (host === "localhost" || host === "127.0.0.1") return true;
  const parts = host.split(".").map(Number);
  if (parts.length !== 4 || parts.some(n => !Number.isInteger(n) || n < 0 || n > 255)) return false;
  const [a, b] = parts;
  return a === 10 || (a === 192 && b === 168) || (a === 172 && b >= 16 && b <= 31);
}
const isLocal = onThisLan(location.hostname);
if (!isLocal) {
  status("请在连接小伴的电脑上打开此页。");
}
async function openWorkspace() {
  $("workspace").hidden = false;
  showSubjectDock(true);
  startPulse();
  await loadGraph({reset: true});
  if (!isLocal) { status("学生档案请在连接小伴的电脑上查看。"); return; }
  const request = new AbortController();
  graphRequest?.abort();
  graphRequest = request;
  status("正在读取学生档案…");
  try {
    const {students} = await api("/students", request.signal);
    if (request.signal.aborted) return;
    if (!students.length) {
      status("");
      return;
    }
    activeStudent = students[0].student_id;
    $("profile").textContent = students[0].display_name;
    if (students.length > 1) {
      renderChoices("profiles", "student", students.map(student => [student.student_id, student.display_name]), activeStudent);
      $("profiles").hidden = false;
    }
    await loadGraph({reset: true});
  } catch (error) {
    if (!request.signal.aborted) status(message(error));
  }
}
renderChoices("subject-choices", "subject", [["", "全部"], ...Object.entries(subjects)]);
renderChoices("kind-choices", "kind", [["", "全部"], ...Object.entries(kinds)]);
renderChoices("level-choices", "level", [["", "全部"], ...Object.entries(levels)]);
openWorkspace();

$("filter-form").addEventListener("submit", event => event.preventDefault());
$("filter-form").addEventListener("change", event => {
  if (event.target.name === "student") {
    clearMemory();
    activeStudent = event.target.value;
    $("profile").textContent = event.target.nextElementSibling.textContent;
    loadGraph({reset: true});
  } else if (filterKeys.includes(event.target.name)) {
    applyFilters();
  }
});
$("search").oninput = () => applyFilters();
$("clear").onclick = $("clear-empty").onclick = () => {
  for (const key of filterKeys) $("filter-form").elements.namedItem(key)[0].checked = true;
  $("search").value = "";
  expandedCategories.clear();
  applyFilters();
  $("filters").open = false;
  $("filters").querySelector("summary").focus();
};
document.addEventListener("pointerdown", event => {
  if (!$("filters").contains(event.target)) $("filters").open = false;
});
$("filters").addEventListener("keydown", event => {
  if (event.key !== "Escape" || !$("filters").open) return;
  event.stopPropagation();
  $("filters").open = false;
  $("filters").querySelector("summary").focus();
});

function resetView() {
  yaw = -.16;
  pitch = .22;
  expandedCategories.clear();
  if (graph) applyFilters({reset: true});
  else fit(350);
}

$("subject-dock")?.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button || !personalGraph) return;
  if (button.dataset.action === "overview") {
    haptic(8);
    resetView();
    return;
  }
  if (button.dataset.subject) jumpSubject(button.dataset.subject);
});
setInterval(() => {
  if (activeStudent && !document.hidden && !scopeLoading && graph && !gesture) loadGraph({fromPoll: true});
}, 3000);
document.addEventListener("visibilitychange", () => {
  if (activeStudent && !document.hidden && graph && !scopeLoading) loadGraph({fromPoll: true});
});
