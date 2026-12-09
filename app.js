/* Staalnieuws – laadt nieuws live in de browser uit openbare RSS-feeds.
   Lukt dat niet (proxy onbereikbaar), dan wordt de momentopname news.json getoond.
   Bronnen, categorieën en filterpatronen staan in sources.json (gedeeld met fetch_news.py). */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const newsEl = $("news");
  const statusEl = $("status");
  const countEl = $("count");
  const emptyEl = $("empty");
  const chipsEl = $("chips");
  const searchEl = $("searchInput");
  const refreshBtn = $("refreshBtn");

  const BASE = document.body.dataset.base || "";
  const FETCH_TIMEOUT_MS = 15000;
  const AUTO_REFRESH_MS = 15 * 60 * 1000;

  let cfg = null;
  let items = [];
  let mode = "loading"; // live | snapshot | loading
  let info = {};
  const activeFilters = new Set();
  let query = "";

  const LANG_CHIPS = [
    { id: "lang:nl", label: "Nederlands" },
    { id: "lang:en", label: "Internationaal (EN)" },
  ];

  // ---------- helpers ----------
  function stripHtml(s) {
    if (!s) return "";
    const doc = new DOMParser().parseFromString(
      "<div>" + s.replace(/<(script|style)[\s\S]*?<\/\1>/gi, " ") + "</div>",
      "text/html"
    );
    return (doc.body.textContent || "").replace(/\s+/g, " ").trim();
  }

  function shorten(s, n) {
    n = n || 260;
    if (s.length <= n) return s;
    let cut = s.slice(0, n);
    const sp = cut.lastIndexOf(" ");
    if (sp > 0) cut = cut.slice(0, sp);
    return cut.replace(/[\s,.;:\-]+$/, "") + "…";
  }

  function normTitle(t) {
    return t
      .toLowerCase()
      .replace(/[‘’'“”"`´]/g, "")
      .replace(/[^a-z0-9à-ÿ]+/g, " ")
      .trim();
  }

  function keywordHit(text, kw) {
    try {
      if (kw.startsWith("\\")) return new RegExp(kw, "i").test(text);
      if (kw.length <= 4 && /^[a-z]+$/i.test(kw)) {
        return new RegExp("\\b" + kw.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "i").test(text);
      }
    } catch (e) {
      return false;
    }
    return text.toLowerCase().includes(kw.toLowerCase());
  }

  function childText(el, tag) {
    const c = el.getElementsByTagName(tag)[0];
    return c ? c.textContent || "" : "";
  }

  function parseDate(s) {
    if (!s) return null;
    const d = new Date(s);
    return isNaN(d.getTime()) ? null : d;
  }

  async function fetchWithTimeout(url, ms) {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), ms);
    try {
      const r = await fetch(url, { signal: ctrl.signal, cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      return await r.text();
    } finally {
      clearTimeout(t);
    }
  }

  // ---------- parsing ----------
  function parseFeed(xmlText, src) {
    const doc = new DOMParser().parseFromString(xmlText, "application/xml");
    if (doc.getElementsByTagName("parsererror").length) throw new Error("XML-fout");
    const out = [];
    const nodes = Array.from(doc.getElementsByTagName("item"));
    for (const it of nodes) {
      let title = stripHtml(childText(it, "title"));
      const link = childText(it, "link").trim();
      const date = parseDate(childText(it, "pubDate"));
      const cats = Array.from(it.getElementsByTagName("category")).map((c) => stripHtml(c.textContent || ""));
      let source = src.name;
      let snippet = "";
      if (src.google) {
        const s = it.getElementsByTagName("source")[0];
        if (s && (s.textContent || "").trim()) source = stripHtml(s.textContent);
        const suffix = " - " + source;
        if (title.endsWith(suffix)) title = title.slice(0, -suffix.length).trim();
        if (/^https?:\/\//.test(source)) source = source.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      } else {
        snippet = stripHtml(childText(it, "description"));
        if (snippet.length < 40) {
          const enc = it.getElementsByTagNameNS("http://purl.org/rss/1.0/modules/content/", "encoded")[0];
          if (enc) snippet = stripHtml(enc.textContent || "");
        }
        snippet = snippet.replace(/\s*(The post .* appeared first on .*|Lees verder.*|Read more.*|\[…\]|\[\.\.\.\])\s*$/i, "");
        snippet = shorten(snippet);
      }
      title = title.replace(/\s+-\s+(News and Statistics|MT SEC Filing.*)$/i, "").trim();
      if (!title || !link) continue;
      out.push({
        title, link, source,
        feed: src.id,
        lang: src.lang || "",
        date: date ? date.toISOString().replace(/\.\d{3}Z$/, "Z") : null,
        snippet,
        _cats: cats,
      });
    }
    return out;
  }

  function isRelevant(item) {
    const steel = new RegExp(cfg.steelPattern, "i");
    const noise = new RegExp(cfg.noisePattern, "i");
    const blocked = new RegExp(cfg.blockedSourcesPattern, "i");
    if (blocked.test(item.source || "") || noise.test(item.title)) return false;
    return steel.test([item.title, (item._cats || []).join(" ")].join(" "));
  }

  function categorize(item) {
    const text = [item.title, item.snippet || "", (item._cats || []).join(" ")].join(" ");
    return cfg.categories.filter((c) => c.keywords.some((k) => keywordHit(text, k))).map((c) => c.id);
  }

  const STOPWORDS = new Set(["that", "this", "with", "from", "voor", "naar", "over", "door", "says", "said", "amid", "after", "will", "have", "been", "zijn", "wordt", "worden", "niet", "meer", "maar", "into", "than", "their"]);

  function titleWords(t) {
    return new Set((t.toLowerCase().match(/[a-z0-9à-ÿ]+/g) || []).filter((w) => w.length > 3 && !STOPWORDS.has(w)));
  }

  function similarity(a, b) {
    const wa = titleWords(a), wb = titleWords(b);
    if (!wa.size || !wb.size) return 0;
    let inter = 0;
    wa.forEach((w) => { if (wb.has(w)) inter++; });
    return inter / (wa.size + wb.size - inter);
  }

  function itemScore(i) {
    return (i.link.includes("news.google.com") ? 0 : 1) + (i.snippet ? 1 : 0);
  }

  function nearDedupe(list, threshold) {
    threshold = threshold || 0.5;
    const kept = [];
    for (const i of list) { // nieuwste eerst
      const idx = kept.findIndex((k) => similarity(i.title, k.title) >= threshold);
      if (idx === -1) kept.push(i);
      else if (itemScore(i) > itemScore(kept[idx])) kept[idx] = i;
    }
    return kept;
  }

  function dedupe(list) {
    const best = new Map();
    for (const i of list) {
      const k = normTitle(i.title);
      if (!k) continue;
      const score = (i.link.includes("news.google.com") ? 0 : 1) + (i.snippet ? 1 : 0);
      const cur = best.get(k);
      if (!cur || score > cur.score) best.set(k, { score, item: i });
    }
    return Array.from(best.values()).map((v) => v.item);
  }

  // ---------- loading ----------
  async function loadConfig() {
    const txt = await fetchWithTimeout(BASE + "sources.json", 10000);
    cfg = JSON.parse(txt);
  }

  async function loadSnapshot() {
    const txt = await fetchWithTimeout(BASE + "news.json", 10000);
    const data = JSON.parse(txt);
    return { items: data.items || [], generated_at: data.generated_at };
  }

  async function loadLive() {
    const proxy = cfg.proxy;
    const cutoff = Date.now() - (cfg.maxAgeDays || 30) * 86400000;
    const results = await Promise.allSettled(
      cfg.sources.map(async (src) => {
        const xml = await fetchWithTimeout(proxy + encodeURIComponent(src.url), FETCH_TIMEOUT_MS);
        return parseFeed(xml, src);
      })
    );
    let ok = 0;
    let all = [];
    results.forEach((r) => {
      if (r.status === "fulfilled") {
        ok++;
        all = all.concat(
          r.value.filter(isRelevant).filter((i) => !i.date || new Date(i.date).getTime() >= cutoff)
        );
      }
    });
    if (ok === 0) throw new Error("Geen enkele bron bereikbaar");
    all = dedupe(all);
    all.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    all = nearDedupe(all);
    all.forEach((i) => {
      i.categories = categorize(i);
      delete i._cats;
    });
    all.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    return { items: all, ok, total: cfg.sources.length };
  }

  async function loadAll(manual) {
    refreshBtn.disabled = true;
    refreshBtn.classList.add("spinning");
    if (!items.length) setStatus("loading", "Nieuws laden…");
    else if (manual) setStatus(mode, "Nieuws vernieuwen…");
    let snapshot = null;
    try {
      snapshot = await loadSnapshot();
    } catch (e) {
      snapshot = null;
    }
    if (snapshot && !items.length) {
      items = snapshot.items;
      mode = "snapshot";
      info = { generated_at: snapshot.generated_at };
      render();
    }
    try {
      const live = await loadLive();
      if (live.items.length) {
        // Combineer live nieuws met de momentopname, zodat ook bronnen die tijdelijk
        // niet bereikbaar zijn zichtbaar blijven.
        let merged = live.items;
        if (snapshot) merged = dedupe(merged.concat(snapshot.items));
        merged.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
        merged = nearDedupe(merged);
        items = merged;
        mode = "live";
        info = { ok: live.ok, total: live.total, at: new Date(), generated_at: snapshot && snapshot.generated_at };
      } else if (!items.length && snapshot) {
        items = snapshot.items;
        mode = "snapshot";
      }
    } catch (e) {
      if (!items.length && snapshot) {
        items = snapshot.items;
        mode = "snapshot";
        info = { generated_at: snapshot.generated_at };
      } else if (items.length && mode !== "live") {
        mode = "snapshot";
      }
    }
    refreshBtn.disabled = false;
    refreshBtn.classList.remove("spinning");
    render();
  }

  // ---------- rendering ----------
  const fmtDate = new Intl.DateTimeFormat("nl-NL", {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Amsterdam",
  });
  const fmtTime = new Intl.DateTimeFormat("nl-NL", {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Amsterdam",
  });

  function setStatus(m, text) {
    statusEl.className = "status " + m;
    statusEl.innerHTML = '<span class="dot" aria-hidden="true"></span>' + escapeHtml(text);
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }

  function statusText() {
    if (mode === "live") {
      return "Live opgehaald om " + fmtTime.format(info.at) + " · " + info.ok + " van " + info.total + " bronnen bereikbaar";
    }
    if (mode === "snapshot") {
      const g = info.generated_at ? fmtTime.format(new Date(info.generated_at)) : "onbekend";
      return "Live bronnen niet bereikbaar · momentopname van " + g;
    }
    return "Nieuws laden…";
  }

  function matchesFilters(item) {
    for (const f of activeFilters) {
      if (f.startsWith("lang:")) {
        if (item.lang !== f.slice(5)) return false;
      } else if (!(item.categories || []).includes(f)) {
        return false;
      }
    }
    if (query) {
      const hay = [item.title, item.source, item.snippet].join(" ").toLowerCase();
      const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
      if (!terms.every((t) => hay.includes(t))) return false;
    }
    return true;
  }

  function renderChips() {
    const defs = [{ id: "all", label: "Alles" }].concat(LANG_CHIPS, cfg ? cfg.categories.map((c) => ({ id: c.id, label: c.label })) : []);
    chipsEl.innerHTML = "";
    for (const d of defs) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      const pressed = d.id === "all" ? activeFilters.size === 0 : activeFilters.has(d.id);
      b.setAttribute("aria-pressed", pressed ? "true" : "false");
      let n = 0;
      if (d.id !== "all") {
        n = items.filter((i) => (d.id.startsWith("lang:") ? i.lang === d.id.slice(5) : (i.categories || []).includes(d.id))).length;
      }
      b.innerHTML = escapeHtml(d.label) + (d.id !== "all" ? '<span class="n">' + n + "</span>" : "");
      b.addEventListener("click", () => {
        if (d.id === "all") activeFilters.clear();
        else if (activeFilters.has(d.id)) activeFilters.delete(d.id);
        else {
          if (d.id.startsWith("lang:")) for (const f of Array.from(activeFilters)) if (f.startsWith("lang:")) activeFilters.delete(f);
          activeFilters.add(d.id);
        }
        render();
      });
      chipsEl.appendChild(b);
    }
  }

  function catLabel(id) {
    const c = cfg && cfg.categories.find((x) => x.id === id);
    return c ? c.label : id;
  }

  function renderCards(list) {
    newsEl.innerHTML = "";
    const frag = document.createDocumentFragment();
    for (const i of list) {
      const card = document.createElement("article");
      card.className = "card";
      const date = i.date ? fmtDate.format(new Date(i.date)) : "";
      const tags = (i.categories || []).map((c) => '<span class="tag">' + escapeHtml(catLabel(c)) + "</span>").join("");
      card.innerHTML =
        '<div class="card-meta">' +
        '<span class="source">' + escapeHtml(i.source || "") + "</span>" +
        (date ? "<time datetime=\"" + escapeHtml(i.date) + "\">" + escapeHtml(date) + "</time>" : "") +
        (i.lang ? '<span class="lang">' + escapeHtml(i.lang) + "</span>" : "") +
        "</div>" +
        '<h2><a href="' + escapeHtml(i.link) + '" target="_blank" rel="noopener noreferrer">' + escapeHtml(i.title) + "</a></h2>" +
        (i.snippet ? '<p class="snippet">' + escapeHtml(i.snippet) + "</p>" : "") +
        (tags ? '<div class="card-tags">' + tags + "</div>" : "") +
        '<a class="readmore" href="' + escapeHtml(i.link) + '" target="_blank" rel="noopener noreferrer">Lees het artikel →</a>';
      frag.appendChild(card);
    }
    newsEl.appendChild(frag);
  }

  function render() {
    setStatus(mode, statusText());
    if (cfg) renderChips();
    const list = items.filter(matchesFilters);
    renderCards(list);
    newsEl.setAttribute("aria-busy", mode === "loading" ? "true" : "false");
    emptyEl.hidden = !(items.length && list.length === 0);
    if (!items.length && mode !== "loading") {
      emptyEl.hidden = false;
      emptyEl.textContent = "Er kon geen nieuws worden geladen. Probeer het later opnieuw.";
    }
    countEl.textContent = items.length ? list.length + " van " + items.length + " berichten" : "";
  }

  // ---------- events ----------
  searchEl.addEventListener("input", () => {
    query = searchEl.value.trim();
    render();
  });
  refreshBtn.addEventListener("click", () => loadAll(true));
  setInterval(() => loadAll(false), AUTO_REFRESH_MS);

  (async function init() {
    try {
      await loadConfig();
    } catch (e) {
      setStatus("snapshot", "Configuratie kon niet worden geladen.");
      return;
    }
    renderChips();
    await loadAll(false);
  })();
})();
