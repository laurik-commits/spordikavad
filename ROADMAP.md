# Teekaart

Ela kaasa (elakaasa.ee) arengusuunad järjekorras. Põhimõtted kehtivad kõigile punktidele; iga punkt tehakse alles pärast plaani kinnitamist omaniku poolt.

## Põhimõtted

- **Automaatika:** kõik peab jooksma automaatselt, hooldust peaaegu null.
- **Tasuta ja serverita:** tasuta teenused, eelistatult staatiline genereerimine.
- **Allikad:** andmed pärinevad liitude ja klubide lehtedelt, alati viide allikale.
- **Ei kasutajakontosid, kommentaare ega kasutajate hinnanguid:** need vajaksid modereerimist ja isikuandmete kaitset.
- **Ei kihlveofirmade linke ega panustamise sõnavara.**
- **Statistika:** miinimumvalimid, usaldusvahemikud, mitmese testimise arvestamine. Koondatud küsimused on olulisemad kui üksikmeeskondade "leiud".

## Järjekord

### 1. iCal tellimine (kohe)

- `.ics` fail iga meeskonna, halli, ala ja linna kohta, genereeritakse koos ülejäänud lehega.
- Nupp "Lisa kalendrisse" vastavatel lehtedel (`webcal://` link ja allalaadimine).
- Sündmusel: aeg, koht koos aadressiga, liiga, link allikale ja elakaasa.ee lehele.
- Stabiilsed UID-d, et muudatused uueneksid, mitte ei dubleeruks.

### 2. Käimasolev

- Kaardi parandused.
- `/analuus/` leht.
- Halli mõju uus metoodika (ootab omaniku ülevaatust).
- Lugude detektor.
- Elo ennustused koos tagasivaatava testiga.

### 3. Ilma kiht välimängudele

- Prognoos (Open-Meteo) mängu ajaks ja kohaks mängu kaardil ja lehel.
- Ainult välialad.

### 4. Spordimaraton

- "Mitu mängu jõuad päeva jooksul ühistranspordiga näha?"
- Tallinna ühistranspordi GTFS, mängude ajad ja hallide koordinaadid.
- Kasutaja valib päeva, alguskoha ja alad.
- Algul ainult Tallinn.

### 5. Meeskondade sõidukilomeetrid (`/analuus/`)

- Võõrsilmängude teekond hallide koordinaatide põhjal.
- Hooaja km meeskonna kaupa, pikimad reisid, hinnanguline CO2.

### 6. Igahommikune taskuhääling

- Umbes 2 minutit "Tänane spordikava", tekst ainult andmete põhjal.
- Ettelugemine TalTechi kõnesünteesiga (Neurokõne).
- Avaldamine RSS-voona.

### 7. Loomuliku keele otsing

- Näide: "võrkpall pühapäeva pärastlõunal Tartus" teisendatakse olemasolevateks filtriteks.
- LLM ainult filtrite tõlkimiseks, mitte vastuste genereerimiseks.

### 8. Üllatusteade

- Kui Elo andis soosikule üle 80% ja too kaotas.
- Kanal: RSS ja/või analüüsi leht (push-teavitused hiljem, kui üldse).

### 9. Hooaja lõpu ilmaanalüüs

- Ajaloolised ilmaandmed (Open-Meteo) iga välimängu kohta tagantjärele.
- Koondatud küsimused: kas vihm vähendab väravaid, kas tugev tuul mõjutab skoori.
- Meeskonnapõhised "leiud" ainult naljana ja selgelt märgistatult.

### 10. Manustatav vidin (kui mõni klubi või hall on huvitatud)

- Koodijupp klubi lehele: nende järgmised mängud ja link elakaasa.ee-le.

### 11. Avalik API (ainult kui keegi konkreetselt küsib)

- Eeldus: allikate ja andmebaasiõiguse küsimus on selge.
- Kuni selleni piisab iCalist ja vidinast.
