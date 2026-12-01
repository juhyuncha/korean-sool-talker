// KOREAN SOOL TALKER 화면. data.json(scripts/build.py가 만든다) 하나를 받아 브라우저에서 거른다.
// 외부 라이브러리를 쓰지 않는다. 데이터 값은 모두 textContent로 넣는다.
// 화면 구성은 기획 슬라이드 "술토커 홈페이지 기획"(2026-11-25 갱신본)을 따른다.
// 화면 문구는 site/i18n.json(ko·en·ja), 유형 이름은 data.json의 vocab(label·label_en·label_ja)에서 온다.
"use strict";

// 탭별 체크박스 묶음. target(대상)은 vocab이 아니라 화면에서 정한다
const TABS = {
  all: { types: ["space", "sool", "event"], groups: ["target", "space_kinds", "sool_types", "event_kinds"] },
  spaces: { types: ["space"], groups: ["space_kinds", "sool_types"] },
  sools: { types: ["sool"], groups: ["sool_types"] },
  events: { types: ["event"], groups: ["event_kinds"] },
};
// 묶음이 걸리는 대상. 걸리지 않는 대상(예: 술에 공간 유형)은 그 묶음으로 거르지 않는다
const GROUP_APPLIES = {
  target: ["space", "sool", "event"],
  space_kinds: ["space"],
  sool_types: ["space", "sool", "event"],
  event_kinds: ["event"],
};
const TARGET_CODES = ["space", "sool", "event"];
const LANGS = ["ko", "en", "ja"];
const LOCALE = { ko: "ko-KR", en: "en-US", ja: "ja-JP" };
const STALE_MONTHS = 12;

const state = { tab: "all", q: "", sort: "recent", checked: {} };
let DB = null;
let DICT = null;
let LANG = LANGS.includes(document.documentElement.lang) ? document.documentElement.lang : "ko";

// 사전에서 문구를 찾는다. 빠진 번역은 한국어로 대신한다. {n} 같은 자리표시자를 채운다
function t(key, vars) {
  const s = (DICT && ((DICT[LANG] && DICT[LANG][key]) || (DICT.ko && DICT.ko[key]))) || key;
  return s.replace(/\{(\w+)\}/g, (m, k) => (vars && k in vars ? String(vars[k]) : m));
}
const num = (n) => n.toLocaleString(LOCALE[LANG]);

const $ = (s) => document.querySelector(s);

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat(Infinity)) {
    if (c === undefined || c === null || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

function safeUrl(u) {
  return typeof u === "string" && /^https?:\/\//i.test(u) ? u : null;
}

const norm = (s) => String(s || "").toLowerCase().replace(/\s+/g, "");
// 검색어는 띄어쓰기로 나눈 낱말이 모두 맞아야 한다
const terms = (q) => String(q || "").split(/\s+/).map(norm).filter(Boolean);

// 앞에 붙은 법인 표기·괄호를 뗀 이름(이름순 정렬과 구글지도 검색에 쓴다)
function bareName(name) {
  let s = String(name || "").trim();
  for (let i = 0; i < 3; i++) {
    s = s.replace(/^(농업회사법인|영농조합법인|주식회사|유한회사|\(주\)|㈜|\(유\)|\(농\)|\(영\))\s*/, "");
  }
  return s.replace(/^[^0-9A-Za-z가-힣]+/, "");
}

function label(group, code) {
  if (group === "target") return t("target." + code);
  const l = DB.labels[group] && DB.labels[group][code];
  return (l && (l[LANG] || l.ko)) || code;
}

// 영어·일본어판은 업장이 쓰는 영문 이름(name_en)이 있으면 그것을 크게, 한국어 이름을 작게 보인다
function displayName(it) {
  return LANG !== "ko" && it.data.name_en ? it.data.name_en : it.name;
}
// 한국어 이름을 그대로 보일 때는 lang="ko"를 붙여 한국어 글꼴로 그린다
function nameLang(it) {
  return LANG !== "ko" && !it.data.name_en ? "ko" : null;
}
function subName(it) {
  return LANG !== "ko" && it.data.name_en ? it.name : null;
}
function sidoText(sido) {
  return sido ? t("sido." + sido) : sido;
}

function isStale(dateStr) {
  if (!dateStr) return false;
  const limit = new Date(dateStr + "T00:00:00");
  limit.setMonth(limit.getMonth() + STALE_MONTHS);
  return new Date() > limit;
}

// ---- 데이터 준비 ----
function prepare(raw) {
  // 대상(공간·술·기타)은 vocab이 아니라 화면 사전에서 이름을 가져온다(label() 참고)
  const vocab = Object.assign({ target: TARGET_CODES.map((code) => ({ code })) }, raw.vocab);
  const labels = {};
  for (const [g, list] of Object.entries(raw.vocab)) {
    labels[g] = Object.fromEntries(list.map((v) => [v.code, { ko: v.label, en: v.label_en, ja: v.label_ja }]));
  }
  const db = { raw, labels, vocab, items: [], byId: {} };
  DB = db;
  for (const s of raw.spaces) {
    db.items.push({ type: "space", id: s.id, name: s.name, data: s,
      codes: { target: ["space"], space_kinds: s.kinds || [], sool_types: s.sool_types || [] } });
  }
  for (const s of raw.sools) {
    db.items.push({ type: "sool", id: s.id, name: s.name, data: s,
      codes: { target: ["sool"], sool_types: [s.category] } });
  }
  for (const e of raw.events) {
    db.items.push({ type: "event", id: e.id, name: e.name, data: e,
      codes: { target: ["event"], event_kinds: [e.kind], sool_types: e.sool_types || [] } });
  }
  for (const it of db.items) db.byId[it.id] = it;
  for (const it of db.items) it.hay = norm(haystack(it));
  db.logsFor = (id) => raw.logs.filter((l) => l.space_id === id || l.sool_id === id || l.event_id === id);
  return db;
}

// 검색은 언어와 상관없이 세 언어 이름을 모두 찾는다(영어판에서 '탁주'를 쳐도 나온다)
function allLabels(group, codes) {
  return [].concat(codes || []).map((c) => {
    const l = DB.labels[group] && DB.labels[group][c];
    return l ? [l.ko, l.en, l.ja] : [c];
  });
}
function allSido(sido) {
  if (!sido || !DICT) return [sido];
  return LANGS.map((l) => (DICT[l] && DICT[l]["sido." + sido]) || sido);
}

function haystack(it) {
  const d = it.data;
  if (it.type === "space") {
    return [d.name, d.name_en, allLabels("space_kinds", d.kinds), allLabels("sool_types", d.sool_types),
      d.signature || [], allSido(d.sido), d.address, d.desc].flat(Infinity).join(" ");
  }
  if (it.type === "sool") {
    return [d.name, d.brand, d.style, allLabels("sool_types", d.category),
      allLabels("legal_types", d.legal_type)].flat(Infinity).join(" ");
  }
  return [d.name, allLabels("event_kinds", d.kind), d.venue, allSido(d.sido),
    allLabels("sool_types", d.sool_types)].flat(Infinity).join(" ");
}

// 술을 찾으면 그 술을 만든 양조장이, 양조장을 찾으면 그 술이 함께 나온다
function matchesQuery(it, qs) {
  return qs.every((q) => matchesTerm(it, q));
}

function matchesTerm(it, q) {
  if (it.hay.includes(q)) return true;
  if (it.type === "space") {
    return (it.data.sools || []).some((id) => DB.byId[id] && DB.byId[id].hay.includes(q));
  }
  if (it.type === "sool") {
    const maker = DB.byId[it.data.maker_space_id];
    return !!maker && maker.hay.includes(q);
  }
  if (it.type === "event" && it.data.space_id) {
    const sp = DB.byId[it.data.space_id];
    return !!sp && sp.hay.includes(q);
  }
  return false;
}

function checkedSet(tab, group) {
  const key = tab + ":" + group;
  if (!state.checked[key]) state.checked[key] = new Set(DB.vocab[group].map((v) => v.code));
  return state.checked[key];
}

function passesGroup(it, tab, group) {
  if (!GROUP_APPLIES[group].includes(it.type)) return true;
  const set = checkedSet(tab, group);
  if (set.size === DB.vocab[group].length) return true;
  const codes = it.codes[group];
  if (!codes || codes.length === 0) return false;
  return codes.some((c) => set.has(c));
}

function tabItems(tab) {
  return DB.items.filter((it) => TABS[tab].types.includes(it.type));
}

// ---- 필터 ----
function renderFilters() {
  const box = $("#filter-groups");
  box.replaceChildren();
  const tab = state.tab;
  const q = terms(state.q);
  const searched = tabItems(tab).filter((it) => matchesQuery(it, q));
  for (const group of TABS[tab].groups) {
    const others = TABS[tab].groups.filter((g) => g !== group);
    const pool = searched.filter((it) => others.every((g) => passesGroup(it, tab, g)));
    const set = checkedSet(tab, group);
    const allOn = set.size === DB.vocab[group].length;
    const chips = DB.vocab[group].map((v) => {
      const n = pool.filter((it) => (it.codes[group] || []).includes(v.code)).length;
      return el("label", { class: "chip" + (n === 0 ? " is-zero" : "") },
        el("input", { type: "checkbox", checked: set.has(v.code),
          onchange: (e) => { if (e.target.checked) set.add(v.code); else set.delete(v.code); render(); } }),
        group === "sool_types" ? el("span", { class: "chip-motif motif motif-" + v.code, "aria-hidden": "true" }) : null,
        el("span", { class: "chip-label", text: label(group, v.code) }),
        el("span", { class: "chip-count", text: num(n) }));
    });
    box.append(el("fieldset", { class: "filter-group" },
      el("legend", {}, t("group." + group),
        el("button", { type: "button", class: "toggle-all", text: allOn ? t("toggle.none") : t("toggle.all"),
          onclick: () => {
            if (allOn) set.clear(); else DB.vocab[group].forEach((v) => set.add(v.code));
            render();
          } })),
      el("div", { class: "chips" }, chips)));
  }
}

// ---- 술 유형 문양 ----
// 사진이 생기기 전까지 카드의 이미지 자리는 그 공간이 다루는 술 유형의 문양으로 채운다.
// 문양 타일은 style.css의 .motif-<코드>에 있고(재료·도구에서 따온 기본 도형), 여러 유형이면 칸을 나눈다.
// 칸이 너무 좁아지지 않게 문양은 앞의 MAX_MOTIFS개까지만 깐다(전체 유형은 아래 태그에 있다)
const MAX_MOTIFS = 4;
function motifs(codes, cls) {
  return el("span", { class: cls, "aria-hidden": "true" },
    codes.slice(0, MAX_MOTIFS).map((c) => el("span", { class: "motif motif-" + c })));
}

// ---- 카드 ----

function toneOf(it) {
  if (it.type === "space") return (it.data.kinds || ["other"])[0];
  if (it.type === "sool") return "sool";
  return "event";
}

function kindText(it) {
  const d = it.data;
  if (it.type === "space") return (d.kinds || []).map((c) => label("space_kinds", c)).join(", ");
  if (it.type === "sool") return label("sool_types", d.category);
  return label("event_kinds", d.kind);
}

function isClosed(it) {
  return (it.type === "space" && it.data.status === "closed") ||
    (it.type === "sool" && it.data.status === "discontinued");
}

function card(it) {
  const d = it.data;
  const closed = isClosed(it);
  const tone = toneOf(it);
  let tags = [];
  if (it.type === "space" || it.type === "event") tags = (d.sool_types || []).map((c) => label("sool_types", c));
  if (it.type === "sool" && d.style) tags = [d.style];
  let line = d.desc;
  if (it.type === "sool") {
    const maker = DB.byId[d.maker_space_id];
    line = [maker ? displayName(maker) : "", d.abv !== undefined ? d.abv + "%" : ""].filter(Boolean).join(", ");
  }
  if (it.type === "event") line = [d.start_date, d.end_date].filter(Boolean).join(" ~ ");
  const region = sidoText(it.type === "sool" ? (DB.byId[d.maker_space_id] || { data: {} }).data.sido : d.sido);
  const sub = subName(it);
  return el("button", { type: "button", class: "card" + (closed ? " is-closed" : ""),
    onclick: () => openDetail(it.id) },
    el("div", { class: "plate tone-" + tone },
      el("span", { class: "plate-kind", text: kindText(it) }),
      region ? el("span", { class: "plate-region", text: region }) : null,
      motifs(it.codes.sool_types || [], "plate-motif"),
      closed ? el("span", { class: "plate-closed", text: it.type === "sool" ? t("card.discontinued") : t("card.closed") }) : null),
    el("div", { class: "card-body" },
      el("h3", { class: "card-name", lang: nameLang(it), text: displayName(it) }),
      sub ? el("p", { class: "card-subname", lang: "ko", text: sub }) : null,
      tags.length ? el("p", { class: "tags" }, tags.map((t) => el("span", { class: "tag", text: "#" + t }))) : null,
      line ? el("p", { class: "card-line", text: line }) : null,
      it.type === "space" && d.last_verified
        ? el("p", { class: "card-verified" + (isStale(d.last_verified) ? " is-stale" : "") },
          t("card.verified", { m: d.last_verified.slice(0, 7) }), isStale(d.last_verified) ? t("card.stale") : "")
        : null));
}

function sortItems(list) {
  if (state.sort === "name") {
    const key = (it) => bareName(displayName(it));
    return list.sort((a, b) => key(a).localeCompare(key(b), LOCALE[LANG]));
  }
  return list.sort((a, b) => {
    const la = a.data.last_log || "", lb = b.data.last_log || "";
    if (la !== lb) return la < lb ? 1 : -1;
    return a.id < b.id ? 1 : a.id > b.id ? -1 : 0;
  });
}

function render() {
  for (const b of document.querySelectorAll(".tabs button")) {
    b.setAttribute("aria-selected", String(b.dataset.tab === state.tab));
  }
  renderFilters();
  const tab = state.tab;
  const base = tabItems(tab);
  const grid = $("#grid");
  const empty = $("#empty");
  if (base.length === 0) {
    grid.replaceChildren();
    $("#summary").textContent = "";
    empty.textContent = t("empty.soon");
    empty.hidden = false;
    return;
  }
  const q = terms(state.q);
  const list = sortItems(base.filter((it) => matchesQuery(it, q) &&
    TABS[tab].groups.every((g) => passesGroup(it, tab, g))));
  grid.replaceChildren(...list.map(card));
  const counts = { space: 0, sool: 0, event: 0 };
  list.forEach((it) => counts[it.type]++);
  const parts = [];
  if (TABS[tab].types.includes("space")) parts.push(t("summary.spaces", { n: num(counts.space) }));
  if (TABS[tab].types.includes("sool") && DB.raw.sools.length) parts.push(t("summary.sools", { n: num(counts.sool) }));
  if (TABS[tab].types.includes("event") && DB.raw.events.length) parts.push(t("summary.events", { n: num(counts.event) }));
  $("#summary").textContent = parts.join(", ");
  empty.textContent = t("empty.none");
  empty.hidden = list.length > 0;
}

// ---- 상세 ----
function row(term, value) {
  if (value === undefined || value === null || value === "" || (Array.isArray(value) && !value.length)) return [];
  return [el("dt", { text: term }), el("dd", {}, value)];
}

function extLink(text, url) {
  const u = safeUrl(url);
  return u ? el("a", { href: u, target: "_blank", rel: "noopener noreferrer", text }) : null;
}

function statusText(d) {
  if (d.status === "closed") return el("span", { class: "status is-closed", text: t("status.closed") });
  if (d.status === "open") return t("status.open");
  return t("status.unknown");
}

function spaceDetail(it) {
  const d = it.data;
  const google = "https://www.google.com/maps/search/?api=1&query=" +
    encodeURIComponent([bareName(d.name), d.address].filter(Boolean).join(" "));
  const links = [extLink(t("link.homepage"), d.homepage), extLink(t("link.instagram"), d.instagram),
    extLink(t("link.smartstore"), d.smartstore), extLink(t("link.naver"), d.naver_url),
    extLink(t("link.google"), google)].filter(Boolean);
  const visit = [];
  if (d.visit_walkin === "Y") visit.push(t("visit.walkin"));
  if (d.visit_reservation === "Y") visit.push(t("visit.reservation"));
  const sools = (d.sools || []).map((id) => DB.byId[id]).filter(Boolean);
  return [
    el("dl", { class: "facts" },
      row(t("f.space_kinds"), kindText(it)),
      row(t("f.sool_types"), (d.sool_types || []).map((c) => label("sool_types", c)).join(", ")),
      row(t("f.signature"), (d.signature || []).join(", ")),
      row(t("f.sido"), sidoText(d.sido)),
      row(t("f.address"), d.address ? el("span", { lang: "ko", text: d.address }) : null),
      row(t("f.status"), statusText(d))),
    links.length ? el("nav", { class: "links", "aria-label": t("links.label") }, links) : null,
    sools.length ? [el("h3", { text: t("detail.made_here") }),
      el("ul", { class: "plain-list" }, sools.map((s) =>
        el("li", {}, el("a", { href: "#" + s.id, text: s.name }), ", " + label("sool_types", s.data.category))))] : null,
    visit.length || d.designated_until ? el("dl", { class: "facts is-minor" },
      row(t("f.visit"), visit.join(", ")),
      row(t("f.designated"), d.designated_until ? t("designated", { y: d.designated_until }) : null)) : null,
  ];
}

function soolDetail(it) {
  const d = it.data;
  const maker = DB.byId[d.maker_space_id];
  return [el("dl", { class: "facts" },
    row(t("f.sool_types"), label("sool_types", d.category)),
    row(t("f.legal_type"), d.legal_type ? label("legal_types", d.legal_type) : null),
    row(t("f.style"), d.style),
    row(t("f.abv"), d.abv !== undefined ? d.abv + "%" : null),
    row(t("f.brand"), d.brand),
    row(t("f.maker"), maker ? el("a", { href: "#" + maker.id, text: displayName(maker) }) : d.maker_space_id),
    row(t("f.sool_status"), t("sool." + (["current", "discontinued"].includes(d.status) ? d.status : "unknown"))),
    row(t("f.category_note"), d.category_note))];
}

function eventDetail(it) {
  const d = it.data;
  const sp = DB.byId[d.space_id];
  const link = extLink(t("link.event"), d.url);
  return [el("dl", { class: "facts" },
    row(t("f.event_kind"), kindText(it)),
    row(t("f.period"), [d.start_date, d.end_date].filter(Boolean).join(" ~ ")),
    row(t("f.venue"), sp ? el("a", { href: "#" + sp.id, text: displayName(sp) }) : d.venue),
    row(t("f.sido"), sidoText(d.sido))), link ? el("nav", { class: "links" }, link) : null];
}

function logsBlock(it) {
  const logs = DB.logsFor(it.id);
  if (!logs.length) return null;
  return [el("h3", { text: t("detail.logs") }), el("ul", { class: "plain-list" }, logs.map((l) => {
    const other = l.space_id && l.space_id !== it.id ? DB.byId[l.space_id]
      : l.sool_id && l.sool_id !== it.id ? DB.byId[l.sool_id] : null;
    return el("li", {}, l.month,
      other ? [", ", el("a", { href: "#" + other.id, text: displayName(other) })] : null,
      l.comment ? ", " + l.comment : null,
      extLink(t("log.review"), l.blog_url) ? [" ", extLink(t("log.review"), l.blog_url)] : null);
  }))];
}

function openDetail(id, fromHash) {
  const it = DB.byId[id];
  if (!it) return;
  const body = it.type === "space" ? spaceDetail(it) : it.type === "sool" ? soolDetail(it) : eventDetail(it);
  $("#detail-content").replaceChildren(el("div", { class: isClosed(it) ? "is-closed" : "" },
    el("h2", { id: "detail-title", lang: nameLang(it), text: displayName(it) }),
    subName(it) ? el("p", { class: "detail-subname", lang: "ko", text: subName(it) }) : null,
    it.data.desc ? el("p", { class: "lead", text: it.data.desc }) : null,
    body, logsBlock(it)));
  const dlg = $("#detail");
  if (!dlg.open) dlg.showModal();
  dlg.querySelector(".detail-body").scrollTop = 0;
  if (!fromHash && location.hash !== "#" + id) history.pushState(null, "", "#" + id);
}

function closeDetail() {
  const dlg = $("#detail");
  if (dlg.open) dlg.close();
}

function onHash() {
  const id = decodeURIComponent(location.hash.slice(1));
  if (id && DB.byId[id]) openDetail(id, true); else closeDetail();
}

// ---- 언어 ----
// 정적 문구(data-i18n)를 바꾸고, 전환 링크에 지금 언어를 표시한다
function applyStatic() {
  document.documentElement.lang = LANG;
  document.title = t("meta.title");
  const desc = document.querySelector('meta[name="description"]');
  if (desc) desc.setAttribute("content", t("meta.desc"));
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for (const node of document.querySelectorAll("[data-i18n-placeholder]")) node.placeholder = t(node.dataset.i18nPlaceholder);
  for (const node of document.querySelectorAll("[data-i18n-aria-label]")) node.setAttribute("aria-label", t(node.dataset.i18nAriaLabel));
  for (const a of document.querySelectorAll(".lang-switch a")) {
    if (a.dataset.lang === LANG) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
  }
  document.documentElement.classList.remove("i18n-pending");
}

function setLang(lang) {
  if (!LANGS.includes(lang) || lang === LANG) return;
  LANG = lang;
  try { localStorage.setItem("lang", lang); } catch (e) { /* 저장 못 해도 이번 화면은 바꾼다 */ }
  const url = new URL(location.href);
  url.searchParams.set("lang", lang);
  history.replaceState(history.state, "", url);
  applyStatic();
  if (DB) {
    render();
    const id = decodeURIComponent(location.hash.slice(1));
    if ($("#detail").open && DB.byId[id]) openDetail(id, true);
  }
}

function bindLang() {
  for (const a of document.querySelectorAll(".lang-switch a")) {
    a.addEventListener("click", (e) => { e.preventDefault(); setLang(a.dataset.lang); });
  }
  // 주소에 ?lang=을 적어 들어온 경우도 기억한다
  if (new URLSearchParams(location.search).get("lang") === LANG) {
    try { localStorage.setItem("lang", LANG); } catch (e) { /* 무시 */ }
  }
}

// ---- 시작 ----
function bind() {
  // 좁은 화면에서는 필터를 접어 두고 시작한다
  $("#filters").open = !window.matchMedia("(max-width: 640px)").matches;
  for (const b of document.querySelectorAll(".tabs button")) {
    b.addEventListener("click", () => { state.tab = b.dataset.tab; render(); });
  }
  $("#q").addEventListener("input", (e) => { state.q = e.target.value; render(); });
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; render(); });
  const dlg = $("#detail");
  dlg.querySelector(".close").addEventListener("click", closeDetail);
  dlg.addEventListener("click", (e) => { if (e.target === dlg) closeDetail(); });
  dlg.addEventListener("close", () => {
    if (location.hash) history.pushState(null, "", location.pathname + location.search);
  });
  window.addEventListener("hashchange", onHash);
  window.addEventListener("popstate", onHash);
}

const getJson = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });

// 사전을 못 받으면 HTML에 적힌 한국어 문구로 보인다
bindLang();
getJson("i18n.json")
  .then((dict) => { DICT = dict; }, () => { LANG = "ko"; })
  .then(() => { applyStatic(); return getJson("data.json"); })
  .then((raw) => { prepare(raw); bind(); render(); onHash(); })
  .catch(() => {
    document.documentElement.classList.remove("i18n-pending");
    $("#empty").textContent = t("empty.error");
    $("#empty").hidden = false;
  });
