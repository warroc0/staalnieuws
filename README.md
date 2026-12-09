# Staalnieuws

Een eenvoudige, statische nieuwssite over de staalindustrie (Nederlands en internationaal):
staalprijzen, Tata Steel IJmuiden, ArcelorMittal, Aperam, EU & CBAM, schroot en metaaldistributie.

Live site: https://warroc0.github.io/staalnieuws/

## Hoe het werkt

- **Live in de browser.** Bij het openen van de pagina haalt `app.js` de RSS-feeds uit `sources.json`
  op via de gratis, openbare CORS-proxy `allorigins.hexlet.app`. Zo is het nieuws altijd actueel,
  zonder server en zonder GitHub Actions. De pagina vernieuwt zichzelf elke 15 minuten en met de knop **Vernieuwen**.
- **Momentopname als reserve.** `news.json` bevat een momentopname van het nieuws. Die wordt direct getoond
  en blijft zichtbaar als de proxy of een bron niet bereikbaar is. De statusregel bovenaan laat zien
  of je live nieuws of de momentopname ziet.
- **Filters.** Zoekveld plus categorieknoppen (Nederlands, Internationaal, Staalprijzen, ArcelorMittal,
  Tata Steel IJmuiden, Aperam, EU & CBAM, Schroot, Metaaldistributie).

Alle berichten komen uit openbare RSS-feeds en linken naar het originele artikel.

## Bronnen

| Bron | Wat |
|---|---|
| Google Nieuws (NL) | Zoekopdrachten: "Tata Steel", "groen staal", staalindustrie/staalprijzen/staalhandel, Aperam, CBAM + staal |
| Google News (EN) | Zoekopdrachten: "steel prices", steel/ferrous scrap, EU/European steel, ArcelorMittal, steel/metal distribution |
| EUROMETAL | Europese staaldistributie en -handel |
| GMK Center | Internationale staalmarkt (prijzen, handel, grondstoffen) |
| Industrielinqs | Nederlandse industrie, o.a. staalindustrie |
| MetaalNieuws | Nederlandse metaalindustrie |
| Metaal Magazine | Nederlandse metaalbewerking en -handel |

Berichten die niet over staal gaan (bijv. personen met de naam "Staal", schaaktoernooien, beurskoers-ruis)
worden eruit gefilterd met de patronen in `sources.json`. Bijna-gelijke koppen van verschillende uitgevers
worden samengevoegd.

## Momentopname verversen

```bash
cd staalnieuws
python3 fetch_news.py      # alleen Python 3-standaardbibliotheek nodig
git add news.json
git commit -m "Momentopname staalnieuws verversen"
git push
```

`fetch_news.py` gebruikt dezelfde bronnen en filterregels als de website (`sources.json`).

## Bestanden

- `index.html`, `style.css`, `app.js` – de website
- `sources.json` – bronnen (RSS-feeds), categorieën en filterpatronen
- `news.json` – momentopname van het nieuws (reserve)
- `fetch_news.py` – script om de momentopname te verversen
