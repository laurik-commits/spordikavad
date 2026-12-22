"""Saalihoki peetud mängu kokkuvõtte laused protokolli käigust (`saalihoki_kaik.py`, omanik 2026-12-22: käsipalli järel saalihoki).

Samad laused kui käsipallis (`analuus/kasipall_lugu.py`), saalihoki väiksemate skooride järgi lävedega. Viskeid protokollis pole, seega
visketäpsust ei ole; selle asemel kahe minuti karistused ja **arvulises ülekaalus löödud väravad**: värav, mille ajal vastasel oli
rohkem kehtivaid karistusi (2 min lõpeb vastase värava või 120 s järel, 5 min ei lõpe väravaga). Mängu pikkus: Eesti-Läti liigas ja
meistriliigas 3 × 20 min (viimase minuti laused); muudes liigades pikkust ei tea, viimase minuti lauset ei tehta.
Tehniline tulemus (kõik väravad omaväravad) jäetakse välja (`saalihoki_kaik.kontrolli`).
"""

from __future__ import annotations

from . import kasipall_lugu as kl

TAGASI_MIN = 3
TAGASI_PEALKIRI = 3
SPURT_MIN = 4
POHIAEG = {"Eesti-Läti liiga": 3600, "Meistriliiga": 3600}   # liiga nime algus → põhiaja pikkus sekundites


def _pohiaeg(liiga: str) -> int | None:
    return next((v for k, v in POHIAEG.items() if liiga.startswith(k)), None)


def pealkiri(r, d: dict) -> str | None:
    return kl.pealkiri(r, d["kaik"], TAGASI_PEALKIRI)


def kaigu_laused(r, d: dict) -> list[str]:
    pohi = _pohiaeg(r.liiga)
    return kl.kaigu_laused(r, d["kaik"], TAGASI_MIN, SPURT_MIN, pohi - 60 if pohi else None, lisaaeg=d.get("lisa") == "LA", verb="lõi")


def ylekaal(kaik: list) -> dict[str, int]:
    """Arvulises ülekaalus löödud väravad meeskonna kaupa."""
    aktiivsed: dict[str, list[list]] = {"k": [], "v": []}   # [lõpp sekund, kas lõpeb väravaga]
    out = {"k": 0, "v": 0}
    for sek, t, c, _, _ in kaik:
        for p in "kv":
            aktiivsed[p] = [a for a in aktiivsed[p] if a[0] > sek]
        if c in ("2", "5"):
            aktiivsed[t].append([sek + (120 if c == "2" else 300), c == "2"])
        elif c in ("V", "O"):
            vastane = "v" if t == "k" else "k"
            if len(aktiivsed[vastane]) > len(aktiivsed[t]):
                out[t] += 1
                lyh = [a for a in aktiivsed[vastane] if a[1]]
                if lyh:   # esimesena lõppev kahe minuti karistus lõpeb väravaga
                    aktiivsed[vastane].remove(min(lyh, key=lambda a: a[0]))
    return out


def arvude_laused(r, d: dict) -> list[str]:
    kaik = d["kaik"]
    k2 = {p: sum(1 for _, t, c, _, _ in kaik if t == p and c == "2") for p in "kv"}
    out = []
    if k2["k"] or k2["v"]:
        out.append(f"Kahe minuti karistusi: {r.kodu} {k2['k']}, {r.kyl} {k2['v']}.")
    yk = ylekaal(kaik)
    if yk["k"] or yk["v"]:
        out.append(f"Arvulises ülekaalus löödud väravaid: {r.kodu} {yk['k']}, {r.kyl} {yk['v']}.")
    return out
