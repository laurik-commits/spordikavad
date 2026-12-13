"""Võrkpalli punktid rollide kaupa (omaniku otsus 2026-12-13: rollid ilma nimedeta).

Allikas: `vorkpall_statistika.py` salvestab iga palli käigu kõrvale `"rollid"`: seti kohta üks täht märgi kohta (s sidemängija, d diagonaal,
a nurgaründaja, t tsenter, l libero, - teadmata, . aeg-maha). Roll tuleb klubi koosseisulehe positsioonist särginumbri järgi; nimesid ega
numbreid ei salvestata.

Mida see ütleb: kust meeskonna punktid tulid (nurgaründajad, diagonaal, tsentrid, sidemängija). Rünnaku tsooni ega löögi suunda avalikus
käigus pole: roll on asendus (diagonaal ründab tavaliselt paremalt äärelt, nurgaründaja vasakult, tsenter keskelt), mitte palli tegelik
asukoht. Arvestatakse ainult palli lõpetanud tegevust (rünnakupunkt, blokipunkt, äss), mitte kõiki rünnakuid.

Näidatakse ainult siis, kui roll on teada vähemalt `MIN_TEADA` osal punktidest ja punkte on vähemalt `MIN_PUNKTE`.
"""

from __future__ import annotations

NIMI = {"a": "nurgaründajad", "d": "diagonaal", "t": "tsentrid", "s": "sidemängija", "l": "libero"}
JARJEKORD = "adts"
TUUBID = {"A#": "runnak", "B#": "blokk", "S#": "ass"}
MIN_TEADA = 0.8     # roll peab olema teada vähemalt nii suurel osal rünnakupunktidest
MIN_PUNKTE = 25     # rünnakupunkte vähemalt (hooaeg või mäng)


def loendid(st: dict, pool: str) -> dict[str, dict[str, int]] | None:
    """Ühe meeskonna (pool 'k'/'v') oma tegevuse punktid rollide kaupa: {"runnak": {roll: n}, "blokk": …, "ass": …}; None, kui rolle pole."""
    pallid, rollid = st.get("pallid"), st.get("rollid")
    if not pallid or not rollid or len(pallid) != len(rollid):
        return None
    out: dict[str, dict[str, int]] = {t: {} for t in TUUBID.values()}
    for sett_, rr in zip(pallid, rollid):
        toks = sett_.split()
        if len(toks) != len(rr):
            return None
        for t, roll in zip(toks, rr):
            if t[0] != pool or len(t) < 4 or t[1] != pool:
                continue
            tyyp = TUUBID.get(t[2:4])
            if tyyp:
                out[tyyp][roll] = out[tyyp].get(roll, 0) + 1
    return out


def liida(koik: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {t: {} for t in TUUBID.values()}
    for x in koik:
        for tyyp, d in x.items():
            for roll, n in d.items():
                out[tyyp][roll] = out[tyyp].get(roll, 0) + n
    return out


def jaotus(l: dict[str, dict[str, int]], tyyp: str = "runnak") -> dict | None:
    """{"punkte": n, "teada_pct": %, "osad": {roll: %}} teada rolliga punktide seas; None, kui andmeid on liiga vähe."""
    d = l.get(tyyp) or {}
    kokku = sum(d.values())
    teada = sum(n for r, n in d.items() if r in NIMI)
    if kokku < MIN_PUNKTE or teada < MIN_TEADA * kokku:
        return None
    osad = {r: round(100 * d.get(r, 0) / teada) for r in JARJEKORD if d.get(r)}
    return {"punkte": kokku, "teada_pct": round(100 * teada / kokku), "osad": osad}


def lause(team: str, j: dict, kus: str) -> str:
    """„PÄRNU VK rünnakupunktid (hooaeg, 412 punkti): nurgaründajad 46%, diagonaal 31%, tsentrid 18%, sidemängija 5%.“"""
    osad = ", ".join(f"{NIMI[r]} {p}%" for r, p in sorted(j["osad"].items(), key=lambda x: -x[1]))
    teada = "" if j["teada_pct"] >= 99 else f", roll teada {j['teada_pct']}%"
    return f"{team} rünnakupunktid rollide kaupa ({kus}, {j['punkte']} punkti{teada}): {osad}."


def hooaeg(u, team: str, r, kaasa: bool = False) -> tuple[dict, int] | None:
    """Meeskonna rollidega mängude loendid kokku enne `r`-i (kõik võistlused): (loendid, mänge)."""
    koik = []
    for x in u.by_team[(r.sport, team)]:
        if not x.t or x.id not in u.stat or (x.start > r.start if kaasa else x.start >= r.start):
            continue
        l_ = loendid(u.stat[x.id], "k" if x.kodu == team else "v")
        if l_:
            koik.append(l_)
    return (liida(koik), len(koik)) if koik else None
