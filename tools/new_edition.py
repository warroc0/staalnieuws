#!/usr/bin/env python3
"""Maakt een CONCEPT voor de volgende maandeditie van De Staalkrant.

Gebruik (vanuit de repo-root):
    python3 tools/new_edition.py 2027-01          # kies de maand
    python3 tools/new_edition.py                   # standaard: de huidige maand

Wat het doet
  1. Haalt (indien nodig) de artikelen van die maand op via tools/corpus.py (directe uitgeversfeeds).
  2. Filtert op staal-relevantie en sorteert de artikelen voorlopig in de rubrieken van de krant.
  3. Schrijft  drafts/<maand>.json  (editiegeraamte met TODO's)  en
              drafts/<maand>-kandidaten.md  (alle kandidaat-artikelen per rubriek, met id, datum en link).

Het script schrijft GEEN teksten: de samenvattingen schrijf je zelf (of laat je assistent schrijven) in eigen woorden,
met alleen cijfers die in het bronartikel staan. Zie README.md, stap 3 en 4.
"""
import json, re, subprocess, sys, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
           "september", "oktober", "november", "december"]

SECTIONS = [
    ("marktbeeld", "Marktbeeld & prijzen", r"price|prijs|hrc|coil|plate|rebar|wire rod|demand|vraag|market|markt|index|output|production|productie|fastmarkets|slab"),
    ("producenten", "Tata Steel, ArcelorMittal & Aperam", r"tata steel|arcelormittal|aperam|ijmuiden|thyssenkrupp|salzgitter|ssab|outokumpu|dillinger|voestalpine"),
    ("eu-cbam", "EU, CBAM & handelsmaatregelen", r"cbam|safeguard|quota|anti-dumping|antidumping|tariff|duties|european commission|europese commissie|eu |wto|handelsmaatregel|invoerrecht"),
    ("schroot", "Schroot & grondstoffen", r"scrap|schroot|iron ore|ijzererts|coking coal|cokes|pig iron|ruwijzer|dri\b|alloy|legering"),
    ("distributie", "Metaaldistributie & servicecentra", r"distribut|servicecent|service cent|stockholder|handel|steel trade|overname|acquisition|acquire|bds|stahlhandel"),
]


def month_range(month):
    y, m = map(int, month.split("-"))
    return y, m


def main():
    month = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime("%Y-%m")
    y, m = month_range(month)
    corp = ROOT / "tools" / "_corpus" / f"{month}.json"
    if not corp.exists():
        print("Corpus ophalen…")
        subprocess.check_call([sys.executable, str(ROOT / "tools" / "corpus.py"), month])
    items = json.loads(corp.read_text(encoding="utf-8"))
    cfg = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    steel = re.compile(cfg["steelPattern"], re.I)
    noise = re.compile(cfg["noisePattern"], re.I) if cfg.get("noisePattern") else None
    bucket = {s[0]: [] for s in SECTIONS}
    bucket["kort"] = []
    n = 0
    for a in sorted(items, key=lambda x: x["date"], reverse=True):
        if not a["date"].startswith(month):
            continue
        blob = a["title"] + " " + (a.get("text") or "")[:400]
        if not steel.search(blob) or (noise and noise.search(a["title"])):
            continue
        n += 1
        t = a["title"].lower()
        placed = False
        for sid, _title, pat in SECTIONS:
            if re.search(pat, t, re.I):
                bucket[sid].append(a); placed = True; break
        if not placed:
            bucket["kort"].append(a)
    drafts = ROOT / "drafts"
    drafts.mkdir(exist_ok=True)
    label = f"{MAANDEN[m-1].capitalize()} {y}"
    skeleton = {
        "month": month, "label": label,
        "status": "tussenstand",          # zet op "definitief" zodra de maand voorbij is
        "data_through": datetime.date.today().isoformat(),
        "published": datetime.date.today().isoformat(),
        "headline": "TODO: kop van de maand (feitelijk, uit de bronnen)",
        "standfirst": "TODO: ondertitel in een of twee zinnen",
        "summary": ["TODO: alinea 1 – marktbeeld met [[bron-id]]", "TODO: alinea 2", "TODO: alinea 3"],
        "figures": {"title": "Cijfers op een rij", "columns": ["Indicator", "Waarde", "Peildatum", "Ontwikkeling", "Bron"],
                    "rows": [["TODO indicator", "TODO waarde uit bron", "TODO datum", "TODO ontwikkeling", "[[bron-id]]"]],
                    "note": "Alle waarden komen uit de genoemde bronartikelen en zijn indicatief. Peildata verschillen per rij."},
        "sections": [{"id": sid, "title": title, "blocks": [{"type": "h3", "text": "TODO koppen"}, {"type": "p", "text": "TODO tekst met [[bron-id]]"}]} for sid, title, _ in SECTIONS]
                    + [{"id": "kort", "title": "Kort nieuws", "blocks": [{"type": "list", "items": ["**Land:** TODO korte zin.[[bron-id]]"]}]}],
        "sources": {"bron-id": {"source": "TODO", "date": f"{month}-01", "title": "TODO titel van het artikel", "url": "https://TODO"}},
    }
    (drafts / f"{month}.json").write_text(json.dumps(skeleton, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# Kandidaat-artikelen {label}", "", f"{n} staal-relevante artikelen. Rubriek-indeling is een eerste gok; schuif vrij.",
             "Gebruik het **id** als `[[id]]` in de tekst en neem het artikel op onder `sources` in het JSON-bestand.", ""]
    names = {s[0]: s[1] for s in SECTIONS}; names["kort"] = "Kort nieuws / overig"
    for sid, arts in bucket.items():
        lines += [f"## {names[sid]} ({len(arts)})", ""]
        for a in arts:
            slug = re.sub(r"[^a-z0-9]+", "_", a["title"].lower()).strip("_")[:24]
            lines.append(f"- `{slug}` · {a['date'][:10]} · {a['source']} · [{a['title']}]({a['link'].split('?')[0]})")
        lines.append("")
    (drafts / f"{month}-kandidaten.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Klaar: drafts/{month}.json en drafts/{month}-kandidaten.md ({n} artikelen).")
    print("Volgende stap: teksten schrijven, bestand naar editions/ verplaatsen, daarna python3 tools/build_site.py")


if __name__ == "__main__":
    main()
