# „Võtan osa“ otsingu agendi uurimislogi

Agent kirjutab siia igal nädalal, mida ta vaatas (teema, kuupäev, allikad, tulemus), et järgmine kord valida teise nurga ja mitte kordada
seda, mis juba kontrollitud ja välja jäetud. **Ainult lõppu lisamine**, olemasolevat teksti ei muudeta (automaatne kontroll nõuab).

Vorm: `## <yyyy-mm-dd> teema: <teema>` ja loend `- <allikas või ala>: <tulemus (lisatud / ei sobi, põhjus / ei vastanud)>`.

## Teada väljajäetud kohad (omaniku otsused)
- Sportos (sportos.eu, is.sportos.eu): robotitõrje, robots.txt keelab. Ei kasutata ega proovita.
- huvi.tallinn.ee: robotitõrje (403). Ei kasutata.
- basket.ee, estlatbl.com: robots keelab.
- Jooks24, ahotu, finishers, timeoutdoors: tingimused või blokeering (SOURCES.md).
- Triatlon (triatlon.ee) ja discgolf (Metrix): JS ja puudub luba (SOURCES.md).

## 2026-12-06 käsitsi: omaniku toodud Sportose nimekiri (vihjena)
Omanik kleepis Sportose kalendri; andmeid Sportosest ei kopeeritud, iga üritus kontrolliti korraldaja lehelt.
- Lisatud: Sportland Kõrvemaa Suusamaraton 2027 (24.01, sport.sportlandkorvemaa.ee), Narva Elamusretk (korraldaja leht: 27.12, mitte Sportose 20.12).
- Ei sobi / ei kinnitatud: Seiklushundi Jõulujooks 13.12 (korraldaja lehel veel 2025), TreeningPluss (leht ei vasta), Winter Ski Narva-Jõesuu (winterfest.ee lehel ainult Winter Run, mis meil olemas), Mulgi Uisumaraton (2027 kuupäeva korraldaja lehel pole), Päkapiku kõnd/jooks, OCR 100 (bestit.ee lehel ei leidnud).
- Blokeeritud: liigume.ee (403 robotile), uisumaraton.ee (403).

## 2026-12-06 käsitsi: omaniku toodud liigume.ee kalendri väljavõte (vihjena)
Väljavõtte tegi omanik ise; liigume.ee robots.txt annab robotile 403, seega me seda ei loe.
- Lisatud: ERGORAMM 2026 (13.12 Pärnu, korraldaja Eesti Aerutamisföderatsioon, harrastajate klass).
- Juba olemas: Staieri, Audi Vana-aasta, Pööripäevajooks, TreeningPluss Muraste, Narva Elamusretk.
- Ei sobi / ei kinnitatud: Ronimaa üritused (korraldaja leht ei vastanud), Talveäss (bridži klubiõhtu), OCR 100 (korraldaja lehelt ei leidnud), Euroopa murdmaajooksu MV (Belgrad, välismaa), kooli- ja maakonnameistrivõistlused, liigamängud.

## 2026-12-16 teema: veealad ja talv (nädal 51)
- Talvine avavesiujumine (taliujumine.ee, robots lubab): kommertskeskuste (Pirita, Pärnu, Kakumäe) infoleht, kalendrit ega avatud võistlusi pole. Ei sobi.
- Eesti Ujumisliit avaveeujumine (swimming.ee, robots lubab): 2027 kalendris ainult rahvusvahelised võistlused välismaal (Eilat, Alghero, Budapest). Ei sobi.
- Uisumaratonid (veebiotsing): 2027 kuupäevi ei leidnud (Mulgi ja Kalevipoja viimati 2012–2020 uudistes); uisumaraton.ee on varem blokeeritud. Ei kinnitatud.
- Tartu uisurahvapidu: peeti 24.02.2026 Raekoja platsi uisuväljakul, 2027 kuupäeva pole. Ei kinnitatud.
- SUP: Eesti avatud võistlust 2027 ei leidnud (ainult välismaa kalendrid). Ei kinnitatud.
- Suusamaratonid (Tartu, Tallinna, Kõrvemaa, Neeruti, Alutaguse, Haanja): juba olemas Estoloppeti ja käsitsi allikast. Võhandu Maraton ja avatud rada: olemas.
- Tulemus: uusi üritusi, alasid ega allikaid ei lisatud. Veebiotsinguid 5, lehti 4.

## 2026-12-23 teema: rattasport ja jooks (nädal 52)
- Tartu Maraton (tartumaraton.ee, robots lubab, Crawl-delay 15): Tartu Rattaralli Gran Fondo 06.06.2027 puudus meie andmetest. Kandidaat LISA (korraldaja lehe toores HTML-is nimi ja kuupäev), aga kirje lisamine rikub testi `test_repo_file_is_valid_and_loads` (eeldab, et kõik käsitsi kirjed on enne 2027-05-01); teste ma ei muuda, seega issue-ettepanek.
- Tartu Rattamaraton 2027 (sügisel, tartumaraton.ee): korraldaja lehelt kuupäeva ei leidnud. Ei kinnitatud.
- EJL rattamaratonid (Rõuge, Mulgi, Raplamaa, Rakvere, Pärnumaa, Tallinna jt): juba olemas.
- Kõrvemaa, Saaremaa, Viljandi rattamaraton 2027: veebiotsing ei andnud rattaüritust (Kõrvemaa 2027 üritused on jooks ja suusk, olemas Jooksma/käsitsi allikatest). Ei kinnitatud.
- Tulemus: 0 üritust lisatud (1 issue), uusi alasid ega allikaid ei lisatud. Veebiotsinguid 2, lehti 3.
