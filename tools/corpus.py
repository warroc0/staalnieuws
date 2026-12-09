#!/usr/bin/env python3
"""Verzamelt artikelen (met volledige RSS-tekst) uit de directe bron-feeds voor een maand.

Gebruik:  python3 tools/corpus.py 2026-12 [uitvoerbestand]
Schrijft standaard tools/_corpus/2026-12.json (wordt niet gecommit).
Alleen directe uitgeversfeeds met paginering; geen Google-redirects, zodat elke
link naar het echte artikel wijst.
"""
import html, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; Staalnieuws/1.0)"
FEEDS = [
    ("GMK Center", "en", "https://gmk.center/en/feed/", 14),
    ("EUROMETAL", "en", "https://www.eurometal.net/feed/", 16),
    ("Industrielinqs", "nl", "https://www.industrielinqs.nl/feed/", 12),
    ("Industrielinqs", "nl", "https://www.industrielinqs.nl/staalindustrie/feed/", 4),
    ("MetaalNieuws", "nl", "https://www.metaalnieuws.nl/feed/", 12),
    ("Metaal Magazine", "nl", "https://www.metaalmagazine.nl/feed/", 6),
]
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read()
        except Exception:
            time.sleep(2 + i)
    return None


def clean(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s or "")
    s = re.sub(r"</p>|<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\n\s*", "\n", s).strip()
    s = re.sub(r"\s*(The post .* appeared first on .*)$", "", s, flags=re.I | re.S)
    return s


def main():
    month = sys.argv[1]
    y, m = map(int, month.split("-"))
    start = datetime(y, m, 1, tzinfo=timezone.utc)
    end = datetime(y + (m == 12), (m % 12) + 1, 1, tzinfo=timezone.utc)
    seen, out = set(), []
    for name, lang, base, maxpages in FEEDS:
        for p in range(1, maxpages + 1):
            url = base if p == 1 else f"{base}?paged={p}"
            raw = get(url)
            if not raw:
                break
            try:
                root = ET.fromstring(raw)
            except ET.ParseError:
                break
            items = list(root.iter("item"))
            if not items:
                break
            oldest = None
            for it in items:
                try:
                    d = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
                except Exception:
                    continue
                oldest = d if oldest is None or d < oldest else oldest
                link = (it.findtext("link") or "").strip()
                if not (start <= d < end) or link in seen:
                    continue
                seen.add(link)
                body = clean(it.findtext(CONTENT) or "") or clean(it.findtext("description") or "")
                out.append({
                    "source": name, "lang": lang, "date": d.isoformat().replace("+00:00", "Z"),
                    "title": clean(it.findtext("title") or ""), "link": link,
                    "categories": [clean(c.text or "") for c in it.findall("category")],
                    "text": body[:6000],
                })
            if oldest and oldest < start:
                break
            time.sleep(0.5)
    out.sort(key=lambda x: x["date"], reverse=True)
    dest = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "tools" / "_corpus" / f"{month}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(out)} artikelen -> {dest}")


if __name__ == "__main__":
    main()
