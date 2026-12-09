#!/usr/bin/env python3
"""Haalt de leesbare tekst van een artikelpagina op (voor het schrijven van eigen samenvattingen).
Gebruik: python3 tools/article.py <url> [maxtekens]"""
import html, re, sys, urllib.request


def article_text(url, maxlen=4000):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; Staalnieuws/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode("utf-8", "ignore")
    raw = re.sub(r"(?is)<(script|style|nav|header|footer|aside|form|svg|noscript)[^>]*>.*?</\1>", " ", raw)
    m = re.search(r"(?is)<article\b.*?</article>", raw) or re.search(r"(?is)<main\b.*?</main>", raw)
    body = m.group(0) if m else raw
    ps = re.findall(r"(?is)<(?:p|h2|h3|li)\b[^>]*>(.*?)</(?:p|h2|h3|li)>", body)
    txt = "\n".join(html.unescape(re.sub(r"<[^>]+>", " ", p)).strip() for p in ps)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = "\n".join(l.strip() for l in txt.split("\n") if len(l.strip()) > 25)
    return txt[:maxlen]


if __name__ == "__main__":
    print(article_text(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4000))
