#!/usr/bin/env python3
"""Ververs news.json met echt staalnieuws uit openbare RSS-feeds.

Gebruik:  python3 fetch_news.py
Alleen de Python-standaardbibliotheek is nodig. De bronnen en categorieën
staan in sources.json (gedeeld met de website, die dezelfde regels gebruikt).
"""
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (compatible; Staalnieuws/1.0; +https://github.com/warroc0/staalnieuws)"

def _load_cfg():
    return json.loads((HERE / "sources.json").read_text(encoding="utf-8"))


_CFG = _load_cfg()
# Moet in titel/categorieën staan, anders is het geen staalnieuws (patroon uit sources.json).
STEEL_RE = re.compile(_CFG["steelPattern"], re.I)
# Ruis: personen/merken die "Staal" heten, schaaktoernooien, beurskoers-ruis enz.
NOISE_RE = re.compile(_CFG["noisePattern"], re.I)
BLOCKED_SOURCES = re.compile(_CFG["blockedSourcesPattern"], re.I)


def fetch(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(2 + 2 * i)
    raise last


def strip_html(s):
    if not s:
        return ""
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def shorten(s, n=260):
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0]
    return cut.rstrip(" ,.;:-") + "…"


def parse_date(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def text_of(el):
    return "".join(el.itertext()) if el is not None else ""


def parse_feed(xml_bytes, src):
    root = ET.fromstring(xml_bytes)
    ns_content = "{http://purl.org/rss/1.0/modules/content/}encoded"
    items = []
    for it in root.iter("item"):
        title = strip_html(text_of(it.find("title")))
        link = (text_of(it.find("link")) or "").strip()
        date = parse_date(text_of(it.find("pubDate")))
        cats = [strip_html(text_of(c)) for c in it.findall("category")]
        source = src["name"]
        if src.get("google"):
            s = it.find("source")
            if s is not None and text_of(s).strip():
                source = strip_html(text_of(s))
            suffix = " - " + source
            if title.endswith(suffix):
                title = title[: -len(suffix)].strip()
            snippet = ""  # Google Nieuws geeft alleen titel + bron
            if re.match(r"^https?://", source):
                source = re.sub(r"^https?://(www\.)?", "", source).rstrip("/")
        else:
            desc = text_of(it.find("description"))
            enc = text_of(it.find(ns_content))
            snippet = strip_html(desc)
            if len(snippet) < 40:
                snippet = strip_html(enc)
            snippet = re.sub(r"\s*(The post .* appeared first on .*|Lees verder.*|Read more.*|\[…\]|\[\.\.\.\])\s*$", "", snippet, flags=re.I)
            snippet = shorten(snippet)
        title = re.sub(r"\s+-\s+(News and Statistics|MT SEC Filing.*)$", "", title).strip()
        if not title or not link:
            continue
        items.append({
            "title": title,
            "link": link,
            "source": source,
            "feed": src["id"],
            "lang": src.get("lang", ""),
            "date": date.isoformat().replace("+00:00", "Z") if date else None,
            "snippet": snippet,
            "_cats": cats,
        })
    return items


def norm_title(t):
    t = t.lower()
    t = re.sub(r"[‘’'“”\"`´]", "", t)
    t = re.sub(r"[^a-z0-9à-ÿ]+", " ", t)
    return t.strip()


def keyword_hit(text, kw):
    if kw.startswith("\\"):
        return re.search(kw, text, re.I) is not None
    if len(kw) <= 4 and kw.isalpha():
        return re.search(r"\b" + re.escape(kw) + r"\b", text, re.I) is not None
    return kw.lower() in text.lower()


STOPWORDS = {"that", "this", "with", "from", "voor", "naar", "over", "door", "says", "said", "amid", "after", "will", "have", "been", "zijn", "wordt", "worden", "niet", "meer", "maar", "into", "than", "their", "says"}


def title_words(t):
    return {w for w in re.findall(r"[a-z0-9à-ÿ]+", t.lower()) if len(w) > 3 and w not in STOPWORDS}


def similarity(a, b):
    wa, wb = title_words(a), title_words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def near_dedupe(items, threshold=0.5):
    """Verwijdert bijna-gelijke koppen van verschillende uitgevers (zelfde nieuws).
    Behoudt het bericht met directe bronlink/samenvatting, anders het nieuwste."""
    def score(i):
        return (0 if "news.google.com" in i["link"] else 1) + (1 if i.get("snippet") else 0)

    kept = []
    for i in items:  # items zijn al nieuwste eerst
        dup = None
        for k in kept:
            if similarity(i["title"], k["title"]) >= threshold:
                dup = k
                break
        if dup is None:
            kept.append(i)
        elif score(i) > score(dup):
            kept[kept.index(dup)] = i
    return kept


def categorize(item, categories):
    text = " ".join([item["title"], item.get("snippet", ""), " ".join(item.get("_cats", []))])
    return [c["id"] for c in categories if any(keyword_hit(text, k) for k in c["keywords"])]


def is_relevant(item):
    text = " ".join([item["title"], item.get("snippet", ""), " ".join(item.get("_cats", []))])
    if BLOCKED_SOURCES.search(item.get("source", "")) or NOISE_RE.search(item["title"]):
        return False
    title_cats = " ".join([item["title"], " ".join(item.get("_cats", []))])
    return STEEL_RE.search(title_cats) is not None


def main():
    cfg = _CFG
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=cfg.get("maxAgeDays", 30))
    all_items, report = [], []
    for src in cfg["sources"]:
        try:
            items = parse_feed(fetch(src["url"]), src)
            kept = [i for i in items if is_relevant(i)]
            kept = [i for i in kept if not i["date"] or datetime.fromisoformat(i["date"].replace("Z", "+00:00")) >= cutoff]
            all_items.extend(kept)
            report.append({"id": src["id"], "ok": True, "items": len(items), "kept": len(kept)})
        except Exception as e:  # noqa
            report.append({"id": src["id"], "ok": False, "error": str(e)[:120]})
        time.sleep(1)

    # Ontdubbelen op titel; voorkeur voor directe bronlink boven Google-link, dan voor snippet.
    best = {}
    for i in all_items:
        k = norm_title(i["title"])
        if not k:
            continue
        cur = best.get(k)
        score = (0 if "news.google.com" in i["link"] else 1) + (1 if i["snippet"] else 0)
        if cur is None or score > cur[0]:
            best[k] = (score, i)
    items = [v[1] for v in best.values()]
    items.sort(key=lambda i: i["date"] or "", reverse=True)
    items = near_dedupe(items)
    for i in items:
        i["categories"] = categorize(i, cfg["categories"])
        i.pop("_cats", None)
    items.sort(key=lambda i: i["date"] or "", reverse=True)

    out = {
        "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "sources": report,
        "items": items,
    }
    (HERE / "news.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for r in report if r["ok"])
    print(f"news.json geschreven: {len(items)} berichten uit {ok}/{len(report)} bronnen")
    for r in report:
        print("  ", r)
    return 0 if items else 1


if __name__ == "__main__":
    sys.exit(main())
