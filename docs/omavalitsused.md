# Omavalitsuste sündmuste kalendrid (ülevaade 2026-12-12)

Kõik 79 omavalitsust: kas sündmuste kalender on olemas, kuidas see on tehtud ja kas sealt saab spordivõistlusi.
Kontroll: robots.txt (kõik 79 lubavad avalehte ja sündmuste lehte), avaleht, levinud sündmuste aadressid, platvorm, voog.
User-Agent `elakaasa-bot/0.1`, iga saidi päringute vahel paus. Tööriist oli ühekordne skript, mitte adapter.

## Kokkuvõte

| Rühm | Omavalitsusi | Mida saab |
|---|---|---|
| **vPortal** (Drupal, omavalitsuste ühine veebiplatvorm) | 41 | Sündmused laeb JavaScript teenusest `search.service.eu-live.vportal.ee/v1/events/<vald>`. Ilma brauseri kontekstita (Origin) annab teenus `null`; saidikaardis ja RSS-is sündmusi pole. **Automaatselt ei loe** (brauseri teesklemine oleks piirangust mööda minek). Ainus ausa tee: küsida platvormi pidajalt avalikku voogu (iCal/RSS/avatud API). |
| **The Events Calendar** (WordPress) | 12 (11 saiti: toila.ee suunab Jõhvi lehele) | Avatud REST-voog `/wp-json/tribe/events/v1/events` ja iCal (`?ical=1`), sama kuju nagu kurlingu adapteril. **Loetakse: „Võtan osa“ adapter `votan_osa/kov.py` (2026-12-12).** Sisu: peamiselt kultuur; sport on harrastus ja osalemine (kepikõnd, darts, ujumise karikasari, kiirmale, lauatennise seeriavõistlus). |
| **Muu** (WordPressi leht, tekst, kalendriplugin) | 26 | Igaüks eri kujuga; mitmes vallas on sündmused ainult uudiste või tekstilehena. Tartu piirkond (Tartu linn, Elva, Kastre, Luunja, Nõo, Tartu vald) viitab **Kultuuriaknale** (serveris renderdatud, spordikategooria `categories=17`: valdavalt kursused ja treeningud). |

**Järeldus:** omavalitsuste kalendrites on vaatamist väärt võistlusi vähe: need on liitude ja klubide kalendrites, mida juba loeme. Kalendrid sobivad paremini
**„Võtan osa“** jaoks (harrastus- ja osalemisüritused). Kandidaadid: The Events Calendari adapter (12 valda, kategooriad „Sport“ ja „Spordisündmus“) ja Kultuuriakna spordikategooria.

## Kõik omavalitsused

| Omavalitsus | Maakond | Sündmuste leht | Platvorm | Märkus |
|---|---|---|---|---|
| Anija vald | Harju | https://anija.ee/ | muu |  |
| Harku vald | Harju | https://harku.ee/sundmused | vPortal (JS) |  |
| Jõelähtme vald | Harju | https://joelahtme.ee/sundmused | vPortal (JS) |  |
| Keila linn | Harju | https://keila.ee/sundmused | vPortal (JS) |  |
| Kiili vald | Harju | https://kiilivald.ee/sundmused | vPortal (JS) |  |
| Kose vald | Harju | https://kosevald.ee/sundmused | vPortal (JS) |  |
| Kuusalu vald | Harju | https://kuusalu.ee/sundmused | vPortal (JS) |  |
| Loksa linn | Harju | https://loksalinn.ee/sundmuste-kalender/ | The Events Calendar (voog) | 3 sündmust 12.12–31.03 |
| Lääne-Harju vald | Harju | https://laaneharju.ee/sundmused | vPortal (JS) |  |
| Maardu linn | Harju | https://maardu.ee/sundmused | vPortal (JS) |  |
| Raasiku vald | Harju | https://raasiku.ee/sundmused | vPortal (JS) |  |
| Rae vald | Harju | https://rae.ee/sundmused | vPortal (JS) |  |
| Saku vald | Harju | https://sakuvald.ee/vaba-aeg-ja-kogukond/kultuur/uritused-ja-vaba-aja-veetmise-voimalused/ | muu |  |
| Saue vald | Harju | https://sauevald.ee/sundmused | vPortal (JS) |  |
| Tallinn | Harju | https://www.tallinn.ee/et/sport | muu | lehel 6 kuupäeva |
| Viimsi vald | Harju | https://viimsi.ee/sundmused | vPortal (JS) |  |
| Hiiumaa vald | Hiiu | https://hiiumaa.ee/sundmused/ | The Events Calendar (voog) | 91 sündmust 12.12–31.03; sport: Kepikõnni ühistreening Kärdla matkarajal; Aktiivne Algus liikumispühapäev; Ujumisvõistluse karikasari AASTA UJUJA 2026/2027 |
| Alutaguse vald | Ida-Viru | https://alutagusevald.ee/sundmused | vPortal (JS) |  |
| Jõhvi vald | Ida-Viru | https://www.johvi.ee/sundmuste-kalender/ | The Events Calendar (voog) | 11 sündmust 12.12–31.03 |
| Kohtla-Järve linn | Ida-Viru | https://kohtla-jarve.ee/sundmuste-kalender/ | The Events Calendar (voog) | 16 sündmust 12.12–31.03 |
| Lüganuse vald | Ida-Viru | https://lyganuse.ee/sundmuste-kalender/ | The Events Calendar (voog) | 24 sündmust 12.12–31.03; sport: Lüganuse valla mälumängusarja 3. mäng |
| Narva linn | Ida-Viru | https://www.narva.ee/sundmused | vPortal (JS) |  |
| Narva-Jõesuu linn | Ida-Viru | https://narva-joesuu.ee/sundmuste-kalender/ | The Events Calendar (voog) | 3 sündmust 12.12–31.03; sport: Kiirmaleturniir |
| Sillamäe linn | Ida-Viru | https://sillamae.ee/sundmused | vPortal (JS) |  |
| Toila vald | Ida-Viru | https://www.johvi.ee/sundmuste-kalender/ | The Events Calendar (voog) | toila.ee suunab johvi.ee lehele (Jõhvi valla kalender) |
| Järva vald | Järva | https://jarva.ee/sundmused/ | muu |  |
| Paide linn | Järva | https://paide.ee/sundmuste-kalender/ | The Events Calendar (voog) | 27 sündmust 12.12–31.03; sport: Jõulujumalateenistus Paide Metodisti kirikus |
| Türi vald | Järva | https://tyri.ee/sundmused | vPortal (JS) |  |
| Jõgeva vald | Jõgeva | https://xn--jgeva-dua.ee/sundmused | vPortal (JS) |  |
| Mustvee vald | Jõgeva | https://mustvee.ee/kalender/ | muu |  |
| Põltsamaa vald | Jõgeva | https://poltsamaa.ee/sundmused | vPortal (JS) |  |
| Haapsalu linn | Lääne | https://haapsalu.ee/linn-uudised-ja-kontakt/uudised-ja-kontakt/sundmused-ja-kultuuriuritused/ | muu |  |
| Lääne-Nigula vald | Lääne | https://laanenigula.ee/sundmused | vPortal (JS) |  |
| Vormsi vald | Lääne | https://vormsi.ee/sundmused/ | muu | lehel 1 kuupäeva |
| Haljala vald | Lääne-Viru | https://haljala.ee/sundmused | vPortal (JS) |  |
| Kadrina vald | Lääne-Viru | https://kadrina.ee/kultuur-sport-ja-kogukonnad/sundmused-ja-avalikud-uritused/ | muu |  |
| Rakvere linn | Lääne-Viru | https://rakvere.ee/sundmused | vPortal (JS) |  |
| Rakvere vald | Lääne-Viru | https://rakverevald.ee/kultuur-sport-ja-kogukond/sport/ | muu |  |
| Tapa vald | Lääne-Viru | https://tapa.ee/sundmused | vPortal (JS) |  |
| Vinni vald | Lääne-Viru | https://vinnivald.ee/sundmuste-kalender/ | The Events Calendar (voog) | 16 sündmust 12.12–31.03 |
| Viru-Nigula vald | Lääne-Viru | https://viru-nigula.ee/sundmused | vPortal (JS) |  |
| Väike-Maarja vald | Lääne-Viru | https://v-maarja.ee/sundmused | vPortal (JS) |  |
| Häädemeeste vald | Pärnu | https://haademeeste.ee/sundmused | vPortal (JS) |  |
| Kihnu vald | Pärnu | https://kihnu.ee/sundmuste-kalender/ | The Events Calendar (voog) | 9 sündmust 12.12–31.03 |
| Lääneranna vald | Pärnu | https://visitlaaneranna.ee/sundmused | muu |  |
| Pärnu linn | Pärnu | https://parnu.ee/sundmused | vPortal (JS) |  |
| Põhja-Pärnumaa vald | Pärnu | https://pparnumaa.ee/sundmused | vPortal (JS) |  |
| Saarde vald | Pärnu | https://saarde.ee/sundmused | vPortal (JS) |  |
| Tori vald | Pärnu | https://torivald.ee/sundmused | vPortal (JS) |  |
| Kanepi vald | Põlva | https://kanepi.ee/sundmused | vPortal (JS) |  |
| Põlva vald | Põlva | https://polva.ee/sundmused/ | muu | lehel 2 kuupäeva |
| Räpina vald | Põlva | https://www.rapina.ee/sport/ | muu |  |
| Kehtna vald | Rapla | https://kehtna.ee/vald-uudised-ja-kontakt/uldinfo/sundmused/ | muu |  |
| Kohila vald | Rapla | https://kohila.ee/haridus-kultuur-ja-sport/sport-ja-vaba-aeg/ | muu |  |
| Märjamaa vald | Rapla | https://marjamaa.ee/sundmused | vPortal (JS) |  |
| Rapla vald | Rapla | https://rapla.ee/sundmused-rapla-vallas-2/ | muu | lehel 32 kuupäeva |
| Muhu vald | Saare | https://muhu.ee/vald-uudised-ja-kontakt/uudised-ja-teated/kalender/ | muu |  |
| Ruhnu vald | Saare | https://ruhnu.ee/sundmuste-kalender/ | The Events Calendar (voog) | 2 sündmust 12.12–31.03 |
| Saaremaa vald | Saare | https://saaremaavald.ee/sundmused | vPortal (JS) |  |
| Elva vald | Tartu | https://elva.ee/sundmused | vPortal (JS) | viitab Kultuuriaknale |
| Kambja vald | Tartu | https://www.kambja.info/kalender/ | muu | lehel 13 kuupäeva |
| Kastre vald | Tartu | https://www.kastre.ee/kultuur-sport-ja-kogukond/sportimise-ja-vaba-aja-veetmise-voimalused/ | muu | lehel 1 kuupäeva; viitab Kultuuriaknale |
| Luunja vald | Tartu | https://luunja.ee/haridus-kultuur-kogukonnad/sundmused-ja-avalikud-uritused/ | muu | lehel 1 kuupäeva; viitab Kultuuriaknale |
| Nõo vald | Tartu | https://nvv.ee/sundmused | vPortal (JS) | viitab Kultuuriaknale |
| Peipsiääre vald | Tartu | https://peipsivald.ee/sundmused | vPortal (JS) |  |
| Tartu linn | Tartu | https://tartu.ee/ | muu | viitab Kultuuriaknale |
| Tartu vald | Tartu | https://tartuvald.ee/sundmused | vPortal (JS) | viitab Kultuuriaknale |
| Otepää vald | Valga | https://otepaa.ee/sundmused | vPortal (JS) |  |
| Tõrva vald | Valga | https://torva.ee/sundmused/ | muu | lehel 10 kuupäeva |
| Valga vald | Valga | https://valga.ee/sundmuste-kalender/ | The Events Calendar (voog) | 0 sündmust 12.12–31.03 |
| Mulgi vald | Viljandi | https://mulgivald.ee/haridus-kultuur-ja-sport/kultuur-ja-sport/sportimisvoimalused/ | muu |  |
| Põhja-Sakala vald | Viljandi | https://pohja-sakala.ee/sundmused | vPortal (JS) |  |
| Viljandi linn | Viljandi | https://viljandi.ee/ | muu |  |
| Viljandi vald | Viljandi | https://viljandivald.ee/sundmused | vPortal (JS) |  |
| Antsla vald | Võru | https://antsla.ee/ | muu |  |
| Rõuge vald | Võru | https://rouge.ee/ | muu |  |
| Setomaa vald | Võru | https://setomaa.ee/sundmused-setomaal-16-22-november/ | muu |  |
| Võru linn | Võru | https://voru.ee/sundmused | vPortal (JS) |  |
| Võru vald | Võru | https://voruvald.ee/sundmused | vPortal (JS) |  |
