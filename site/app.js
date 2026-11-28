// KOREAN SOOL TALKER 화면. data.json(scripts/build.py가 만든다) 하나를 받아 브라우저에서 거른다.
// 외부 라이브러리를 쓰지 않는다. 데이터 값은 모두 textContent로 넣는다.
// 화면 구성은 기획 슬라이드 "술토커 홈페이지 기획"(2026-11-25 갱신본)을 따른다.
"use strict";

// 탭별 체크박스 묶음. target(대상)은 vocab이 아니라 화면에서 정한다
const TABS = {
  all: { types: ["space", "sool", "event"], groups: ["target", "space_kinds", "sool_types", "event_kinds"] },
  spaces: { types: ["space"], groups: ["space_kinds", "sool_types"] },
  sools: { types: ["sool"], groups: ["sool_types"] },
  events: { types: ["event"], groups: ["event_kinds"] },
};
const GROUP_TITLE = { target: "대상", space_kinds: "공간 유형", sool_types: "술 유형", event_kinds: "기타 유형" };
// 묶음이 걸리는 대상. 걸리지 않는 대상(예: 술에 공간 유형)은 그 묶음으로 거르지 않는다
const GROUP_APPLIES = {
  target: ["space", "sool", "event"],
  space_kinds: ["space"],
  sool_types: ["space", "sool", "event"],
  event_kinds: ["event"],
};
const TARGET_VOCAB = [
  { code: "space", label: "공간" },
  { code: "sool", label: "술" },
  { code: "event", label: "기타" },
];
const STALE_MONTHS = 12;

const state = { tab: "all", q: "", sort: "recent", checked: {} };
let DB = null;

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
  return (DB.labels[group] && DB.labels[group][code]) || code;
}

function isStale(dateStr) {
  if (!dateStr) return false;
  const limit = new Date(dateStr + "T00:00:00");
  limit.setMonth(limit.getMonth() + STALE_MONTHS);
  return new Date() > limit;
}

// ---- 데이터 준비 ----
function prepare(raw) {
  const vocab = Object.assign({ target: TARGET_VOCAB }, raw.vocab);
  const labels = {};
  for (const [g, list] of Object.entries(vocab)) {
    labels[g] = Object.fromEntries(list.map((v) => [v.code, v.label]));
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
  for (const it of db.items) { it.hay = norm(haystack(it)); it.sortName = bareName(it.name); }
  db.logsFor = (id) => raw.logs.filter((l) => l.space_id === id || l.sool_id === id || l.event_id === id);
  return db;
}

function haystack(it) {
  const d = it.data;
  if (it.type === "space") {
    return [d.name, (d.kinds || []).map((c) => label("space_kinds", c)),
      (d.sool_types || []).map((c) => label("sool_types", c)), d.signature || [],
      d.sido, d.address, d.desc].flat().join(" ");
  }
  if (it.type === "sool") {
    return [d.name, d.brand, d.style, label("sool_types", d.category), d.legal_type].join(" ");
  }
  return [d.name, label("event_kinds", d.kind), d.venue, d.sido,
    (d.sool_types || []).map((c) => label("sool_types", c))].flat().join(" ");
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
        el("span", { class: "chip-label", text: v.label }),
        el("span", { class: "chip-count", text: n.toLocaleString("ko-KR") }));
    });
    box.append(el("fieldset", { class: "filter-group" },
      el("legend", {}, GROUP_TITLE[group],
        el("button", { type: "button", class: "toggle-all", text: allOn ? "모두 해제" : "모두 선택",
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
    line = [maker ? maker.name : "", d.abv !== undefined ? d.abv + "%" : ""].filter(Boolean).join(", ");
  }
  if (it.type === "event") line = [d.start_date, d.end_date].filter(Boolean).join(" ~ ");
  const region = it.type === "sool" ? (DB.byId[d.maker_space_id] || { data: {} }).data.sido : d.sido;
  return el("button", { type: "button", class: "card" + (closed ? " is-closed" : ""),
    onclick: () => openDetail(it.id) },
    el("div", { class: "plate tone-" + tone },
      el("span", { class: "plate-kind", text: kindText(it) }),
      region ? el("span", { class: "plate-region", text: region }) : null,
      motifs(it.codes.sool_types || [], "plate-motif"),
      closed ? el("span", { class: "plate-closed", text: it.type === "sool" ? "단종" : "영업 종료" }) : null),
    el("div", { class: "card-body" },
      el("h3", { class: "card-name", text: it.name }),
      tags.length ? el("p", { class: "tags" }, tags.map((t) => el("span", { class: "tag", text: "#" + t }))) : null,
      line ? el("p", { class: "card-line", text: line }) : null,
      it.type === "space" && d.last_verified
        ? el("p", { class: "card-verified" + (isStale(d.last_verified) ? " is-stale" : "") },
          "확인 " + d.last_verified.slice(0, 7), isStale(d.last_verified) ? " (12개월 넘음)" : "")
        : null));
}

function sortItems(list) {
  if (state.sort === "name") {
    return list.sort((a, b) => a.sortName.localeCompare(b.sortName, "ko"));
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
    empty.textContent = "준비 중";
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
  if (TABS[tab].types.includes("space")) parts.push(`공간 ${counts.space.toLocaleString("ko-KR")}곳`);
  if (TABS[tab].types.includes("sool") && DB.raw.sools.length) parts.push(`술 ${counts.sool}개`);
  if (TABS[tab].types.includes("event") && DB.raw.events.length) parts.push(`행사 ${counts.event}개`);
  $("#summary").textContent = parts.join(", ");
  empty.textContent = "조건에 맞는 곳이 없습니다. 검색어를 줄이거나 체크를 더 켜 보세요.";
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
  if (d.status === "closed") return el("span", { class: "status is-closed", text: "영업 종료" });
  if (d.status === "open") return "영업 중";
  return "확인 전";
}

function spaceDetail(it) {
  const d = it.data;
  const google = "https://www.google.com/maps/search/?api=1&query=" +
    encodeURIComponent([bareName(d.name), d.address].filter(Boolean).join(" "));
  const links = [extLink("홈페이지", d.homepage), extLink("인스타그램", d.instagram), extLink("스마트스토어", d.smartstore),
    extLink("네이버지도", d.naver_url), extLink("구글지도", google)].filter(Boolean);
  const visit = [];
  if (d.visit_walkin === "Y") visit.push("상시 방문");
  if (d.visit_reservation === "Y") visit.push("예약 방문");
  const sools = (d.sools || []).map((id) => DB.byId[id]).filter(Boolean);
  return [
    el("dl", { class: "facts" },
      row("공간 유형", kindText(it)),
      row("술 유형", (d.sool_types || []).map((c) => label("sool_types", c)).join(", ")),
      row("대표 술", (d.signature || []).join(", ")),
      row("지역", d.sido),
      row("주소", d.address),
      row("영업 여부", statusText(d))),
    links.length ? el("nav", { class: "links", "aria-label": "바깥 링크" }, links) : null,
    sools.length ? [el("h3", { text: "이곳에서 만든 술" }),
      el("ul", { class: "plain-list" }, sools.map((s) =>
        el("li", {}, el("a", { href: "#" + s.id, text: s.name }), ", " + label("sool_types", s.data.category))))] : null,
    visit.length || d.designated_until ? el("dl", { class: "facts is-minor" },
      row("방문", visit.join(", ")),
      row("선정", d.designated_until ? `찾아가는 양조장, 유효기간 ${d.designated_until}년` : null)) : null,
  ];
}

function soolDetail(it) {
  const d = it.data;
  const maker = DB.byId[d.maker_space_id];
  return [el("dl", { class: "facts" },
    row("술 유형", label("sool_types", d.category)),
    row("법정 주종", d.legal_type),
    row("스타일", d.style),
    row("도수", d.abv !== undefined ? d.abv + "%" : null),
    row("브랜드", d.brand),
    row("제조원", maker ? el("a", { href: "#" + maker.id, text: maker.name }) : d.maker_space_id),
    row("상태", d.status === "discontinued" ? "단종" : d.status === "current" ? "판매 중" : "확인 전"),
    row("유형 근거", d.category_note))];
}

function eventDetail(it) {
  const d = it.data;
  const sp = DB.byId[d.space_id];
  const link = extLink("행사 페이지", d.url);
  return [el("dl", { class: "facts" },
    row("기타 유형", kindText(it)),
    row("기간", [d.start_date, d.end_date].filter(Boolean).join(" ~ ")),
    row("장소", sp ? el("a", { href: "#" + sp.id, text: sp.name }) : d.venue),
    row("지역", d.sido)), link ? el("nav", { class: "links" }, link) : null];
}

function logsBlock(it) {
  const logs = DB.logsFor(it.id);
  if (!logs.length) return null;
  return [el("h3", { text: "기록" }), el("ul", { class: "plain-list" }, logs.map((l) => {
    const other = l.space_id && l.space_id !== it.id ? DB.byId[l.space_id]
      : l.sool_id && l.sool_id !== it.id ? DB.byId[l.sool_id] : null;
    return el("li", {}, l.month,
      other ? [", ", el("a", { href: "#" + other.id, text: other.name })] : null,
      l.comment ? ", " + l.comment : null,
      extLink("후기", l.blog_url) ? [" ", extLink("후기", l.blog_url)] : null);
  }))];
}

function openDetail(id, fromHash) {
  const it = DB.byId[id];
  if (!it) return;
  const body = it.type === "space" ? spaceDetail(it) : it.type === "sool" ? soolDetail(it) : eventDetail(it);
  $("#detail-content").replaceChildren(el("div", { class: isClosed(it) ? "is-closed" : "" },
    el("h2", { id: "detail-title", text: it.name }),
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

fetch("data.json")
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((raw) => { prepare(raw); bind(); render(); onHash(); })
  .catch(() => {
    $("#empty").textContent = "데이터를 불러오지 못했습니다. 페이지를 새로 고쳐 주세요.";
    $("#empty").hidden = false;
  });
