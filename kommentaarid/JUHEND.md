# Võrkpalli mängukommentaarid: juhend kirjutajale (agent)

Omaniku otsus 2026-12-12: võrkpalli tase 1 ja 2 täiskasvanute mängudele (meistriliiga, Balti liiga, karikas, esiliiga) kirjutab agent
kaks lühikest teksti enne ja pärast mängu. **Kood arvutab, agent ainult sõnastab.** Esimene nädal vaatab omanik iga PR-i enne
merge'i üle (automaatset merge'i pole).

## Töövoog

1. `python -m analuus.faktileht --vaja`: mängud, millele kommentaar puudub või on vananenud (id, enne/parast, olek, kuupäev, meeskonnad).
2. Iga mängu kohta `python -m analuus.faktileht <id>`: faktileht (JSON). **Ainult see on allikas.** Ära otsi veebist, ära arva.
3. Kirjuta fail `kommentaarid/<id>-<enne|parast>.json`:
   ```json
   {"id": "<id>", "tyyp": "enne", "rasi": "<faktilehe sõrmejälg>", "kirjutaja": "<mudel>", "kirjutatud": "YYYY-MM-DD",
    "fann": "…", "treener": "…"}
   ```
   Sõrmejälg: `python -c "from analuus import faktileht as fl; import datetime; u=fl.lae_ulevaated(); print(fl.rasi(fl.faktileht(u, '<id>')))"`.
4. `python -m analuus.kommentaar kommentaarid/<id>-<tyyp>.json`: kontroll. Paranda, kuni on `OK`. Kui ei õnnestu, jäta fail tegemata
   (lehel jääb reeglipõhine tekst).
5. Haru `claude/kommentaarid-<yyyymmdd>`, commit, PR. Testid peavad läbima.

## Tekstid

- **fann** (150–700 tähemärki): lugu fännile. Enne mängu: mis teeb selle mängu huvitavaks (vorm, seeria, omavaheline mäng, kelle serv
  või vastuvõtt, mudeli hinnang). Pärast mängu: kuidas mäng läks (setid, pöörded, pikim seeria, otsustav hetk).
- **treener** (200–1400 tähemärki): treeneri vaade. Side-out ja murre, serv ja vastuvõtt, rünnaku tõhusus ja blokk, seti faasid
  (algus, keskosa, lõpp), aeg-mahad. Enne mängu küsimuse vormis („Kas … ?“), sest me ei tea taktikat ega koosseisu.

## Reeglid (kontroll kontrollib)

- Iga arv ja seis peab olema faktilehel. Ära arvuta ise uusi arve (vahed, summad, keskmised): kui vajad, peab need lisama faktilehele.
- Meeskonnanimed täpselt nagu faktilehel, **nimetavas käändes** („Barrus Võru VK (mehed) võitis“, mitte „Võrule“). Sõna nimest üksi
  on lubatud („Võru“).
- Mängijaid, treenereid, kohtunikke, vigastusi, koosseise ei mainita (neid andmeid pole). Mängijate rolle (libero, sidemängija jne) ei mainita.
- Panustamise sõnavara puudub. Mudeli hinnang on „mudeli hinnang“, mitte kindel tulemus. Ainult faktilehe arvud, ei üldistusi („alati“).
- Tõenäosus ainult siis, kui faktilehel on `mudel`.
- Väike valim: kui `statistikaga_mange` on alla 3, ära tee hooaja keskmistest järeldusi.
- Kontroll ei tea, **kes** mida võitis: seis „25:20“ läbib ka siis, kui võitja on vale. Kontrolli ise: `setid` on alati kodu:külaline.
