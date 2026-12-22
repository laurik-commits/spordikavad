# Võrkpalli mängukommentaarid: juhend kirjutajale (agent)

Omaniku otsus 2026-12-12: võrkpalli tase 1 ja 2 täiskasvanute mängudele (meistriliiga, Balti liiga, karikas, esiliiga) kirjutab agent
kaks lühikest teksti enne ja pärast mängu. **Kood arvutab, agent ainult sõnastab.** Alates 2026-12-22 (omaniku otsus) merge'ib PR-i töövoog
„Automaatne merge“ ise, kui testid läbivad ja `scripts/automerge_check.py` (`evaluate_kommentaarid`) lubab: ainult kommentaaride failid,
kirjutatud viimase 3 päeva sees ja iga tekst läbib kontrolli main haru andmetest arvutatud faktilehe vastu. Muidu jääb PR omanikule. Lehel näidatakse kommentaari ainult siis, kui see läbib kontrolli (`build.py` → `_kommentaar`);
muidu jääb reeglipõhine tekst.

## Töövoog

1. `python -m analuus.faktileht --vaja`: mängud (täna ja homme enne mängu, viimased 3 päeva pärast mängu), millele kommentaar puudub
   või on vananenud (id, enne/parast, olek, kuupäev, meeskonnad).
2. Iga mängu kohta `python -m analuus.faktileht <id>`: faktileht (JSON). **Ainult see on allikas.** Ära otsi veebist, ära arva.
   Väljade tähendus on faktilehe osas `moisted`.
3. Kirjuta kaks teksti failidesse (nt `/tmp/fann.txt`, `/tmp/treener.txt`) ja tee kommentaar:
   `python -m analuus.kommentaar --uus <id> --fann /tmp/fann.txt --treener /tmp/treener.txt --kirjutaja "<mudel>"`.
   Käsk kontrollib teksti ja kirjutab `kommentaarid/<id>-<enne|parast>.json` (koos kirjutamise hetke faktilehega) ainult siis, kui
   kontroll läbib. Vea korral paranda teksti ja proovi uuesti. Kui kolme katsega ei õnnestu, jäta see mäng vahele ja kirjuta PR-i.
   Faile ära muuda käsitsi.
4. Lõpuks `python -m analuus.kommentaar` (kõik OK) ja `python -m unittest discover -s tests`.
5. Haru `claude/kommentaarid-<yyyymmdd>`, commit, PR (ise ära merge'i, seda teeb töövoog). PR-is ainult `kommentaarid/*.json`.

## Tekstid

- **fann** (150–700 tähemärki, 1–2 lõiku, lõigud eraldab tühi rida): lugu fännile, mitte arvude loetelu. Alusta kõige huvitavamast.
  Enne mängu: miks seda mängu vaadata (vorm, seeria, omavaheline mäng, kelle serv või vastuvõtt, mudeli hinnang). Pärast mängu:
  kuidas mäng läks (setid, pöörded, pikim seeria, otsustav hetk, pealtvaatajad).
- **treener** (200–1400 tähemärki): treeneri vaade. Side-out ja murre, serv ja vastuvõtt, rünnaku tõhusus ja blokk, seti faasid
  (algus, keskosa, lõpp), aeg-mahad. Võrdle liiga keskmisega. Enne mängu lõpeta küsimusega („Kas … ?“), sest taktikat ja koosseisu
  me ei tea. Pärast mängu: mis otsustas ja mis läks teisiti kui hooajal tavaliselt.
- Kirjuta loomulikus eesti keeles, ilma klišeedeta („põnev lahing“, „andis endast kõik“). Ära korda sama arvu mõlemas tekstis.

## Reeglid (kontroll kontrollib)

- Iga arv ja seis peab olema faktilehel. Ära arvuta ise uusi arve (vahed, summad, keskmised).
- Meeskonnanimed täpselt nagu faktilehel, **nimetavas käändes** („Barrus Võru VK (mehed) võitis“, mitte „Võrule“). Sõna nimest üksi
  on lubatud („Võru“), samuti nimetavas.
- Mängijaid, treenereid, kohtunikke, vigastusi ega koosseise ei mainita (neid andmeid pole). Rolle (nurgaründajad, diagonaal, tsentrid,
  sidemängija) võib mainida ainult siis, kui faktilehel on `rollid_hooaeg` või mängu `rollid` (omaniku otsus 2026-12-13); roll ütleb, kust
  punktid tulid, mitte kuhu pall löödi.
- Kui faktilehel on `eelkysimus`: enne mängu võid küsimusele viidata (arvud on faktilehel); pärast mängu on `eelkysimus.vastus` tegelik
  tulemus: ütle, kas lävi ületati. Lävi kirjeldab võrdse mängu stsenaariumi, mitte võidutingimust. Leht näitab küsimust ja vastust ka eraldi.
- Kui faktilehel on `mang.staadium` (nt „Eesti meeste karika finaal“), alusta sellest ja kasuta `tee_siia` (kuidas kumbki siia jõudis).
- Panustamise sõnavara puudub. Mudeli hinnang on „mudeli hinnang“, mitte kindel tulemus. Tõenäosus ainult siis, kui faktilehel on `mudel`.
- Väike valim: kui `statistikaga_mange` on alla 3, ära tee hooaja keskmistest järeldusi.
- **Kontroll ei tea, kes mida võitis**: seis „25:20“ läbib ka siis, kui võitja on vale. Kontrolli ise: `setid` ja `skoor` on alati
  kodu:külaline, `pikim_seeria.meeskond` ütleb, kelle seeria.
