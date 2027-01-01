# Hooldus

Siin on näha, kui palju käsitsi hooldust leht tegelikult nõuab. Tabel „Automaatsete Issue'de logi“ täitub ise
(`scripts/report_issues.py` igal ehitusel); tabelisse „Käsitsi hooldus“ lisab rea igaüks, kes katkist allikat või
muud asja parandab (inimene või agent, üks rida: mis oli katki, mis parandus oli ja PR). Kokkuvõte arvutatakse ridadest.

## Kokkuvõte

| Kuu | Avatud | Suletud | Käsitsi parandusi |
|---|---|---|---|
| 2026-11 | 20 | 20 | 2 |
| 2026-12 | 37 | 37 | 6 |
| **Kokku** | **57** | **57** | **8** |

- Praegu avatud automaatseid Issue'sid: **5**: [#72](https://github.com/laurik-commits/spordikavad/issues/72) Allikas katki: jaahoki_everest, [#160](https://github.com/laurik-commits/spordikavad/issues/160) Allikas katki: jaahoki_everest, [#161](https://github.com/laurik-commits/spordikavad/issues/161) Allikas katki: votan_osa_okalender, [#260](https://github.com/laurik-commits/spordikavad/issues/260) Tundmatud toimumiskohad, [#261](https://github.com/laurik-commits/spordikavad/issues/261) Mängud ilma toimumiskohata
- Keskmine aeg avamisest sulgemiseni: 1.4 päeva (52 suletud Issue't)

## Käsitsi hooldus

| Kuupäev | Mis oli katki | Parandus |
|---|---|---|
| 2026-11-28 | Võrkpalli tulemused (DataProject) olid nihkunud: adapter luges igale mängule järgmise mängu tulemuse (HTML-is on plokil lõpus naaberrea peidetud väljad); 52 rida 125-st fikstuuris oli vale | `scrapers/vorkpall_dataproject.py` loeb tulemuse rea enda nähtavatest väljadest; regressioonitestid; vanad nädalaraportid (W45–W47) uuendatakse parandatud andmetega |
| 2026-11-30 | Issue #21: 17 tundmatut toimumiskohta (Kohila, Pärnu TK-d, Alta TK Laagri, Kuristiku, välismaa kohad) puudusid `venues.toml`-ist | Kohad lisatud `venues.toml`-i (+ aliased olemasolevatele Koordi/Massu), välismaa riigid `config.toml [geo] foreign` alla; „Täpsustamisel“ jäetud lisamata (PR) |
| 2026-12-21 | Analüüs ja faktileht (`analuus/andmed.py`) võtsid arhiivist ka allikast kadunud mängud (`missing_since`); vana kirje (karikafinaal, kodu ja võõras vahetusid) peitis päris tulemuse, Pärnu bilanss näitas 9–0, õige 9–1 | Arhiivist jäetakse kadunud mängud välja nagu `archive.past_events`; test, PR #212 |
| 2026-12-22 | Issue #164: Jooksma.ee `sitemap.xml` muutus indeksiks, allikas andis 0 üritust (parandus PR #166 jäi merge'imata) | `votan_osa/jooksma.py` `load_sitemap` loeb indeksist `sitemap-en.xml` (PR #166 kood); PR |
| 2026-12-22 | Omavalitsuste kalendrid (`votan_osa_kov`) aegusid Actionsi IP-lt, 3 katset × 20 s × 11 saiti venitasid iga ehitust ~13 min | Üks katse, ooteaeg 10 s (`kov._kiire`); PR |
| 2026-12-28 | Ujumisliidu kalendri nimekiri peidab mõne võistluse paar päeva enne algust: lühiraja Eesti MV (18.–20.12) märgiti 16.12 „ära jäänuks“ ja kadus lehelt | `scrapers/ujumine_eul.py` kontrollib nimekirjast kadunud taseme 1–2 võistlust oma lehelt ja hoiab selle alles; PR |
| 2026-12-22 | `kava_err` (ERR-i 403/520 Actionsi IP-lt) avas ja sulges Issue peaaegu iga päev | Allika Issue avatakse alles teisel järjestikusel vea päeval (`data/allikate_vead.json`); PR |
| 2026-12-29 | IBU andmeliides (`api.biathlonresults.com`) hakkas vastama 401 Unauthorized, laskesuusatamise MM-i eelvaade jäi tühjaks | `ibu.py` loeb IBU ametlikku lehte biathlonworld.com (`__NEXT_DATA__`, robots lubab); rahvaste karikas välja; PR |

## Automaatsete Issue'de logi

| Kuupäev | Sündmus | Issue | Märkus |
|---|---|---|---|
| 2026-11-20 | avatud | [#1](https://github.com/laurik-commits/spordikavad/issues/1) Tundmatud toimumiskohad |  |
| 2026-11-20 | suletud | [#1](https://github.com/laurik-commits/spordikavad/issues/1) Tundmatud toimumiskohad | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-21 | avatud | [#3](https://github.com/laurik-commits/spordikavad/issues/3) Mängud ilma toimumiskohata |  |
| 2026-11-21 | suletud | [#3](https://github.com/laurik-commits/spordikavad/issues/3) Mängud ilma toimumiskohata | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-21 | avatud | [#7](https://github.com/laurik-commits/spordikavad/issues/7) Allikas katki: korvpall_ut |  |
| 2026-11-21 | avatud | [#11](https://github.com/laurik-commits/spordikavad/issues/11) Allikas katki: kasipall_liigad |  |
| 2026-11-21 | suletud | [#11](https://github.com/laurik-commits/spordikavad/issues/11) Allikas katki: kasipall_liigad | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-21 | avatud | [#12](https://github.com/laurik-commits/spordikavad/issues/12) Tundmatud toimumiskohad |  |
| 2026-11-21 | suletud | [#12](https://github.com/laurik-commits/spordikavad/issues/12) Tundmatud toimumiskohad | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-22 | avatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad |  |
| 2026-11-23 | avatud | [#51](https://github.com/laurik-commits/spordikavad/issues/51) Allikas katki: kava_err |  |
| 2026-11-23 | suletud | [#51](https://github.com/laurik-commits/spordikavad/issues/51) Allikas katki: kava_err | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-24 | avatud | [#54](https://github.com/laurik-commits/spordikavad/issues/54) Allikas katki: kasipall_bhl |  |
| 2026-11-24 | suletud | [#54](https://github.com/laurik-commits/spordikavad/issues/54) Allikas katki: kasipall_bhl | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-24 | avatud | [#55](https://github.com/laurik-commits/spordikavad/issues/55) Allikas katki: kava_err |  |
| 2026-11-24 | suletud | [#55](https://github.com/laurik-commits/spordikavad/issues/55) Allikas katki: kava_err | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-24 | avatud | [#56](https://github.com/laurik-commits/spordikavad/issues/56) Allikas katki: kava_err |  |
| 2026-11-24 | suletud | [#56](https://github.com/laurik-commits/spordikavad/issues/56) Allikas katki: kava_err | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-26 | avatud | [#62](https://github.com/laurik-commits/spordikavad/issues/62) Allikas katki: kava_err |  |
| 2026-11-26 | suletud | [#62](https://github.com/laurik-commits/spordikavad/issues/62) Allikas katki: kava_err | algseis, sulgemise kuupäev ligikaudu |
| 2026-11-27 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-11-27 | suletud | [#7](https://github.com/laurik-commits/spordikavad/issues/7) Allikas katki: korvpall_ut | Allikas töötab jälle |
| 2026-11-27 | avatud | [#72](https://github.com/laurik-commits/spordikavad/issues/72) Allikas katki: jaahoki_everest |  |
| 2026-11-28 | avatud | [#75](https://github.com/laurik-commits/spordikavad/issues/75) Allikas katki: jaahoki_everest |  |
| 2026-11-28 | suletud | [#75](https://github.com/laurik-commits/spordikavad/issues/75) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-11-28 | avatud | [#80](https://github.com/laurik-commits/spordikavad/issues/80) Allikas katki: jaahoki_everest |  |
| 2026-11-28 | suletud | [#79](https://github.com/laurik-commits/spordikavad/issues/79) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-11-28 | avatud | [#85](https://github.com/laurik-commits/spordikavad/issues/85) Allikas katki: kava_err |  |
| 2026-11-28 | suletud | [#80](https://github.com/laurik-commits/spordikavad/issues/80) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-11-28 | avatud | [#87](https://github.com/laurik-commits/spordikavad/issues/87) Allikas katki: jaahoki_everest |  |
| 2026-11-28 | suletud | [#85](https://github.com/laurik-commits/spordikavad/issues/85) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-11-28 | suletud | [#87](https://github.com/laurik-commits/spordikavad/issues/87) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-11-28 | avatud | [#91](https://github.com/laurik-commits/spordikavad/issues/91) Allikas katki: kava_err |  |
| 2026-11-28 | avatud | [#93](https://github.com/laurik-commits/spordikavad/issues/93) Allikas katki: jaahoki_everest |  |
| 2026-11-28 | suletud | [#91](https://github.com/laurik-commits/spordikavad/issues/91) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-11-28 | suletud | [#93](https://github.com/laurik-commits/spordikavad/issues/93) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-11-28 | avatud | [#96](https://github.com/laurik-commits/spordikavad/issues/96) Allikas katki: jaahoki_everest |  |
| 2026-11-29 | suletud | [#96](https://github.com/laurik-commits/spordikavad/issues/96) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-11-29 | avatud | [#102](https://github.com/laurik-commits/spordikavad/issues/102) Allikas katki: kava_err |  |
| 2026-11-29 | suletud | [#102](https://github.com/laurik-commits/spordikavad/issues/102) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-11-29 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-11-29 | suletud | [#101](https://github.com/laurik-commits/spordikavad/issues/101) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-11-30 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-01 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-01 | avatud | [#112](https://github.com/laurik-commits/spordikavad/issues/112) Allikas katki: kava_err |  |
| 2026-12-01 | avatud | [#113](https://github.com/laurik-commits/spordikavad/issues/113) Allikas katki: jaahoki_everest |  |
| 2026-12-01 | suletud | [#112](https://github.com/laurik-commits/spordikavad/issues/112) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-01 | suletud | [#113](https://github.com/laurik-commits/spordikavad/issues/113) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-12-02 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-02 | avatud | [#119](https://github.com/laurik-commits/spordikavad/issues/119) Allikas katki: kava_err |  |
| 2026-12-02 | suletud | [#119](https://github.com/laurik-commits/spordikavad/issues/119) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-03 | suletud | [#123](https://github.com/laurik-commits/spordikavad/issues/123) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-03 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-03 | suletud | [#131](https://github.com/laurik-commits/spordikavad/issues/131) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-04 | avatud | [#136](https://github.com/laurik-commits/spordikavad/issues/136) Allikas katki: kava_err |  |
| 2026-12-04 | avatud | [#139](https://github.com/laurik-commits/spordikavad/issues/139) Allikas katki: votan_osa_jooksma |  |
| 2026-12-04 | suletud | [#136](https://github.com/laurik-commits/spordikavad/issues/136) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-05 | avatud | [#140](https://github.com/laurik-commits/spordikavad/issues/140) Allikas katki: kava_err |  |
| 2026-12-05 | suletud | [#139](https://github.com/laurik-commits/spordikavad/issues/139) Allikas katki: votan_osa_jooksma | Allikas töötab jälle |
| 2026-12-05 | suletud | [#140](https://github.com/laurik-commits/spordikavad/issues/140) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-05 | avatud | [#150](https://github.com/laurik-commits/spordikavad/issues/150) Allikas katki: kava_err |  |
| 2026-12-06 | suletud | [#150](https://github.com/laurik-commits/spordikavad/issues/150) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-06 | avatud | [#152](https://github.com/laurik-commits/spordikavad/issues/152) Allikas katki: kava_err |  |
| 2026-12-06 | suletud | [#152](https://github.com/laurik-commits/spordikavad/issues/152) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-07 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-07 | avatud | [#160](https://github.com/laurik-commits/spordikavad/issues/160) Allikas katki: jaahoki_everest |  |
| 2026-12-07 | avatud | [#161](https://github.com/laurik-commits/spordikavad/issues/161) Allikas katki: votan_osa_okalender |  |
| 2026-12-07 | avatud | [#163](https://github.com/laurik-commits/spordikavad/issues/163) Allikas katki: kava_err |  |
| 2026-12-08 | suletud | [#163](https://github.com/laurik-commits/spordikavad/issues/163) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-09 | avatud | [#164](https://github.com/laurik-commits/spordikavad/issues/164) Allikas katki: votan_osa_jooksma |  |
| 2026-12-09 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-10 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-10 | avatud | [#169](https://github.com/laurik-commits/spordikavad/issues/169) Allikas katki: saalihoki_meistriliiga |  |
| 2026-12-11 | avatud | [#171](https://github.com/laurik-commits/spordikavad/issues/171) Allikas katki: jaahoki_everest |  |
| 2026-12-11 | avatud | [#172](https://github.com/laurik-commits/spordikavad/issues/172) Allikas katki: votan_osa_okalender |  |
| 2026-12-11 | suletud | [#169](https://github.com/laurik-commits/spordikavad/issues/169) Allikas katki: saalihoki_meistriliiga | Allikas töötab jälle |
| 2026-12-11 | suletud | [#171](https://github.com/laurik-commits/spordikavad/issues/171) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-12-11 | suletud | [#172](https://github.com/laurik-commits/spordikavad/issues/172) Allikas katki: votan_osa_okalender | Allikas töötab jälle |
| 2026-12-12 | avatud | [#174](https://github.com/laurik-commits/spordikavad/issues/174) Allikas katki: kava_err |  |
| 2026-12-12 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-12 | suletud | [#174](https://github.com/laurik-commits/spordikavad/issues/174) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-12 | avatud | [#177](https://github.com/laurik-commits/spordikavad/issues/177) Allikas katki: jaahoki_everest |  |
| 2026-12-12 | avatud | [#178](https://github.com/laurik-commits/spordikavad/issues/178) Allikas katki: votan_osa_okalender |  |
| 2026-12-12 | suletud | [#177](https://github.com/laurik-commits/spordikavad/issues/177) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-12-12 | suletud | [#178](https://github.com/laurik-commits/spordikavad/issues/178) Allikas katki: votan_osa_okalender | Allikas töötab jälle |
| 2026-12-12 | avatud | [#183](https://github.com/laurik-commits/spordikavad/issues/183) Allikas katki: korvpall_kalev |  |
| 2026-12-12 | avatud | [#185](https://github.com/laurik-commits/spordikavad/issues/185) Allikas katki: kava_err |  |
| 2026-12-12 | suletud | [#183](https://github.com/laurik-commits/spordikavad/issues/183) Allikas katki: korvpall_kalev | Allikas töötab jälle |
| 2026-12-12 | suletud | [#185](https://github.com/laurik-commits/spordikavad/issues/185) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-13 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-13 | avatud | [#194](https://github.com/laurik-commits/spordikavad/issues/194) Allikas katki: kava_err |  |
| 2026-12-14 | avatud | [#196](https://github.com/laurik-commits/spordikavad/issues/196) Allikas katki: vorkpall_dataproject |  |
| 2026-12-14 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-14 | suletud | [#194](https://github.com/laurik-commits/spordikavad/issues/194) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-15 | avatud | [#199](https://github.com/laurik-commits/spordikavad/issues/199) Mängud ilma toimumiskohata |  |
| 2026-12-15 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-16 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-17 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-18 | suletud | [#199](https://github.com/laurik-commits/spordikavad/issues/199) Mängud ilma toimumiskohata | Kõigil lähipäevade mängudel on nüüd toimumiskoht |
| 2026-12-18 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-18 | avatud | [#207](https://github.com/laurik-commits/spordikavad/issues/207) Allikas katki: kava_err |  |
| 2026-12-18 | suletud | [#196](https://github.com/laurik-commits/spordikavad/issues/196) Allikas katki: vorkpall_dataproject | Allikas töötab jälle |
| 2026-12-20 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-20 | suletud | [#207](https://github.com/laurik-commits/spordikavad/issues/207) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-21 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-21 | avatud | [#215](https://github.com/laurik-commits/spordikavad/issues/215) Allikas katki: jaahoki_everest |  |
| 2026-12-21 | avatud | [#216](https://github.com/laurik-commits/spordikavad/issues/216) Allikas katki: votan_osa_okalender |  |
| 2026-12-21 | suletud | [#214](https://github.com/laurik-commits/spordikavad/issues/214) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-21 | suletud | [#215](https://github.com/laurik-commits/spordikavad/issues/215) Allikas katki: jaahoki_everest | Allikas töötab jälle |
| 2026-12-21 | suletud | [#216](https://github.com/laurik-commits/spordikavad/issues/216) Allikas katki: votan_osa_okalender | Allikas töötab jälle |
| 2026-12-21 | avatud | [#219](https://github.com/laurik-commits/spordikavad/issues/219) Allikas katki: kava_err |  |
| 2026-12-21 | suletud | [#219](https://github.com/laurik-commits/spordikavad/issues/219) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-22 | avatud | [#223](https://github.com/laurik-commits/spordikavad/issues/223) Allikas katki: kava_err |  |
| 2026-12-22 | uuendatud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-22 | suletud | [#223](https://github.com/laurik-commits/spordikavad/issues/223) Allikas katki: kava_err | Allikas töötab jälle |
| 2026-12-22 | suletud | [#164](https://github.com/laurik-commits/spordikavad/issues/164) Allikas katki: votan_osa_jooksma | Allikas töötab jälle |
| 2026-12-22 | suletud | [#21](https://github.com/laurik-commits/spordikavad/issues/21) Tundmatud toimumiskohad | Kõik toimumiskohad on nüüd teada |
| 2026-12-23 | avatud | [#233](https://github.com/laurik-commits/spordikavad/issues/233) Tundmatud toimumiskohad |  |
| 2026-12-23 | suletud | [#233](https://github.com/laurik-commits/spordikavad/issues/233) Tundmatud toimumiskohad | Kõik toimumiskohad on nüüd teada |
| 2026-12-24 | avatud | [#236](https://github.com/laurik-commits/spordikavad/issues/236) Tundmatud toimumiskohad |  |
| 2026-12-25 | avatud | [#238](https://github.com/laurik-commits/spordikavad/issues/238) Mängud ilma toimumiskohata |  |
| 2026-12-25 | uuendatud | [#236](https://github.com/laurik-commits/spordikavad/issues/236) Tundmatud toimumiskohad | nimekiri muutus |
| 2026-12-28 | suletud | [#236](https://github.com/laurik-commits/spordikavad/issues/236) Tundmatud toimumiskohad | Kõik toimumiskohad on nüüd teada |
| 2026-12-28 | suletud | [#238](https://github.com/laurik-commits/spordikavad/issues/238) Mängud ilma toimumiskohata | Kõigil lähipäevade mängudel on nüüd toimumiskoht |
| 2026-12-28 | avatud | [#242](https://github.com/laurik-commits/spordikavad/issues/242) Tundmatud toimumiskohad |  |
| 2026-12-28 | avatud | [#243](https://github.com/laurik-commits/spordikavad/issues/243) Mängud ilma toimumiskohata |  |
| 2026-12-28 | suletud | [#242](https://github.com/laurik-commits/spordikavad/issues/242) Tundmatud toimumiskohad | Kõik toimumiskohad on nüüd teada |
| 2026-12-28 | suletud | [#243](https://github.com/laurik-commits/spordikavad/issues/243) Mängud ilma toimumiskohata | Kõigil lähipäevade mängudel on nüüd toimumiskoht |
| 2026-12-29 | avatud | [#252](https://github.com/laurik-commits/spordikavad/issues/252) Tundmatud toimumiskohad |  |
| 2026-12-29 | avatud | [#253](https://github.com/laurik-commits/spordikavad/issues/253) Mängud ilma toimumiskohata |  |
| 2026-12-29 | suletud | [#252](https://github.com/laurik-commits/spordikavad/issues/252) Tundmatud toimumiskohad | Kõik toimumiskohad on nüüd teada |
| 2026-12-29 | suletud | [#253](https://github.com/laurik-commits/spordikavad/issues/253) Mängud ilma toimumiskohata | Kõigil lähipäevade mängudel on nüüd toimumiskoht |
| 2026-12-30 | avatud | [#260](https://github.com/laurik-commits/spordikavad/issues/260) Tundmatud toimumiskohad |  |
| 2026-12-30 | avatud | [#261](https://github.com/laurik-commits/spordikavad/issues/261) Mängud ilma toimumiskohata |  |
| 2027-01-01 | uuendatud | [#260](https://github.com/laurik-commits/spordikavad/issues/260) Tundmatud toimumiskohad | nimekiri muutus |
