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
- Täisehitus võrguga käib ainult Actionsis (8–12 min, enamus on allikate viisakas ooteaeg). `data/` ja `archive/` commit'ib
  töövoog („Andmete uuendus …“): neid käsitsi ei muuda.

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
  **kalendri rida viib mängu lehele** (`/m/<id>/`, allika link on mängu lehel); **`/liigad/`** = kõigi alade ja liigade ülevaade (menüüs „Liigad“, `site/liigad.html`),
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
- `analuus/kaart.py` + `site/kaart.html` + `site/kaart.js` + `site/vendor/leaflet/`: spordikaart `/kaart/` (Leaflet 1.9.4 oma koopiana, ei CDN-i; aluskaart OSM-i standardplaadid heledaks CSS-filtriga:
  CARTO `light_all` nõuab 2026. aastast API võtit ja annab vesimärgiga plaadi). Ringid paikade kaupa (suurus = mängude arv ajaaknas, värv = peamine ala), vaated päev ja nädal (7 päeva alates valitud kuupäevast; filtrid kehtivad terve vahemiku peale, nimekiri kellaaja järgi, nädalal päevapealkirjadega, iga rida viib mängulehele). Alanupul on mängude arv valitud vahemikus, tühjad on hallid ja lõpus. `kaart/andmed.json` (paigad, linnad, mängud reana koos id-ga) ja `kaart/tekstid.json` (pealkirjad, laetakse hiljem).
  Mobiilis kaart kohe päise all ja filtrid kokkuvolditud ribas „Filtrid (N aktiivset)“ (CSS `order`); algvaade Tallinn või `?linn=`/localStorage `spordikavad-linn`; nupp „Kogu Eesti“; **seis on URL-is** (v=paev|nadal, d, a, l, tbc, c, z; pushState/popstate). Mobiilis jääb kaart filtreid avades ekraani ülaossa (sticky).
  Ring ja nimekirja rida tõstavad teineteist esile, ringi klõps kerib nimekirja. Ainult nähtavad tasemed.
- `/analuus/` (`site/analuus.html`, `kaart.ehita_analuus`): **nädala lood** (`nadalaraport.lehe_lood`: viimane täisnädal, ainult tase 1–2 ja koondised loetelus, noored/madalamad ainult arvuna) ja **mudeli aus tulemuslikkus** (`analuus/tulemuslikkus.py`: jalgpall tase 1–2 liigamängud, ennustus ainult varasemate tulemustega, Brier vs sagedus, täpsus vs tabeli valik, kalibratsioon, liigati; väited on arvutatud tingimustega), uueneb igal ehitusel; indekseeritav, sitemapis. **Kodueelis ala kaupa ja halli mõju kokkuvõte** (`analuus/kodueelis.py`, omaniku otsus 2026-12-01): kodu-%, viik-%, külalise-% ja kodueelis (kodu-% − külalise-%, 95% vahemik) kõigil tulemusega aladel (alla 100 mängu märgitud „andmeid vähe“, ikkagi näidatud) ning lõik, mitu hallist 37-st lahkub keskmisest rohkem kui juhuse korral oodata. **Hallide järjestust ei avaldata** (mitmene testimine, väikesed valimid).
  `analuus/halliefekt.py`: halli efekt = meeskonna kodu-% hallis miinus sama meeskonna võõrsil-% samal hooajal (kaalutud, viik eraldi, Newcombe'i vahemik; välistab koondised, turniirid/karika, mitte-regulaarkasutajad);
  raport: `python -m analuus.halliefekt --koht Wismari`. **Mitte põhjuslik.**
- `analuus/ennustus.py` + `analuus/tagasivaatav.py` + `analuus/ulevaade.py`: Elo-tüüpi tugevusnumber (jalgpall, võit/viik/kaotus), tagasivaatav test (`python -m analuus.tagasivaatav --kontroll`: parameetrid valitakse teistel liigadel, ennustus ainult varasemate mängudega) ja
  **mängu lehe automaatne ülevaade** (`site/game.html`): kõigil meeskonnamängude aladel faktid (vorm, arvutatud tabelikoht, omavahelised mängud, koht, mõlema järgmine mäng).
  Mängu lehe ülevaade on **lugu, mitte andmekaart**: pealause (`_kokku_enne`/`_kokku_parast`: huvitavaim nurk (seeria, omavaheliste mängude ülekaal, tabeli tipp vs põhi) + mudeli lause), tõenäosuse riba, vorm täppidena, kuni 3 fakti ja kokkuvolditav „Täpsemalt“ (kogu detailne tekst + täpsustused). Nimesid ei käänata (laused on nimetavas). Mängu lehe ülaosas „Ala › Liiga“ (`crumbs`).
  **Skoorid ja puhkus** (`_punktid_osa`, `_puhkus_osa`, test `tests/test_ulevaade_skoorid.py`): „Täpsemalt“ all hooaja keskmiselt visatud/lastud skoorid (ala ühik: punkt/värav; võrkpallil mitte), viimase 5 mängu vahe, suurim võit/kaotus, kodu-/võõrsilbilanss (≥ 3 mängu) ja puhkepäevad eelmisest mängust (ainult meie andmestikust, päris puhkus võib olla lühem; fakt „mängis alles N päeva tagasi“ kuni 2 päeva). Faktid, mitte pealause.
  **Tõenäosused (ennustus) kõigil tulemusega võistkonnaaladel, tase 1–2** (`ulevaade.ENNUSTA`, `ENNUSTUSE_TASEMED`; omaniku otsus 2026-12-02: mudel kõigile aladele, varem ainult jalgpall ja võrkpall; otsus 2026-11-28 kehtib edasi: noored, madalamad liigad ja koondised ei saa tõenäosusi, ei enne ega pärast mängu). **Ainult jalgpalli mudel on testitud**; teiste alade (korvpall, käsipall, jäähoki, saalihoki, saalijalgpall, võrkpall) parameetrid on mõõdukad vaikeväärtused, leht ütleb „ala mudelit ei ole testitud“ ja ennustus tuleb alles, kui mõlemal meeskonnal on liigas ≥ 3 mängu (praegu andmeid vähe).
  Ennustusel on tekst „Mudeli hinnang“ ja „ei ole kihlveo nõuanne“; võrkpalli mudel on **testimata** (andmeid vähe) ja lehel on see täpsustusena; kevadel teha sama tagasivaatav test kui jalgpallil.
  **Liigalehe „meie tabel“** (`list.html`, `Ulevaated.tabel`): samal alal ja tasemel (jalgpall, võrkpall; tase 1–2; karikad, turniirid ja finaalid välja) järjestus meie tugevushinnangu järgi (± ≈ 350/√mänge) + arvutatud punktid, väravad/setid ja vorm; lehel „ei ole ametlik tabel ega ennustus“, võrkpallil lisaks „mudelit ei ole testitud“. Arvutatud tabel klapib allika omaga (`scripts/tulemuste_audit.py`).
  **Võiduprotsent (V%)** on liigalehe tabelis ja meeskonna lehe bilansis kõigil tulemusega aladel (`tulemus.RESULT_SPORTS`, tase 1–2): alal ilma mudelita (käsipall, korvpall, jäähoki, saalihoki, saalijalgpall) järjestab tabelit võiduprotsent ja tugevuse veergu pole (`table.hinnang` = False).
  Ennustus alles kui mõlemal meeskonnal ≥ 3 mängu liiga andmetes. **Ainult arvutatud faktid** (ei vigastusi, taustu, piletiandmeid; kihlveofirmasid ei lingita, panustamise sõnavara pole); tekst on reeglipõhine, mitte keelemudeli kirjutatud ja lehel nii öeldud.
  Andmetes on üks hooaeg (2026), hooaja vahetuse taandumist pole testitud.
- `ics.py` + `site/kalendrid.html` + `site/_ics.html`: **iCal-voog** (roadmap 1): `ics/<meeskond|hall|liiga|ala|linn>/….ics` ja `m/<id>/mang.ics` (ainult eelseisvad), `/kalendrid/` ülevaade (menüüs „Kalendrid“). Ajad UTC-s (suve-/talveaeg õige), kellaajata ja mitmepäevased täispäevasena, `UID = <mängu id>@host`, `SEQUENCE` arhiivi muudatuste arvust (`archive.change_counts`), `GEO` ainult `tapne` paikadel (aadresse andmetes pole), `webcal://` tellimus + `.ics` allalaadimine. Linnavood: `-tipp` (tase 1, 2, koondised) ja `-koik`. Märkus: mängu kuupäeva muutus annab uue id (uus UID). Test `tests/test_ics.py`.
- `instagram.py` + `site/fonts/inter/`: **iganädalane Instagrami karussell** (Tallinna mängud, tase 1, 2, koondised; Pillow, Inter OFL; ainult tekst/kujundid/ala värvid, logod ja fotod keelatud). Andmed → slaidi mudel (`koosta`, taaskasutatav nt videoks) → PNG (`renderda`). Alla 3 mängu: ei tehta. `build.py` kirjutab `dist/instagram/<nädal>/` (+ZIP, noindex, robots Disallow, lingita); viga → `instagram_viga.txt` → töövoog avab Issue (silt `instagram`); artifact esmaspäeval/dispatch'il. Postitab omanik ise (README). Test `tests/test_instagram.py`.
- `valismangud.py` + `data/valismangud.json`: **Eesti meeskonnad välismaal (telekavast)**. Kava rida, millega ükski kalendri mäng ei seostu: koondis (täpselt „Eesti“ + U-vanus/mehed/naised, mõlemal pool) või `ulekanded.toml` `[[valismeeskond]]` klubi KÜLALISENA, kui kodumeeskond ei ole Eesti meeskond (koondis, `[[valismeeskond]]`/`[[koduhall]]` klubi või meie andmetes Eestis kodumänguga meeskond). Mitu kanalit liidetakse üheks reaks. Näidatakse iga päeva lõpus kokkuvolditud osas (`details.valis`, ka JS-vaated, `kalender.json` võti `valis`), ala filter kehtib, tase/piirkond mitte; link viib kanali kavale, mängu lehte ei ole. **Ei ole `events`-is**: ei mõjuta kaarti, tabeleid, analüüsi, Instagrami, mängulehti ega sitemapi. Eraldi iCal-voog `ics/valismaal.ics`. Salvestus uueneb võrguga ehitusel (`update`: kavast kadunud tulevased kustuvad, kava ebaõnnestumisel jäävad). Klubide nimekiri on käsitsi hooldatav. Test `tests/test_valismangud.py`.
- `ilm.py`: **ilmaprognoos** (Open-Meteo, tasuta, CC BY 4.0: viitamine lehel on kohustus, ainult mittekommertskasutus): mängu ajaks temperatuur, sademed, tuul ja õhurõhk (pressure_msl) kõigil mängudel (ka siseruumis: ilm mõjutab teekonda). Päring ehituse ajal (kuni 50 koordinaati korraga, kilomeetri täpsus, `paigad.toml`), ainult võrguga ehitusel ja ainult mängudele, mis algavad täna kuni 15 päeva pärast ja millel on kellaaeg; prognoosi ei salvestata. Näidatakse päevaloendi real (`.wx`, ka `kalender.json` võtmed `wx`/`wt`) ja mängu lehel („Ilm mängu ajal“); kaardil ja iCalis mitte. Viga ei tohi ehitust katki teha. Test `tests/test_ilm.py`.
- `votan_osa/` + `site/votan_osa*.{html,css,js}` + `data/votan_osa.json`: **„Võtan osa“** (osalemisüritused: orienteerumine, jooksud, suusavõistlused), varjatud arendus. **Lüliti `config.toml [features] votan_osa`: `off` (vaikimisi, ei ehitata ega päringuid), `peidetud` (`/votan-osa/` olemas, noindex, nofollow, saidikaardil ja robots.txt-s pole, ühelgi lehel linki pole), `avalik` (menüülink, saidikaart; ainult omaniku loal).** Peidetud olek ei muuda ühtegi olemasolevat faili (test `tests/test_votan_osa_pages.py` võrdleb baidi täpselt). Oma mudel `ParticipationEvent` (väärtus puudub = None, omadusi ei arvata). Allikad (`votan_osa/<allikas>.py`, aruandes `votan_osa_*`, katkine allikas avab Issue nagu mängudel): O-kalender (HTML, RSS on katki), Osport.ee (tähtajad, hinnad; kuni 25 lehte ehituse kohta), Estoloppet (Crawl-delay 15), EJL rattasport (ürituse leht annab koha ja korraldaja kodulehe, **kontaktandmeid ei loeta**; hooajavälisel ajal tühi nimekiri ei ole viga), EKJL jooksud ja hobiturniirid (`hobi.py`: ujumine, sulgpall, tennis; kogutud mängudest), Jooksma.ee (ainult faktid + viide; kuni 40 lehte ehituse kohta). Triatlon ja discgolf on teadlikult välja jäetud (SOURCES.md). Sama üritus mitmest allikast liidetakse (`util.merge`). Filtrid (kliendipoolsed): ala, maakond, algajale, litsentsi pole vaja, lastele: ainult teada „jah“, teadmata jääb välja. Ürituste lehed alati noindex. Eelvaade: `python build.py --eelvaade`. Kaardistus: SOURCES.md „Võtan osa“.
- `ogimage.py` + `site/fonts/`: mängu OG-pilt (Pillow, DejaVu; igale eelseisvale mängule `m/<id>/og.png`, muul juhul üldine `og.png`)
- `scripts/tulemuste_audit.py`: **tulemuste audit** (`python scripts/tulemuste_audit.py [jalgpall|saalijalgpall|vorkpall]`): meie tulemustest arvutatud tabel vs allika ametlik tabel (jalgpall.ee, DataProject). Käivita pärast iga tulemusi lugeva adapteri muutust ja uue allika lisamisel; „sama mängude arvuga erineb“ = adapteri viga (nihe, vale suund), „meil vähem mänge“ = tehnilised tulemused, mida kalender ei näita.
- `scripts/`: `automerge_check.py` (agendi PR-i kontroll), `report_issues.py` (katkised allikad → GitHub Issue ja rida `MAINTENANCE.md`-i),
  `maintenance_log.py` (hoolduslogi ja kokkuvõte)
- `SOURCES.md`: **allikate otsused ala kaupa** (miks midagi kasutatakse või jäetakse välja). Loe ainult asjakohane osa
  (`grep -n "^## " SOURCES.md`), mitte kogu faili.

## Reeglid
- **Allikas peab olema avalik ja robots.txt lubab** (kontrolli enne iga uut allikat). Korvpalliliidu lehed (basket.ee,
  estlatbl.com) keelavad robotid: neid ei koguta, ka mitte käsitsi. Sotsiaalmeedia ei ole allikas. Isikuandmeid (mängijad,
  treenerid) ei lisata. Ainult Eestis toimuv; **ainus erand (omanik 2026-12-01):** Eesti koondised ja klubid välismaal, ainult telekavast (Delfi TV, ERR, Go3) ja eraldi osas „Eesti meeskonnad välismaal“, mitte kalendri mänguna (vt `valismangud.py`). Iga allikas: viisakas päring, ühe päeva jooksul üks (`config.toml [http]`).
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
