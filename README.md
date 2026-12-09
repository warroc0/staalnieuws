# Staalnieuws

Een eenvoudige, statische nieuwssite over de staalindustrie (Nederlands en internationaal):
staalprijzen, Tata Steel IJmuiden, ArcelorMittal, Aperam, EU & CBAM, schroot en metaaldistributie.

Live site: https://warroc0.github.io/staalnieuws/

- **De Staalkrant** (voorpagina `/`): maandelijkse krant in eigen woorden, met bronverwijzingen. Edities: `/editie/2026-12/`, `/editie/2026-11/`, archief op `/editie/`.
- **Laatste nieuws** (`/nieuws/`): het doorlopende, live nieuwsoverzicht met zoeken en filters.

## De Staalkrant: maandelijkse editie

Een editie is één JSON-bestand in `editions/` (bijv. `editions/2026-12.json`). `tools/build_site.py` maakt daaruit statische HTML:
`/index.html` (voorpagina), `/editie/index.html` (archief) en `/editie/<maand>/index.html`.
Elke editie heeft: kop en inleiding, **In het kort**, een tabel **Cijfers op een rij**, en de rubrieken
*Marktbeeld & prijzen*, *Tata Steel, ArcelorMittal & Aperam*, *EU, CBAM & handelsmaatregelen*, *Schroot & grondstoffen*,
*Metaaldistributie & servicecentra* en *Kort nieuws*, plus een bronnenlijst. Het ontwerp (kolommen, serif-koppen) staat in
`journal.css`; de printstijl is ingesteld op A4, dus **Afdrukken / pdf** werkt rechtstreeks vanuit de browser.

### Regels voor de inhoud

- Alleen eigen samenvattingen in het Nederlands; geen tekst, logo of beeld van andere uitgevers overnemen.
- Elke bewering heeft een bronverwijzing `[[id]]`; die wordt een genummerd verwijsje dat direct naar het originele artikel linkt.
- Cijfers (prijzen, percentages, tonnages) alleen noemen als ze letterlijk in het genoemde artikel staan. Anders de trend in woorden beschrijven.
- Google Nieuws-items alleen gebruiken voor wat in de kop staat (veld `"via": "Google Nieuws"`).
- Een lopende maand krijgt `"status": "tussenstand"` en `"data_through"`; zet op `"definitief"` als de maand voorbij is.

### Volgende maand maken (stappen)

```bash
# 1. Concept + kandidaat-artikelen (haalt zelf de bronfeeds op; draai dit bij voorkeur in de eerste dagen van de maand)
python3 tools/new_edition.py 2027-01
#    -> drafts/2027-01.json (geraamte met TODO's) en drafts/2027-01-kandidaten.md (artikelen per rubriek, met links)

# 2. Volledige tekst van een artikel lezen om een samenvatting te schrijven
python3 tools/article.py <artikel-url> 3000

# 3. Schrijf de teksten in drafts/2027-01.json (kop, samenvatting, tabel, rubrieken, sources), zonder TODO's.
#    Controleer elk getal tegen het bronartikel.

# 4. Verplaats naar editions/ en bouw de site
mv drafts/2027-01.json editions/2027-01.json
python3 tools/build_site.py      # stopt bij onbekende of ongebruikte bron-id's en bij resterende TODO's

# 5. Controleer lokaal (python3 -m http.server) en publiceer
git add -A && git commit -m "Staalkrant januari 2027" && git push
```

`new_edition.py` schrijft zelf geen teksten; het bespaart het zoeken en indelen. Er draait **geen** automatische
publicatie (geen GitHub Actions): een nieuwe editie verschijnt pas na stap 5.
Vereist Python 3.12 of nieuwer; verder alleen de standaardbibliotheek.

## Laatste nieuws (live pagina): hoe het werkt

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

| Bestand | Doel |
|---|---|
| `index.html`, `editie/` , `sitemap.xml` | Gegenereerd door `tools/build_site.py` (niet met de hand bewerken) |
| `editions/*.json` | Inhoud per maandeditie |
| `journal.css` | Krantenlook en printstijl |
| `tools/build_site.py` | Bouwt voorpagina, archief en edities |
| `tools/new_edition.py` | Maakt concept voor de volgende maand |
| `tools/corpus.py`, `tools/article.py` | Artikelen en artikeltekst ophalen uit de bronfeeds |
| `nieuws/index.html`, `app.js`, `style.css` | Live nieuwspagina |
| `sources.json`, `news.json`, `fetch_news.py` | Bronnen, momentopname en generator voor de live pagina |
