# Ela kaasa (elakaasa.ee): töökaart

Staatiline leht: mis spordivõistlusi Eestis kohapeal vaatamas saab käia. Python ehitab HTML-i (`build.py`), GitHub Actions
ehitab ja avaldab iga päev GitHub Pagesi. Omanik tahab hooldusele kulutada peaaegu null aega: lihtsus, automaatika, mitte
ühtegi tasulist teenust ega serverit. Vestlus ja tekstid on **eesti keeles**. Taust: `SPEC.md`, `docs/VISION.md`.

**Teekaart:** `ROADMAP.md` (põhimõtted ja punktide järjekord; iga punkt: esita plaan, oota omaniku kinnitust, siis kood).

## Käsud
- Testid: `python -m unittest discover -s tests` (~20 s, peavad enne iga commit'i läbima)
- Ehitus kohapeal: `python build.py --offline` (5 s, kasutab salvestatud `data/`, tulemus `dist/`, gitignore'is)
- Lighthouse (mobiil): `python build.py --offline`, `cd dist && python3 -m http.server 8765 &`, `npx lighthouse http://localhost:8765/ --only-categories=performance,accessibility,best-practices,seo`
  (Chromium: `CHROME_PATH=/opt/pw-browsers/chromium`, lipud `--headless=new --no-sandbox`). Eesmärk: kõik ≥ 95 (mõõdetud 2026-11-26: 99–100, Best Practices 96:
  kohalikul serveril Cloudflare'i analüütika CORS-viga, päris lehel seda pole). Värvikontrast ≥ 4.5:1 (test kontrollib ala värve).
- Täisehitus võrguga käib ainult Actionsis hommikul (cron) ja käsitsi käivitamisel (~10 min, enamus on allikate viisakas ooteaeg). `data/` ja `archive/` commit'ib
  töövoog („Andmete uuendus …“): neid käsitsi ei muuda. Merge'i järel (push, automaatne merge) ehitab töövoog lehe
  salvestatud andmetest (`--offline`, omanik/koordinaator 2026-12-22): allikaid küsitakse üks kord päevas. Võrguga kogumine kirjutab `data/kogutud.txt` (kuupäev); hilinev ajastatud käivitus, mis näeb tänast kuupäeva, ehitab salvestatud andmetest.

## Kus mis on
- `sports.toml`: **alade register** (üks ala = üks `[[sport]]` plokk: nimi, käänded, värv, rühm, allikate lingid,
  Delfi/Go3/ERR kava tuvastus). Sellest tuleb kõik: `scrapers/sports.py` → model, build, CSS/JS (markerid `/* @sports:… */` failides
  `site/style.css` ja `site/kalender.js` täidab `build.py`), kavad.
- `scrapers/<allikas>.py`: adapter (`fetch(fetcher)` ja `parse(html)`), `config.toml` `[[source]]`: allikas, hooaeg, tasemed
- `scrapers/model.py`: `Event` (valikulised väljad: `end`, `video`, `note`), tasemed `LEVELS` (1 tipp, 2 esi, 3 peidetud, 4 noored, 5 koondised)
- `venues.toml`: saalid (peavad olema siin ja linn `config.toml` `[geo]` all; test kontrollib), `config.toml [geo] foreign`: välismaa kohad
- `kasitsi.toml`: käsitsi lisatud mängud (otsinguagent); `allikad.toml`: allikate register; `ulekanded.toml` + `ulekanded.py`:
  kes mida näitab, kavad (Delfi, ERR, Go3), `[[koduhall]]` (kava rida → mäng)
- `build.py` (ehitus, leht, sitemap, mängulehed `/m/<id>/` KÕIGIL mängudel, ala- ja liigalehed `/<ala>/…`; `game_title`, `event_ld`),
  **võistkonna lehed `/meeskond/<ala>/<nimi>/`** (`site/meeskond.html`, `Ulevaated.meeskonna_leht`, ~385 lehte, tulemusega meeskonnaalad): hooaja bilanss, vorm täppidena, eelseisvad mängud ja viimased tulemused, liigalingid, tugevusnumber ainult lubatud alal ja tasemel; mängu leht lingib mõlemale meeskonnale, liigalehe tabel meeskonnanimedele; sitemapis ainult eelseisvate mängudega meeskonnad, teised noindex.
  **kalendri rida viib mängu lehele** (`/m/<id>/`, allika link on mängu lehel); **`/liigad/`** = kõigi alade ja liigade ülevaade (menüüs „Liigad“, `site/liigad.html`), **`/meistrivoistlused/`** = kõigi alade Eesti MV + Eestis peetavad MM/EM (`championship_kind`, `site/meistrivoistlused.html`, link liigade lehelt ja MV mängulehtedelt); võistluse (ürituse ala) pealkiri „Ala: nimi | kuupäevad | koht“ (`event_name`),
  `site/*.html` (`game.html` mängulehed, `list.html` ala- ja liigalehed), `site/style.css`, `site/app.js`, `site/kalender.js`
- `site/praktikum/`: eraldiseisev praktikumi alamleht `/praktikum/` (omaniku TalTechi praktikum, tegi ChatGPT, avaldatud 2026-11-27): staatiline `index.html` + `assets/` (PDF, DOCX),
  `build.py` kopeerib kausta `site/praktikum/` väljundisse; `noindex, nofollow, noarchive`, sitemapis, menüüs ja statistikas pole, test `test_praktikum_is_private_from_navigation_and_search`.
  **Avalik** (GitHub Pages ei piira ligipääsu), seega ei pane sinna isikuandmeid ega salajast. Uus fail: pane `assets/` alla ja lisa link `index.html`-i.
- `site/lopueksam/`: **lõpueksami trenn** `/lopueksam/` (omaniku ja sõprade laste matemaatika- ja eesti keele trenn, 2026-12-04): `build.py` `write_lopueksam` kopeerib kausta (v.a `_*`, `*.md`, `lapsed.txt`) ja teeb mallist `_laps.html` lehe `/lopueksam/<KOOD>/` igale koodile failis `lapsed.txt`. noindex, menüüs ja saidikaardis pole, test `test_lopueksam_is_private_and_has_kid_pages`. Edetabel: `lt.js` (Firebase Firestore REST, ainult kood + tehtud ülesannete arv), seadistus ja reeglid `site/lopueksam/LOEMIND.md`. Lastel ainult initsiaalid, mitte nimed.
- `analuus/` + `meeskonnad.toml` + `raportid/`: andmepõhine analüüs (kiirstart: `python -m analuus.nadalaraport --stdout`). `tulemus.py` ühtlustab võit/kaotus/viik/vahe ala kaupa,
  `meeskonnad.py` ühtlustab meeskonnanimed (`meeskonnad.toml` aliased; kandidaadid: `python -m analuus.meeskonnad`), `lood.py` detektorid (üllatused tabeli järgi,
  seeriad, tasavägised, rekordid), `nadalaraport.py` kirjutab `raportid/<nädal>.md` ja `.json` (töövoog igal ehitusel; sama nädal kirjutatakse üle). Tulemused on ainult
  7 alal, jalgpall on 92% neist; tabelit andmetes pole (arvutatakse), seetõttu loe `analuus/lood.py` docstringi enne tulemuste tõlgendamist.
- `paigad.toml` + `analuus/paigad.py` + `analuus/geokodeeri.py`: toimumiskohtade tabel: **paik** = üks või mitu `venues.toml` kohta ühe koordinaadiga (duplikaadid seotud),
  `tapsus` = `tapne` (OSM spordiobjekt, nimi ühtib) | `umbes` (lähedal olev objekt, asula, kool) | `linn` (ainult linna keskpunkt). Uus koht lehel:
  `python -m analuus.paigad --puudu`, siis `python -m analuus.geokodeeri` (Nominatim, 1 päring sekundis) ja lisa tulemus `paigad.toml`-i; test nõuab ≥ 95% mängudest paigaga.
- **Kaart, `/analuus/`, mängu lehe ülevaade, tõenäosused, liigatabel, võrkpalli statistika ja mudelid, faktileht ja agendi
  kommentaarid, peetud mängu kokkuvõte ja `/eile/`: üksikasjad ja omaniku otsused failis `docs/ANALUUS.md`** (loe asjakohane lõik enne
  nende failide muutmist). Lühidalt: `analuus/kaart.py` (`/kaart/`, Leaflet oma koopiana), `analuus/ulevaade.py` (mängu lehe lugu),
  `analuus/ennustus.py` (Elo, testitud ainult jalgpallil), `analuus/sideout.py` (võrkpalli ennustus), `vorkpall_statistika.py`,
  `vorkpall_tabelid.py` (ametlik tabel), `analuus/faktileht.py` + `analuus/kommentaar.py` (agendi tekstid, `kommentaarid/JUHEND.md`),
  `analuus/kokkuvote.py` (võrkpall, käsipall, saalihoki ja lühidalt saalijalgpall; käik `kasipall_kaik.py`, `saalihoki_kaik.py`, laused `analuus/kasipall_lugu.py`, `analuus/saalihoki_lugu.py`). Püsivad reeglid: **ainult arvutatud faktid**; tõenäosused ainult tase 1–2 (noored, madalamad, koondised mitte);
  „Mudeli hinnang“, mitte kihlveo nõuanne; **mängijate, treenerite ja kohtunike nimesid ei loeta ega salvestata** (rollid ilma nimedeta
  lubatud; individuaalalade erand: nimereegel all „Reeglid“); tabelipõhised väited ametliku tabeli järgi; seeria ütleb ulatuse (liigas / kõigis võistlustes); hallide järjestust ei avaldata;
  halli efekt pole põhjuslik.
- `ics.py` + `site/kalendrid.html` + `site/_ics.html`: **iCal-voog** (roadmap 1): `ics/<meeskond|hall|liiga|ala|linn>/….ics` ja `m/<id>/mang.ics` (ainult eelseisvad), `/kalendrid/` ülevaade (menüüs „Kalendrid“). Ajad UTC-s (suve-/talveaeg õige), kellaajata ja mitmepäevased täispäevasena, `UID = <mängu id>@host`, `SEQUENCE` arhiivi muudatuste arvust (`archive.change_counts`), `GEO` ainult `tapne` paikadel (aadresse andmetes pole), `webcal://` tellimus + `.ics` allalaadimine. Linnavood: `-tipp` (tase 1, 2, koondised) ja `-koik`. Märkus: mängu kuupäeva muutus annab uue id (uus UID). Test `tests/test_ics.py`.
- `instagram.py` + `site/fonts/inter/`: **iganädalane Instagrami karussell** (Tallinna mängud, tase 1, 2, koondised; Pillow, Inter OFL; ainult tekst/kujundid/ala värvid, logod ja fotod keelatud). Andmed → slaidi mudel (`koosta`, taaskasutatav nt videoks) → PNG (`renderda`). Alla 3 mängu: ei tehta. `build.py` kirjutab `dist/instagram/<nädal>/` (+ZIP, noindex, robots Disallow, lingita); viga → `instagram_viga.txt` → töövoog avab Issue (silt `instagram`); artifact esmaspäeval/dispatch'il. Postitab omanik ise (README). Test `tests/test_instagram.py`.
- `valismangud.py` + `data/valismangud.json`: **Eesti meeskonnad välismaal (telekavast)**. Kava rida, millega ükski kalendri mäng ei seostu: koondis (täpselt „Eesti“ + U-vanus/mehed/naised, mõlemal pool) või `ulekanded.toml` `[[valismeeskond]]` klubi KÜLALISENA, kui kodumeeskond ei ole Eesti meeskond (koondis, `[[valismeeskond]]`/`[[koduhall]]` klubi või meie andmetes Eestis kodumänguga meeskond). Mitu kanalit liidetakse üheks reaks. Näidatakse iga päeva lõpus kokkuvolditud osas (`details.valis`, ka JS-vaated, `kalender.json` võti `valis`), ala filter kehtib, tase/piirkond mitte; link viib kanali kavale, mängu lehte ei ole. **Ei ole `events`-is**: ei mõjuta kaarti, tabeleid, analüüsi, Instagrami, mängulehti ega sitemapi. Eraldi iCal-voog `ics/valismaal.ics`. Salvestus uueneb võrguga ehitusel (`update`: kavast kadunud tulevased kustuvad, kava ebaõnnestumisel jäävad). Klubide nimekiri on käsitsi hooldatav. Test `tests/test_valismangud.py`.
- `ilm.py`: **ilmaprognoos** (Open-Meteo, tasuta, CC BY 4.0: viitamine lehel on kohustus, ainult mittekommertskasutus): mängu ajaks temperatuur, sademed, tuul ja õhurõhk (pressure_msl) kõigil mängudel (ka siseruumis: ilm mõjutab teekonda). Päring ehituse ajal (kuni 50 koordinaati korraga, kilomeetri täpsus, `paigad.toml`), ainult võrguga ehitusel ja ainult mängudele, mis algavad täna kuni 15 päeva pärast ja millel on kellaaeg; prognoos salvestub `data/ilm.json`-i ja sama päeva võrguta ehitus kasutab seda. Näidatakse päevaloendi real (`.wx`, ka `kalender.json` võtmed `wx`/`wt`) ja mängu lehel („Ilm mängu ajal“); kaardil ja iCalis mitte. Viga ei tohi ehitust katki teha. Test `tests/test_ilm.py`.
- `votan_osa/` + `votan_osa_alad.toml` + `data/votan_osa.json`: **„Võtan osa“** (osalemisüritused), varjatud arendus, lüliti
  `config.toml [features] votan_osa` (`off` | `peidetud` | `avalik`, avalikuks ainult omaniku loal). Üksikasjad: `docs/VOTAN_OSA.md`.
- `ibu.py` + `analuus/laskesuusatamine.py` + `data/ibu.json`: **laskesuusatamise MM-i eelvaade ja kokkuvõte** (IBU leht `biathlonworld.com`, `__NEXT_DATA__`; andmeliides `api.biathlonresults.com` nõuab alates 29.12 sisselogimist, ei kasutata): ainult Eesti read (koht, tiir, vahe, teatesõidu vahetused), võistlejate arv, esikolmiku riigid; nimi ainult nimereegli järgi (vanus sportlase lehelt ainult mälus; faili jõuab ainult täiskasvanu nimi, mitte sünnikuupäev ega IBUId). Täpitähed: `ibu.OIGE_KIRJAPILT`. Seos kalendriga algusaja järgi (`kasitsi.toml` liiga „Laskesuusatamine“). Toomine ainult võrguga ehitusel, ainult lõppenud ja salvestamata võistlused. Test `tests/test_ibu.py`.
- `fis_nk.py` + `analuus/kahevoistlus.py` + `data/fis_kahevoistlus.json`: **kahevõistluse MK Otepää etapi eelvaade ja kokkuvõte** (FIS `fis-ski.com/DB/`, robots lubab): hooaja MK individuaalvõistluste esikolmik ja Eesti read, üldarvestuse esiviisik ja Eesti, mullune Otepää etapp. Nimi ainult siis, kui sünniaasta on ≥ 19 aastat enne võistluse aastat (FIS annab ainult aasta); üldarvestuses nimi ainult siis, kui sportlane on hooaja tulemustes täiskasvanuna. Seos kalendriga (`kasitsi.toml` „Kahevõistluse MK: naiste|meeste <liik>“) kuupäeva, soo ja liigi järgi. Toomine ainult võrguga ehitusel. Test `tests/test_fis_nk.py`.
- `fis_jmm.py` + `analuus/jmm.py` + `data/fis_jmm.json`: **põhja suusaalade juunioride ja U23 MM Otepää 2027** (FIS `/DB/`): `kasitsi.toml` 22 võistlust („Juunioride ja U23 MM, <ala>: …“), eelvaade mullusest MM-ist (Lillehammer 2026) ja kokkuvõte, **ainult riigid ja kohad, nimesid ei loeta**. Seos kuupäeva, ala, klassi, soo ja liigi järgi. Test `tests/test_fis_jmm.py`.
- `kurling.toml` + `analuus/kurling.py`: **kurlingu turniiri ajalugu** (käsitsi, riikide kaupa, nimedeta): Tallinna jaanuari segapaaride turniiri eelvaade; uue aasta tulemus lisa pärast turniiri (curlingzone). Test `tests/test_kurling.py`.
- `iluuisutamine.toml` + `analuus/iluuisutamine.py`: **iluuisutamise võistluse lehe ajakava ja kokkuvõte** (käsitsi, uisuliidu uudised + results.isu.org, vt SOURCES.md → Uisutamine): seos nime ja alguskuupäeva järgi; enne ajakava, avaldatud osalejate hooaja parimad ISU võistlustel ja ISU tiitlid, pärast võitja, vahe, lühikava koht vs lõppkoht, poodium, ISU tiitlid. Nimi ainult `[[sportlane]]` all (ISU leht, vanus kontrollitud, nimereegli iluuisutamise erand). Test `tests/test_iluuisutamine.py`.
- `ujumine.py` + `analuus/ujumine.py` + `data/ujumine.json`: **ujumise Eesti MV kokkuvõte** (live.swimrankings.net PDF-id, pypdf; vt SOURCES.md → Ujumine): klubide medalid (ainult vanuseklass „Open“), Eesti rekordid, World Aquaticsi punktide parimad, mitu tiitlit ühel ujujal, mitu tiitlit noortel. Toomine ainult võrguga ehitusel, lõppenud ja salvestamata täiskasvanute MV-l (mitte masters, noored), seos kalendriga alguspäeva ja nime järgi. Ujumise kellaajad ja nimekirjast kadunud võistluste kontroll: `scrapers/ujumine_eul.py`. Test `tests/test_ujumine.py` (fixture'ites alla 19-aastaste nimed asendatud).
- `kergejoustik.py` + `kergejoustik.toml` + `analuus/kergejoustik.py` + `data/kergejoustik.json`: **kergejõustiku võistluse eelvaade (eelmine kord) ja kokkuvõte** EKJL-i tulemuste PDF-idest (ekjl.ee/statistika/tulemused, robots lubab; sportos ja OpenTrack mitte): osalejad, alade võitjate tulemus ja klubi, mitmevõistluse kokkuvõte, karikavõistluste klubide punktiarvestus, noorte MV klubide alavõidud. Seos `kergejoustik.toml` kaudu (`eelmine` PDF käsitsi, tänavune otsitakse kuupäeva ja nime järgi). Nimi ainult `nimed = true` (täiskasvanute Eesti MV), täiskasvanute arvestuses ja PDF-i sünnikuupäeva järgi ≥ 18; sünnikuupäeva ei salvestata. PDF-i „ti“ ligatuuri viga parandab `parandus`. Toomine ainult võrguga ehitusel. Test `tests/test_kergejoustik.py`.
- `voistlusinfo.toml` + `analuus/voistlusinfo.py`: **võistluse teave ametlikust juhendist** (käsitsi: algusaeg `kellaaeg` kellaajata kalendrikirjele, kaaluklassid, alagrupid jms), eelvaade enne võistlust, kui muud ülevaadet pole. Praegu judo Eesti MV ja sulgpalli EM-i sessioonid. Test `tests/test_voistlusinfo.py`.
- `ogimage.py` + `site/fonts/`: mängu OG-pilt (Pillow, DejaVu; igale eelseisvale mängule `m/<id>/og.png`, muul juhul üldine `og.png`)
- `scripts/tulemuste_audit.py`: **tulemuste audit** (`python scripts/tulemuste_audit.py [jalgpall|saalijalgpall|vorkpall]`): meie tulemustest arvutatud tabel vs allika ametlik tabel (jalgpall.ee, DataProject). Käivita pärast iga tulemusi lugeva adapteri muutust ja uue allika lisamisel; „sama mängude arvuga erineb“ = adapteri viga (nihe, vale suund), „meil vähem mänge“ = tehnilised tulemused, mida kalender ei näita.
- `scripts/`: `automerge_check.py` (agendi PR-i kontroll), `report_issues.py` (katkised allikad → GitHub Issue ja rida `MAINTENANCE.md`-i),
  `maintenance_log.py` (hoolduslogi ja kokkuvõte)
- `SOURCES.md`: **allikate otsused ala kaupa** (miks midagi kasutatakse või jäetakse välja). Loe ainult asjakohane osa
  (`grep -n "^## " SOURCES.md`), mitte kogu faili.

## Reeglid
- **Allikas peab olema avalik ja robots.txt lubab** (kontrolli enne iga uut allikat). Korvpalliliidu lehed (basket.ee,
  estlatbl.com) keelavad robotid: neid ei koguta, ka mitte käsitsi. Sotsiaalmeedia ei ole allikas. Isikuandmeid (mängijad,
  treenerid) ei lisata, v.a **Nimereegel (omanik 2026-12-28):** sportlase nime ja ametlikku tulemust võib kasutada ainult täiskasvanute tippvõistlustel (MM, EM, MK, täiskasvanute Eesti meistrivõistlused) ja ainult siis, kui sportlane on võistluse päeval vähemalt 18-aastane ja vanus on allikast teada; teadmata vanus → nimi jääb välja. **Iluuisutamise erand (omanik 2026-12-28):** piir on 17 (ISU täiskasvanute klassi alampiir alates 2024/25), vanus ISU sportlase lehelt (`iluuisutamine.toml`); tippvõistlused on lisaks ka Tallink Hotels Cup ja Crystal Skate Spring täiskasvanute klassis. **Ujumine (2026-12-28):** allikas annab ainult sünniaasta, seega nimi ainult siis, kui sünniaasta on vähemalt 19 aastat enne võistluse aastat; noorem on „<klubi> ujuja“ ilma sünniaastata (`ujumine.py`). Pallimängudes (mängijad, treenerid, kohtunikud) nimesid endiselt ei kasutata. Ainult Eestis toimuv; **ainus erand (omanik 2026-12-01):** Eesti koondised ja klubid välismaal, ainult telekavast (Delfi TV, ERR, Go3) ja eraldi osas „Eesti meeskonnad välismaal“, mitte kalendri mänguna (vt `valismangud.py`). Iga allikas: viisakas päring, ühe päeva jooksul üks (`config.toml [http]`).
- Iga uue adapteri jaoks **fixture-test** (`tests/fixtures/…`, `tests/test_<allikas>.py`), fixture on päris lehe lühendatud HTML.
- Üritusalad (`event = true`): `home` = ürituse nimi, `away` tühi. Mitmepäevasel on `end`.
- **Hooldus:** kui parandad katkist allikat või teed muu hoolduse (PR), lisa rida `MAINTENANCE.md` tabelisse „Käsitsi hooldus“
  (kuupäev | mis oli katki | parandus + PR). Automaatsete Issue'de logi ja kokkuvõte täituvad ise (`scripts/report_issues.py`).
- Kõik vahele jäetud allikad ja põhjus kirjuta `SOURCES.md`-i; ka allikate register `allikad.toml` ja README „järgmised alad“.
- Commit'i sõnum eesti keeles, ühe rea kokkuvõte + lühike loend; lõppu eeldatud attribuutiread. **Püsiv luba (omanik 2026-11-26): PR-i teeb ja merge'ib (squash) agent ise, küsimata**,
  kui testid läbivad; seejärel kontrolli ehituse tulemust (Actions) ja anna lühike kokkuvõte. Jätkuvalt omaniku käsitsi samm: kontod (Search Console, Cloudflare).

## Alamagendid (`.claude/agents/`, omanik 2026-11-26 lubas kasutada töö keerukuse järgi)
- `allika-adapter` (Sonnet): uus allikas või ala mustri järgi (kontroll robots.txt-ga, adapter, fixture-test, seadistus, päris vastuse vastu proov). Ei tee PR-i.
- `ulevaataja` (Opus): loeb muudatuse üle enne merge'i (korrektsus, reeglid, testid, ehituse ja lehe mõju); ei muuda midagi.
- Põhisessioon teeb arhitektuuri, ümberehitused ja raske silumise ise; mustritööd ja kiired kontrollid võib delegeerida. Uus alamagent: fail
  `.claude/agents/<nimi>.md` (frontmatter `name`, `description`, `tools`, `model`); ainult need kaustas on repos, ülejäänud `.claude/` on gitignore'is.

## Uue ala lisamine (kontrollnimekiri)
1. `sports.toml`: uus `[[sport]]` (+ vajadusel `[[group]]`). Test `tests/test_alad.py` ja `tests/test_sports_register.py` kontrollivad.
2. Kui on adapter: `scrapers/<nimi>.py` + `config.toml [[source]]` (+ `venues.toml`, `[geo] foreign`/`place`) + fixture-test.
   Kui mitte: võistlused lisab agent `kasitsi.toml`-i, ainult `allikad.toml` kirje (`kasutus = "agent"`).
3. `allikad.toml` kirje, `SOURCES.md` osa, README järgmiste alade loend. Lõpuks testid.

## Uue allika lisamine olemasolevale alale
Adapter + `config.toml [[source]]` (`competitions` = „Meist“ tabel ja seire; `check = false` harva toimuvatel) +
venues + fixture-test + `allikad.toml` + `SOURCES.md`. Dedupe (`build.dedupe`) liidab sama mängu mitmest allikast.
