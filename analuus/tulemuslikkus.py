"""Ennustusmudeli aus tulemuslikkus (lehele /analuus/, uueneb igal ehitusel).

Iga mängu ennustus tehakse ainult varasemate tulemustega (`ennustus.kaiguta`); hinnatakse jalgpalli tasemeid 1–2 (sama, kus ennustus lehel näidatakse),
liigad (mitte karikad, turniirid ega finaalid), alates mängust, kus mõlemal meeskonnal on vähemalt `SOOJENDUS` mängu. Võrdlusalused:
pikaajaline sagedus (kodu/viik/külaline, kõigi hinnatud mängude keskmine; mudelile soodne, sest sisaldab ka hinnatud mänge ise: võrdlus on seega karm) ja
„tabelis kõrgemal võidab“ (arvutatud tabel enne mängu).
Parameetrid (K, kodueelis, viigi parameeter) valiti 2026. hooaja liigade tulemuste põhjal enne avaldamist (vt `tagasivaatav.py`), nii et testitud mängud ei ole
täiesti sõltumatud parameetrite valikust; leht ütleb seda ka. Hooaja vahetuse taandumist ei testita (andmetes on üks hooaeg).
"""

from __future__ import annotations

from collections import defaultdict

from . import ennustus as en
from . import lood
from .ulevaade import ENNUSTA, ENNUSTUSE_TASEMED, PARAMS

SOOJENDUS = 5
KALIBRATSIOONI_KASTE = 5
VALJA = ("karikas", "turniir", "finaal")


def koosta(ms, ulevaated=None) -> dict | None:
    """`ms` = lood.mangud(...) (jalgpall + võrkpall jne); `ulevaated` = ulevaade.Ulevaated (võrkpalli tulemuste arvu jaoks). None, kui hinnata pole midagi."""
    grupid: dict[tuple[str, str], list] = defaultdict(list)
    for m in ms:
        if m.sport == "jalgpall" and m.tase in ENNUSTUSE_TASEMED and not any(w in m.liiga.lower() for w in VALJA):
            grupid[(m.liiga, m.hooaeg)].append(m)
    rows, tabel_rows, rows_liigati = [], [], defaultdict(lambda: ([], []))
    for (liiga, _hoo), games in grupid.items():
        games.sort(key=lambda m: m.jarjekord)
        elo = [(pr, w) for m, pr, w, a, b in en.kaiguta(games, PARAMS) if a >= SOOJENDUS and b >= SOOJENDUS]
        tab = [(v, w) for m, v, w, a, b in en.tabeli_ennustus(games) if a >= SOOJENDUS and b >= SOOJENDUS]
        rows += elo
        tabel_rows += tab
        rows_liigati[liiga][0].extend(elo)
        rows_liigati[liiga][1].extend(tab)
    if len(rows) < 30:
        return None
    sag = [sum(1 for _, w in rows if w == o) / len(rows) for o in en.OUTCOMES]
    baas = [(tuple(sag), w) for _, w in rows]
    h = en.hinda(rows)
    hb = en.hinda(baas)
    tab_ok = sum(1 for v, w in tabel_rows if v == w) / len(tabel_rows)
    kodu_ok = sum(1 for _, w in rows if w == "kodu") / len(rows)
    b_elo = [en.brier(p, w) for p, w in rows]
    b_baas = [en.brier(p, w) for p, w in baas]
    diff, lo, hi = en.bootstrap_vahe(b_elo, b_baas)
    liigad = []
    for liiga, (e, t) in sorted(rows_liigati.items(), key=lambda kv: -len(kv[1][0])):
        if len(e) >= 30:
            he = en.hinda(e)
            liigad.append({"liiga": liiga, "n": len(e), "tapsus": he["tapsus"], "tabel": sum(1 for v, w in t if v == w) / len(t), "brier": he["brier"]})
    muud = defaultdict(int)   # testimata alad: tulemusi tase 1–2
    for m in ms:
        if m.sport != "jalgpall" and m.sport in ENNUSTA and m.tase in ENNUSTUSE_TASEMED:
            muud[m.sport] += 1
    testimata = [{"sport": s, "n": n} for s, n in sorted(muud.items(), key=lambda kv: -kv[1])]
    return {"n": len(rows), "tapsus": h["tapsus"], "brier": h["brier"], "brier_baas": hb["brier"], "diff": diff, "lo": lo, "hi": hi,
            "tabel_tapsus": tab_ok, "kodu_tapsus": kodu_ok, "kalibratsioon": en.kalibratsioon(rows, bins=KALIBRATSIOONI_KASTE),
            "liigad": liigad, "testimata": testimata, "soojendus": SOOJENDUS, "sagedused": sag}
