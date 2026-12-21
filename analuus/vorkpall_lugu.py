"""Võrkpalli mängueelne lugu (omaniku otsus 2026-12-12): huvitav lugemine fännile, ainult arvutatud faktid, reeglipõhine tekst.

Allikad: meeskondade statistika (`vorkpall_statistika.py`: kokkuvõtted ja iga palli käik ilma nimedeta) ja side-out mudel (`sideout.py`).
Lugu koosneb nurkadest (skoor, tüüp, lause) ja ühest **küsimusest enne mängu**: treeneri mõttekäik on sõnastatud küsimusena, mitte väitena
(me ei tea taktikat, koosseise ega vigastusi). Kõik arvud on ainult mängudest enne seda mängu. Nimesid ei käänata (laused nimetavas).
"""

from __future__ import annotations

from dataclasses import dataclass

from . import sideout as so

MIN_LOPP = 30        # vähemalt nii palju lõpupalle (setid 1–4 seisust 20:20, 5. sett seisust 10:10), et lõpu protsenti näidata
LOPP_VAHE = 0.10     # lõpu protsent peab erinema 50%-st vähemalt nii palju
SUUR_BLOKK = 12      # blokipunkte mängus, mis on lugu


@dataclass
class Hooaeg:
    """Meeskonna statistikaga mängude keskmised enne seda mängu."""
    mange: int
    asse: float
    serviviga: float
    blokk: float
    vastuvott_pos: float | None     # positiivse vastuvõtu %, vastuvõttude arvuga kaalutud
    runnak_pct: float | None        # rünnakupunktid / rünnakud
    lopp_voidetud: int = 0          # lõpupallid (iga palli käigust)
    lopp_kokku: int = 0


def _pct(a, b) -> float | None:
    return a / b if b else None


def _lopp(st: dict, kodus: bool) -> tuple[int, int]:
    """Seti lõpu pallid: mõlemal jääb setivõidust puudu kuni 5 punkti (setid 1–4 seisust 20:20, 5. sett seisust 10:10): (võitis, kokku)."""
    pb = so.pallid(st)
    if not pb:
        return 0, 0
    oma = "k" if kodus else "v"
    won = tot = 0
    for i, sett_ in enumerate(pb[:5]):
        piir = 20 if i < 4 else 10
        a = b = 0
        for w, _, _ in sett_:
            if a >= piir and b >= piir:
                tot += 1
                won += w == oma
            a, b = a + (w == "k"), b + (w == "v")
    return won, tot


def hooaeg(u, team: str, r) -> Hooaeg | None:
    games = [x for x in u.by_team[(r.sport, team)] if x.t and x.start < r.start and x.id in u.stat]
    if not games:
        return None
    s = {"asse": 0, "serviviga": 0, "blokipunkte": 0, "vpos": 0.0, "vtot": 0, "rp": 0, "rt": 0}
    lw = lt = 0
    n = 0
    for x in games:
        st = u.stat[x.id]
        kodus = x.kodu == team
        a = st["kodu"] if kodus else st["kyl"]
        if a.get("asse") is None:
            continue
        n += 1
        s["asse"] += a.get("asse") or 0
        s["serviviga"] += a.get("serviviga") or 0
        s["blokipunkte"] += a.get("blokipunkte") or 0
        if a.get("vastuvotte") and a.get("vastuvott_pos") is not None:
            s["vpos"] += a["vastuvott_pos"] * a["vastuvotte"] / 100
            s["vtot"] += a["vastuvotte"]
        if a.get("runnakuid") and a.get("runnakupunkte") is not None:
            s["rp"] += a["runnakupunkte"]
            s["rt"] += a["runnakuid"]
        w, t = _lopp(st, kodus)
        lw, lt = lw + w, lt + t
    if not n:
        return None
    return Hooaeg(n, s["asse"] / n, s["serviviga"] / n, s["blokipunkte"] / n, _pct(s["vpos"], s["vtot"]), _pct(s["rp"], s["rt"]), lw, lt)


def _d(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _p(x: float) -> str:
    return f"{round(100 * x)}%"


def _h2h_vahe(u, r) -> tuple[float, str] | None:
    """Viimase omavahelise statistikaga mängu suurim vahe (positiivne vastuvõtt, rünnak, ässad, blokk)."""
    h2h = [x for x in u.by_team[(r.sport, r.kodu)] if x.t and x.start < r.start and {x.kodu, x.kyl} == {r.kodu, r.kyl} and x.id in u.stat]
    if not h2h:
        return None
    x = max(h2h, key=lambda g: g.start)
    st = u.stat[x.id]
    w = x.kodu if x.t.kodu > x.t.kylaline else x.kyl
    l_ = x.kyl if w == x.kodu else x.kodu
    a, b = (st["kodu"], st["kyl"]) if w == x.kodu else (st["kyl"], st["kodu"])
    skoor = f"{max(x.t.kodu, x.t.kylaline)}:{min(x.t.kodu, x.t.kylaline)}"
    from .ulevaade import _kp
    alg = f"Eelmises omavahelises mängus ({_kp(x.start.date())}) võitis {w} {skoor}"
    cands = []
    if a.get("vastuvott_pos") is not None and b.get("vastuvott_pos") is not None:
        d = a["vastuvott_pos"] - b["vastuvott_pos"]
        cands.append((abs(d) / 10, f"{alg}; suurim vahe oli vastuvõtus: positiivne vastuvõtt {w} {a['vastuvott_pos']}%, {l_} {b['vastuvott_pos']}%" if d > 0 else None))
    if a.get("runnaku_pct") is not None and b.get("runnaku_pct") is not None:
        d = a["runnaku_pct"] - b["runnaku_pct"]
        cands.append((abs(d) / 6, f"{alg}; vahe tuli rünnakust: rünnaku tõhusus {w} {a['runnaku_pct']}%, {l_} {b['runnaku_pct']}%" if d > 0 else None))
    if a.get("asse") is not None and b.get("asse") is not None:
        d = a["asse"] - b["asse"]
        cands.append((d / 3, f"{alg} ja servis {a['asse']} ässa, {l_} {b['asse']}" if d >= 3 else None))
    if a.get("blokipunkte") is not None and b.get("blokipunkte") is not None:
        d = a["blokipunkte"] - b["blokipunkte"]
        cands.append((d / 3, f"{alg} ja blokis {a['blokipunkte']} punkti, {l_} {b['blokipunkte']}" if d >= 4 else None))
    cands = [c for c in cands if c[1]]
    if not cands:
        return (1.0, f"{alg}")
    return max(cands, key=lambda c: c[0])


def _viimane_mang(u, team: str, r) -> tuple[float, str] | None:
    """Meeskonna viimane statistikaga mäng: tagasitulek 0:2 seisult või väga palju blokipunkte."""
    prev = [x for x in u.by_team[(r.sport, team)] if x.t and x.start < r.start and x.id in u.stat]
    if not prev:
        return None
    x = max(prev, key=lambda g: g.start)
    if {x.kodu, x.kyl} == {r.kodu, r.kyl}:
        return None   # omavaheline mäng on eraldi nurk
    st = u.stat[x.id]
    kodus = x.kodu == team
    vastane = x.kyl if kodus else x.kodu
    sets = [(a, b) if kodus else (b, a) for a, b in st.get("setid", [])]
    oma = st["kodu"] if kodus else st["kyl"]
    from .ulevaade import _kp
    if len(sets) == 5 and sets[0][0] < sets[0][1] and sets[1][0] < sets[1][1] and sets[4][0] > sets[4][1]:
        return (5.5, f"{team} tuli eelmises mängus ({_kp(x.start.date())}) vastu {vastane} 0:2 kaotusseisust tagasi ja võitis 3:2")
    if len(sets) == 5 and sets[0][0] > sets[0][1] and sets[1][0] > sets[1][1] and sets[4][0] < sets[4][1]:
        return (4.5, f"{team} juhtis eelmises mängus ({_kp(x.start.date())}) vastu {vastane} 2:0, aga kaotas 2:3")
    if (oma.get("blokipunkte") or 0) >= SUUR_BLOKK:
        return (3.0, f"{team} tegi eelmises mängus ({_kp(x.start.date())}) vastu {vastane} {oma['blokipunkte']} blokipunkti")
    return None


def lugu(u, r) -> dict:
    """{"nurgad": [(skoor, tüüp, lause)], "kysimus": str | None}. Ainult enne mängu; `r.sideout` = side-out mudeli tulemus (kui on)."""
    nurgad: list[tuple[float, str, str]] = []
    h = {t: hooaeg(u, t, r) for t in (r.kodu, r.kyl)}
    kohad = u.so_kohad(r)
    duell = _tyypide_duell(r, kohad)
    if duell:
        nurgad.append(duell)
    for team, k in ({} if duell else kohad).items():
        so_, mu, ks, km, n = k
        if ks == 1:
            nurgad.append((4.2, "so:" + team, f"{team} võidab vastase servilt alanud pallidest {_p(so_)}, mis on liiga parim näitaja"))
        elif km == 1:
            nurgad.append((4.0, "so:" + team, f"{team} võidab oma servilt alanud pallidest {_p(mu)}, mis on liiga parim näitaja"))
        elif ks == n and n >= 5:
            nurgad.append((3.0, "so:" + team, f"{team} side-out ({_p(so_)}) on liigas viimane: vastase servi vastu on raske"))
    v = _h2h_vahe(u, r)
    if v:
        nurgad.append((3.5 + min(v[0], 2) / 2, "h2h_stat", v[1]))
    for team in (r.kodu, r.kyl):
        m = _viimane_mang(u, team, r)
        if m:
            nurgad.append((m[0], "viimane:" + team, m[1]))
        hh = h[team]
        if hh and hh.lopp_kokku >= MIN_LOPP and abs(hh.lopp_voidetud / hh.lopp_kokku - 0.5) >= LOPP_VAHE:
            pct = hh.lopp_voidetud / hh.lopp_kokku
            alg = f"{team} on seti lõpus tugev" if pct > 0.5 else f"{team} jääb seti lõpus hätta"
            nurgad.append((3.2, "lopp:" + team, f"{alg}: tasavägises seti lõpus (20:20 ja edasi, otsustavas setis 10:10) on meeskond võitnud {_p(pct)} pallidest "
                                                f"({hh.lopp_kokku} palli meie andmetes)"))
    return {"nurgad": sorted(nurgad, key=lambda x: -x[0]), "kysimus": _kysimus(r, h)}


def _koht_sona(koht: int, omastav: bool = False) -> str:
    sona = "parima" if omastav else "parim"
    return sona if koht == 1 else f"{koht}. {sona}"


def _tyypide_duell(r, kohad: dict) -> tuple[float, str, str] | None:
    """Ühe meeskonna side-out ja teise murre on mõlemad liiga kahe parema seas (Smarter Volley meeskonna tüübi eeskujul): vastuvõtva
    meeskonna tugevus kohtub serveeriva meeskonna tugevusega. Ainult kui meeskondi on vähemalt 4."""
    if len(kohad) < 2:
        return None
    for a, b in ((r.kodu, r.kyl), (r.kyl, r.kodu)):
        so_a, _, ks_a, _, n = kohad[a]
        _, mu_b, _, km_b, _ = kohad[b]
        if n >= 4 and ks_a <= 2 and km_b <= 2:
            return (4.3, "duell", f"Liiga {_koht_sona(ks_a)} side-out ({a}, {_p(so_a)} vastase servilt alanud pallidest) kohtub liiga "
                                  f"{_koht_sona(km_b, True)} murdega ({b}, {_p(mu_b)} oma servilt alanud pallidest)")
    return None


def _kysimus(r, h: dict) -> str | None:
    """Üks küsimus enne mängu (treeneri vaade), arvudega. Järjekord: võrdse mängu murre, servi ja vastuvõtu duell, blokk ja rünnak."""
    so_info = r.sideout or {}
    vord = so_info.get("vordne")
    if vord:
        team, vaja, praegu, hooaeg_ = vord
        return (f"Kas {team} võidab oma servil vähemalt {_p(vaja)} pallidest? Hooajal on see olnud {_p(hooaeg_)}, aga mudel ootab "
                f"selle vastase vastu {_p(praegu)}. Umbes {_p(vaja)} juures oleks mäng mudeli järgi võrdne.")
    a, b = h.get(r.kodu), h.get(r.kyl)
    if not a or not b or min(a.mange, b.mange) < so.MIN_MANGE:
        return None
    # servi ja vastuvõtu duell: kelle serv on ohtlikum ja kelle vastuvõtt nõrgem
    for srv, vv, sn, vn in ((a, b, r.kodu, r.kyl), (b, a, r.kyl, r.kodu)):
        if vv.vastuvott_pos is not None and srv.asse - vv.asse >= 1.5 and vv.vastuvott_pos < 0.45:
            return (f"Kas {sn} serv lööb {vn} vastuvõtu rahutuks? {sn} teeb keskmiselt {_d(srv.asse)} ässa ja {_d(srv.serviviga)} servi viga mängus, "
                    f"{vn} positiivne vastuvõtt on {_p(vv.vastuvott_pos)}.")
    for bl, at, bn, an in ((a, b, r.kodu, r.kyl), (b, a, r.kyl, r.kodu)):
        if at.runnak_pct is not None and bl.blokk - at.blokk >= 2:
            return (f"Kas {bn} blokk peatab {an} rünnaku? {bn} teeb keskmiselt {_d(bl.blokk)} blokipunkti mängus, "
                    f"{an} rünnaku tõhusus on {_p(at.runnak_pct)}.")
    if a.vastuvott_pos is not None and b.vastuvott_pos is not None:
        parem, halvem = (r.kodu, r.kyl) if a.vastuvott_pos >= b.vastuvott_pos else (r.kyl, r.kodu)
        pa, ph = max(a.vastuvott_pos, b.vastuvott_pos), min(a.vastuvott_pos, b.vastuvott_pos)
        return (f"Kas vastuvõtt otsustab? {parem} positiivne vastuvõtt on hooajal {_p(pa)}, {halvem} oma {_p(ph)}: "
                f"kumb serveerib nii, et vastane peab mängima ebamugavalt?")
    return None
