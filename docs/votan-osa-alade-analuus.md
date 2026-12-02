# „Võtan osa“: alade ja ürituste järjekord (analüüs 2026-12-02)

Eesmärk: katta osalemisüritused võimalikult hästi, nagu elakaasa katab vaatamisväärsed mängud. Põhimõtted samad: ainult avalikud andmed (robots.txt ja tingimused kontrollitud), allikale viitamine, ei suhelda liitude ega korraldajatega, ei arvata väärtusi, minimaalne hooldus, tasuta.

## 1. Praegune seis (olek `peidetud`)

| Ala | Allikad | Üritusi (2026-12-02) | Kaetud |
|---|---|---:|---|
| Orienteerumine | O-kalender (+ Osport: tähtajad, hinnad) | ~307 | väga hea |
| Jooksud | EKJL jooksud, Osport (trepijooksud), Jooksma (faktid) | ~63 | osaline, Jooksma täitub järk-järgult |
| Suusavõistlused | Estoloppet | 5 | maratonid hästi, muu vähe |

## 2. Hindamise alus

Iga ala järjekord = **osalejate hulk Eestis** × **andmete kättesaadavus ja kvaliteet** ÷ **hooldus**. Allikatüübid eelisjärjekorras:
1. liidu või koondkalender serveris renderdatud HTML-iga (robots lubab): odav, püsiv;
2. registreerimisplatvorm, mis annab tähtajad ja hinnad (Osport): rikastab olemasolevat;
3. korraldaja enda sait: üks adapter ühe ürituse kohta, kallis ja habras (kasutame ainult suurimate puhul);
4. rahvusvahelised koondajad: tingimused ebaselged, kasutame ainult fakte ja ainult kui tingimused seda ei keela.

Koondkalendrit, mis hõlmaks **kõik** Eesti spordiüritused, **ei leidnud**: Eesti Olümpiakomitee „Sport for All“ ei loetle üritusi, linnade (Tallinn, Tartu) spordikalendreid otsing ei leidnud ja spordiregister.ee-l robots.txt puudub ning üritusi ei loetle. Seega ehitame ala kaupa.

## 3. Kandidaadid ja järjekord

Vaeva hinnang: S = üks väike adapter, M = adapter ja ürituse lehtede lugemine, L = mitu allikat või käsitsi hooldust.

### Tase 1: teeme esimesena (allikas olemas ja kontrollitud)

**1. Triatlon, duatlon, uju-ja-jookse, metsatriatlon: Eesti Triatloni Liit** (`https://www.triatlon.ee/voistlused/kalender/`, vaev S)
- WordPressi sündmuste plugin (`/eventer/<nimi>/edate/<kuupäev>`), filtrid kategooria (rahvatriatlon, metsatriatlon, uju ja jookse, karikasari), korraldaja ja koht järgi. robots.txt lubab (keelab ainult wp-admin). Avalehel on 2027 üritusi juba näha (nt Eesti Metsatriatlon 10.07, Mustamäe-Haabersti rahvatriatlon 10.07, noortesarja etapid 14.02, 3.04, 2.05).
- Väljad: nimi, kuupäev, korraldaja, koht (ürituse lehel), kategooria. Distantsid ja hinnad: kontrollimata. Maht: ~30–40 üritust aastas (hinnang).
- Miks esimesena: väike, puhas, rahvaspordi osa on suur (rahvatriatlon), uus ala lehele.

**2. Rattasport (rattamaratonid, maastikuratas, maantee, gravel, cyclocross): Eesti Jalgratturite Liit** (`https://ejl.ee/voistlused/voistluskalender/`, vaev S–M)
- Serveris renderdatud nimekiri: kuupäev, kategooria (MTB, MNT, BMX, GRV, TRK), nimi, võistluse kategooria (1.–3., EMV, UCI). robots.txt lubab. 2026: **86 üritust** (MTB 37, maantee 33, BMX 11, gravel 4), sealhulgas ~10 rattamaratoni (Mulgi, Rõuge, Valga, Alutaguse, Rakvere, Elva, Rapla, Rakke, Jõulumäe) ja Elva Talikross, Huppa cup. **2027 kalendrit ei ole veel avaldatud** (nimekiri on alles 2026), seega ilmub tulemus, kui EJL selle lisab.
- Väljad: kuupäev, nimi, kategooria. Koht ja distants peavad tulema ürituse lehelt või jäävad tühjaks. Osa võistlusi on tipptasemel (EMV, UCI), seega vajab reeglit „harrastajale avatud“ (rattamaraton, rahvasõit, Talikross).
- Lisaks: **Škoda We Love Cycling Eesti** (`welovecycling.com/ee/…?event=N`, robots.txt lubab; tingimusi pole kontrollitud). Tartu Rattamaraton on septembris, 2027 kuupäev pole avaldatud.

**3. Jooksud: suurte ürituste täiendus** (vaev M)
- Jooksma katab 180 üritust, aga **suurimad ei pruugi kaetud olla** (Tallinna Maraton, Tartu Linnamaraton, Rakvere Ööjooks, Võhandu Maraton, Kõrvemaa Kevadjooks). Kasutame ainult nende korraldajate enda lehti (üks väike adapter igaühele). `jooks.ee` robots.txt puudub (404), `tartumaraton.ee` robots keelab ainult `/cache/noindex/`.
- Enne kui neid teeme: oota 1–2 nädalat Jooksma täitumist ja vaata, mis puudu jääb.

### Tase 2: kasutame juba kogutud andmeid (vähe uut hooldust)

Nende alade kalendrid on elakaasa all juba kogutud (võistluste vaatamiseks). Osa neist on harrastajale avatud ja sobiks ka „Võtan osa“ alla, aga seda tuleb klassifitseerida reegliga (mitte arvamusega):
- **Ujumine** (`ujumine_eul`, 40): Masters-ujumise MV, klubide jõuluvõistlused; avaveeujumine puudub.
- **Tennis** (`tennis_etl`, 59), **sulgpall** (`sulgpall_esl`, 36, nt „Paarismänguturniir“): harrastajate turniirid, aga tippvõistlused ja noortesarjad on segi. Vajab kategooriate reeglit; lauatennis lisandub käsitsi.
- **Ratsasport** (`ratsasport_ratsanet`, 63), **kurling** (5), **uisutamine** (27, peamiselt iluuisutamise võistlused): osaleja on võistleja, mitte hobiosaleja; eelisjärjekord madal.
- **Kergejõustik, mitte-jooksud** (EKJL, 124 kokku): võistlused, mitte harrastusüritused.

### Tase 3: allikas puudub või tingimused ebaselged (uurime enne)

| Ala | Mis on teada | Takistus |
|---|---|---|
| Matkamine ja rahvamatkad | Eesti Matkaliit (eestimatkaliit.ee): koduleht ei vastanud minu päringule | allikat ei saanud kontrollida; RMK matkad vajavad eraldi uurimist |
| Discgolf (Eestis väga populaarne) | Disc Golf Metrix ja PDGA kalender sisaldavad turniire; Eesti Discgolfi Liit | Metrixi robots.txt nimetab ainult mõnda bot'i, `*` reeglit pole; **kasutustingimused ja API-luba kontrollimata**; ei kasuta enne kontrolli |
| Takistusjooks, seiklusvõistlused | otsing ei leidnud Eesti koondkalendrit (Spartan Race ei ole Eestis 2027 ajakavas) | allikas puudub |
| Rulluisutamine, rullsuusatamine | Suusaliidu kalendris on osa; rulluisumaratonid korraldajate saitidel | väike maht, korraldajate saidid |
| Avaveeujumine, SUP, aerutamine | Võhandu Maraton (100 km, 24.04.2027) korraldaja saidil | väike maht |
| Purjetamine, sõudmine | liitude regatikalendrid (praegu käsitsi kaetud alad) | peamiselt võistlused |
| Golf, squash, padel | liitude turniirid; padel (Playtomic) on suletud süsteem | suletud või väike |
| Rahvaspordi sarjad (nt Tallinna Linnajooksud) | korraldajate saidid | kallis |

Rahvusvahelised koondajad (`ahotu.com` blokeerib botid, `finishers.com` ja `timeoutdoors.com` on ärilised ja Eesti valim väike, `jooks24.ee` keelab sisu kopeerimise) jäävad välja, nagu SOURCES.md-s.

## 3a. Tulemus (2026-12-02, omaniku kinnitusel)

- **Rattasport** (EJL) lisatud, **hobiturniirid** (ujumine, sulgpall, tennis) lisatud (omaniku otsus: kuuluvad „Võtan osa“ alla).
- **Triatlon: ei saa praegu usaldusväärselt:** kalender laeb JavaScriptiga, REST API on piiratud, karikasari on vabateksti; ei tee piirangu kõrvaldamist.
- **Discgolf: ei kasuta:** kasutustingimused puuduvad, nimekiri on JS-iga ja API ilma dokumentatsioonita (SOURCES.md).

## 4. Soovituslik järjekord

1. **Triatlon** (Eesti Triatloni Liit): väike ja puhas, uus ala.
2. **Rattasport** (EJL + osalised rattamaratonid): suur osalejate hulk, 2027 kalender ilmub talve jooksul.
3. **Osporti rikastus**: tähtaegade ja hindade lugemine laiemaks (praegu 25 lehte ehituse kohta, esimestel nädalatel täitub iseenesest).
4. **Jooksude täiendus** pärast Jooksma täitumist: ainult need suurimad, mis puudu jäävad.
5. **Ujumine ja avavesi** (Masters + Võhandu Maraton jt): olemasoleva `ujumine_eul` klassifitseerimine ja käsitsi suuremad üritused.
6. **Hobiturniirid** (tennis, sulgpall, lauatennis): kategooriate reegel.
7. **Matkamine**: kui allikat saab kontrollida.
8. **Discgolf**: ainult pärast tingimuste ja API kontrolli.
9. Ülejäänud alad vastavalt nõudlusele.

## 5. Mida ma ei tee ilma sinu otsuseta

- Uusi alasid avaliku lehe menüüsse või saidikaardile (olek jääb `peidetud`).
- Ürituste liigitamist „algajasõbralikuks“ või „lastele“ ilma allika sõnaselge märketa.
- Allikaid, mille tingimused sisu kopeerimise keelavad või mille kasutamiseks tuleks luba küsida.

## 6. Avatud küsimused sulle

1. Kas järjekord (triatlon, rattasport, Osport, jooksude täiendus, ujumine, hobiturniirid, matkamine, discgolf) sobib?
2. Kas hobiturniirid (tennis, sulgpall, lauatennis) kuuluvad „Võtan osa“ alla või jäävad nad ainult mängude lehele?
3. Kas kontrollin discgolfi (Disc Golf Metrix) tingimused enne, kui sellega edasi läheme?
