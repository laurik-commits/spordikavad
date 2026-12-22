"""Käsipalli (ja saalihoki, `analuus/saalihoki_lugu.py`) peetud mängu kokkuvõtte laused mängu käigust (`kasipall_kaik.py`, omaniku otsus 2026-12-22).

Ainult arvutatud faktid, nimed nimetavas, mängijaid pole (käigus neid ei salvestata). Seis on alati kodu:külaline.

- Väravate ajajoon tuleb lehel näidatud seisust (allikas on mõni värav vale meeskonna all või seis hüppab tagasi; siis seda väravat
  ajajoonele ei lisata, seis võetakse lehelt).
- Tagasitulek: võitja (viigi korral kumbki) oli mingil hetkel vähemalt `TAGASI_MIN` väravat taga.
- Spurt: üks meeskond viskas vähemalt `SPURT_MIN` väravat järjest; kui vastane oli spurdi esimese värava ajal kahe minuti
  karistuse tõttu vähemuses (karistus ≤ 120 s enne), öeldakse see (põhjust ei väideta).
- Lõpp: viimase minuti värav, mis viigistas või andis ühe väravaga võidu; tasavägises mängus juhtimise vahetuste arv.
- Visketäpsus = väravad / (väravad + möödaviseted), 7 m eraldi, kahe minuti karistused ja tehnilised vead (kui vahe ≥ `TEHN_VAHE`).
"""

from __future__ import annotations

TAGASI_MIN = 4        # nii suur kaotusseis, millest tagasitulekut mainida
TAGASI_PEALKIRI = 5   # ... pealkirjas
SPURT_MIN = 5         # väravat järjest
VAHETUS_MIN = 3       # juhtimise vahetusi, mida mainida
TEHN_VAHE = 4         # tehniliste vigade vahe, mida mainida
LOPP_SEK = 3540       # viimane minut


def _minut(sek: int) -> int:
    return sek // 60 + 1


def _aeg(sek: int) -> str:
    return f"{sek // 60}:{sek % 60:02d}"


def varavad(kaik: list) -> list[tuple[int, str, int, int]]:
    """[(sekund, "k"|"v", kodu, külaline)] iga värava kohta, lehel näidatud seisust."""
    out, eel = [], (0, 0)
    for sek, _, _, a, b in kaik:
        if (a, b) == eel:
            continue
        if (a, b) == (eel[0] + 1, eel[1]):
            out.append((sek, "k", a, b))
        elif (a, b) == (eel[0], eel[1] + 1):
            out.append((sek, "v", a, b))
        eel = (a, b)
    return out


def suurim_kaotusseis(goals, pool: str) -> tuple[int, tuple[int, int, int]] | None:
    """(väravaid taga, (sekund, kodu, külaline)) meeskonna suurima kaotusseisu esimesel hetkel."""
    best = None
    for sek, _, a, b in goals:
        taga = (b - a) if pool == "k" else (a - b)
        if taga > 0 and (best is None or taga > best[0]):
            best = (taga, (sek, a, b))
    return best


def pikim_spurt(goals) -> dict | None:
    """{"pool", "n", "seisult": (k, v), "seisuni": (k, v), "algus": sek, "lopp": sek}"""
    best, i = None, 0
    while i < len(goals):
        j = i
        while j + 1 < len(goals) and goals[j + 1][1] == goals[i][1]:
            j += 1
        n = j - i + 1
        if best is None or n > best["n"]:
            eel = (goals[i - 1][2], goals[i - 1][3]) if i else (0, 0)
            best = {"pool": goals[i][1], "n": n, "seisult": eel, "seisuni": (goals[j][2], goals[j][3]), "algus": goals[i][0],
                    "lopp": goals[j][0]}
        i = j + 1
    return best


def vahetused(goals) -> tuple[int, int]:
    """(juhtimise vahetused, viigiseisud pärast 0:0)."""
    vah, viik, eel = 0, 0, 0
    for _, _, a, b in goals:
        m = (a > b) - (a < b)
        if m == 0:
            viik += 1
        elif eel and m != eel:
            vah += 1
        if m:
            eel = m
    return vah, viik


def arvud(kaik: list) -> dict:
    """Meeskonna kaupa: viskeid, väravaid, 7 m viskeid ja väravaid, kahe minuti karistusi, tehnilisi vigu (sündmuse meeskonna järgi)."""
    out = {p: {"viskeid": 0, "varavaid": 0, "7m": 0, "7m_v": 0, "2min": 0, "tehn": 0} for p in "kv"}
    for _, t, c, _, _ in kaik:
        d = out[t]
        if c in ("V", "M", "7V", "7M"):
            d["viskeid"] += 1
            d["varavaid"] += c in ("V", "7V")
        if c in ("7V", "7M"):
            d["7m"] += 1
            d["7m_v"] += c == "7V"
        if c == "2":
            d["2min"] += 1
        if c == "T":
            d["tehn"] += 1
    return out


def tagasitulek(r, kaik: list, tagasi_min: int = TAGASI_MIN) -> tuple[str, int, tuple[int, int, int]] | None:
    """(meeskond, väravaid taga, (sek, k, v)): mitte kaotanud meeskonna suurim kaotusseis, kui ≥ `tagasi_min`."""
    goals = varavad(kaik)
    pooled = ["k"] if r.t.kodu > r.t.kylaline else ["v"] if r.t.kylaline > r.t.kodu else ["k", "v"]
    best = None
    for p in pooled:
        s = suurim_kaotusseis(goals, p)
        if s and s[0] >= tagasi_min and (best is None or s[0] > best[1]):
            best = (r.kodu if p == "k" else r.kyl, s[0], s[1])
    return best


def pealkiri(r, kaik: list, min_: int = TAGASI_PEALKIRI) -> str | None:
    t = tagasitulek(r, kaik, min_)
    if not t or t[1] < min_:
        return None
    team, n, _ = t
    vastane = r.kyl if team == r.kodu else r.kodu
    a, b = (r.t.kodu, r.t.kylaline) if team == r.kodu else (r.t.kylaline, r.t.kodu)
    if a == b:
        return f"{team} tuli {n}-väravaliselt kaotusseisult tagasi ja mängis {vastane} vastu viiki {a}:{b}"
    return f"{team} tuli {n}-väravaliselt kaotusseisult tagasi ja alistas {vastane} {a}:{b}"


def poolaja_lause(r, d: dict) -> str:
    a, b = d["poolaeg"]
    return f"Poolaeg {a}:{b}, teine poolaeg {r.t.kodu - a}:{r.t.kylaline - b}."


def kaigu_laused(r, kaik: list, tagasi_min: int = TAGASI_MIN, spurt_min: int = SPURT_MIN, lopp_sek: int | None = LOPP_SEK,
                 lisaaeg: bool = False, verb: str = "viskas") -> list[str]:
    """`lopp_sek`: viimase minuti algus põhiajas (None = mängu pikkus teadmata, lõpulauset ei tehta); `lisaaeg`: mäng läks lisaajale
    (saalihoki: viimane värav otsustas)."""
    nimi = {"k": r.kodu, "v": r.kyl}
    goals = varavad(kaik)
    out: list[str] = []
    t = tagasitulek(r, kaik, tagasi_min)
    if t:
        team, n, (sek, a, b) = t
        lopp = "viigistas" if r.t.kodu == r.t.kylaline else "võitis"
        out.append(f"{team} oli {_minut(sek)}. minutil {n} väravaga taga ({a}:{b}), aga {lopp}.")
    s = pikim_spurt(goals)
    if s and s["n"] >= spurt_min and s["n"] < len(goals):   # kõik mängu väravad ühe meeskonna omad ei ole spurt
        p, vastane = s["pool"], "v" if s["pool"] == "k" else "k"
        lause = (f"{nimi[p]} {verb} {s['n']} väravat järjest, seisult {s['seisult'][0]}:{s['seisult'][1]} seisuni "
                 f"{s['seisuni'][0]}:{s['seisuni'][1]} ({_minut(s['algus'])}.–{_minut(s['lopp'])}. minut).")
        if any(c == "2" and tt == vastane and 0 <= s["algus"] - sek <= 120 for sek, tt, c, _, _ in kaik):
            lause = lause[:-1] + f"; spurdi alguses oli {nimi[vastane]} kahe minuti karistuse tõttu vähemuses."
        out.append(lause)
    viimane = [x for x in kaik if x[2] in ("V", "7V", "O")][-1:]
    oma = bool(viimane) and viimane[0][2] == "O"   # saalihoki omavärav: värava sai vastane, „lõi“ oleks vale
    if lisaaeg and goals:
        if oma:
            out.append(f"Mäng läks lisaajale ja otsustas omavärav ajal {_aeg(goals[-1][0])}: värava sai {nimi[goals[-1][1]]}.")
        else:
            out.append(f"Mäng läks lisaajale, võiduvärava {verb} {nimi[goals[-1][1]]} ajal {_aeg(goals[-1][0])}.")
    elif lopp_sek is not None and goals and goals[-1][0] >= lopp_sek and abs(r.t.kodu - r.t.kylaline) <= 1:
        sek, p, a, b = goals[-1]
        eel = (a - 1, b) if p == "k" else (a, b - 1)
        if oma:
            out.append(f"Viimane värav ajal {_aeg(sek)} oli omavärav: {'viigiseisu' if a == b else 'võiduvärava'} sai {nimi[p]}.")
        elif a == b:
            out.append(f"Viimase värava {verb} {nimi[p]} ajal {_aeg(sek)} ja viigistas {a}:{b}.")
        elif eel[0] == eel[1]:
            out.append(f"Võiduvärava {verb} {nimi[p]} ajal {_aeg(sek)}.")
    vah, viik = vahetused(goals)
    if vah >= VAHETUS_MIN:
        out.append(f"Juhtimine vahetus {vah} korda, viigiseis oli {viik} korda.")
    return out


def _pct(a: int, b: int) -> str:
    return f"{round(100 * a / b)}%"


def arvude_laused(r, kaik: list) -> list[str]:
    nimi = {"k": r.kodu, "v": r.kyl}
    n = arvud(kaik)
    k, v = n["k"], n["v"]
    out = []
    if k["viskeid"] and v["viskeid"]:
        out.append(f"Visketäpsus: {r.kodu} {_pct(k['varavaid'], k['viskeid'])} ({k['varavaid']}/{k['viskeid']}), "
                   f"{r.kyl} {_pct(v['varavaid'], v['viskeid'])} ({v['varavaid']}/{v['viskeid']}).")
    if k["7m"] or v["7m"]:
        out.append(f"7 m karistusvisked: {r.kodu} {k['7m_v']}/{k['7m']}, {r.kyl} {v['7m_v']}/{v['7m']}.")
    if k["2min"] or v["2min"]:
        out.append(f"Kahe minuti karistusi: {r.kodu} {k['2min']}, {r.kyl} {v['2min']}.")
    if abs(k["tehn"] - v["tehn"]) >= TEHN_VAHE:
        rohkem = "k" if k["tehn"] > v["tehn"] else "v"
        out.append(f"Tehnilisi vigu tegi {nimi[rohkem]} rohkem: {n[rohkem]['tehn']}, vastasel {n['v' if rohkem == 'k' else 'k']['tehn']}.")
    return out
