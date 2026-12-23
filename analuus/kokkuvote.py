"""Peetud mängu automaatne kokkuvõte (omaniku otsus 2026-12-21, eeskuju PitchLabi mängukokkuvõtted).

Reeglipõhine tekst ainult meie arvutatud faktidest (tulemused, võrkpalli meeskonnastatistika ja iga palli käik ilma nimedeta, ametlik
tabel `vorkpall_tabelid.py`), mitte keelemudeli kirjutatud. Nimed on nimetavas (neid ei käänata).

- `pealkiri(u, r)`: üks lause igale tulemusega meeskonnamängule (ka leht `/eile/`).
- `koosta(u, r)`: pealkiri + lõigud, võrkpall, käsipall ja saalihoki (mängu käigu põhjal, `analuus/kasipall_lugu.py`, `analuus/saalihoki_lugu.py`) tase 1–2, saalijalgpall lühidalt lõppskoorist (mängu lehel „Kokkuvõte“ all, kui agendi kommentaari pole).

**Seeriareegel (omanik 2026-12-21):** seeria või „esimene kaotus“ ütleb alati, kus see kehtib („selles liigas“ või „kõiki võistlusi
arvestades“), ja kui meeskonna eelmine mäng oli teises sarjas, mainitakse ka seda (nt karikafinaal neli päeva varem).
"""

from __future__ import annotations

from datetime import date

from . import tulemus as tul

TASEMED = (1, 2)
SEERIA_MIN = 3        # nii pikk võidu- või kaotusseeria on mainimist väärt
ULLATUS = 0.30        # mudeli hinnang võitjale alla selle = üllatus
JADA_MIN = 4          # punktiseeria (palli järjest), mida mainida otsustavas setis
JADA_MUU = 5          # ... muus setis
LOPP_PCT = 54         # seti lõpu (20+) võidetud pallide osa, mida mainida
BLOKK_VAHE = 5        # blokipunktide vahe, mida mainida
ARVUD = {2: "kaks", 3: "kolm", 4: "neli", 5: "viis", 6: "kuus", 7: "seitse", 8: "kaheksa", 9: "üheksa", 10: "kümme"}
SETT_SEES = {1: "Esimeses", 2: "Teises", 3: "Kolmandas", 4: "Neljandas", 5: "Viiendas"}
SETT = {1: "Esimene", 2: "Teine", 3: "Kolmas", 4: "Neljas", 5: "Viies"}


def _arv(n: int) -> str:
    return ARVUD.get(n, str(n))


def _kp(d: date) -> str:
    from .ulevaade import _kp as kp
    return kp(d)


def voitis(x, team: str) -> str:
    """Meeskonna tulemus mängus: "V", "K" või "X" (viik)."""
    w = tul.voitja(x.t)
    if w == "viik":
        return "X"
    return "V" if (w == "kodu") == (x.kodu == team) else "K"


def _skoor(x, team: str) -> tuple[int, int]:
    return (x.t.kodu, x.t.kylaline) if x.kodu == team else (x.t.kylaline, x.t.kodu)


def hooaja_mangud(u, team: str, r, sama_liiga: bool) -> list:
    """Meeskonna selle hooaja tulemusega mängud enne `r`-i (kõik võistlused või ainult sama liiga), ka välismaa mängud
    (Balti liiga võõrsilmängud on ainult `data/valismaal/`, ilma nendeta oleks seeria vale)."""
    from .ulevaade import hooaeg
    eesti = [x for x in u.by_team[(r.sport, team)] if x.t and x.start < r.start and x.hooaeg == r.hooaeg and x.id != r.id]
    valis = [v for v in u.valis.get((r.sport, team), []) if v.t and v.start < r.start and hooaeg(r.sport, v.start.date()) == r.hooaeg]
    return sorted((x for x in eesti + valis if not sama_liiga or x.liiga == r.liiga), key=lambda x: x.start)


def _eesti_meeskond(u, team: str, r) -> bool:
    """Meeskonnal on meie andmetes kodumänge (välismaa meeskonna bilanss oleks ainult mängudest Eesti meeskondadega)."""
    return any(x.kodu == team for x in u.by_team[(r.sport, team)])


def _jada(seq: list, team: str, mark: str) -> int:
    n = 0
    for x in reversed(seq):
        if voitis(x, team) != mark:
            break
        n += 1
    return n


def _sari(x) -> str:
    from .ulevaade import staadiumi_nimi
    st = getattr(x, "staadium", "")
    return staadiumi_nimi(x.liiga, st) if st else x.liiga


def _setid(u, r) -> list[tuple[int, int]]:
    st = u.stat.get(r.id) or {}
    return [tuple(s) for s in st.get("setid") or []]


def _voitja(r) -> tuple[str, str] | None:
    w = tul.voitja(r.t)
    if w == "viik":
        return None
    return (r.kodu, r.kyl) if w == "kodu" else (r.kyl, r.kodu)


def _tagasitulek(u, r, w: str) -> bool:
    """Võrkpall: võitja kaotas kaks esimest setti."""
    setid = _setid(u, r)
    if len(setid) < 5:
        return False
    i = 0 if w == r.kodu else 1
    return all(s[i] < s[1 - i] for s in setid[:2])


def pealkiri(u, r) -> str:
    """Üks lause tulemusega mängu kohta (nimed nimetavas)."""
    lisa = f" {r.t.lisa}" if r.t.lisa else ""
    kaik = (getattr(u, "kaik", None) or {}).get(r.id)
    if r.sport == "kasipall" and kaik:
        from . import kasipall_lugu
        p = kasipall_lugu.pealkiri(r, kaik["kaik"])
        if p:
            return p
    if r.sport == "saalihoki" and kaik:
        from . import saalihoki_lugu
        p = saalihoki_lugu.pealkiri(r, kaik)
        if p:
            return p
        if kaik.get("lisa") == "LA":
            lisa = " lisaajal"
    wl = _voitja(r)
    if not wl:
        return f"{r.kodu} ja {r.kyl} mängisid viiki {r.t.kodu}:{r.t.kylaline}"
    w, l = wl
    a, b = _skoor(r, w)
    if r.sport == "vorkpall" and _tagasitulek(u, r, w):
        return f"{w} tuli 0:2 kaotusseisust tagasi ja võitis {l} vastu 3:2"
    if _jada(hooaja_mangud(u, l, r, True), l, "V") >= SEERIA_MIN:
        return f"{w} alistas {l} {a}:{b}{lisa} ja katkestas nende võiduseeria"
    if r.ennustus_ok:
        p = r.pr[0] if w == r.kodu else r.pr[2]
        if p < ULLATUS:
            return f"Üllatus: {w} alistas {l} {a}:{b}{lisa}"
    if r.sport == "vorkpall" and b == 0:
        return f"{w} võitis {l} vastu kindlalt {a}:0"
    return f"{w} alistas {l} {a}:{b}{lisa}"


def _seeria_laused(u, r, w: str, l: str) -> list[str]:
    """Seeriareegel: ulatus (liiga / kõik võistlused) alati välja öeldud, teise sarja eelmine mäng mainitud."""
    out = []
    l_liiga, l_koik = hooaja_mangud(u, l, r, True), hooaja_mangud(u, l, r, False)
    n = _jada(l_liiga, l, "V")
    if n >= SEERIA_MIN:
        if n == len(l_liiga):
            out.append(f"{l} oli selles liigas sel hooajal võitnud kõik {n} mängu ja see on nende esimene kaotus selles liigas.")
        else:
            out.append(f"{l} oli selles liigas võitnud {n} mängu järjest.")
    w_liiga = hooaja_mangud(u, w, r, True)
    k = _jada(w_liiga, w, "K")
    if k >= SEERIA_MIN:
        out.append(f"{w} oli selles liigas kaotanud {k} mängu järjest, see seeria katkes.")
    for team, seq in ((l, l_koik), (w, hooaja_mangud(u, w, r, False))):
        if not seq or seq[-1].liiga == r.liiga:
            continue
        x = seq[-1]
        if (r.start.date() - x.start.date()).days > 14:
            continue
        a, b = _skoor(x, team)
        vastane = x.kyl if x.kodu == team else x.kodu
        tulemus = {"V": "võiduga", "K": "kaotusega", "X": "viigiga"}[voitis(x, team)]
        lause = f"{team} eelmine mäng teises sarjas lõppes {tulemus}: {_kp(x.start.date())}, {_sari(x)}, {vastane} vastu {a}:{b}."
        if team == l and voitis(x, team) == "K":
            kk = _jada(seq, team, "K") + 1   # + see mäng
            lause += f" Kõiki võistlusi arvestades on neil nüüd {_arv(kk)} kaotust järjest."
        out.append(lause)
    return out


def _mudel_lause(r, w: str) -> str | None:
    if not r.ennustus_ok:
        return None
    from .ulevaade import _ph
    p = r.pr[0] if w == r.kodu else r.pr[2]
    return f"Mudeli hinnang enne mängu: {w} võit {_ph(p)}."


def _kaigu_laused(u, r, w: str, l: str) -> list[str]:
    """Mängu käik võrkpalli statistikast ja iga palli käigust (kõige rohkem kolm lauset)."""
    from . import faktileht as fl
    st = u.stat.get(r.id)
    if not st:
        return []
    setid = _setid(u, r)
    iw = 0 if w == r.kodu else 1
    out: list[str] = []
    lood = fl._seti_lood(st, r.kodu, r.kyl) if st.get("pallid") else []
    if lood:
        viimane = lood[-1]
        j = viimane.get("pikim_seeria")
        if j and j["meeskond"] == w and j["punkte"] >= JADA_MIN and len(lood) >= 4:
            lause = f"{SETT_SEES[viimane['sett']]} setis võitis {w} seisult {j['seisult']} {_arv(j['punkte'])} palli järjest"
            out.append(lause + (f" ja lõpetas {j['seisuni']}." if j["seisuni"] == viimane["skoor"] else f" ({j['seisuni']})."))
        else:
            muu = max((s for s in lood if (s.get("pikim_seeria") or {}).get("meeskond") == w), key=lambda s: s["pikim_seeria"]["punkte"],
                      default=None)
            if muu and muu["pikim_seeria"]["punkte"] >= JADA_MUU:
                j = muu["pikim_seeria"]
                out.append(f"{SETT_SEES[muu['sett']]} setis võitis {w} {_arv(j['punkte'])} palli järjest ({j['seisult']} → {j['seisuni']}).")
    pw = sum(s[iw] for s in setid)
    pl = sum(s[1 - iw] for s in setid)
    a_w, a_l = (st["kodu"], st["kyl"]) if iw == 0 else (st["kyl"], st["kodu"])
    tw, tl_ = a_w.get("runnaku_pct"), a_l.get("runnaku_pct")
    if setid and pl > pw:
        lause = f"Kokku võitis {l} rohkem palle ({pl} vs {pw})"
        if tw is not None and tl_ is not None and tl_ > tw:
            lause += f" ja ründas tõhusamalt ({tl_}% vs {tw}%)"
        out.append(lause + ".")
    elif tw is not None and tl_ is not None and tw - tl_ >= 8:
        out.append(f"{w} ründas palju tõhusamalt: {tw}% rünnakutest tõi punkti, {l} puhul {tl_}%.")
    if st.get("pallid"):
        n = fl.kaigu_naitajad(st, "k" if iw == 0 else "v") or {}
        kokku, voidetud = n.get("faas_kokku:20+", 0), n.get("faas_voidetud:20+", 0)
        if kokku >= 20 and len(setid) >= 4:
            pct = round(100 * voidetud / kokku)
            if pct >= LOPP_PCT:
                out.append(f"Setide lõppudes, seisust 20 edasi, võitis {w} {pct}% pallidest.")
    for i, (a, b) in enumerate(setid, start=1):
        if max(a, b) > (15 if i == 5 else 25):
            out.append(f"{SETT[i]} sett läks lisapallidele: {a}:{b}.")
            break
    bw, bl = a_w.get("blokipunkte"), a_l.get("blokipunkte")
    if bw is not None and bl is not None and bw - bl >= BLOKK_VAHE and len(out) < 3:
        out.append(f"Blokis oli {w} selgelt parem: {bw} punkti, {l} {bl}.")
    return out[:3]


def kolmnurk(pallid: list[str]) -> dict:
    """Iga palli käigust (Smarter Volley „Triangle“ eeskujul, aga meie käigus on ainult palli lõpetav tegevus):
    - "serv": {k/v: servil lõppenud pallid, mille meeskond võitis (oma ässad + vastase servivead)}, "asse", "vigu" meeskonna kaupa;
    - "vv": {k/v: [võidetud, kokku]} pallid, kus meeskond võttis vastu ja pall servil ei lõppenud (teadmata serveerijaga pallid välja).
    Esimest rünnakut ja pikka palli ei erista (käigus pole)."""
    serv, asse, vigu = {"k": 0, "v": 0}, {"k": 0, "v": 0}, {"k": 0, "v": 0}
    vv = {"k": [0, 0], "v": [0, 0]}
    for sett_ in pallid:
        eelmine = None
        for t in sett_.split():
            if t[0] == "T":
                continue
            w, team, kood = t[0], t[1], t[2:]
            if team == "?":
                eelmine = None
                continue
            srv = eelmine
            if srv is None and kood[:1] == "S" and team in "kv":
                srv = team
            eelmine = w
            if kood in ("S#", "S=") and team in "kv":
                serv[w] += 1
                (asse if kood == "S#" else vigu)[team] += 1
                continue
            if srv is None:
                continue
            vastu = "v" if srv == "k" else "k"
            vv[vastu][1] += 1
            vv[vastu][0] += w == vastu
    return {"serv": serv, "asse": asse, "vigu": vigu, "vv": vv}


def _pct(a: int, b: int) -> str:
    return f"{round(100 * a / b)}%"


def _kolmnurga_laused(u, r) -> list[str]:
    """Serv, kummagi vastuvõtt (kui pall servil ei lõppenud) ja otsustav sett; kõigil mängudel, millel on iga palli käik (omanik 2026-12-21)."""
    st = u.stat.get(r.id) or {}
    if not st.get("pallid"):
        return []
    nimi = {"k": r.kodu, "v": r.kyl}
    k = kolmnurk(st["pallid"])
    out = []
    sv = k["serv"]["k"] - k["serv"]["v"]
    servid = (f"ässad {k['asse']['k']}:{k['asse']['v']}, servivead {k['vigu']['k']}:{k['vigu']['v']}")
    if sv:
        parem = "k" if sv > 0 else "v"
        out.append(f"Servil lõppenud pallides oli {nimi[parem]} parem +{abs(sv)} ({servid}).")
    else:
        out.append(f"Servil lõppenud pallides oldi võrdsed ({servid}).")
    (ka, kb), (va, vb) = k["vv"]["k"], k["vv"]["v"]
    if kb and vb:
        out.append(f"Kui pall servil ei lõppenud, võitis {r.kodu} oma vastuvõtult {ka} palli {kb}-st ({_pct(ka, kb)}), "
                   f"{r.kyl} {va} palli {vb}-st ({_pct(va, vb)}).")
    if len(st["pallid"]) == 5:
        k5 = kolmnurk(st["pallid"][4:])
        (a1, b1), (a2, b2) = k5["vv"]["k"], k5["vv"]["v"]
        if b1 >= 3 and b2 >= 3:
            out.append(f"Otsustavas setis: {r.kodu} oma vastuvõtult {a1}/{b1}, {r.kyl} {a2}/{b2}.")
    return out


KOHT = {1: "esimene", 2: "teine", 3: "kolmas", 4: "neljas", 5: "viies", 6: "kuues", 7: "seitsmes", 8: "kaheksas", 9: "üheksas",
        10: "kümnes"}


def _jargmine(u, team: str, r) -> str | None:
    """Järgmine mäng ainult siis, kui see on veel ees (kokkuvõtet loetakse ka hiljem: juba peetud mängu „järgmisena“ ei näidata)."""
    nxt = u._next(team, r)
    v = u._next_valis(team, r)
    x = v or nxt
    if not x or x.t or x.start.date() < u.today:
        return None
    return u._jargmine_lyhike(team, r) + "."


def _vk(v: int, k: int, x: int = 0) -> str:
    viik = f", {x} {'viik' if x == 1 else 'viiki'}" if x else ""
    return f"{v} {'võit' if v == 1 else 'võitu'}{viik} ja {k} {'kaotus' if k == 1 else 'kaotust'}"


def _ametlik(u, r, team: str) -> tuple[int, int, bool] | None:
    """(koht, punkte, jagatud) ametlikus tabelis pärast seda mängu: ainult kui tabel on loetud pärast mängu päeva ja meeskond pole vahepeal mänginud."""
    from .ulevaade import _kaalul_koht
    tabelid = getattr(u, "tabelid", None) or {}
    tb = next((t for k, t in tabelid.items() if t.get("ala", "vorkpall") == r.sport and t.get("liiga", k) == r.liiga
               and any(u.canon(r.sport, x["nimi"], r.liiga) == team for x in t.get("read", []))), None)
    if not tb:
        return None
    try:
        kontrollitud = date.fromisoformat(tb.get("kontrollitud", ""))
    except ValueError:
        return None
    if kontrollitud <= r.start.date():
        return None
    hiljem = [x for x in u.by_team[(r.sport, team)] if x.start > r.start and x.start.date() <= kontrollitud]
    hiljem += [v for v in u.valis.get((r.sport, team), []) if v.start > r.start and v.start.date() <= kontrollitud]
    if hiljem:
        return None
    pts = {u.canon(r.sport, x["nimi"], r.liiga): x["punkte"] for x in tb.get("read", [])}
    if team not in pts:
        return None
    koht, sama = _kaalul_koht(pts, team)
    return koht, pts[team], sama > 0


def _parast_laused(u, r, w: str, l: str) -> list[str]:
    out = []
    bil = []
    for team in (w, l):
        if _eesti_meeskond(u, team, r):
            seq = hooaja_mangud(u, team, r, False) + [r]
            v = sum(1 for x in seq if voitis(x, team) == "V")
            x = sum(1 for g in seq if voitis(g, team) == "X")
            bil.append(f"{team} {_vk(v, len(seq) - v - x, x)}")
    if bil:
        out.append("Hooaja bilanss nüüd (kõik võistlused): " + ", ".join(bil) + ".")
    osad = []
    for team in (w, l):
        a = _ametlik(u, r, team)
        if a:
            koht, p, jagatud = a
            osad.append(f"{team} {p} punktiga {'jagatud ' if jagatud else ''}{KOHT.get(koht, f'{koht}.')}")
    if osad:
        out.append("Ametlikus tabelis on " + " ja ".join(osad) + ".")
    for team in (w, l):
        j = _jargmine(u, team, r)
        if j:
            out.append(j)
    st = u.stat.get(r.id) or {}
    if st.get("pealtvaatajaid"):
        try:
            n = int(st["pealtvaatajaid"])
        except (TypeError, ValueError):
            n = 0
        if n > 0:
            out.append(f"Kohal oli {n} pealtvaatajat.")
    return out


def _koosta_kaigust(u, r) -> dict | None:
    """Käsipall ja saalihoki (omanik 2026-12-22): ainult mängudel, millel on klappiv käik (`kasipall_kaik.py`, `saalihoki_kaik.py`);
    viigi korral seeriaid ei mainita."""
    from . import kasipall_lugu as kl
    from . import saalihoki_lugu as sl
    d = (getattr(u, "kaik", None) or {}).get(r.id)
    if not d:
        return None
    wl = _voitja(r)
    if r.sport == "kasipall":
        esimene, kaik, arvud = [kl.poolaja_lause(r, d)], kl.kaigu_laused(r, d["kaik"]), kl.arvude_laused(r, d["kaik"])
    else:
        esimene, kaik, arvud = [], sl.kaigu_laused(r, d), sl.arvude_laused(r, d)
    if wl:
        esimene += _seeria_laused(u, r, *wl)
        m = _mudel_lause(r, wl[0])
        if m:
            esimene.append(m)
    loigud = [" ".join(esimene), " ".join(kaik), " ".join(arvud),
              " ".join(_parast_laused(u, r, *(wl or (r.kodu, r.kyl))))]
    return {"pealkiri": pealkiri(u, r), "loigud": [p for p in loigud if p]}


def _eelmine_omavaheline(u, r) -> str | None:
    """Selle hooaja eelmine omavaheline mäng (kõik võistlused, ka välismaal), skoor selle mängu kodumeeskonna vaates."""
    eel = [x for x in hooaja_mangud(u, r.kodu, r, False) if {x.kodu, x.kyl} == {r.kodu, r.kyl}]
    if not eel:
        return None
    x = eel[-1]
    tul_ = voitis(x, r.kodu)
    a, b = _skoor(x, r.kyl if tul_ == "K" else r.kodu)   # skoor võitja vaates
    koht = "" if x.liiga == r.liiga else f", {_sari(x)}"
    n = len(eel) + 1
    algus = f"Hooaja {KOHT.get(n, f'{n}.')} omavaheline mäng; "
    if tul_ == "X":
        return algus + f"eelmine ({_kp(x.start.date())}{koht}) lõppes viigiga {a}:{b}."
    return algus + f"eelmise ({_kp(x.start.date())}{koht}) võitis {r.kodu if tul_ == 'V' else r.kyl} {a}:{b}."


SUURIM_MIN = 3   # nii palju varasemaid hooaja mänge, et „hooaja suurim võit/kaotus“ oleks mainimist väärt


def _suurim_lause(u, r, w: str, l: str) -> str | None:
    """Võitja hooaja suurim võit või kaotaja suurim kaotus (kõik võistlused, vahe rangelt suurem kui varem)."""
    vahe = r.t.vahe
    for team, mark, sona in ((w, "V", "võidu"), (l, "K", "kaotuse")):
        if not _eesti_meeskond(u, team, r):
            continue
        seq = hooaja_mangud(u, team, r, False)
        if len(seq) >= SUURIM_MIN and all(voitis(x, team) != mark or x.t.vahe < vahe for x in seq) and any(voitis(x, team) == mark for x in seq):
            return f"{team} sai hooaja suurima {sona} (kõik võistlused)."
    return None


def _koosta_lyhike(u, r) -> dict:
    """Saalijalgpall (omanik 2026-12-22): käiku allikas pole, ainult lõppskoorist: seeriad, mudel, eelmine omavaheline, bilanss, järgmine mäng."""
    wl = _voitja(r)
    esimene = []
    if wl:
        esimene += _seeria_laused(u, r, *wl)
        m = _mudel_lause(r, wl[0])
        if m:
            esimene.append(m)
        s = _suurim_lause(u, r, *wl)
        if s:
            esimene.append(s)
    o = _eelmine_omavaheline(u, r)
    if o:
        esimene.append(o)
    loigud = [" ".join(esimene), " ".join(_parast_laused(u, r, *(wl or (r.kodu, r.kyl))))]
    return {"pealkiri": pealkiri(u, r), "loigud": [p for p in loigud if p]}


def koosta(u, r) -> dict | None:
    """{"pealkiri", "loigud": [str]} peetud võrkpalli-, käsipalli-, saalihoki- või saalijalgpallimängule (tase 1–2) või None."""
    if r.level not in TASEMED or not r.t or not r.kyl:
        return None
    if r.sport in ("kasipall", "saalihoki"):
        return _koosta_kaigust(u, r)
    if r.sport == "saalijalgpall":
        return _koosta_lyhike(u, r)
    if r.sport != "vorkpall":
        return None
    wl = _voitja(r)
    if not wl:
        return None
    w, l = wl
    setid = _setid(u, r)
    esimene = []
    if setid:
        esimene.append("Setid " + ", ".join(f"{a}:{b}" for a, b in setid) + ".")
    if r.staadium:
        from .ulevaade import staadiumi_nimi
        esimene.append(f"See oli {staadiumi_nimi(r.liiga, r.staadium)}.")
    esimene += _seeria_laused(u, r, w, l)
    m = _mudel_lause(r, w)
    if m:
        esimene.append(m)
    loigud = [" ".join(esimene), " ".join(_kaigu_laused(u, r, w, l)), " ".join(_kolmnurga_laused(u, r)), " ".join(_parast_laused(u, r, w, l))]
    return {"pealkiri": pealkiri(u, r), "loigud": [p for p in loigud if p]}


def _main() -> int:
    import sys

    from .faktileht import lae_ulevaated
    u = lae_ulevaated()
    for gid in sys.argv[1:]:
        r = u.recs.get(gid)
        k = koosta(u, r) if r else None
        if not k:
            print(f"{gid}: kokkuvõtet pole")
            continue
        print(k["pealkiri"])
        for p in k["loigud"]:
            print("  " + p)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
