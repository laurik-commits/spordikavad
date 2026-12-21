"""Võrkpalli side-out ja murde mudel (omaniku otsus 2026-12-12).

Võrkpallis algab iga pall servist, seega kirjeldavad meeskonda kaks arvu:
- **side-out %**: kui suure osa vastase serviga algavatest pallidest meeskond võidab;
- **murde %**: kui suure osa oma serviga algavatest pallidest meeskond võidab.

Andmed: `data/vorkpall_statistika.json` (DataProjecti meeskonna kokkuvõtted, vt `vorkpall_statistika.py`). Pallide arv = servide arv
(kontrollitud: kahe meeskonna servid kokku = setipunktid kokku). DataProjecti veerg „BP“ loeb ainult meeskonna enda tegevusega võidetud
murdepunkte (rünnak, blokk, äss), mitte vastase vigu. Seetõttu hindame tegelikud murdepunktid nii:
  1. vastase vigadest saadud punktid (v.a servivead, mis on alati side-out) = punktid kokku − oma tegevuse punktid − vastase servivead;
  2. jagame need murde- ja side-out faasi samas suhtes kui meeskonna enda tegevuse punktid (BP / Tot);
  3. parandame mõlema meeskonna hinnangut nii, et kehtiks täpne seos: A murdepunktid − B murdepunktid = A punktid − B servid.
Tulemus on hinnang (± mõni pall mängus), mitte DataVolley täpne arv. Kui mängul on iga palli käik ("pallid", vt `vorkpall_statistika.py`),
loetakse side-out ja murre otse sellest (täpne; teadmata serveerijaga seti esimesed pallid jäävad välja).

Mudel: meeskonna hooaja side-out % ja murde % kahandatakse liiga keskmise poole (`PRIOR_PALLE` näilist palli, väikese valimi kaitse).
Palli võidu tõenäosus omal servil: log5 (A murde % ja B lubatud murde % liiga keskmise suhtes). Seti tõenäosus: Markovi ahel
(punkt-punkti haaval 25-ni, 5. sett 15-ni, vahe 2; palli võitja serveerib järgmisena). Mängu tõenäosus: parim viiest.

Tagasivaatav test: `python -m analuus.sideout --test` (iga mängu ennustus ainult varasemate mängude andmetega).
"""

from __future__ import annotations

import argparse
import functools
import math
from collections import defaultdict
from dataclasses import dataclass, field

PRIOR_PALLE = 150            # kahandus: nii mitu näilist liiga keskmist palli lisatakse meeskonna andmetele
VAIKE_SIDEOUT = 0.62         # liiga keskmine side-out %, kui andmeid veel pole (võrkpalli tüüpiline väärtus)
MIN_MANGE = 3                # profiil lehel alles siis, kui meeskonnal on nii mitu statistikaga mängu
PROFIILI_PIIR = 0.02         # meeskonna tüüp: side-out või murre loetakse tugevaks/nõrgaks, kui see erineb liiga keskmisest vähemalt nii palju


def sugu(liiga: str) -> str:
    """Liigagrupp keskmise jaoks: mehed ja naised eraldi (sama mängutase, erinev side-out)."""
    return "naised" if "naised" in liiga.lower() else "mehed"


@dataclass
class Faasid:
    """Ühe mängu ühe meeskonna hinnangulised pallid."""
    servid: int            # oma serviga alanud pallid
    murded: float          # neist võidetud (hinnang)
    vastase_servid: int    # vastase serviga alanud pallid
    sideoutid: float       # neist võidetud (hinnang)


def pallid(st: dict) -> list[list[tuple[str, str | None, str]]] | None:
    """Iga palli käik (vorkpall_statistika "pallid"): iga seti kohta [(võitja k/v, serveerija k/v/None, tegevuse kood)], aeg-mahad välja.
    Serveerija: eelmise palli võitja; seti esimesel pallil tegevusest (serv = tegevuse meeskond, vastuvõtt = vastane), muidu teadmata."""
    raw = st.get("pallid")
    if not raw:
        return None
    out = []
    for sett_ in raw:
        rallies, eelmine = [], None
        for t in sett_.split():
            if t[0] == "T":
                continue
            w, team, kood = t[0], t[1], t[2:]
            if team == "?":   # peidetud pall teadmata järjekorras: serveerija ja järgmise palli serveerija teadmata
                rallies.append((w, None, ""))
                eelmine = None
                continue
            srv = eelmine
            if srv is None and kood[:1] == "S" and team in "kv":
                srv = team
            elif srv is None and kood[:1] == "R" and team in "kv":
                srv = "v" if team == "k" else "k"
            rallies.append((w, srv, kood))
            eelmine = w
        out.append(rallies)
    return out


def faasid(st: dict) -> tuple[Faasid, Faasid] | None:
    """Mängu statistikast (vorkpall_statistika.parse) kodu- ja külalismeeskonna faasid; None, kui andmed on puudulikud.
    Kui iga palli käik on olemas, on arvud täpsed (teadmata serveerijaga seti esimesed pallid jäävad välja), muidu hinnang kokkuvõtetest."""
    pb = pallid(st)
    if pb:
        c = {(s, w): 0 for s in "kv" for w in "kv"}
        for sett_ in pb:
            for w, srv, _ in sett_:
                if srv:
                    c[(srv, w)] += 1
        ks, vs_ = c[("k", "k")] + c[("k", "v")], c[("v", "k")] + c[("v", "v")]
        if ks and vs_:
            return (Faasid(ks, c[("k", "k")], vs_, c[("v", "k")]), Faasid(vs_, c[("v", "v")], ks, c[("k", "v")]))
    h, g, sets = st.get("kodu") or {}, st.get("kyl") or {}, st.get("setid") or []
    need = ("servi", "serviviga", "punkte", "murdepunkte")
    if not sets or any(h.get(k) is None or g.get(k) is None for k in need):
        return None
    hp, gp = sum(a for a, _ in sets), sum(b for _, b in sets)
    if h["servi"] + g["servi"] != hp + gp or h["servi"] <= 0 or g["servi"] <= 0:
        return None   # servide arv peab olema pallide arv

    def hinnang(oma: dict, vastane: dict, punktid: int) -> float:
        kingitud = max(0, punktid - oma["punkte"] - vastane["serviviga"])
        osa = oma["murdepunkte"] / oma["punkte"] if oma["punkte"] > 0 else 0.0
        return oma["murdepunkte"] + kingitud * osa

    bh, bg = hinnang(h, g, hp), hinnang(g, h, gp)
    d = hp - g["servi"]                     # täpne seos: kodu murded − külalise murded = kodu punktid − külalise servid
    bh, bg = (bh + bg + d) / 2, (bh + bg - d) / 2
    bh, bg = min(max(bh, 0.0), h["servi"]), min(max(bg, 0.0), g["servi"])
    return (Faasid(h["servi"], bh, g["servi"], g["servi"] - bg), Faasid(g["servi"], bg, h["servi"], h["servi"] - bh))


@dataclass
class Profiil:
    mange: int = 0
    servid: int = 0
    murded: float = 0.0
    vastase_servid: int = 0
    sideoutid: float = 0.0

    def lisa(self, f: Faasid) -> None:
        self.mange += 1
        self.servid += f.servid
        self.murded += f.murded
        self.vastase_servid += f.vastase_servid
        self.sideoutid += f.sideoutid

    def murde_pct(self, keskmine: float, prior: int = PRIOR_PALLE) -> float:
        return (self.murded + prior * keskmine) / (self.servid + prior)

    def sideout_pct(self, keskmine: float, prior: int = PRIOR_PALLE) -> float:
        return (self.sideoutid + prior * keskmine) / (self.vastase_servid + prior)


@dataclass
class Mang:
    """Mudeli sisend: üks statistikaga mäng (meeskonnad kanooniliste nimedega)."""
    id: str
    start: object
    liiga: str
    kodu: str
    kyl: str
    st: dict


@dataclass
class Mudel:
    profiilid: dict[tuple[str, str], Profiil] = field(default_factory=dict)   # (sugu, meeskond) → profiil
    keskmine_sideout: dict[str, float] = field(default_factory=dict)          # sugu → liiga keskmine side-out

    @classmethod
    def ehita(cls, mangud: list[Mang]) -> "Mudel":
        m = cls()
        so = defaultdict(lambda: [0.0, 0])
        for g in mangud:
            f = faasid(g.st)
            if not f:
                continue
            s = sugu(g.liiga)
            for team, ff in ((g.kodu, f[0]), (g.kyl, f[1])):
                m.profiilid.setdefault((s, team), Profiil()).lisa(ff)
                so[s][0] += ff.sideoutid
                so[s][1] += ff.vastase_servid
        m.keskmine_sideout = {s: v[0] / v[1] for s, v in so.items() if v[1]}
        return m

    def keskmine(self, s: str) -> float:
        return self.keskmine_sideout.get(s, VAIKE_SIDEOUT)

    def profiil(self, liiga: str, team: str) -> Profiil:
        return self.profiilid.get((sugu(liiga), team), Profiil())

    def protsendid(self, liiga: str, team: str) -> tuple[float, float]:
        """(side-out %, murde %), kahandatud liiga keskmise poole."""
        k = self.keskmine(sugu(liiga))
        p = self.profiil(liiga, team)
        return p.sideout_pct(k), p.murde_pct(1 - k)

    def palli_toenaosus(self, liiga: str, serveerija: str, vastuvotja: str) -> float:
        """Tõenäosus, et serveerija võidab oma serviga alanud palli (log5 liiga keskmise suhtes)."""
        k = self.keskmine(sugu(liiga))
        _, murre = self.protsendid(liiga, serveerija)
        so, _ = self.protsendid(liiga, vastuvotja)
        return log5(murre, 1 - so, 1 - k)

    def mangu_toenaosus(self, liiga: str, kodu: str, kyl: str) -> dict:
        pa = self.palli_toenaosus(liiga, kodu, kyl)
        pb = self.palli_toenaosus(liiga, kyl, kodu)
        return mang(pa, pb)


def tyyp(sideout: float, murre: float, keskmine: float, piir: float = PROFIILI_PIIR) -> str:
    """Meeskonna tüüp (Smarter Volley „team profile“ eeskujul): side-out ja murre liiga keskmise suhtes (`keskmine` = liiga side-out %,
    murde keskmine on 1 − keskmine). Sama bilansiga meeskonnad võivad olla eri tüüpi: üks võidab oma vastuvõtult, teine oma servilt."""
    def aste(x: float, k: float) -> int:   # täisarvuliste protsendipunktide järgi, nagu lehel näidatakse (0,0195 → +2 = tugev)
        v, p = round((x - k) * 100), round(piir * 100)
        return 1 if v >= p else -1 if v <= -p else 0
    a, b = aste(sideout, keskmine), aste(murre, 1 - keskmine)
    if a == b:
        return {1: "tugev nii side-outis kui murdes", 0: "keskmine nii side-outis kui murdes", -1: "jääb keskmisele alla nii side-outis kui murdes"}[a]
    sona = {1: "tugev", 0: "keskmine", -1: "nõrgem"}
    return f"{sona[a]} side-outis, {sona[b]} murdes"


def _odds(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return p / (1 - p)


def log5(a: float, b: float, keskmine: float) -> float:
    """Kahe määra kombinatsioon liiga keskmise suhtes (Bill Jamesi log5): odds = odds(a) · odds(b) / odds(keskmine)."""
    o = _odds(a) * _odds(b) / _odds(keskmine)
    return o / (1 + o)


def sett(pa: float, pb: float, siht: int = 25, a_serveerib: bool = True) -> float:
    """Tõenäosus, et A võidab seti. pa = A võidab palli oma servil, pb = B võidab palli oma servil. Palli võitja serveerib järgmisena."""
    # võrdne seis siht-1 : siht-1 ja kaugemal (vahe 2): lahendame kaks lineaarvõrrandit
    # w1 = P(A võidab | viik, A serveerib), w2 = P(A võidab | viik, B serveerib)
    # w1 = pa·(pa + (1−pa)·w2) + (1−pa)·(1−pb)·w1
    # w2 = (1−pb)·(pa + (1−pa)·w2) + pb·(1−pb)·w1
    a11, a12, c1 = 1 - (1 - pa) * (1 - pb), -pa * (1 - pa), pa * pa
    a21, a22, c2 = -pb * (1 - pb), 1 - (1 - pb) * (1 - pa), (1 - pb) * pa
    det = a11 * a22 - a12 * a21
    w1 = (c1 * a22 - a12 * c2) / det
    w2 = (a11 * c2 - c1 * a21) / det

    @functools.lru_cache(maxsize=None)
    def f(a: int, b: int, a_srv: bool) -> float:
        if a >= siht - 1 and b >= siht - 1 and a == b:
            return w1 if a_srv else w2
        if a >= siht and a - b >= 2:
            return 1.0
        if b >= siht and b - a >= 2:
            return 0.0
        p = pa if a_srv else 1 - pb       # A võidab selle palli
        return p * f(a + 1, b, True) + (1 - p) * f(a, b + 1, False)

    return f(0, 0, a_serveerib)


def mang(pa: float, pb: float) -> dict:
    """Parim viiest: {"kodu": P(kodu võidab), "skoorid": {"3:0": p, ...}}. Seti esimene serv: keskmiselt pooleks."""
    s25 = (sett(pa, pb, 25, True) + sett(pa, pb, 25, False)) / 2
    s15 = (sett(pa, pb, 15, True) + sett(pa, pb, 15, False)) / 2
    q = 1 - s25
    sk = {"3:0": s25 ** 3, "3:1": 3 * s25 ** 3 * q, "3:2": 6 * s25 ** 2 * q ** 2 * s15,
          "0:3": q ** 3, "1:3": 3 * q ** 3 * s25, "2:3": 6 * s25 ** 2 * q ** 2 * (1 - s15)}
    return {"kodu": sk["3:0"] + sk["3:1"] + sk["3:2"], "sett": s25, "skoorid": sk}


# ---- andmed ja tagasivaatav test -----------------------------------------------------------------------------------

def mangud_andmetest(events, statistika: dict, teams) -> list[Mang]:
    out = []
    for e in events:
        if e.sport == "vorkpall" and e.id in statistika and e.away:
            out.append(Mang(e.id, e.start, e.league, teams.canonical("vorkpall", e.home), teams.canonical("vorkpall", e.away), statistika[e.id]))
    return sorted(out, key=lambda g: (g.start, g.id))


def tagasivaatav(mangud: list[Mang], min_mange: int = 2) -> dict:
    """Iga mängu ennustus ainult varasemate mängudega. Hinnatakse mänge, kus mõlemal meeskonnal on ≥ min_mange varasemat mängu.
    Võrdlus: 50% (teadmata) ja kodu-% (varasemate mängude kodu võiduprotsent)."""
    rows = []
    for i, g in enumerate(mangud):
        varasem = [x for x in mangud[:i] if x.start < g.start]
        m = Mudel.ehita(varasem)
        if min(m.profiil(g.liiga, g.kodu).mange, m.profiil(g.liiga, g.kyl).mange) < min_mange:
            continue
        sets = g.st["setid"]
        kodu_voitis = sum(1 for a, b in sets if a > b) > sum(1 for a, b in sets if b > a)
        p = m.mangu_toenaosus(g.liiga, g.kodu, g.kyl)["kodu"]
        kodu_pct = (sum(1 for x in varasem if sum(a > b for a, b in x.st["setid"]) > sum(b > a for a, b in x.st["setid"])) + 1) / (len(varasem) + 2)
        rows.append((p, kodu_pct, 1.0 if kodu_voitis else 0.0))
    n = len(rows)
    if not n:
        return {"n": 0}
    brier = sum((p - y) ** 2 for p, _, y in rows) / n
    brier_50 = 0.25
    brier_kodu = sum((k - y) ** 2 for _, k, y in rows) / n
    tapsus = sum((p > 0.5) == (y == 1.0) for p, _, y in rows) / n
    logloss = -sum(math.log(max(1e-9, p if y else 1 - p)) for p, _, y in rows) / n
    return {"n": n, "brier": brier, "brier_50": brier_50, "brier_kodu": brier_kodu, "tapsus": tapsus, "logloss": logloss}


def _main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--test", action="store_true", help="tagasivaatav test")
    ap.add_argument("--profiilid", action="store_true", help="meeskondade side-out ja murde % (kahandatud)")
    a = ap.parse_args(argv)
    import vorkpall_statistika
    from analuus.meeskonnad import Teams
    from instagram import _load_events
    events, _ = _load_events(True)
    import archive
    from datetime import date
    have = {e.id for e in events}
    events += [e for e in archive.past_events(date.today(), 3650) if e.id not in have]
    st = vorkpall_statistika.load()
    games = mangud_andmetes = mangud_andmetest(events, st, Teams.load().fit(events))
    print(f"Statistikaga mänge: {len(games)}")
    if a.profiilid:
        m = Mudel.ehita(games)
        for s in sorted({k[0] for k in m.profiilid}):
            print(f"\n{s}: liiga keskmine side-out {m.keskmine(s):.1%}")
            rows = [(t, p) for (ss, t), p in m.profiilid.items() if ss == s]
            for t, p in sorted(rows, key=lambda r: -r[1].sideout_pct(m.keskmine(s))):
                so, mu = p.sideout_pct(m.keskmine(s)), p.murde_pct(1 - m.keskmine(s))
                print(f"  {t:40s} {p.mange:2d} mängu  side-out {so:.1%}  murre {mu:.1%}")
    if a.test:
        r = tagasivaatav(games)
        if not r["n"]:
            print("Testiks pole piisavalt mänge.")
        else:
            print(f"Tagasivaatav test, {r['n']} mängu: Brier {r['brier']:.3f} (50%: {r['brier_50']:.3f}, kodu-%: {r['brier_kodu']:.3f}), "
                  f"täpsus {r['tapsus']:.0%}, log-loss {r['logloss']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
