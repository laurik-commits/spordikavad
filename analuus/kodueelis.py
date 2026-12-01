"""Kodueelis ala kaupa ja halli mõju kokkuvõte lehele /analuus/ (omaniku otsus 2026-12-01: avaldame koondtulemuse, hallide järjestust mitte).

Ala kaupa (`alad`): kodu-võidu-%, viik-% ja võõrsil-võidu-% kõigis tulemusega mängudes; kodueelis = kodu-% − võõrsil-%. Koondised, karikad ja
turniirid on välja (`halliefekt.valjajaetud`). Väikese valimiga alad (alla `MIN_ALAL` mängu) märgitakse „andmeid vähe“, ka siis näidatakse (omaniku
otsus: täpsus ei ole oluline, vahemik on ausalt lai). **Ei ole põhjuslik seos.** Halli kohta: `halliefekt.koosta` tulemusest loetakse ainult, mitu halli lahkub keskmisest (vahemik ei sisalda keskmist)
ja mitu võiks juhuse korral lahkuda (5%); üksikuid halle ei järjestata.
"""

from __future__ import annotations

import math

from . import halliefekt as he, tulemus as tul

MIN_ALAL = 100   # mänge alal; alla selle märgitakse „andmeid vähe“
ORDER = ("jalgpall", "korvpall", "vorkpall", "kasipall", "jaahoki", "saalihoki", "saalijalgpall")


def alad(events, nimed: dict[str, str]) -> list[dict]:
    """Ala kaupa kõik tulemusega mängud (v.a koondised, karikad, turniirid): kodu-võit-%, viik-%, võõrsil-võit-% ja
    kodueelis = kodu-% − võõrsil-% (igas mängus on üks kodu- ja üks külalismeeskond, seega tugevuse vahe kaob keskmisest ära).
    95% vahemik on normaalhinnang kahe sama mängu osakaalu vahele (var = (p_k + p_v − (p_k − p_v)²) / n). `vahe` = valim alla `MIN_ALAL`."""
    count: dict[str, dict[str, int]] = {s: {"kodu": 0, "viik": 0, "külaline": 0} for s in ORDER}
    for e in events:
        t = tul.parse(e.sport, e.result) if e.away else None
        if t and e.sport in count and not he.valjajaetud(e):
            count[e.sport][tul.voitja(t)] += 1
    out = []
    for sport in ORDER:
        c = count[sport]
        n = sum(c.values())
        if not n:
            continue
        ph, pd, pv = c["kodu"] / n, c["viik"] / n, c["külaline"] / n
        d = ph - pv
        se = math.sqrt(max(ph + pv - d * d, 0.0) / n)
        out.append({"sport": sport, "nimi": nimed.get(sport, sport), "mange": n, "viigiga": sport in tul.DRAWS, "vahe": n < MIN_ALAL,
                    "kodu_pct": round(100 * ph), "viik_pct": round(100 * pd), "voor_pct": round(100 * pv), "efekt_pp": round(100 * d, 1),
                    "lo": round(100 * (d - 1.96 * se)), "hi": round(100 * (d + 1.96 * se))})
    return out


def hallid(res: dict) -> dict:
    """Halli mõju kokkuvõte `halliefekt.koosta` tulemusest: kui mitu halli lahkub keskmisest rohkem kui juhuse korral oodata."""
    arv = [h for h in res["hallid"] if h["n"] >= he.MIN_TULEMUSI]
    avg = res["alus"]["keskmine_efekt_pp"]
    lahkuvad = [h for h in arv if h["lo"] > avg or h["hi"] < avg]
    return {"n": len(arv), "mangud": res["alus"]["kodumange"], "keskmine": avg, "lahkuvad": len(lahkuvad), "oodatud": round(0.05 * len(arv), 1)}


def koosta(events, paigad, teams, nimed: dict[str, str]) -> dict:
    return {"alad": alad(events, nimed), "hall": hallid(he.koosta(events, paigad, teams)),
            "min_alal": MIN_ALAL, "min_kodu": he.MIN_KODU, "min_voor": he.MIN_VOORAS, "min_hall": he.MIN_TULEMUSI}
