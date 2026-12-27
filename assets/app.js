"use strict";

// Category id -> label. The order here is the order of the buttons.
const CATEGORIES = {
  general: "General purpose",
  ai: "AI & machine learning",
  data: "Data & queries",
  science: "Science & arrays",
  web: "Web",
  markup: "Markup & documents",
  shell: "Shell & scripting",
  config: "Configuration & formats",
  build: "Build tools",
  gpu: "GPU & shaders",
  lowlevel: "Assembly & IR",
  hardware: "Hardware & automation",
  proof: "Proof & verification",
  blockchain: "Smart contracts",
  edu: "Teaching",
  creative: "Creative & diagrams",
  esoteric: "Esoteric",
};

const $ = (id) => document.getElementById(id);
const FILTERS = ["q", "paradigm", "typing", "sort"];
let languages = [];
let category = "";

const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const escapeHtml = (s) =>
  String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const words = () => fold($("q").value).split(/\s+/).filter(Boolean);

function prepare(l) {
  l.key = fold(l.name);
  l.names = [l.key, ...l.key.split(/[\s-]+/), ...l.aliases.map(fold)];
  l.exts = l.extensions.map(fold);
  l.text = fold([
    l.name, ...l.aliases, ...l.extensions, l.year, l.by, l.about, l.typing,
    ...l.paradigms, ...l.categories.map((c) => CATEGORIES[c]),
  ].join(" "));
  return l;
}

// 0 means no match. Every word has to match; matches in the name rank first.
// A single character is compared with names only, so "c" does not match everything.
function score(l, terms, phrase) {
  if (!terms.length) return 1;
  let total = 0;
  for (const t of terms) {
    if (l.names.includes(t)) total += 50;
    else if (l.exts.includes(t)) total += 40;
    else if (l.names.some((n) => n.startsWith(t))) total += 20;
    else if (t.length === 1) return 0;
    else if (l.key.includes(t)) total += 10;
    else if (new RegExp("(^|[^a-z0-9])" + t.replace(/[^a-z0-9]/g, "\\$&")).test(l.text)) total += 3;
    else if (t.length > 2 && l.text.includes(t)) total += 1;
    else return 0;
  }
  return total + (l.key === phrase ? 100 : 0);
}

// Marks search words in a text. Folding can change the length of a string;
// in that rare case the text is left unmarked.
function mark(text, terms) {
  const folded = fold(text);
  const long = terms.filter((t) => t.length > 1);
  if (!long.length || folded.length !== text.length) return escapeHtml(text);
  let out = "";
  let i = 0;
  while (i < text.length) {
    const hit = long.filter((t) => folded.startsWith(t, i)).sort((a, b) => b.length - a.length)[0];
    if (hit) out += `<mark>${escapeHtml(text.slice(i, i + hit.length))}</mark>`;
    else out += escapeHtml(text[i]);
    i += hit ? hit.length : 1;
  }
  return out;
}

function row(l, terms) {
  const typing = l.typing === "none" ? [] : [`${l.typing} typing`];
  const facts = [...l.categories.map((c) => CATEGORIES[c]), ...l.paradigms, ...typing];
  const influences = l.influences.map((name) => {
    const other = languages.find((o) => o.name === name);
    return other ? `<a href="#${other.id}">${escapeHtml(name)}</a>` : escapeHtml(name);
  });
  const ext = l.extensions.map((e) => `<code>${mark(e, terms)}</code>`).join(" ");
  return `<article id="${escapeHtml(l.id)}">
    <time datetime="${l.year}">${l.year}</time>
    <div><h2><a href="${escapeHtml(l.url)}">${mark(l.name, terms)}</a></h2>
      <p class="by">${mark(l.by, terms)}</p>${ext && `<p class="by">${ext}</p>`}</div>
    <div><p>${mark(l.about, terms)}</p>
      <p class="meta">${escapeHtml(facts.join(", "))}</p>
      ${influences.length ? `<p class="meta">Influenced by ${influences.join(", ")}</p>` : ""}</div>
  </article>`;
}

function render() {
  const terms = words();
  const phrase = terms.join(" ");
  const paradigm = $("paradigm").value;
  const typing = $("typing").value;
  const sort = $("sort").value;

  const found = languages
    .map((l) => ({ l, s: score(l, terms, phrase) }))
    .filter(({ l, s }) => s && (!paradigm || l.paradigms.includes(paradigm)) && (!typing || l.typing === typing));

  // The numbers on the buttons follow the search and the other filters.
  for (const b of $("kinds").children) {
    const id = b.dataset.id;
    b.setAttribute("aria-pressed", id === category);
    b.lastElementChild.textContent = found.filter(({ l }) => !id || l.categories.includes(id)).length;
  }

  const byName = (a, b) => a.l.key.localeCompare(b.l.key, "en");
  const order = {
    "": (a, b) => b.s - a.s || byName(a, b),
    name: byName,
    new: (a, b) => b.l.year - a.l.year || byName(a, b),
    old: (a, b) => a.l.year - b.l.year || byName(a, b),
  }[sort];
  const shown = found.filter(({ l }) => !category || l.categories.includes(category)).sort(order);

  $("count").textContent = `${shown.length} ${shown.length === 1 ? "language" : "languages"}`;
  $("results").innerHTML = shown.length
    ? shown.map(({ l }) => row(l, terms)).join("")
    : `<p class="empty">No language matches this search and these filters.<br><button type="button" id="reset">Clear search and filters</button></p>`;

  const hits = new Set(shown.map(({ l }) => l.id));
  for (const dot of $("timeline").querySelectorAll("a")) {
    dot.classList.toggle("hit", hits.has(dot.dataset.id));
  }
}

function drawTimeline() {
  const box = $("timeline");
  const first = 1945;
  const last = Math.max(...languages.map((l) => l.year));
  const step = box.clientWidth / (last - first + 1);
  const stacks = {};
  for (const l of languages) (stacks[l.year] ??= []).push(l);
  const highest = Math.max(...Object.values(stacks).map((s) => s.length));
  const pitch = Math.min(step, (box.clientHeight - 36) / highest);
  const size = pitch * 0.8;
  let html = "";
  for (const [year, stack] of Object.entries(stacks)) {
    stack.forEach((l, i) => {
      html += `<a href="#${escapeHtml(l.id)}" data-id="${escapeHtml(l.id)}" tabindex="-1" title="${escapeHtml(l.name)}, ${l.year}" style="left:${(year - first) * step}px;bottom:${34 + i * pitch}px;width:${size}px;height:${size}px"></a>`;
    });
  }
  for (let y = 1950; y <= last; y += step < 7 ? 20 : 10) {
    html += `<span style="left:${(y - first) * step + size / 2}px">${y}</span>`;
  }
  box.innerHTML = html;
}

function clearFilters() {
  for (const id of FILTERS) $(id).value = "";
  category = "";
}

function readUrl() {
  const p = new URLSearchParams(location.search);
  for (const id of FILTERS) {
    $(id).value = p.get(id) || "";
    if ($(id).selectedIndex === -1) $(id).value = "";
  }
  category = Object.hasOwn(CATEGORIES, p.get("category") || "") ? p.get("category") : "";
}

// Keeps the address shareable without adding a history entry per keystroke.
function writeUrl() {
  const p = new URLSearchParams();
  for (const id of FILTERS) if ($(id).value.trim()) p.set(id, $(id).value.trim());
  if (category) p.set("category", category);
  const query = p.toString();
  history.replaceState(null, "", location.pathname + (query ? `?${query}` : ""));
}

function update() {
  writeUrl();
  render();
}

// A link to a language that the current filters hide clears them first.
function showTarget() {
  const id = decodeURIComponent(location.hash.slice(1));
  if (!languages.some((l) => l.id === id)) return;
  const row = () => $("results").querySelector(`#${CSS.escape(id)}`);
  if (row()?.matches(":target")) return;
  if (!row()) {
    clearFilters();
    history.replaceState(null, "", location.pathname);
    render();
  }
  // The browser ignores rows created after navigation, so remove the hash and
  // set it again: that scrolls to the row and applies :target.
  history.replaceState(null, "", location.pathname + location.search);
  location.hash = id;
}

async function start() {
  try {
    const response = await fetch("data/languages.json");
    if (!response.ok) throw new Error(response.status);
    languages = (await response.json()).map(prepare);
  } catch (error) {
    $("results").innerHTML = `<p class="empty">The list could not be loaded. ${
      location.protocol === "file:" ? "Open this page through a web server, for example <code>python3 -m http.server</code>." : "Please reload the page."
    }</p>`;
    return;
  }

  $("kinds").innerHTML = [["", "All"], ...Object.entries(CATEGORIES)]
    .map(([id, label]) => `<button type="button" data-id="${id}">${escapeHtml(label)} <small></small></button>`).join("");
  for (const p of [...new Set(languages.flatMap((l) => l.paradigms))].sort()) {
    $("paradigm").add(new Option(p[0].toUpperCase() + p.slice(1), p));
  }

  readUrl();
  drawTimeline();
  render();
  showTarget();

  $("q").addEventListener("input", update);
  for (const id of ["paradigm", "typing", "sort"]) $(id).addEventListener("change", update);
  $("form").addEventListener("submit", (e) => {
    e.preventDefault();
    $("results").focus();
  });
  $("kinds").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    category = b.dataset.id === category ? "" : b.dataset.id;
    update();
  });
  $("results").addEventListener("click", (e) => {
    if (e.target.id !== "reset") return;
    clearFilters();
    update();
    $("q").focus();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || e.target.matches("input, select, textarea")) return;
    e.preventDefault();
    $("q").focus();
  });
  addEventListener("hashchange", showTarget);
  addEventListener("popstate", () => { readUrl(); render(); });
  let width = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === width) return;
    width = innerWidth;
    drawTimeline();
    render();
  });
}

start();
