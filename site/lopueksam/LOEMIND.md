# Lõpueksami trenn (/lopueksam/)

Omaniku ja sõprade laste matemaatika- ja eesti keele trenn. Avaldatud 2026-12. Lehed ei ole Google'is (`noindex`), menüüs ega saidikaardis.
**Avalik:** link töötab igaühel, kes selle teab. Seepärast on lastel ainult koodid (initsiaalid), mitte nimed.

- `matemaatika.html`, `eesti.html`: trennid (iseseisvad HTML-failid). Lapse kood tuleb aadressist `?k=JK`, edenemine on brauseris eraldi iga koodi kohta.
- `lt.js`: lapse kood, tehtud ülesannete loendur ja edetabel. Firebase'i seadistus on faili alguses (`FB`).
- `_laps.html`: lapse lehe mall. `build.py` teeb sellest lehe `/lopueksam/<KOOD>/` iga koodi kohta failis `lapsed.txt`.
- `index.html`: ainult edetabel.
- `riigieksam.html` + `riigieksam_pank.txt`: gümnaasiumi riigieksami matemaatika tasemetrenn (plokk = 3 ülesannet, tasemed 1–7 põhikoolist olümpiaadini). Ülesanded on tekstifailis, vorming on kirjas faili alguses. `riigieksam_seletus.txt`: iga ülesande väga põhjalik algaja seletus (nupp „Seleta päris algusest“); mõistete lühiseletused on `riigieksam.html`-is (`GLOSS`). Kalkulaator, joonistus- ja kirjutusala, tõestusülesanded (järjestamine, vea leidmine, enesehindamine). Edetabelis ei ole. Kaart on kõigi laste lehel.

**Uus laps:** midagi ei pea tegema. Mõtle välja kood (2–3 tähte, nt initsiaalid) ja saada link `https://elakaasa.ee/lopueksam/<kood>/`. Kui sellist kausta pole, näitab saidi `404.html` lapse lehe malli (`laps-mall.html`) selle koodiga ja edetabel võtab koodi vastu esimese trenni järel. Koodid failis `lapsed.txt` saavad lisaks päris kaustad (vanad lingid). Kaks last ei tohi saada sama koodi, muidu jagavad nad edetabelis üht rida.

## Edetabel (Firebase Firestore)

Firebase'i saadetakse ainult: kood, aine (`mat`/`est`), tehtud ülesannete arv päevade kaupa (viimased 60 päeva), selgeks saadud
teemade arv, teemade arv ja XP. Nimesid ega vastuseid ei saadeta. Kuni `FB` on tühi, edetabel ei tööta, trenn töötab.

### Seadistamine (ühekordne, omanik)

1. Ava https://console.firebase.google.com ja loo uus projekt (nt `lopueksam`). Google Analytics ei ole vaja.
2. Vasakult **Build → Firestore Database → Create database**. Asukoht `eur3 (europe-west)`, režiim **production**.
3. Vahelehel **Rules** asenda kogu tekst allolevate reeglitega ja vajuta **Publish**.
4. Hammasratas → **Project settings → General → Your apps → Web (`</>`)**. Rakenduse nimi `lopueksam`, Hosting ei ole vaja.
   Kopeeri `apiKey` ja `projectId` ning pane need `lt.js` real `const FB = {...}`.
5. Soovi korral: Google Cloud Console → APIs & Services → Credentials → see API võti → *Website restrictions*: `elakaasa.ee/*`.

Veebi API võti ei ole salajane (see on igas Firebase'i veebilehes näha). Kirjutamist piiravad reeglid.

### Firestore'i reeglid

```
rules_version = '2';
service cloud.firestore {
  match /databases/{db}/documents {
    match /edetabel/{id} {
      allow read: if true;
      allow create, update: if id.matches('^[A-Z]{2,3}_(mat|est)$')
        && request.resource.data.keys().hasOnly(['kid', 'aine', 'kokku', 'paevad', 'selge', 'teemad', 'xp', 'uuendatud'])
        && request.resource.data.kid + '_' + request.resource.data.aine == id
        && request.resource.data.kokku is int && request.resource.data.kokku >= 0 && request.resource.data.kokku < 100000
        && request.resource.data.selge is int && request.resource.data.teemad is int && request.resource.data.xp is int
        && request.resource.data.paevad is map && request.resource.data.paevad.size() <= 60
        && request.resource.data.uuendatud is timestamp;
      allow delete: if false;
    }
  }
}
```

**Piirang:** sisselogimist ei ole. Kes teab koodi, saab teoreetiliselt teise lapse numbreid muuta. Sõprade ringis on see
aktsepteeritav. Kui keegi hakkab sohki tegema, saab numbrid Firebase'i konsoolis parandada või kustutada.
Tasuta pakett (Spark) annab 20 000 kirjutust ja 50 000 lugemist päevas, mõnele lapsele piisab sellest kordades.
