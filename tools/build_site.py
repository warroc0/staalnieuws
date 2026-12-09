#!/usr/bin/env python3
"""Bouwt de krant (voorpagina, archief, edities) uit editions/*.json naar statische HTML.

Gebruik (vanuit de repo-root):  python3 tools/build_site.py
Alleen de Python 3-standaardbibliotheek is nodig.

Citaties: in de tekst staat [[id]]; dat wordt een genummerd bronverwijsje dat rechtstreeks naar het
originele artikel linkt. Onderaan elke editie staat de bronnenlijst met de volledige URL's (ook voor print/pdf).
"""
import html, json, re, glob, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://warroc0.github.io/staalnieuws/"
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
           "september", "oktober", "november", "december"]
FIRST_MONTH = (2026, 11)  # nr. 1 van jaargang 1
e = html.escape


def nl_date(iso):
    y, m, d = (int(x) for x in iso[:10].split("-"))
    return f"{d} {MAANDEN[m-1]} {y}"


def edition_no(month):
    y, m = (int(x) for x in month.split("-"))
    return (y - FIRST_MONTH[0]) * 12 + (m - FIRST_MONTH[1]) + 1


def inline(text, cites):
    """Escape + **vet** + [[id]] -> genummerd verwijsje (nummering op volgorde van eerste gebruik)."""
    out = e(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)

    def rep(m):
        sid = m.group(1)
        if sid not in cites["src"]:
            raise SystemExit(f"Onbekende bron-id: {sid}")
        if sid not in cites["order"]:
            cites["order"].append(sid)
        n = cites["order"].index(sid) + 1
        s = cites["src"][sid]
        tip = e(f'{s["source"]}, {nl_date(s["date"])}: {s["title"]}', quote=True)
        return (f'<sup class="cite"><a href="{e(s["url"], quote=True)}" target="_blank" rel="noopener" '
                f'title="{tip}">{n}</a></sup>')
    out = re.sub(r"\s*\[\[(\w+)\]\]", lambda m: rep(m), out)
    out = out.replace("</sup><sup", "</sup><sup class=\"sep\"></sup><sup")  # kleine ruimte tussen opeenvolgende verwijzingen
    return out


def head(title, desc, depth, extra_css="journal.css", canonical=""):
    up = "../" * depth
    return f"""<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc, quote=True)}">
<meta name="theme-color" content="#f6f1e7">
<meta property="og:title" content="{e(title, quote=True)}">
<meta property="og:description" content="{e(desc, quote=True)}">
<meta property="og:type" content="article">
{f'<link rel="canonical" href="{canonical}">' if canonical else ''}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='10' fill='%231b1b1b'/%3E%3Cpath d='M12 40h40v8H12zM18 28h28v8H18zM24 16h16v8H24z' fill='%23c8892b'/%3E%3C/svg%3E">
<link rel="stylesheet" href="{up}{extra_css}">
</head>
<body>
"""


def topnav(depth, current):
    up = "../" * depth
    def a(href, label, key):
        cls = ' aria-current="page"' if key == current else ""
        return f'<a href="{up}{href}"{cls}>{label}</a>'
    return f"""<nav class="topnav" aria-label="Hoofdmenu">
<a class="logo" href="{up}">Staalnieuws</a>
<span class="spacer"></span>
{a('', 'Voorpagina', 'home')}
{a('editie/', 'Archief', 'archief')}
{a('nieuws/', 'Laatste nieuws', 'nieuws')}
<button type="button" class="printbtn" onclick="window.print()">Afdrukken / pdf</button>
</nav>
"""


def footer(depth):
    return """<footer class="colofon">
<p><strong>Colofon.</strong> De Staalkrant is een maandelijks overzicht van Staalnieuws. Alle teksten zijn eigen samenvattingen in het Nederlands, gebaseerd op openbare artikelen van EUROMETAL, GMK Center, Industrielinqs, MetaalNieuws, Metaal Magazine en andere genoemde uitgevers.
Elk genummerd verwijsje leidt naar het originele artikel; de rechten op die artikelen liggen bij de uitgevers.</p>
<p>Cijfers komen uitsluitend uit de genoemde bronnen en zijn indicatief. Dit overzicht is geen advies voor inkoop, verkoop of belegging. Bronnen met de vermelding &lsquo;via Google Nieuws&rsquo; zijn alleen op basis van de kop gebruikt.</p>
</footer>
</body>
</html>
"""


def load_editions():
    eds = []
    for f in sorted(glob.glob(os.path.join(ROOT, "editions", "*.json"))):
        raw = open(f, encoding="utf-8").read()
        if "TODO" in raw:
            raise SystemExit(f"{f} bevat nog TODO's; werk de tekst af voor je bouwt.")
        ed = json.loads(raw)
        eds.append(ed)
    eds.sort(key=lambda x: x["month"], reverse=True)
    return eds


def render_blocks(blocks, cites):
    out = []
    for b in blocks:
        if b["type"] == "h3":
            out.append(f"<h3>{inline(b['text'], cites)}</h3>")
        elif b["type"] == "p":
            out.append(f"<p>{inline(b['text'], cites)}</p>")
        elif b["type"] == "list":
            out.append("<ul class='kort'>" + "".join(f"<li>{inline(i, cites)}</li>" for i in b["items"]) + "</ul>")
        else:
            raise SystemExit("Onbekend bloktype " + b["type"])
    return "\n".join(out)


def status_line(ed):
    if ed.get("status") == "tussenstand":
        return f"Tussenstand t/m {nl_date(ed['data_through'])}"
    return "Definitieve maandeditie"


def render_edition(ed, eds):
    month = ed["month"]
    cites = {"src": ed["sources"], "order": []}
    no = edition_no(month)
    title = f"De Staalkrant – {ed['label']}: {ed['headline']}"
    out = [head(title, ed["standfirst"], 2, canonical=f"{SITE}editie/{month}/")]
    out.append(topnav(2, "edities"))
    out.append('<main class="paper">')
    out.append(f"""<header class="masthead">
<p class="kicker">Maandelijks staaloverzicht · Nederland &amp; Europa</p>
<h1 class="nameplate">De Staalkrant</h1>
<p class="edline"><span>Jaargang 1 · nr. {no}</span><span class="ed-month">{e(ed['label'])}</span><span>{status_line(ed)}</span></p>
</header>""")
    out.append(f"""<section class="lead">
<h2 class="headline">{e(ed['headline'])}</h2>
<p class="standfirst">{inline(ed['standfirst'], cites)}</p>
</section>""")
    out.append('<section class="inshort"><h2 class="rubriek">In het kort</h2><div class="cols">')
    for p in ed["summary"]:
        out.append(f"<p>{inline(p, cites)}</p>")
    out.append("</div></section>")
    fg = ed["figures"]
    out.append(f'<section class="figures"><h2 class="rubriek">{e(fg["title"])}</h2><div class="tablewrap"><table><thead><tr>'
               + "".join(f"<th>{e(c)}</th>" for c in fg["columns"][:-1]) + "<th>Bron</th></tr></thead><tbody>")
    for r in fg["rows"]:
        out.append("<tr>" + "".join(f"<td>{inline(c, cites)}</td>" for c in r[:-1]) + f"<td class='src'>{inline(r[-1], cites).replace('<sup class=\"cite\">', '<span class=\"cite\">').replace('</sup>', '</span>')}</td></tr>")
    out.append(f"</tbody></table></div><p class='note'>{e(fg['note'])}</p></section>")
    toc = "".join(f'<li><a href="#{s["id"]}">{e(s["title"])}</a></li>' for s in ed["sections"])
    out.append(f'<nav class="toc" aria-label="In deze editie"><h2 class="rubriek">In deze editie</h2><ol>{toc}<li><a href="#bronnen">Bronnen</a></li></ol></nav>')
    for s in ed["sections"]:
        body = render_blocks(s["blocks"], cites)
        out.append(f'<section class="rubric" id="{s["id"]}"><h2 class="rubriek">{e(s["title"])}</h2><div class="cols">{body}</div></section>')
    if ed.get("outlook"):
        pass
    # bronnenlijst
    out.append('<section class="bronnen" id="bronnen"><h2 class="rubriek">Bronnen</h2><ol>')
    for i, sid in enumerate(cites["order"], 1):
        s = ed["sources"][sid]
        via = f' <em class="via">(via {e(s["via"])}, alleen kop)</em>' if s.get("via") else ""
        shown = s["url"] if "news.google.com" not in s["url"] else "news.google.com (doorverwijzing naar het artikel)"
        out.append(f'<li value="{i}"><a href="{e(s["url"], quote=True)}" target="_blank" rel="noopener">{e(s["title"])}</a> '
                   f'<span class="meta">– {e(s["source"])}, {nl_date(s["date"])}{via}</span>'
                   f'<span class="url">{e(shown)}</span></li>')
    unused = set(ed["sources"]) - set(cites["order"])
    if unused:
        raise SystemExit(f"Ongebruikte bronnen in {month}: {sorted(unused)}")
    out.append("</ol></section>")
    # vorige/volgende
    idx = [x["month"] for x in eds]
    i = idx.index(month)
    nav = []
    if i + 1 < len(eds):
        nav.append(f'<a class="prev" href="../{eds[i+1]["month"]}/">← {e(eds[i+1]["label"])}</a>')
    nav.append('<a href="../">Alle edities</a>')
    if i > 0:
        nav.append(f'<a class="next" href="../{eds[i-1]["month"]}/">{e(eds[i-1]["label"])} →</a>')
    out.append('<nav class="pager">' + "".join(nav) + "</nav>")
    out.append("</main>")
    out.append(footer(2))
    return "\n".join(out), cites


def render_archive(eds):
    out = [head("Archief – De Staalkrant", "Alle edities van De Staalkrant, het maandelijkse staaloverzicht van Staalnieuws.", 1, canonical=SITE + "editie/")]
    out.append(topnav(1, "archief"))
    out.append('<main class="paper"><header class="masthead small"><p class="kicker">Archief</p><h1 class="nameplate">De Staalkrant</h1><p class="edline"><span>Alle edities</span></p></header>')
    out.append('<ul class="archive">')
    for ed in eds:
        out.append(f'<li><a href="{ed["month"]}/"><span class="m">{e(ed["label"])}</span> <span class="n">nr. {edition_no(ed["month"])} · {status_line(ed)}</span></a><p class="h">{e(ed["headline"])}</p><p class="s">{e(re.sub(r"\[\[\w+\]\]", "", ed["standfirst"]))}</p></li>')
    out.append("</ul></main>")
    out.append(footer(1))
    return "\n".join(out)


def render_home(eds):
    ed = eds[0]
    cites = {"src": ed["sources"], "order": []}
    out = [head("Staalnieuws – De Staalkrant: maandelijks staaloverzicht", "De Staalkrant: elke maand een overzicht van staalprijzen, Tata Steel, ArcelorMittal, Aperam, EU en CBAM, schroot en metaaldistributie, met bronnen.", 0, canonical=SITE)]
    out.append(topnav(0, "home"))
    out.append('<main class="paper">')
    out.append(f"""<header class="masthead">
<p class="kicker">Maandelijks staaloverzicht · Nederland &amp; Europa</p>
<h1 class="nameplate">De Staalkrant</h1>
<p class="edline"><span>Jaargang 1 · nr. {edition_no(ed['month'])}</span><span class="ed-month">{e(ed['label'])}</span><span>{status_line(ed)}</span></p>
</header>""")
    first = ed["summary"][0]
    out.append(f"""<section class="lead">
<h2 class="headline"><a href="editie/{ed['month']}/">{e(ed['headline'])}</a></h2>
<p class="standfirst">{inline(ed['standfirst'], cites)}</p>
<div class="cols"><p>{inline(first, cites)}</p>
<p><a class="more" href="editie/{ed['month']}/">Lees de hele editie {e(ed['label'])} →</a></p></div>
</section>""")
    toc = "".join(f'<li><a href="editie/{ed["month"]}/#{s["id"]}">{e(s["title"])}</a></li>' for s in ed["sections"])
    out.append(f'<section class="toc front"><h2 class="rubriek">In deze editie</h2><ol>{toc}</ol></section>')
    out.append('<section class="rubric"><h2 class="rubriek">Eerdere edities</h2><ul class="archive">')
    for o in eds[1:] or []:
        out.append(f'<li><a href="editie/{o["month"]}/"><span class="m">{e(o["label"])}</span> <span class="n">nr. {edition_no(o["month"])}</span></a><p class="h">{e(o["headline"])}</p></li>')
    out.append('</ul><p><a href="editie/">Naar het volledige archief →</a></p></section>')
    # laatste nieuws teaser (momentopname)
    try:
        nj = json.load(open(os.path.join(ROOT, "news.json"), encoding="utf-8"))
        its = nj["items"][:8]
    except Exception:
        its = []
    out.append('<section class="rubric live"><h2 class="rubriek">Laatste nieuws</h2>')
    out.append('<p class="note">Los van de maandedities: het doorlopende nieuwsoverzicht met zoeken en filters. Hieronder een momentopname; op de nieuwspagina wordt het live opgehaald.</p><ul class="newslist">')
    for i in its:
        d = (i.get("published") or i.get("date") or "")[:10]
        ds = nl_date(d) if re.match(r"\d{4}-\d\d-\d\d", d) else ""
        out.append(f'<li><a href="{e(i["link"], quote=True)}" target="_blank" rel="noopener">{e(i["title"])}</a> <span class="meta">{e(i.get("source",""))}{" · " + ds if ds else ""}</span></li>')
    out.append('</ul><p><a class="more" href="nieuws/">Alle live nieuws →</a></p></section>')
    out.append("""<section class="rubric about"><h2 class="rubriek">Zo wordt De Staalkrant gemaakt</h2><div class="cols">
<p>Elke maand verzamelen we de belangrijkste staalberichten uit openbare nieuwsbronnen en vatten die in eigen woorden samen, per thema: marktbeeld en prijzen, de producenten, EU en CBAM, schroot en grondstoffen, metaaldistributie en kort nieuws.</p>
<p>Bij elke bewering staat een genummerd verwijsje naar het originele artikel. Cijfers worden alleen genoemd als ze in dat artikel staan; ontbreken ze, dan beschrijven we de ontwikkeling in woorden. Lopende maanden verschijnen als tussenstand.</p>
</div></section>""")
    out.append("</main>")
    out.append(footer(0))
    return "\n".join(out)


def render_live_nav_patch():
    pass


def write(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(content)
    print("geschreven:", path)


def main():
    eds = load_editions()
    if not eds:
        raise SystemExit("Geen edities in editions/")
    # edities
    for ed in eds:
        page, _ = render_edition(ed, eds)
        write(f"editie/{ed['month']}/index.html", page)
    write("editie/index.html", render_archive(eds))
    write("index.html", render_home(eds))
    # sitemap
    urls = [SITE, SITE + "editie/", SITE + "nieuws/"] + [f"{SITE}editie/{x['month']}/" for x in eds]
    today = datetime.date.today().isoformat()
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + \
         "".join(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n"
    write("sitemap.xml", sm)


if __name__ == "__main__":
    main()
