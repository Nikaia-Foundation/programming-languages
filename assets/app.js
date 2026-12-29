"use strict";

// Category id -> label. The order here is the order of the buttons.
const CATEGORIES = {
  general: "General purpose",
  agents: "For AI agents",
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
  quantum: "Quantum",
  proof: "Proof & verification",
  blockchain: "Smart contracts",
  edu: "Teaching",
  creative: "Creative & diagrams",
  esoteric: "Esoteric",
};

// Guarantees: id -> [label, explanation]. The first MAIN ones are always visible.
const FEATURES = {
  memorySafe: ["Memory safe", "No access out of bounds or after free"],
  dataRaceFree: ["No data races", "Tasks cannot change the same value at the same time"],
  nullSafe: ["Null safe", "A missing value is a case the compiler makes you handle"],
  checkedErrors: ["Errors must be handled", "An ignored failure is a compile error"],
  noGcPauses: ["No GC pauses", "No tracing garbage collector stops the program"],
  overflowChecked: ["Integer overflow caught", "Checked, or impossible with big integers"],
  exhaustive: ["Exhaustive matching", "Every case of a type has to be covered"],
  immutableDefault: ["Immutable by default", "A value changes only where marked"],
  contracts: ["Contracts", "Preconditions, postconditions or invariants in the language"],
  provenContracts: ["Compile-time proofs", "Contracts or refined types are proved before the program runs"],
  termination: ["Termination checked", "The compiler shows that functions end"],
  effects: ["Effects in types", "A signature shows side effects"],
  taskIsolation: ["Crash isolation", "A failing task does not stop the others"],
  structuredConcurrency: ["Structured concurrency", "A task cannot outlive the scope that started it"],
  deadlockFree: ["No deadlocks", "Ruled out by the design of the language"],
  taint: ["Outside data tracked", "Input has to be checked before sensitive use"],
  sandbox: ["Sandboxed", "No access to files or network unless granted"],
};
const MAIN = 5;

// Runtime overhead 1 to 7: [label, example, mechanism].
const OVERHEAD = [
  ["Zero", "C", "Machine code without garbage collection, automatic reference counting or required run-time checks"],
  ["Very small", "Rust", "Machine code without garbage collection or automatic reference counting; the language keeps some run-time checks"],
  ["Small", "Koka", "Machine code with reference counting that the compiler reduces and reuses"],
  ["Medium", "Go", "Machine code with a garbage collector or ordinary reference counting"],
  ["Bytecode VM", "Java", "Bytecode compiled ahead and run by a virtual machine with a JIT compiler"],
  ["High", "JavaScript", "Run from source by an engine with a JIT compiler"],
  ["Very high", "Python", "Interpreted, without a JIT compiler by default"],
];

const MEMORY = {
  manual: "Manual",
  ownership: "Decided by the compiler",
  "reference counting": "Reference counting",
  "reference counting with cycle collection": "Reference counting with cycle collection",
  "garbage collection": "Garbage collection",
  none: "No heap",
};

// Status in the data -> label. An entry without one has no sourced status.
const STATUS = {
  research: "Research language",
  "in development": "In development",
  inactive: "Inactive",
};

// Maturity today: 1 to 4 -> label. The timeline draws a mark of 2, 3, 4 or 6 units.
const MATURITY = ["Experiment or no longer maintained", "Early, not yet production-ready", "Production-ready", "Established"];
const SIZE = [2, 3, 4, 6];
const atLeast = (l, level) => !level || (level === 1 ? l.maturity === 1 : l.maturity >= level);
const PAGE = 100; // rows added to the list at a time

// How much of the language itself was made with AI. "" = commits counted, no AI tool named in any of them.
// uncounted = there is no public commit history of the language that we could read.
const AI = { made: "Mostly made with AI", assisted: "Partly made with AI", little: "Small part made with AI", "": "No AI found in its commits", uncounted: "Not countable, no public commits" };
const AI_ORDER = ["", "little", "assisted", "made", "uncounted"];

const $ = (id) => document.getElementById(id);
const SELECTS = ["maturity", "ai", "status", "overhead", "memory", "paradigm", "typing", "sort"];
const FILTERS = ["q", ...SELECTS];
const ADVANCED = ["ai", "status", "memory", "paradigm", "typing"];
const boxes = () => [...document.querySelectorAll("#filters [data-feature]")];
const wanted = () => boxes().filter((b) => b.checked).map((b) => b.dataset.feature);
let languages = [];
let category = "";
let limit = PAGE; // rows in the list now
const evidence = {}; // first character of an id -> promise of data/evidence/<character>.json

const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const escapeHtml = (s) =>
  String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const words = () => fold($("q").value).split(/\s+/).filter(Boolean);

function prepare(l) {
  l.key = fold(l.name);
  l.names = [l.key, ...l.key.split(/[\s-]+/), ...l.aliases.map(fold)];
  l.exts = l.extensions.map(fold);
  l.features ??= {};
  l.status ??= [];
  l.ai ??= l.aiShare === undefined ? "uncounted" : "";
  if (l.memory && !/collection$/.test(l.memory)) l.features.noGcPauses = "yes";
  l.text = fold([
    l.name, ...l.aliases, ...l.extensions, l.year, l.by, l.about, l.typing,
    ...l.paradigms, ...l.categories.map((c) => CATEGORIES[c]), ...l.status.map((s) => STATUS[s]),
    MATURITY[l.maturity - 1], AI[l.ai],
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
  const having = (value) => Object.keys(FEATURES).filter((f) => l.features[f] === value).map((f) => FEATURES[f][0]).join(", ").replace(/[A-Z](?=[a-z])/g, (c) => c.toLowerCase());
  const runtime = [
    l.overhead && `${OVERHEAD[l.overhead - 1][0]} runtime overhead`,
    l.memory && `memory: ${MEMORY[l.memory].toLowerCase()}`,
  ].filter(Boolean).join(", ");
  const status = [MATURITY[l.maturity - 1], ...l.status.filter((s) => s === "research").map((s) => STATUS[s]), AI[l.ai] + (!l.ai || l.aiShare === undefined ? "" : ` (${l.aiShare || "under 1"} % of commits)`)].filter(Boolean);
  const influences = l.influences.map((name) => {
    const other = languages.find((o) => o.name === name);
    return other ? `<a href="#${other.id}">${escapeHtml(name)}</a>` : escapeHtml(name);
  });
  const ext = l.extensions.map((e) => `<code>${mark(e, terms)}</code>`).join(" ");
  return `<article id="${escapeHtml(l.id)}">
    <time datetime="${l.year}">${l.year}<small>${escapeHtml(l.yearOf)}</small></time>
    <div><h2><a href="${escapeHtml(l.url)}">${mark(l.name, terms)}</a></h2>
      <p class="status">${status.join("<br>")}</p>
      <p class="by">${mark(l.by, terms)}</p>${ext && `<p class="by">${ext}</p>`}${l.official ? "" : `<p class="by">No official site, link to a reference</p>`}</div>
    <div><p>${mark(l.about, terms)}</p>
      ${l.distinct ? `<p class="meta">${escapeHtml(l.distinct)}</p>` : ""}
      <p class="meta">${escapeHtml(facts.join(", "))}</p>
      ${runtime ? `<p class="meta">${escapeHtml(runtime)}${l.implementation ? `. Applies to: ${escapeHtml(l.implementation)}` : ""}</p>` : ""}
      ${having("yes") ? `<p class="meta has">Guaranteed: ${escapeHtml(having("yes"))}</p>` : ""}
      ${having("partial") ? `<p class="meta">Partly: ${escapeHtml(having("partial"))}</p>` : ""}
      ${influences.length ? `<p class="meta">Influenced by ${influences.join(", ")}</p>` : ""}
      <details><summary>${l.sources} ${l.sources === 1 ? "source" : "sources"}</summary><div></div></details>
      <p class="meta"><a href="language/${escapeHtml(l.id)}">Page about ${escapeHtml(l.name)}</a></p></div>
  </article>`;
}

// "paradigm:functional" -> "Functional paradigm"
function claim(field) {
  const [kind, ...rest] = field.split(":");
  const value = rest.join(":");
  if (kind === "status") return STATUS[value];
  if (FEATURES[kind]) return FEATURES[kind][0];
  return {
    maturity: "Maturity today", ai: "Use of AI", year: "Year", by: "Creator", typing: "Typing", official: "Website", about: "Description", distinct: "Not to be confused", overhead: "Runtime overhead", memory: "Memory management",
    paradigm: `Paradigm ${value}`, influence: `Influenced by ${value}`, extension: `File extension ${value}`, alias: `Also ${value}`,
  }[kind];
}

async function showSources(details) {
  const box = details.lastElementChild;
  if (box.childElementCount) return;
  try {
    const { id } = details.closest("article");
    evidence[id[0]] ??= fetch(`data/evidence/${id[0]}.json`).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
    const sources = (await evidence[id[0]])[id];
    box.innerHTML = `<ol>${sources.map((s) => `<li><a href="${escapeHtml(s.url)}">${escapeHtml(s.title)}</a>, read ${s.read}
      <dl>${s.quotes.map((q) => `<dt>${escapeHtml(q.for.map(claim).join(", "))}</dt>
        <dd>${q.quote ? `<q>${escapeHtml(q.quote)}</q>` : ""}${q.note ? ` ${escapeHtml(q.note)}` : ""}</dd>`).join("")}</dl></li>`).join("")}</ol>`;
  } catch {
    delete evidence[details.closest("article").id[0]];
    box.textContent = "The sources could not be loaded. Close and open this list to try again.";
  }
}

function render() {
  const terms = words();
  const phrase = terms.join(" ");
  const paradigm = $("paradigm").value;
  const typing = $("typing").value;
  const memory = $("memory").value;
  const status = $("status").value;
  const maturity = Number($("maturity").value);
  const ai = $("ai").value;
  const overhead = Number($("overhead").value);
  const features = wanted();
  const partial = $("partial").checked;
  const sort = $("sort").value;

  const matches = (partial) => languages
    .map((l) => ({ l, s: score(l, terms, phrase) }))
    .filter(({ l, s }) => s && (!paradigm || l.paradigms.includes(paradigm)) && (!typing || l.typing === typing)
      && atLeast(l, maturity) && (!ai || l.ai === (ai === "none" ? "" : ai))
      && (!status || l.status.includes(status)) && (!memory || l.memory === memory) && (!overhead || l.overhead <= overhead)
      && features.every((f) => l.features[f] === "yes" || (partial && l.features[f])));
  const found = matches(partial);

  // The numbers on the buttons follow the search and the other filters.
  for (const b of $("kinds").children) {
    const id = b.dataset.id;
    b.setAttribute("aria-pressed", id === category);
    b.lastElementChild.textContent = found.filter(({ l }) => !id || l.categories.includes(id)).length.toLocaleString("en");
  }

  const byName = (a, b) => a.l.key.localeCompare(b.l.key, "en");
  const byMaturity = (a, b) => b.l.maturity - a.l.maturity || byName(a, b);
  const order = {
    "": (a, b) => b.s - a.s || byMaturity(a, b),
    name: byName,
    new: (a, b) => b.l.year - a.l.year || byMaturity(a, b),
    old: (a, b) => a.l.year - b.l.year || byMaturity(a, b),
  }[sort];
  const inCategory = ({ l }) => !category || l.categories.includes(category);
  const shown = found.filter(inCategory).sort(order);
  const partly = shown.length || partial || !features.length ? 0 : matches(true).filter(inCategory).length;

  const advanced = ADVANCED.filter((id) => $(id).value).length + partial
    + features.filter((f) => Object.keys(FEATURES).indexOf(f) >= MAIN).length;
  $("more").lastElementChild.textContent = advanced || "";
  $("clear").hidden = !(advanced || features.length || overhead || maturity || category || terms.length);
  $("hint").hidden = !(features.length || overhead || memory || status);
  $("count").textContent = `${shown.length.toLocaleString("en")} ${shown.length === 1 ? "language" : "languages"}`;
  $("results").innerHTML = shown.length
    ? shown.slice(0, limit).map(({ l }) => row(l, terms)).join("")
    : `<p class="empty">No language matches this search and these filters.<br>${
      partly ? `<button type="button" id="widen">Include partial support (${partly})</button><br>` : ""}<button type="button" id="reset">Clear search and filters</button><br><a href="https://github.com/Nikaia-Foundation/programming-languages/issues/new?template=language.yml&language=${encodeURIComponent($("q").value.trim())}">Submit a missing language</a></p>`;

  const left = shown.length - limit;
  $("next").hidden = left <= 0;
  $("next").textContent = `Show ${Math.min(left, PAGE)} more (${left.toLocaleString("en")} left)`;

  const hits = new Set(shown.map(({ l }) => l.id));
  for (const dot of $("timeline").querySelectorAll("a")) {
    dot.classList.toggle("hit", hits.has(dot.dataset.id));
  }
  // The number below a year follows the search and the filters as well.
  for (const label of $("timeline").querySelectorAll("span")) {
    const [from, to] = label.dataset.years.split("-").map(Number);
    label.lastElementChild.textContent = shown.filter(({ l }) => l.year >= from && l.year <= to).length.toLocaleString("en");
  }
}

// `room` is the least distance between two labels.
function drawTimeline(room = $("timeline").clientWidth < 600 ? 58 : 42) {
  const box = $("timeline");
  // Narrow screens group five years, otherwise the marks would be too small to see.
  const span = box.clientWidth < 600 ? 5 : 1;
  const start = (l) => l.year - l.year % span;
  const first = Math.min(...languages.map(start));
  const last = Math.max(...languages.map(start));
  const height = box.clientHeight - 50;
  const stacks = {};
  for (const l of languages) (stacks[start(l)] ??= []).push(l);
  for (const stack of Object.values(stacks)) {
    stack.sort((a, b) => b.maturity - a.maturity || AI_ORDER.indexOf(a.ai) - AI_ORDER.indexOf(b.ai) || a.key.localeCompare(b.key, "en"));
  }
  // Fills rows of `width` units, the biggest marks at the bottom and smaller ones in the gaps.
  const pack = (stack, width) => {
    const queues = [...SIZE].reverse().map((size) => ({ size, next: 0, list: stack.filter((l) => SIZE[l.maturity - 1] === size) }));
    const open = (q) => q.next < q.list.length;
    const marks = [];
    let bottom = 0;
    while (queues.some(open)) {
      const rise = queues.find(open).size;
      let left = 0;
      for (const q of queues) {
        for (; open(q) && left + q.size <= width; left += q.size) marks.push([q.list[q.next++], left, bottom, q.size]);
      }
      bottom += rise;
    }
    return { marks, width, height: bottom };
  };
  // A year grows in width and height alike, so its area shows how many languages appeared,
  // and one crowded year does not shrink all marks. The most crowded year has the full height.
  const area = (stack) => stack.reduce((sum, l) => sum + SIZE[l.maturity - 1] ** 2, 0);
  const root = Math.sqrt(Math.max(...Object.values(stacks).map(area)));
  const layout = (unit) => {
    const years = [];
    let x = 0;
    for (let year = first; year <= last; year += span) {
      const stack = stacks[year] ?? [];
      let column = { marks: [], width: 2 };
      if (stack.length) {
        let width = Math.max(SIZE[stack[0].maturity - 1], Math.round(Math.sqrt(area(stack)) * root * unit / height));
        while ((column = pack(stack, width)).height * unit > height) width++;
      }
      years.push({ year, x, ...column });
      x += column.width + 1.5;
    }
    return { years, width: x };
  };
  let low = .5;
  let high = 4;
  for (let i = 0; i < 9; i++) {
    const unit = (low + high) / 2;
    if (layout(unit).width * unit <= box.clientWidth) low = unit;
    else high = unit;
  }
  const unit = low;
  let html = `<svg width="${box.clientWidth}" height="${height}">`;
  const { years } = layout(unit);
  // Whole device pixels, so that small marks stay even and apart.
  const pixel = (value) => Math.round(value * devicePixelRatio) / devicePixelRatio;
  for (const { x, marks } of years) {
    for (const [l, left, bottom, size] of marks) {
      const [x1, y1, x2, y2] = [x + left, bottom, x + left + size, bottom + size].map((units) => pixel(units * unit));
      const gap = Math.max(pixel(1 / devicePixelRatio), pixel(Math.min(2, size * unit * .25)));
      html += `<a href="#${escapeHtml(l.id)}" data-id="${escapeHtml(l.id)}" class="${l.ai}" tabindex="-1"><title>${escapeHtml(`${l.name}, ${l.year}. ${MATURITY[l.maturity - 1]}. ${AI[l.ai]}`)}</title><rect x="${x1}" y="${height - y2 + gap}" width="${x2 - x1 - gap}" height="${y2 - y1 - gap}"/></a>`;
    }
  }
  html += "</svg>";
  // The last year and the decades are labelled first, then every other year that has room.
  const placed = [];
  const rank = ({ year }) => (year === last ? 0 : year % 10 === 0 ? 1 : 2);
  for (const { year, x, width } of [...years].sort((a, b) => rank(a) - rank(b) || b.year - a.year)) {
    const middle = Math.min(Math.max((x + width / 2) * unit, room / 2), box.clientWidth - room / 2);
    if (placed.some((other) => Math.abs(other - middle) < room)) continue;
    placed.push(middle);
    html += `<span data-years="${year}-${year + span - 1}" style="left:${middle}px">${year}${span > 1 ? `–${String(Math.min(year + span - 1, new Date().getFullYear())).slice(2)}` : ""}<b></b></span>`;
  }
  box.innerHTML = html;
}

function clearFilters() {
  for (const id of FILTERS) $(id).value = "";
  for (const b of [...boxes(), $("partial")]) b.checked = false;
  category = "";
}

function readUrl() {
  const p = new URLSearchParams(location.search);
  for (const id of FILTERS) {
    $(id).value = p.get(id) || "";
    if ($(id).selectedIndex === -1) $(id).value = "";
  }
  const has = (p.get("has") || "").split(",");
  for (const b of boxes()) b.checked = has.includes(b.dataset.feature);
  $("partial").checked = p.has("partial");
  category = Object.hasOwn(CATEGORIES, p.get("category") || "") ? p.get("category") : "";
}

// Keeps the address shareable without adding a history entry per keystroke.
function writeUrl() {
  const p = new URLSearchParams();
  for (const id of FILTERS) if ($(id).value.trim()) p.set(id, $(id).value.trim());
  if (wanted().length) p.set("has", wanted().join(","));
  if ($("partial").checked) p.set("partial", "1");
  if (category) p.set("category", category);
  const query = p.toString().replaceAll("%2C", ",");
  history.replaceState(null, "", location.pathname + (query ? `?${query}` : ""));
}

function update() {
  limit = PAGE;
  writeUrl();
  render();
}

function showAdvanced(open) {
  $("advanced").hidden = !open;
  $("more").setAttribute("aria-expanded", open);
}

// A link to a language that the current filters hide clears them first.
function showTarget() {
  const id = decodeURIComponent(location.hash.slice(1));
  if (!languages.some((l) => l.id === id)) return;
  const row = () => $("results").querySelector(`#${CSS.escape(id)}`);
  if (row()?.matches(":target")) return;
  if (!row()) {
    limit = Infinity;
    render();
  }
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

// Shares the address with the search and the filters: the system's own dialog where there is one, otherwise a copied link.
async function share() {
  const url = location.href;
  if (navigator.share) return navigator.share({ title: document.title, url }).catch(() => {}); // closed by the user
  try {
    await navigator.clipboard.writeText(url);
    const label = $("share").querySelector("span");
    label.textContent = "Link copied";
    setTimeout(() => { label.textContent = "Share"; }, 2500);
  } catch {
    prompt("Copy this link:", url);
  }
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

  for (const [value, label] of [[2, "Without experiments"], [3, "Production-ready or established"], [4, "Established"], [1, "Only experiments"]]) $("maturity").add(new Option(label, value));
  for (const [value, label] of Object.entries(AI)) $("ai").add(new Option(label, value || "none"));
  $("sizes").innerHTML = MATURITY.map((label, i) => `<li><i style="--size:${SIZE[i] * 2}px"></i>${label}</li>`).join("");
  $("colours").innerHTML = AI_ORDER.map((id) => `<li><i class="${id}"></i>${AI[id]}</li>`).join("");
  for (const [value, label] of Object.entries(STATUS)) $("status").add(new Option(label, value));
  OVERHEAD.forEach(([label, example], i) => {
    $("overhead").add(new Option(`${i ? "Up to " : ""}${i ? label.toLowerCase().replace("vm", "VM") : label} (${example})`, i + 1));
  });
  $("classes").innerHTML = OVERHEAD.map(([label, example, text]) => `<dt>${label}, such as ${example}</dt><dd>${text}</dd>`).join("");
  for (const [value, label] of Object.entries(MEMORY)) $("memory").add(new Option(label, value));
  const feature = ([id, [label, text]], main) => main
    ? `<label title="${text}"><input type="checkbox" data-feature="${id}"> ${label}</label>`
    : `<label class="check"><input type="checkbox" data-feature="${id}"> <span><b>${label}</b> ${text}</span></label>`;
  const all = Object.entries(FEATURES);
  $("main-features").innerHTML = all.slice(0, MAIN).map((f) => feature(f, true)).join("");
  $("more-features").innerHTML = all.slice(MAIN).map((f) => feature(f)).join("");

  readUrl();
  showAdvanced(!!($("partial").checked || ADVANCED.some((id) => $(id).value) || $("more-features").querySelector(":checked")));
  drawTimeline();
  render();
  showTarget();

  $("q").addEventListener("input", update);
  $("sort").addEventListener("change", update);
  $("filters").addEventListener("change", update);
  $("more").addEventListener("click", () => showAdvanced($("advanced").hidden));
  $("clear").addEventListener("click", () => { clearFilters(); update(); $("q").focus(); });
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
  $("next").addEventListener("click", () => {
    const first = $("results").childElementCount;
    limit += PAGE;
    render();
    $("results").children[first]?.querySelector("h2 a").focus();
  });
  $("results").addEventListener("click", (e) => {
    if (e.target.id === "widen") {
      $("partial").checked = true;
      showAdvanced(true);
      update();
      $("results").focus();
      return;
    }
    if (e.target.id !== "reset") return;
    clearFilters();
    update();
    $("q").focus();
  });
  // "toggle" does not bubble, so listen in the capture phase.
  $("results").addEventListener("toggle", (e) => { if (e.target.open) showSources(e.target); }, true);
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || e.target.matches("input, select, textarea")) return;
    e.preventDefault();
    $("q").focus();
  });
  addEventListener("hashchange", showTarget);
  addEventListener("popstate", () => { limit = PAGE; readUrl(); render(); });
  let width = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === width) return;
    width = innerWidth;
    drawTimeline();
    render();
  });
}

$("share").addEventListener("click", share);
start();
