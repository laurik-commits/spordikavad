"""Mängu lehe automaatne ülevaade (enne ja pärast mängu).

Kõik read on arvutatud andmestikus olevatest tulemustest, kohtadest ja ülekannetest: vigastusi, koosseise, taustalugusid ega piletiandmeid
siin ei ole ega väljamõelda. Ülevaade ei ole tehisintellekti (keelemudeli) kirjutatud, vaid reeglipõhine tekst, mis tuleb samadest andmetest
igal ehitusel ühtmoodi.

Faktid (vorm, omavahelised mängud, arvutatud tabelikoht, koht, järgmised mängud) on kõigil aladel, kus on meeskonnamängud tulemustega
(`tulemus.RESULT_SPORTS`). **Ennustus** (Elo-tüüpi tugevusnumber, vt `ennustus.py`) on ainult alal ja tasemel, mille kohta omanik on selle lubanud
(`ENNUSTA`, `ENNUSTUSE_TASEMED`): kõik võistkonnaalad tulemustega, tase 1 (tipp) ja 2 (esiliigad); ainult jalgpalli mudel on testitud. Noorte-, madalama liiga- ja koondisemängudel tõenäosusi ei näidata
(ei enne ega pärast mängu). Ennustus on meelelahutuslik analüüs, mitte kihlveo nõuanne.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime

from . import eelkysimus
from . import ennustus as en
from . import rollid
from . import sideout as so
from . import vorkpall_lugu
from . import tulemus as tul
from .lood import MIN_MANGE, hooaeg
from .meeskonnad import Teams

# Jalgpalli Elo parameetrid: häälestusliigad (kõik teised liigad kui testitav) valisid K = 80; tundlikkuse kontroll näitas Brier skoori lamedat
# platood K = 60…120 juures, seega võetud on platoo vasak äär (K = 60). Kodueelis 60, viigi c 0,3.
PARAMS = en.Parameetrid(k=60.0, kodueelis=60.0, c=0.3, taandumine=0.33)
# Võrkpall: viike pole, andmeid on vähe (testi pole võimalik teha); parameetrid on mõõdukad vaikeväärtused ja TESTIMATA (lehel öeldud).
PARAMS_VORK = en.Parameetrid(k=40.0, kodueelis=60.0, c=0.0, taandumine=0.33)
# Teised võistkonnaalad (omaniku otsus 2026-12-02: mudel kõigile): samad Elo-mõisted, mõõdukad vaikeväärtused, kõik TESTIMATA (andmeid vähe;
# lehel öeldud). c = viigi tõenäosus (0 = viike pole, jäähokis otsustab lisaaeg/karistuslaskmised); kodueelis (Elo punkti) on ala tavaline.
PARAMS_KORV = en.Parameetrid(k=40.0, kodueelis=70.0, c=0.0, taandumine=0.33)
PARAMS_KASI = en.Parameetrid(k=40.0, kodueelis=80.0, c=0.1, taandumine=0.33)
PARAMS_HOKI = en.Parameetrid(k=30.0, kodueelis=40.0, c=0.0, taandumine=0.33)
PARAMS_SAALIHOKI = en.Parameetrid(k=40.0, kodueelis=60.0, c=0.2, taandumine=0.33)
PARAMS_SAALIJALGPALL = en.Parameetrid(k=50.0, kodueelis=60.0, c=0.2, taandumine=0.33)
ENNUSTA = {"jalgpall": PARAMS, "vorkpall": PARAMS_VORK, "korvpall": PARAMS_KORV, "kasipall": PARAMS_KASI, "jaahoki": PARAMS_HOKI,
           "saalihoki": PARAMS_SAALIHOKI, "saalijalgpall": PARAMS_SAALIJALGPALL}
ENNUSTUSE_TASEMED = (1, 2)
MIN_TABEL_MEESKONDI = 6       # tabeli koha näitamiseks (vähemalt nii mitu meeskonda on jõudnud MIN_MANGE mänguni)
MIN_ENNUSTUS = 3              # ennustus alles siis, kui mõlemal meeskonnal on nii mitu mängu selle liiga andmetes enne mängu
VORM = 5                      # vormi pikkus
OMAVAHELISI = 5               # nii palju omavahelisi mänge näidatakse
HALLI_MIN = 10                # halli statistika alumine piir (tulemusega mänge saalis)
PUNKTE_MIN = 3                # skooride ja kodu/võõrsil bilansi alumine piir (mänge meeskonna kohta)
PUNKTID_ALAD = {"jalgpall", "saalijalgpall", "kasipall", "korvpall", "jaahoki", "saalihoki"}   # võrkpallil skoor on setid, punkte seteriti andmetes pole
PUHKUS_MAX = 7                # puhkepäevi näidatakse, kui eelmisest mängust on kuni nii palju päevi
PUHKUS_LYHIKE = 2             # „alles N päeva tagasi“ fakt kuni nii mitme päevaga
# „Mis on kaalul“ (omaniku otsus 2026-12-18): ainult võrkpall ja ainult AMETLIKU tabeli põhjal (vorkpall_tabelid.py): meie arvutatud tabel
# oleks Balti liigas vale (välismaa mänge meil pole)
KAALUL_MIN_MANGE = 3          # mõlemal meeskonnal vähemalt nii mitu mängu ametlikus tabelis
KAALUL_VANIM = 3              # päeva: vanemat tabelit (viimane edukas lugemine) ei kasutata

KUU = ["jaanuar", "veebruar", "märts", "aprill", "mai", "juuni", "juuli", "august", "september", "oktoober", "november", "detsember"]


def _dec(x: float, märk: bool = False) -> str:
    """Arv komaga, ühe kümnendkohaga (märk=True: alati + või −)."""
    t = f"{x:+.1f}" if märk else f"{x:.1f}"
    return t.replace("-", "−").replace(".", ",")


def _paeva(n: int) -> str:
    return "täna" if n == 0 else ("eile" if n == 1 else f"{n} päeva tagasi")


def _kp(d: date) -> str:
    return f"{d.day}. {KUU[d.month - 1]}"


_NAISED = ("naised", "neiud", "tüdrukud", "tütarlaste")
_MEHED = ("mehed", "noormehed", "poisid", "poeglaste")


def liiga_sugu(liiga: str) -> str | None:
    """Liiga nimes märgitud sugu (naised/mehed) või None."""
    s = liiga.lower()
    if any(w in s for w in _NAISED):
        return "naised"
    if any(w in s for w in _MEHED):
        return "mehed"
    return None


ROLLIDE_MEETOD = ["Rollid: klubi koosseisu positsioon (nurgaründaja, diagonaal, tsenter, sidemängija) särginumbri järgi; arvestatud on palli "
                  "lõpetanud rünnakupunktid. Rünnaku tsooni ega löögi suunda avalikus pallide käigus pole, seega on roll ligikaudne asendus "
                  "(diagonaal ründab tavaliselt paremalt, nurgaründaja vasakult, tsenter keskelt). Mängijate nimesid ega numbreid ei salvestata."]

_STAADIUMI_SONA = {"Finaal": "finaal", "Poolfinaal": "poolfinaal", "Veerandfinaal": "veerandfinaal", "3. koha mäng": "3. koha mäng"}


def staadiumi_nimi(liiga: str, staadium: str) -> str:
    """„Eesti karikas (mehed)“ + „Finaal“ → „Eesti meeste karika finaal“; staadium, millel on oma nimi, jääb sulgudesse."""
    if not staadium:
        return ""
    import re as _re
    m = _re.match(r"(.*?)\s*\((mehed|naised)\)\s*$", liiga)
    nimi, sugu = (m.group(1), {"mehed": "meeste", "naised": "naiste"}[m.group(2)]) if m else (liiga, "")
    sonad = nimi.split()
    viimane = sonad[-1] if sonad else ""
    viimane = {"karikas": "karika"}.get(viimane.lower(), viimane)
    if len(sonad) > 1 or not sugu:
        sonad[-1:] = ([sugu] if sugu else []) + [viimane]
    else:
        sonad = [sugu, viimane.lower()]
    sona = _STAADIUMI_SONA.get(staadium)
    if sona:
        return f"{' '.join(sonad)} {sona}"
    return f"{' '.join(sonad)} ({staadium})"


def _ph(x: float) -> str:
    """Protsent; äärmused ei ümardu 0%-ks ega 100%-ks (mudel ei ole nii kindel)."""
    if x > 0.99:
        return "üle 99%"
    if x < 0.01:
        return "alla 1%"
    return f"{round(x * 100)}%"


@dataclass
class Valis:
    """Välismaal peetav meeskonnamäng (ainult „järgmine mäng“ jaoks)."""
    start: datetime
    kodu: str
    kyl: str
    linn: str
    t: tul.Tulemus | None
    liiga: str = ""


@dataclass
class Rec:
    id: str
    sport: str
    liiga: str
    level: int
    hooaeg: str
    start: datetime
    kodu: str
    kyl: str
    venue: str
    t: tul.Tulemus | None
    pr: tuple[float, float, float] = (0.0, 0.0, 0.0)
    r_enne: tuple[float, float] = (en.ALGUS, en.ALGUS)
    r_parast: tuple[float, float] | None = None
    mange_enne: tuple[int, int] = (0, 0)
    tabel: dict = field(default_factory=dict)   # {"kodu": (koht, ppg, mänge), "kyl": ..., "meeskondi": n}
    tbc: bool = False                           # kellaaeg täpsustamisel
    mudel: str = "elo"                          # "elo" või "sideout" (võrkpall, kui mõlemal on statistikat)
    sideout: dict | None = None                 # side-out mudeli tulemus: {"kodu", "skoorid", "n": (kodu mänge, külalise mänge)}
    staadium: str = ""                          # väljalangemismängu staadium allikast (nt „Finaal“; scrapers/vorkpall_dataproject.py)
    kaalul: dict | None = None                  # eelseisval võrkpallimängul: ametliku tabeli koht praegu ja iga tulemuse korral (`_kaalul_arvuta`)

    @property
    def ennusta(self) -> bool:
        """Selle mängu kohta tohib tõenäosusi näidata (ala ja tase on lubatud)."""
        return self.sport in ENNUSTA and self.level in ENNUSTUSE_TASEMED

    @property
    def ennustus_ok(self) -> bool:
        """Tõenäosusi näidatakse: lubatud ala ja tase ning piisavalt andmeid (Elo: liigamänge, side-out: statistikaga mänge)."""
        return self.ennusta and (self.mudel == "sideout" or min(self.mange_enne) >= MIN_ENNUSTUS)

    @property
    def viigiga(self) -> bool:
        return self.sport in tul.DRAWS


def _voit(t: tul.Tulemus, kodu_poolt: bool) -> str:
    """V = võit, X = viik, K = kaotus meeskonna vaates."""
    w = tul.voitja(t)
    if w == "viik":
        return "X"
    return "V" if (w == "kodu") == kodu_poolt else "K"


def _toenaosused(r_kodu: float, r_kyl: float, p: en.Parameetrid, viigiga: bool) -> tuple[float, float, float]:
    return en.tõenäosused(r_kodu, r_kyl, p) if viigiga else en.tõenäosused_kaks(r_kodu, r_kyl, p)


def _kaalul_koht(pts: dict[str, int], team: str) -> tuple[int, int]:
    """(koht, mitu teist on sama punktiarvuga): koht = 1 + punktidelt eespool olevate arv. Võrdsete punktide korral otsustavad ametlikus
    tabelis võidud ja setisuhe, mida eelseisva mängu kohta ette ei tea, seega võrdsed jagavad kohta."""
    oma = pts[team]
    return 1 + sum(1 for t, x in pts.items() if x > oma), sum(1 for t, x in pts.items() if x == oma and t != team)


def _kaalul_arvuta(r: Rec, tabel: dict[str, int], mange: dict[str, int]) -> dict | None:
    """Ametlik tabel (`tabel`: meeskond → punktid, `mange`: meeskond → mänge) enne mängu ja iga tulemuse korral, kui teiste tulemused
    ei muutu; võidu punktid liiga süsteemist (`tulemus.liigapunktid`, võrkpallis 3:0/3:1 võit = 3 punkti). Ainult liigamäng (mitte
    karikas, turniir ega väljalangemismäng), tase 1–2."""
    nimi = (r.liiga or "").lower()
    if r.level not in ENNUSTUSE_TASEMED or r.staadium or any(w in nimi for w in ("karikas", "turniir", "finaal")):
        return None
    if r.kodu not in tabel or r.kyl not in tabel or len(tabel) < MIN_TABEL_MEESKONDI or min(mange[r.kodu], mange[r.kyl]) < KAALUL_MIN_MANGE:
        return None
    voit = tul.Tulemus(3, 1) if r.sport == "vorkpall" else tul.Tulemus(1, 0)   # võrkpall: 3:0 või 3:1 võit = 3 punkti; käsipall: võit 2
    tulemused = {"kodu": voit, "kyl": tul.Tulemus(voit.kylaline, voit.kodu)}
    out = {"praegu": {t: (*_kaalul_koht(tabel, t), tabel[t]) for t in (r.kodu, r.kyl)}, "meeskondi": len(tabel)}
    for key, t in tulemused.items():
        kp, gp = tul.liigapunktid(r.sport, t)
        uus = dict(tabel)
        uus[r.kodu] += kp
        uus[r.kyl] += gp
        out[key] = {m: _kaalul_koht(uus, m) for m in (r.kodu, r.kyl)}
    return out


def _pp(x: float) -> str:
    """Protsendipunktide vahe märgiga, nt „+4 protsendipunkti“."""
    v = round(x * 100)
    return f"{'+' if v > 0 else '−' if v < 0 else '±'}{abs(v)} protsendipunkti"


def _koht_tekst(koht: tuple[int, int]) -> str:
    k, v = koht
    if v and k == 1:
        return "punktidelt liidriga võrdseks" if v == 1 else f"punktidelt võrdseks {v} liidriga"
    return f"{k}. kohale" + (f" (punktivõrdselt {'veel ühe meeskonnaga' if v == 1 else f'veel {v} meeskonnaga'})" if v else "")


def _punkti(n: int) -> str:
    return f"{n} punkt" if n == 1 else f"{n} punkti"


class Ulevaated:
    """Ehitab ühe läbimisega kõigi meeskonnamängude (tulemusega alad) tabeli kohad, meeskonnaajaloo ja lubatud aladel ennustused."""

    def __init__(self, events, teams: Teams, today: date, statistika: dict | None = None, valis=None, eelkysimused: dict | None = None,
                 tabelid: dict | None = None, kaik: dict | None = None) -> None:
        """`valis`: välismaal peetavad meeskonnamängud (build.load_abroad): kalendris neid pole, aga „järgmine mäng“ arvestab nendega.
        `eelkysimused`: salvestatud „Enne mängu küsisime“ küsimused (analuus/eelkysimus.py), peetud mängu vastuse jaoks.
        `tabelid`: võrkpalli ametlikud tabelid (vorkpall_tabelid.load(): liiga → {"kontrollitud", "read"}), „mis on kaalul“ jaoks."""
        self.today = today
        self.kaik = kaik or {}   # käsipalli mängu käik (kasipall_kaik.lae()): mängu id → {"poolaeg", "kaik"}
        self.eelkysimused = eelkysimused or {}
        self.tabelid = tabelid or {}
        self.teams = teams
        self.stat = statistika or {}   # võrkpalli meeskonnastatistika (vorkpall_statistika.py): mängu id → arvud
        recs: list[Rec] = []
        # Sama klubinimi nii meeste kui naiste liigas (nt Barrus Võru VK): eraldi võistkonnad, nimele lisatakse „(naised)“/„(mehed)“
        sood: dict[tuple[str, str], set[str]] = defaultdict(set)
        for e in events:
            g = liiga_sugu(e.league or "")
            if g and e.sport in tul.RESULT_SPORTS and e.away:
                for nm in (e.home, e.away):
                    sood[(e.sport, teams.canonical(e.sport, nm))].add(g)
        self._kahesoolised = {k for k, v in sood.items() if len(v) > 1}
        self.n_tulemusi: dict[str, int] = defaultdict(int)
        self.venue_games: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)   # (ala, koht) → [(võitja, id)] tulemusega mängud
        for e in sorted(events, key=lambda x: (x.start, x.id)):
            if e.sport in tul.RESULT_SPORTS and e.away:
                t = tul.parse(e.sport, e.result)
                recs.append(Rec(e.id, e.sport, e.league, e.level, hooaeg(e.sport, e.start.date()), e.start, self.canon(e.sport, e.home, e.league),
                                self.canon(e.sport, e.away, e.league), e.venue or "", t, tbc=e.time_tbc,
                                staadium=e.note if e.source == "vorkpall_dataproject" else ""))
        self.recs = {r.id: r for r in recs}
        self.by_team: dict[tuple[str, str], list[Rec]] = defaultdict(list)
        for r in recs:
            self.by_team[(r.sport, r.kodu)].append(r)
            self.by_team[(r.sport, r.kyl)].append(r)
            if r.t:
                self.n_tulemusi[r.sport] += 1
                if r.venue:
                    self.venue_games[(r.sport, r.venue)].append((tul.voitja(r.t), r.id))
        self.valis: dict[tuple[str, str], list[Valis]] = defaultdict(list)   # (ala, võistkond) → välismaa mängud ajalises järjekorras
        for e in sorted(valis or [], key=lambda x: (x.start, x.id)):
            if e.sport in tul.RESULT_SPORTS and e.away and e.id not in self.recs:
                v = Valis(e.start, self.canon(e.sport, e.home, e.league), self.canon(e.sport, e.away, e.league), e.city or e.venue,
                          tul.parse(e.sport, e.result), e.league or "")
                self.valis[(e.sport, v.kodu)].append(v)
                self.valis[(e.sport, v.kyl)].append(v)
        self._walk(recs)
        self._sideout(recs)
        self._kaalul(recs, tabelid or {})

    def _kaalul(self, recs: list[Rec], tabelid: dict) -> None:
        """Eelseisvatele võrkpalli- ja käsipallimängudele „mis on kaalul“ ametlikust tabelist (ainult värske tabel, vt KAALUL_VANIM).
        Tabeli kirje võib öelda ala ja liiga (`kasipall_tabelid.py`: üks liiga, mitu tabelit); vaikimisi võrkpall ja võti = liiga."""
        for key, tb in tabelid.items():
            ala, liiga = tb.get("ala", "vorkpall"), tb.get("liiga", key)
            try:
                kontrollitud = date.fromisoformat(tb.get("kontrollitud", ""))
            except ValueError:
                continue
            if (self.today - kontrollitud).days > KAALUL_VANIM:
                continue
            punktid = {self.canon(ala, x["nimi"], liiga): x["punkte"] for x in tb.get("read", [])}
            mange = {self.canon(ala, x["nimi"], liiga): x["mange"] for x in tb.get("read", [])}
            jarg: dict[str, str] = {}   # meeskond → järgmise selle liiga mängu id: tabel kehtib ainult järgmise mängu kohta
            for r in recs:
                if r.sport == ala and r.liiga == liiga and not r.t and r.start.date() >= self.today and r.kodu in punktid and r.kyl in punktid:
                    for t in (r.kodu, r.kyl):
                        jarg.setdefault(t, r.id)
                    valis_enne = any(self.today <= v.start.date() and v.start < r.start   # Balti liiga võõrsilmäng välismaal vahepeal
                                     for t in (r.kodu, r.kyl) for v in self.valis.get((ala, t), []))
                    if jarg[r.kodu] == r.id and jarg[r.kyl] == r.id and not valis_enne:
                        r.kaalul = _kaalul_arvuta(r, punktid, mange)

    def _walk(self, recs: list[Rec]) -> None:
        by_league: dict[tuple[str, str], list[Rec]] = defaultdict(list)
        for r in recs:
            by_league[(r.sport, r.liiga)].append(r)
        for (sport, _liiga), games in by_league.items():
            p = ENNUSTA.get(sport)
            rat: dict[str, float] = defaultdict(lambda: en.ALGUS)
            mange: dict[str, int] = defaultdict(int)
            pts: dict[str, int] = defaultdict(int)
            hoo = None
            for r in games:
                if hoo is not None and r.hooaeg != hoo:
                    if p:
                        en.taanda(rat, p.taandumine)
                    pts.clear()
                    mange.clear()
                hoo = r.hooaeg
                r.mange_enne = (mange[r.kodu], mange[r.kyl])
                if p and r.ennusta:
                    r.r_enne = (rat[r.kodu], rat[r.kyl])
                    r.pr = _toenaosused(*r.r_enne, p, r.viigiga)
                ranked = sorted((t for t in mange if mange[t] >= MIN_MANGE), key=lambda t: (-pts[t] / mange[t], -pts[t], t))
                if len(ranked) >= MIN_TABEL_MEESKONDI:
                    koht = {t: i + 1 for i, t in enumerate(ranked)}
                    r.tabel = {"meeskondi": len(ranked)}
                    for key, t in (("kodu", r.kodu), ("kyl", r.kyl)):
                        if t in koht:
                            r.tabel[key] = (koht[t], pts[t] / mange[t], mange[t])
                if r.t:
                    if p and r.ennusta:
                        w = en.tegelik(_Wrap(r.t))
                        s = {"kodu": 1.0, "viik": 0.5, "kylaline": 0.0}[w]
                        d = p.k * (s - (r.pr[0] + 0.5 * r.pr[1]))
                        rat[r.kodu] += d
                        rat[r.kyl] -= d
                        r.r_parast = (rat[r.kodu], rat[r.kyl])
                    kp, gp = tul.liigapunktid(sport, r.t)
                    pts[r.kodu] += kp
                    pts[r.kyl] += gp
                    mange[r.kodu] += 1
                    mange[r.kyl] += 1

    def _sideout(self, recs: list[Rec]) -> None:
        """Võrkpall (omaniku otsus 2026-12-12): kui mõlemal meeskonnal on enne mängu ≥ so.MIN_MANGE statistikaga mängu, tuleb ennustus
        side-out mudelist (`analuus/sideout.py`, ainult varasemad mängud), muidu jääb Elo. Elo tugevusnumber arvutatakse edasi (liigatabel)."""
        games = sorted((so.Mang(r.id, r.start, r.liiga, r.kodu, r.kyl, self.stat[r.id]) for r in recs
                        if r.sport == "vorkpall" and r.id in self.stat and r.t), key=lambda g: (g.start, g.id))
        if not games:
            return
        mudelid: dict[int, so.Mudel] = {}
        for r in recs:
            if r.sport != "vorkpall" or not r.ennusta:
                continue
            n = sum(1 for g in games if g.start < r.start)
            if n not in mudelid:
                mudelid[n] = so.Mudel.ehita(games[:n])
            m = mudelid[n]
            n1, n2 = m.profiil(r.liiga, r.kodu).mange, m.profiil(r.liiga, r.kyl).mange
            if min(n1, n2) < so.MIN_MANGE:
                continue
            res = m.mangu_toenaosus(r.liiga, r.kodu, r.kyl)
            r.mudel = "sideout"
            r.sideout = {"kodu": res["kodu"], "skoorid": res["skoorid"], "n": (n1, n2),
                         "pr": (m.protsendid(r.liiga, r.kodu), m.protsendid(r.liiga, r.kyl)),
                         "pall": (m.palli_toenaosus(r.liiga, r.kodu, r.kyl), m.palli_toenaosus(r.liiga, r.kyl, r.kodu))}
            r.pr = (res["kodu"], 0.0, 1 - res["kodu"])
            if max(r.pr[0], r.pr[2]) >= 0.6:   # treeneri küsimus: kui palju peab altvedaja oma servil võitma, et mäng oleks võrdne
                alt_kodu = r.pr[0] < r.pr[2]
                team = r.kodu if alt_kodu else r.kyl
                pa, pb = m.palli_toenaosus(r.liiga, r.kodu, r.kyl), m.palli_toenaosus(r.liiga, r.kyl, r.kodu)
                lo, hi = 0.0, 1.0
                for _ in range(40):
                    mid = (lo + hi) / 2
                    pk = so.mang(mid, pb)["kodu"] if alt_kodu else 1 - so.mang(pa, mid)["kodu"]
                    lo, hi = (mid, hi) if pk < 0.5 else (lo, mid)
                praegu = pa if alt_kodu else pb
                if lo > praegu:
                    r.sideout["vordne"] = (team, lo, praegu, m.protsendid(r.liiga, team)[1])

    # ---- ülevaate osad ---------------------------------------------------------------------------------------------

    def _vorm(self, team: str, r: Rec, kaasa: bool = False) -> str | None:
        """Meeskonna viimased VORM mängu enne `r`-i (kaasa = ka `r` ise)."""
        seq = [x for x in self.by_team[(r.sport, team)] if x.t and (x.start <= r.start if kaasa else x.start < r.start)][-VORM:]
        if not seq:
            return None
        letters = [_voit(x.t, x.kodu == team) for x in seq]
        v, x_, k = letters.count("V"), letters.count("X"), letters.count("K")
        sc = sum((x.t.kodu if x.kodu == team else x.t.kylaline) for x in seq)
        gc = sum((x.t.kylaline if x.kodu == team else x.t.kodu) for x in seq)
        unit = tul.UNITS_PL[tul.UNITS[r.sport]]
        viik = f", {x_} viiki" if r.viigiga else ""
        return f"{team}: {' '.join(letters)} (viimased {len(seq)}: {v} võitu{viik}, {k} kaotust; {unit} {sc}:{gc})"

    def tee(self, team: str, r: Rec) -> list[Rec]:
        """Meeskonna varasemad tulemusega mängud samas väljalangemisturniiris (sama liiga ja hooaeg) enne seda mängu."""
        return [x for x in self.by_team[(r.sport, team)] if x.t and x.start < r.start and x.liiga == r.liiga and x.hooaeg == r.hooaeg]

    def _tee(self, team: str, r: Rec) -> str | None:
        """„PÄRNU VK tee finaali: veerandfinaal Tallinna Ülikool 3:1; poolfinaal Eesti Maaülikool/Embach 3:0 ja 3:0“ (meeskonna vaatest)."""
        ryhmad: list[list] = []   # [[staadium, vastane, [skoorid]]]
        for x in self.tee(team, r):
            vastane = x.kyl if x.kodu == team else x.kodu
            a, b = (x.t.kodu, x.t.kylaline) if x.kodu == team else (x.t.kylaline, x.t.kodu)
            st = _STAADIUMI_SONA.get(x.staadium, x.staadium)
            if ryhmad and ryhmad[-1][0] == st and ryhmad[-1][1] == vastane:
                ryhmad[-1][2].append(f"{a}:{b}")
            else:
                ryhmad.append([st, vastane, [f"{a}:{b}"]])
        if not ryhmad:
            return None
        sona = _STAADIUMI_SONA.get(r.staadium)
        kuhu = f"{sona}i" if sona and sona.endswith("finaal") else "siia"
        osad = [f"{st + ' ' if st else ''}{v} {' ja '.join(sk)}" for st, v, sk in ryhmad]
        return f"{team} tee {kuhu}: " + "; ".join(osad)

    def _omavahel(self, r: Rec) -> list[str]:
        out = []
        for x in self.by_team[(r.sport, r.kodu)]:
            if x.t and x.start < r.start and {x.kodu, x.kyl} == {r.kodu, r.kyl}:
                out.append(f"{_kp(x.start.date())}: {x.kodu} {x.t.tekst} {x.kyl} ({x.liiga})")
        return out[-OMAVAHELISI:]

    def _koht(self, r: Rec) -> list[str]:
        out = []
        if not r.venue:
            return out
        rows = [(w, i) for w, i in self.venue_games.get((r.sport, r.venue), []) if i != r.id and self.recs[i].start < r.start]
        n = len(rows)
        if n >= HALLI_MIN:
            kodu = sum(1 for w, _ in rows if w == "kodu")
            viik = sum(1 for w, _ in rows if w == "viik")
            viigid = f", viigiga lõppes {viik}" if r.viigiga else ""
            out.append(f"{r.venue}: andmestikus on {n} varasemat tulemusega mängu, neist võitis kodumeeskond {kodu}{viigid}, külaline võitis {n - kodu - viik}.")
        elif n:
            out.append(f"{r.venue}: andmestikus on sellest kohast {n} varasemat tulemusega mängu (statistikaks liiga vähe).")
        return out

    def _next(self, team: str, r: Rec) -> Rec | None:
        return next((x for x in self.by_team[(r.sport, team)] if x.start > r.start and x.id != r.id), None)

    def _next_valis(self, team: str, r: Rec) -> Valis | None:
        """Meeskonna järgmine välismaa mäng pärast `r`-i, kui see on enne järgmist Eesti mängu."""
        v = next((x for x in self.valis.get((r.sport, team), []) if x.start > r.start), None)
        nxt = self._next(team, r)
        return v if v and (not nxt or v.start < nxt.start) else None

    @staticmethod
    def _valis_tekst(team: str, v: Valis) -> str:
        kodus = v.kodu == team
        s = f"{_kp(v.start.date())} {'kodus' if kodus else 'võõrsil'} ({v.linn}) vastu {v.kyl if kodus else v.kodu}"
        if v.t:
            a, b = (v.t.kodu, v.t.kylaline) if kodus else (v.t.kylaline, v.t.kodu)
            s += f", lõppes {a}:{b}"
        return s

    def _jargmine(self, team: str, r: Rec) -> str | None:
        """Meeskonna järgmine mäng pärast `r`-i: vastane, aeg, tulemus; tõenäosus ainult siis, kui see mäng on lubatud ennustama."""
        v = self._next_valis(team, r)
        if v:
            return f"{team}: {self._valis_tekst(team, v)}"
        nxt = self._next(team, r)
        if not nxt:
            return None
        kodus = nxt.kodu == team
        vastane = nxt.kyl if kodus else nxt.kodu
        kus = "kodus" if kodus else "võõrsil"
        pw = nxt.pr[0] if kodus else nxt.pr[2]
        if nxt.t:
            skoor = (nxt.t.kodu, nxt.t.kylaline) if kodus else (nxt.t.kylaline, nxt.t.kodu)
            kasv = f" (enne mängu andis mudel võiduks {_ph(pw)})" if nxt.ennusta else ""
            return f"{team}: {_kp(nxt.start.date())} {kus} vastu {vastane}, lõppes {skoor[0]}:{skoor[1]}{kasv}"
        kasv = f", mudeli hinnang võidule {_ph(pw)}" if nxt.ennusta else ""
        return f"{team}: {_kp(nxt.start.date())} {kus} vastu {vastane}{kasv}"

    def _jargmised(self, r: Rec) -> dict:
        nxt = [(t, self._jargmine(t, r), None if self._next_valis(t, r) else (self._next(t, r) or r).id) for t in (r.kodu, r.kyl)]
        nxt = [x for x in nxt if x[1]]
        return {"title": "Järgmised mängud", "items": [x[1] for x in nxt] or ["Järgmisi mänge andmestikus (veel) pole."], "ids": [x[2] for x in nxt]}

    def tabel(self, sport: str, liiga: str) -> dict | None:
        """Liigalehe „meie tabel“: võistkonnad meie mudeli tugevuse järgi (viimane hooaeg selles liigas) + arvutatud punktid ja vorm.
        Ainult alal ja tasemel, kus ennustus on lubatud (`ENNUSTA`, `ENNUSTUSE_TASEMED`); karikad, turniirid ja finaalid välja.
        Tugevuse ebakindlus ≈ 350/√mänge (ligikaudne: 36 mängu ±60); lähedased numbrid on praktiliselt võrdsed."""
        nimi = liiga.lower()
        if sport not in tul.RESULT_SPORTS or any(w in nimi for w in ("karikas", "turniir", "finaal")):
            return None
        games = [r for r in self.recs.values() if r.sport == sport and r.liiga == liiga and r.level in ENNUSTUSE_TASEMED and r.t]
        if not games:
            return None
        hoo = max(r.hooaeg for r in games)
        games = sorted((r for r in games if r.hooaeg == hoo), key=lambda r: (r.start, r.id))
        st: dict[str, dict] = defaultdict(lambda: {"m": 0, "v": 0, "x": 0, "k": 0, "gf": 0, "ga": 0, "pts": 0, "letters": [], "rating": en.ALGUS})
        for r in games:
            for team, kodus, rt in ((r.kodu, True, r.r_parast[0] if r.r_parast else None), (r.kyl, False, r.r_parast[1] if r.r_parast else None)):
                x = st[team]
                gf, ga = (r.t.kodu, r.t.kylaline) if kodus else (r.t.kylaline, r.t.kodu)
                letter = _voit(r.t, kodus)
                x["m"] += 1
                x["v"] += letter == "V"
                x["x"] += letter == "X"
                x["k"] += letter == "K"
                x["gf"] += gf
                x["ga"] += ga
                kp, gp = tul.liigapunktid(sport, r.t)
                x["pts"] += kp if kodus else gp
                x["letters"].append(letter)
                if rt is not None:
                    x["rating"] = rt
        by_pts = sorted(st, key=lambda t: (-st[t]["pts"], -(st[t]["gf"] - st[t]["ga"]), -st[t]["gf"], t))
        pts_rank = {t: i + 1 for i, t in enumerate(by_pts)}
        rows = []
        hinnang = sport in ENNUSTA   # tugevushinnang alal, kus mudel on (ENNUSTA)
        if hinnang:
            order = sorted(st, key=lambda t: (-st[t]["rating"], t))
        else:
            order = sorted(st, key=lambda t: (-st[t]["v"] / st[t]["m"], -st[t]["v"], pts_rank[t], t))
        for i, t in enumerate(order, 1):
            x = st[t]
            rows.append({"koht": i, "team": t, "vp": int(round(100.0 * x["v"] / x["m"])),
                         "tugevus": int(round(x["rating"] / 10.0)) * 10, "unc": int(round(350 / math.sqrt(x["m"]) / 10.0)) * 10,
                         "m": x["m"], "v": x["v"], "x": x["x"], "k": x["k"], "gf": x["gf"], "ga": x["ga"], "pts": x["pts"],
                         "pts_koht": pts_rank[t], "vorm": " ".join(x["letters"][-VORM:])})
        return {"hooaeg": hoo, "rows": rows, "viigiga": sport in tul.DRAWS, "yhik": tul.UNITS_PL[tul.UNITS[sport]], "mangud": len(games),
                "punktireegel": tul.PUNKTID[sport], "hinnang": hinnang, "testimata": hinnang and sport != "jalgpall", "n_tulemusi": self.n_tulemusi[sport]}

    # ---- lühikokkuvõte: pealause, vorm täppidena, tõenäosuse riba, kuni 3 fakti ------------------------------------------

    def _seeriad(self, team: str, r: Rec, kaasa: bool = False) -> tuple[int, int]:
        """(võiduseeria, kaotusseeria) meeskonna mängude lõpus enne `r`-i (kaasa = ka `r` ise)."""
        seq = [x for x in self.by_team[(r.sport, team)] if x.t and (x.start <= r.start if kaasa else x.start < r.start)]
        letters = [_voit(x.t, x.kodu == team) for x in seq]

        def run(ch: str) -> int:
            n = 0
            for letter in reversed(letters):
                if letter != ch:
                    break
                n += 1
            return n
        return run("V"), run("K")

    def _h2h(self, r: Rec) -> tuple[dict[str, int], int, int]:
        """Varasemad omavahelised mängud: ({meeskond: võite}, viike, mänge)."""
        w = {r.kodu: 0, r.kyl: 0}
        d = n = 0
        for x in self.by_team[(r.sport, r.kodu)]:
            if x.t and x.start < r.start and {x.kodu, x.kyl} == {r.kodu, r.kyl}:
                n += 1
                res = tul.voitja(x.t)
                if res == "viik":
                    d += 1
                else:
                    w[x.kodu if res == "kodu" else x.kyl] += 1
        return w, d, n

    def _nurgad(self, r: Rec, kaasa: bool = False) -> list[tuple[float, str, str]]:
        """Huvitavad faktid (skoor, tüüp, lause), huvitavaim ees. Nimed on lauses alati nimetavas käändes (nimesid ei käänata)."""
        out: list[tuple[float, str, str]] = []
        for team in (r.kodu, r.kyl):
            v, k = self._seeriad(team, r, kaasa)
            nuud = "nüüd " if kaasa else ""
            if v >= 3:
                out.append((3 + v, "seeria:" + team, f"{team} on {nuud}võitnud {'viimased ' if not kaasa else ''}{v} mängu järjest"))
            if k >= 3:
                out.append((3 + k, "seeria:" + team, f"{team} on {nuud}kaotanud {'viimased ' if not kaasa else ''}{k} mängu järjest"))
        for team in (r.kodu, r.kyl):
            p = self._punktid(team, r, kaasa)
            if p and p["n"] >= 5:
                unit = tul.UNITS_PL[tul.UNITS[r.sport]]
                out.append((1.0 + p["n"] / 100, "punktid:" + team,
                            f"{team} viskab hooajal keskmiselt {_dec(p['visatud'])} ja laseb {_dec(p['lastud'])} {unit} mängus"))
        if not kaasa:
            for team in (r.kodu, r.kyl):
                pk = self._puhkus(team, r)
                if pk and pk[0] <= PUHKUS_LYHIKE:
                    out.append((2.5 - pk[0] / 10, "puhkus:" + team, f"{team} mängis eelmise mängu {_paeva(pk[0])} (meie andmetes)"))
        if not kaasa:
            w, d, n = self._h2h(r)
            if n >= 3:
                for a, b in ((r.kodu, r.kyl), (r.kyl, r.kodu)):
                    if w[a] == n:
                        out.append((4 + n / 10, "h2h", f"{a} on võitnud kõik {n} omavahelist mängu"))
                        break
                    if n >= 4 and w[a] >= n - 1 and w[a] > w[b]:
                        out.append((4 + n / 10, "h2h", f"{a} on võitnud {w[a]} viimasest {n} omavahelisest mängust"))
                        break
            if "kodu" in r.tabel and "kyl" in r.tabel:
                (ka, _, _), (kb, _, _), tot = r.tabel["kodu"], r.tabel["kyl"], r.tabel["meeskondi"]
                if abs(ka - kb) >= 4 or (min(ka, kb) <= 2 and max(ka, kb) >= tot - 1):
                    out.append((2 + abs(ka - kb) / 10, "tabel", f"{r.kodu} on arvutatud tabelis {ka}. kohal, {r.kyl} {kb}. kohal"))
        return sorted(out, key=lambda x: -x[0])

    def _hooaja_mangud(self, team: str, r: Rec, kaasa: bool = False) -> list[Rec]:
        """Meeskonna selle hooaja tulemusega mängud (kõik liigad) enne `r`-i (kaasa = ka `r` ise)."""
        return [x for x in self.by_team[(r.sport, team)]
                if x.t and x.hooaeg == r.hooaeg and (x.start <= r.start if kaasa else x.start < r.start)]

    @staticmethod
    def _poolt(x: Rec, team: str) -> tuple[int, int]:
        """(meeskonna enda, vastase) skoor mängus."""
        return (x.t.kodu, x.t.kylaline) if x.kodu == team else (x.t.kylaline, x.t.kodu)

    def _punktid(self, team: str, r: Rec, kaasa: bool = False) -> dict | None:
        """Hooaja skoorid: keskmiselt visatud/lastud, viimaste mängude vahe, suurim võit ja kaotus. Vähemalt PUNKTE_MIN mängu."""
        seq = self._hooaja_mangud(team, r, kaasa)
        if len(seq) < PUNKTE_MIN or r.sport not in PUNKTID_ALAD:
            return None
        sc = [self._poolt(x, team) for x in seq]
        n = len(sc)
        viimased = sc[-VORM:]
        wins = [a - b for a, b in sc if a > b]
        losses = [b - a for a, b in sc if b > a]
        return {"team": team, "n": n, "visatud": sum(a for a, _ in sc) / n, "lastud": sum(b for _, b in sc) / n,
                "viimased_n": len(viimased), "viimased_vahe": sum(a - b for a, b in viimased),
                "suurim_voit": max(wins) if wins else None, "suurim_kaotus": max(losses) if losses else None}

    def _punktid_osa(self, r: Rec, kaasa: bool = False) -> dict | None:
        unit = tul.UNITS_PL[tul.UNITS[r.sport]]
        items = []
        for team in (r.kodu, r.kyl):
            p = self._punktid(team, r, kaasa)
            if not p:
                continue
            txt = (f"{team}: {p['n']} mängu selle hooaja andmetes, keskmiselt {_dec(p['visatud'])} {unit} visatud ja {_dec(p['lastud'])} lastud "
                   f"(vahe {_dec(p['visatud'] - p['lastud'], märk=True)}); viimase {p['viimased_n']} mängu vahe kokku {p['viimased_vahe']:+d}")
            vahega = {"punkti": "punktiga", "väravat": "väravaga", "setti": "setiga"}[unit]
            if p["suurim_voit"]:
                txt += f"; suurim võit {p['suurim_voit']} {vahega}"
            if p["suurim_kaotus"]:
                txt += f", suurim kaotus {p['suurim_kaotus']} {vahega}"
            items.append(txt + ".")
        for team, kodus in ((r.kodu, True), (r.kyl, False)):
            seq = [x for x in self._hooaja_mangud(team, r, kaasa) if (x.kodu == team) == kodus]
            if len(seq) >= PUNKTE_MIN:
                w = sum(1 for x in seq if _voit(x.t, kodus) == "V")
                items.append(f"{team} {'kodus' if kodus else 'võõrsil'}: {len(seq)} mängu, {w} võitu.")
        if not items:
            return None
        return {"title": "Skoorid ja kodu/võõrsil", "items": items, "meetod": [
            "Hooaja andmed on ainult need mängud, mis meie andmestikus on (meeskonnal võib olla ka teisi mänge); vähese mängude arvuga on keskmised ebakindlad."]}

    @staticmethod
    def _stat_read(r: Rec, st: dict, team: str) -> str:
        """Ühe mängu statistika `team` vaatevinklist (meeskond : vastane). Ainult meeskonna kokkuvõte, mängijaid pole."""
        a, b = (st["kodu"], st["kyl"]) if r.kodu == team else (st["kyl"], st["kodu"])

        def paar(key: str, suf: str = "") -> str | None:
            return f"{a[key]}{suf} : {b[key]}{suf}" if a.get(key) is not None and b.get(key) is not None else None
        bits = [("rünnaku tõhusus", paar("runnaku_pct", "%")), ("serviässi", paar("asse")), ("servivigu", paar("serviviga")),
                ("blokipunkte", paar("blokipunkte")), ("positiivne vastuvõtt", paar("vastuvott_pos", "%"))]
        txt = ", ".join(f"{n} {v}" for n, v in bits if v)
        return txt[:1].upper() + txt[1:]

    def _stat_mang(self, r: Rec, team: str, silt: str) -> list[str]:
        st = self.stat.get(r.id)
        if not st or not r.t:
            return []
        sets = ", ".join(f"{x}:{y}" for x, y in st.get("setid", []))
        head = f"{silt} ({_kp(r.start.date())}): {r.kodu} {r.t.tekst} {r.kyl}" + (f" ({sets})" if sets else "")
        out = [head + "."]
        line = self._stat_read(r, st, team)
        if line:
            out.append(f"{line} (arvud: {team} : vastane).")
        if st.get("pealtvaatajaid"):
            out.append(f"Pealtvaatajaid: {st['pealtvaatajaid']}.")
        return out

    def _statistika_osa(self, r: Rec) -> dict | None:
        """Võrkpall: mõlema meeskonna viimase mängu ja viimase omavahelise mängu statistika (ainult need, mille statistika on kogutud)."""
        if r.sport != "vorkpall" or not self.stat:
            return None
        items: list[str] = []
        h2h = [x for x in self.by_team[(r.sport, r.kodu)] if x.t and x.start < r.start and {x.kodu, x.kyl} == {r.kodu, r.kyl} and x.id in self.stat]
        h2h_mang = max(h2h, key=lambda x: x.start) if h2h else None
        sama: list[str] = []   # meeskonnad, kelle viimane mäng oli see omavaheline mäng (ei korrata)
        for team in (r.kodu, r.kyl):
            prev = [x for x in self.by_team[(r.sport, team)] if x.t and x.start < r.start and x.id in self.stat]
            if not prev:
                continue
            last = max(prev, key=lambda x: x.start)
            if h2h_mang and last.id == h2h_mang.id:
                sama.append(team)
            else:
                items += self._stat_mang(last, team, f"{team} viimane mäng")
        if h2h_mang:
            silt = "Viimane omavaheline mäng"
            if len(sama) == 2:
                silt += " (see oli ka mõlema meeskonna viimane mäng)"
            elif sama:
                silt += f" (see oli ka {sama[0]} viimane mäng)"
            items += self._stat_mang(h2h_mang, r.kodu, silt)
        profiil = self._profiil_read(r)
        items += profiil[:-1]
        rollid = self._rollid_read(r)
        items += rollid
        if not items:
            return None
        return {"title": "Võrkpalli statistika", "items": items,
                "meetod": profiil[-1:] + (ROLLIDE_MEETOD if rollid else []) + ["Statistika: DataProject, ainult meeskondade kokkuvõtted; kaks arvu on kujul meeskond : vastane."]}

    def _rollid_read(self, r: Rec, kaasa: bool = False) -> list[str]:
        """Hooaja rünnakupunktid rollide kaupa (analuus.rollid), kui roll on piisavalt sageli teada."""
        out = []
        for team in (r.kodu, r.kyl):
            h = rollid.hooaeg(self, team, r, kaasa)
            j = rollid.jaotus(h[0]) if h else None
            if j:
                out.append(rollid.lause(team, j, f"hooaeg, {h[1]} mängu"))
        return out

    def _so_mudel(self, r: Rec) -> so.Mudel | None:
        varasem = [so.Mang(x.id, x.start, x.liiga, x.kodu, x.kyl, self.stat[x.id]) for x in self.recs.values()
                   if x.sport == "vorkpall" and x.id in self.stat and x.t and x.start < r.start]
        return so.Mudel.ehita(varasem) if varasem else None

    def so_kohad(self, r: Rec) -> dict[str, tuple[float, float, int, int, int]]:
        """Meeskond → (side-out %, murde %, side-out koht, murde koht, meeskondi) samast soost meeskondade seas (≥ so.MIN_MANGE mängu), ainult varasemad mängud."""
        m = self._so_mudel(r)
        if not m:
            return {}
        s = so.sugu(r.liiga)
        teised = {t: m.protsendid(r.liiga, t) for (ss, t), p in m.profiilid.items() if ss == s and p.mange >= so.MIN_MANGE}
        out = {}
        for team in (r.kodu, r.kyl):
            if team in teised:
                sideout, murre = teised[team]
                out[team] = (sideout, murre, 1 + sum(1 for v in teised.values() if v[0] > sideout),
                             1 + sum(1 for v in teised.values() if v[1] > murre), len(teised))
        return out

    def _profiil_read(self, r: Rec) -> list[str]:
        """Hooaja side-out ja murde % (analuus.sideout) ainult varasemate mängudega; koht samast soost meeskondade seas (≥ MIN_MANGE mängu)."""
        m = self._so_mudel(r)
        if not m:
            return []
        s = so.sugu(r.liiga)
        k = m.keskmine(s)
        out = []
        for team, (sideout, murre, koht_so, koht_mu, n) in self.so_kohad(r).items():
            p = m.profiil(r.liiga, team)
            out.append(f"{team} hooaeg ({p.mange} statistikaga mängu): side-out {sideout:.0%} ({koht_so}. koht {n} meeskonnast), "
                       f"murre {murre:.0%} ({koht_mu}. koht).")
            if r.t is None:   # meeskonna tüüp ainult eelseisval mängul (omanik 2026-12-21)
                out.append(f"{team} tüüp: {so.tyyp(sideout, murre, k)} (side-out {_pp(sideout - k)}, murre {_pp(murre - (1 - k))} "
                           f"võrreldes liiga keskmisega).")
        if out:
            out.append(f"Side-out: kui suure osa vastase serviga alanud pallidest meeskond võidab; murre: kui suure osa oma serviga alanud pallidest. "
                       f"Liiga keskmine side-out ({s}) on {k:.0%}. Koht on arvutatud meeskondade seas, kellel on vähemalt {so.MIN_MANGE} statistikaga mängu. Arvud on hinnangulised meeskondade kokkuvõtetest ja väikese mängude arvu tõttu "
                       f"liiga keskmise poole kahandatud."
                       + (f" Tüüp: side-out või murre on tugev või nõrk, kui see erineb liiga keskmisest vähemalt {so.PROFIILI_PIIR * 100:.0f} protsendipunkti."
                          if r.t is None else ""))
        return out

    def _puhkus(self, team: str, r: Rec) -> tuple[int, Rec] | None:
        """(päevi eelmisest mängust meie andmetes, see mäng). Ainult mänge, mis on andmestikus; päris puhkus võib olla lühem."""
        prev = [x for x in self.by_team[(r.sport, team)] if x.start < r.start and x.id != r.id]
        if not prev:
            return None
        x = prev[-1]
        return (r.start.date() - x.start.date()).days, x

    def _puhkus_osa(self, r: Rec) -> dict | None:
        items, vahed = [], {}
        for team in (r.kodu, r.kyl):
            pk = self._puhkus(team, r)
            if not pk:
                continue
            days, x = pk
            if days > PUHKUS_MAX:
                continue
            vastane = x.kyl if x.kodu == team else x.kodu
            kus = "kodus" if x.kodu == team else "võõrsil"
            vahed[team] = days
            items.append(f"{team}: eelmine mäng meie andmetes {_paeva(days)} ({_kp(x.start.date())} {kus} vastu {vastane}).")
        if not items:
            return None
        return {"title": "Puhkus eelmisest mängust", "items": items, "meetod": [
            "Puhkepäevad on arvutatud ainult meie andmestikus olevatest mängudest: kui meeskond mängis vahepeal ka mängu, mida meil pole, on tegelik puhkus lühem."]}

    def _vorm_tahed(self, r: Rec, kaasa: bool = False) -> list[dict]:
        out = []
        for team in (r.kodu, r.kyl):
            seq = [x for x in self.by_team[(r.sport, team)] if x.t and (x.start <= r.start if kaasa else x.start < r.start)][-VORM:]
            if seq:
                out.append({"team": team, "tahed": [_voit(x.t, x.kodu == team) for x in seq]})
        return out

    def _riba(self, r: Rec, pealkiri: str) -> dict | None:
        """Tõenäosuse riba (kodu / viik / külaline); ainult kui ennustus on lubatud ja andmeid on piisavalt."""
        if not r.ennustus_ok:
            return None
        nimed = [(r.kodu, "kodu", r.pr[0])] + ([("viik", "viik", r.pr[1])] if r.viigiga else []) + [(r.kyl, "kyl", r.pr[2])]
        tot = sum(p for _, _, p in nimed) or 1.0
        raw = [100.0 * p / tot for _, _, p in nimed]
        pct = [int(x) for x in raw]
        for i in sorted(range(len(raw)), key=lambda i: raw[i] - pct[i], reverse=True)[: 100 - sum(pct)]:   # suurima jäägi meetod: summa 100
            pct[i] += 1
        silt = [">99" if p > 0.99 * tot else "<1" if p < 0.01 * tot else str(pct[i]) for i, (_, _, p) in enumerate(nimed)]   # mitte 100% / 0%
        osad = [{"nimi": n, "klass": k, "w": round(raw[i], 1), "pct": pct[i], "silt": silt[i]} for i, (n, k, _) in enumerate(nimed)]
        aria = f"{pealkiri}: " + ", ".join(f"{o['nimi']} {o['silt']}%" for o in osad)
        return {"osad": osad, "pealkiri": pealkiri, "aria": aria}

    def _markus(self, r: Rec) -> str:
        t = "Arvutatud meie andmetest, mitte tehisintellekti kirjutatud."
        if r.ennusta:
            t += " Mudeli hinnang on meelelahutuslik analüüs, mitte soovitus ega kihlveo nõuanne."
            if r.mudel == "sideout":
                t += " Võrkpalli mudel on testitud ainult väikesel valimil."
            elif r.sport != "jalgpall":
                t += " Selle ala mudelit ei ole testitud: andmeid on vähe, seega hinnang on ainult ligikaudne."
        return t

    def _kaalul_laused(self, r: Rec) -> list[tuple[float, str, str]]:
        """„Mis on kaalul“: (skoor, tüüp, lause) iga meeskonna kohta, kelle koht ametlikus tabelis selle mängu tulemusest muutub; huvitavaim ees."""
        k = r.kaalul
        if not k:
            return []
        out = []
        both_top = all(k[key][t] == (1, 0) for key, t in (("kodu", r.kodu), ("kyl", r.kyl)))
        if both_top:
            out.append((6.5, "kaalul:tipp", "Kaalul on tabeli tipp: võitja on pärast mängu ametlikus tabelis esimene"))
        for key, team, vastu in (("kodu", r.kodu, "kyl"), ("kyl", r.kyl, "kodu")):
            praegu = k["praegu"][team][:2]
            voit, kaotus = k[key][team], k[vastu][team]
            osad, sc = [], 0.0
            if voit[0] < praegu[0] or (voit[0] == praegu[0] and voit[1] < praegu[1]):
                osad.append("võiduga tõuseks tabeli tippu" if voit == (1, 0) else
                            f"võiduga {'jõuaks' if voit[0] == 1 else 'tõuseks'} {_koht_tekst(voit)}")
                sc = max(sc, 5.5 if voit == (1, 0) else 2.5 + (praegu[0] - voit[0]) / 10)
            if praegu == (1, 0) and kaotus[0] == 1 and kaotus[1]:
                osad.append("kaotusega jagaks esikohta punktidelt")
                sc = max(sc, 4.5)
            if kaotus[0] > praegu[0]:
                if praegu == (1, 0):
                    osad.append("kaotusega jääks esikohast ilma" + (f" (langeks {_koht_tekst(kaotus)})" if kaotus[0] > 2 else ""))
                    sc = max(sc, 5.5)
                else:
                    osad.append(f"kaotusega langeks {_koht_tekst(kaotus)}")
                    sc = max(sc, 2.4 + (kaotus[0] - praegu[0]) / 10)
            if not osad:
                continue
            jada = osad[0] if len(osad) == 1 else ", ".join(osad[:-1]) + " ja " + osad[-1]
            p, v, punkte = k["praegu"][team]
            koht = f"{p}." + (f"–{p + v}." if v else "")
            if both_top:
                sc = min(sc, 2.4)
            out.append((sc, "kaalul:" + team, f"{team} on praegu {koht} kohal ({_punkti(punkte)}), {jada}"))
        return sorted(out, key=lambda x: -x[0])

    def _kaalul_osa(self, r: Rec) -> dict | None:
        laused = self._kaalul_laused(r)
        if not laused:
            return None
        if r.sport == "kasipall":
            meetod = ("Koht on liiga ametlikus tabelis (baltichandball.eu, loetakse iga päev) ja tulemus lisatakse sellele, eeldusel et teiste "
                      f"meeskondade tulemused vahepeal ei muutu. Punktid: {tul.PUNKTID[r.sport]}; viigi mõju siin ei näidata. "
                      "Võrdsete punktide korral otsustavad ametlikus tabelis omavahelised mängud ja väravate vahe, mida ette ei tea, seega on koht siis jagatud.")
        else:
            meetod = ("Koht on liiga ametlikus tabelis (DataProject, loetakse iga päev) ja tulemus lisatakse sellele, eeldusel et teiste meeskondade "
                      f"tulemused vahepeal ei muutu. Punktid: {tul.PUNKTID[r.sport]}; võiduks on siin arvestatud 3 punkti (3:0 või 3:1). "
                      "Võrdsete punktide korral otsustavad ametlikus tabelis võidud ja setisuhe, mida ette ei tea, seega on koht siis jagatud.")
        return {"title": "Mis on kaalul", "items": [txt + "." for _, _, txt in laused], "meetod": [meetod]}

    def _kokku_enne(self, r: Rec) -> dict:
        cands = sorted(self._nurgad(r) + self._kaalul_laused(r), key=lambda x: -x[0])
        kysimus = None
        max_osad = 1
        if r.sport == "vorkpall" and self.stat:   # võrkpalli lugu: kaks nurka pealauses + küsimus enne mängu (analuus/vorkpall_lugu.py)
            vl = vorkpall_lugu.lugu(self, r)
            cands = sorted(cands + vl["nurgad"], key=lambda x: -x[0])
            q = eelkysimus.koosta(r)
            kysimus = q["tekst"] if q else vl["kysimus"]
            max_osad = 2
        osad, kasutatud = [], set()
        for sc, tyyp, txt in cands:
            if tyyp.startswith("kaalul"):
                tyyp = "kaalul"   # pealauses ainult üks „kaalul“ lause, teine jääb faktiks
            if tyyp in kasutatud or len(osad) >= max_osad or tyyp.startswith(("punktid", "puhkus")):   # need on faktid, mitte pealause
                continue
            kasutatud.add(tyyp)
            osad.append(txt)
        fakte = [txt for _, tyyp, txt in cands if txt not in osad][:3]
        if r.ennustus_ok:
            ph, _pv, pg = r.pr
            top = max(ph, pg)
            if top >= 0.55:
                osad.append(f"Mudeli järgi on soosik {r.kodu if ph >= pg else r.kyl} ({_ph(top)})")
            else:
                osad.append(f"Mudel näeb tasavägist mängu ({_ph(ph)} : {_ph(pg)})")
        if r.staadium:
            osad.insert(0, f"See on {staadiumi_nimi(r.liiga, r.staadium)}")
            tee = [t for t in (self._tee(r.kodu, r), self._tee(r.kyl, r)) if t]
            fakte = (tee + fakte)[:3]
        oma = self._omavahel(r)
        if oma and len(fakte) < 2 and not any(o.startswith("Eelmises omavahelises") for o in osad):
            fakte.append("Viimane omavaheline kohtumine: " + oma[-1])
        if not osad and not fakte and not oma:
            osad.append("Nende kahe meeskonna omavahelist kohtumist ega pikemat tulemuste ajalugu meie andmetes veel pole")
        return {"kokkuvote": ". ".join(osad) + "." if osad else "", "faktid": fakte[:3], "vorm": self._vorm_tahed(r),
                "tod": self._riba(r, "Mudeli hinnang"), "markus": self._markus(r), "kysimus": kysimus}

    def _jargmine_lyhike(self, team: str, r: Rec) -> str | None:
        """„X järgmine mäng: 20. august võõrsil vastu Y“ (tulemusega, kui see on juba mängitud); tõenäosust siin ei ole (see on „Täpsemalt“ all)."""
        v = self._next_valis(team, r)
        if v:
            return f"{team} järgmine mäng: {self._valis_tekst(team, v)}"
        nxt = self._next(team, r)
        if not nxt:
            return None
        kodus = nxt.kodu == team
        vastane = nxt.kyl if kodus else nxt.kodu
        s = f"{team} järgmine mäng: {_kp(nxt.start.date())} {'kodus' if kodus else 'võõrsil'} vastu {vastane}"
        if nxt.t:
            a, b = (nxt.t.kodu, nxt.t.kylaline) if kodus else (nxt.t.kylaline, nxt.t.kodu)
            s += f", lõppes {a}:{b}"
        return s

    def _kokku_parast(self, r: Rec) -> dict:
        res = tul.voitja(r.t)
        lisa = f" {r.t.lisa}" if r.t.lisa else ""
        if res == "viik":
            kokku = f"Mäng lõppes viigiga {r.t.kodu}:{r.t.kylaline}"
        else:
            winner = r.kodu if res == "kodu" else r.kyl
            a, b = max(r.t.kodu, r.t.kylaline), min(r.t.kodu, r.t.kylaline)
            kokku = f"{winner} võitis {a}:{b}{lisa}"
        if r.ennustus_ok and res != "viik":
            p_act = r.pr[0] if res == "kodu" else r.pr[2]
            fav = max(range(3), key=lambda i: r.pr[i])
            if fav == (0 if res == "kodu" else 2):
                kokku += f". Tulemus oli mudeli ootuspärane ({_ph(p_act)} võidule)"
            elif p_act < 0.30:
                kokku = f"Üllatus: {kokku}. Mudel andis võidule ainult {_ph(p_act)}"
            else:
                kokku += f". Soosik jäi võitmata, aga tulemus oli võimalik ({_ph(p_act)} võidule)"
        fakte = [txt for _, _, txt in self._nurgad(r, kaasa=True)][:2]
        if r.staadium:
            kokku = f"See oli {staadiumi_nimi(r.liiga, r.staadium)}. {kokku}"
        for team in (r.kodu, r.kyl):
            nxt = self._jargmine_lyhike(team, r)
            if nxt and len(fakte) < 3:
                fakte.append(nxt)
        out = {"kokkuvote": kokku + ".", "faktid": fakte[:3], "vorm": self._vorm_tahed(r, kaasa=True),
               "tod": self._riba(r, "Mudeli hinnang enne mängu"), "markus": self._markus(r), "eelkysimus": eelkysimus.plokk(self, r)}
        from . import kokkuvote as kv   # võrkpalli ja käsipalli mängu kokkuvõte (pealkiri + lõigud) asendab pealause ja faktid
        lugu = kv.koosta(self, r)
        if lugu:
            out.update(lugu=lugu, faktid=[])
        return out

    # ---- võistkonna leht (/meeskond/<ala>/<nimi>/) -------------------------------------------------------------------

    def canon(self, sport: str, name: str, liiga: str = "") -> str:
        """Võistkonna nimi ülevaates; kui sama nimi on nii meeste kui naiste liigas, lisatakse sugu (liiga järgi)."""
        c = self.teams.canonical(sport, name)
        if (sport, c) in getattr(self, "_kahesoolised", ()):
            g = liiga_sugu(liiga)
            if g:
                return f"{c} ({g})"
        return c

    def meeskonnad(self) -> list[tuple[str, str]]:
        """Kõik (ala, võistkond), kellel on mänge (tulemusega alad)."""
        return sorted(self.by_team)

    def _mangu_rida(self, x: Rec, team: str) -> dict:
        kodus = x.kodu == team
        res = None
        if x.t:
            a, b = (x.t.kodu, x.t.kylaline) if kodus else (x.t.kylaline, x.t.kodu)
            res = {"skoor": f"{a}:{b}" + (f" {x.t.lisa}" if x.t.lisa else ""), "taht": _voit(x.t, kodus)}
        return {"id": x.id, "start": x.start, "tbc": x.tbc, "opp": x.kyl if kodus else x.kodu, "kodus": kodus, "liiga": x.liiga,
                "level": x.level, "venue": x.venue, "tulemus": res}

    def meeskonna_leht(self, sport: str, team: str) -> dict | None:
        """Võistkonna lehe andmed: eelseisvad mängud, viimased tulemused, vorm, viimase hooaja bilanss, liigad ja (ainult lubatud alal ja tasemel) tugevusnumber.
        Ainult arvutatud faktid; noorte, madalamate liigade ja koondiste meeskondadel tugevusnumbrit ega tõenäosusi ei ole."""
        games = self.by_team.get((sport, team))
        if not games:
            return None
        games = sorted(games, key=lambda r: (r.start, r.id))
        played = [r for r in games if r.t]
        upcoming = [r for r in games if not r.t and r.start.date() >= self.today]
        out = {"sport": sport, "team": team, "viigiga": sport in tul.DRAWS, "yhik": tul.UNITS_PL[tul.UNITS[sport]],
               "tulevased": [self._mangu_rida(r, team) for r in upcoming[:10]], "tulemused": [self._mangu_rida(r, team) for r in reversed(played[-10:])],
               "vorm": [_voit(r.t, r.kodu == team) for r in played[-VORM:]], "bilanss": None, "liigad": [], "tugevus": None}
        if played:
            hoo = played[-1].hooaeg
            cur = [r for r in played if r.hooaeg == hoo]
            letters = [_voit(r.t, r.kodu == team) for r in cur]
            gf = sum(r.t.kodu if r.kodu == team else r.t.kylaline for r in cur)
            ga = sum(r.t.kylaline if r.kodu == team else r.t.kodu for r in cur)
            out["bilanss"] = {"hooaeg": hoo, "m": len(cur), "v": letters.count("V"), "x": letters.count("X"), "k": letters.count("K"), "gf": gf, "ga": ga,
                              "vp": int(round(100.0 * letters.count("V") / len(cur)))}
            out["liigad"] = sorted({r.liiga for r in games if r.hooaeg == hoo})
            rated = [r for r in cur if r.r_parast]
            if rated:
                last = rated[-1]
                rt = last.r_parast[0] if last.kodu == team else last.r_parast[1]
                out["tugevus"] = {"nr": int(round(rt / 10.0)) * 10, "unc": int(round(350 / math.sqrt(len(rated)) / 10.0)) * 10, "mange": len(rated)}
        else:
            out["liigad"] = sorted({r.liiga for r in games})
        return out

    def for_game(self, e) -> dict | None:
        """{"enne"|"parast": [{"title", "items"[, "ids"]}], "ennustus": bool, "meetod": str} või None, kui seda mängu ülevaade ei kata."""
        r = self.recs.get(e.id)
        if not r:
            return None
        if r.t:
            return self._parast(r)
        if r.start.date() < self.today:
            return None   # möödunud, tulemus puudub (nt edasi lükatud): ülevaadet ei näidata
        return self._enne(r)

    def _vorm_osa(self, r: Rec, kaasa: bool = False) -> dict | None:
        forms = [f for f in (self._vorm(r.kodu, r, kaasa), self._vorm(r.kyl, r, kaasa)) if f]
        if not forms:
            return None
        legend = "V võit, X viik, K kaotus" if r.viigiga else "V võit, K kaotus"
        return {"title": f"Vorm ({legend}{', kaasa arvatud see mäng' if kaasa else ''})", "items": forms}

    def _sideout_osa(self, r: Rec) -> dict:
        ph, _, pg = r.pr
        n1, n2 = r.sideout["n"]
        (so1, mu1), (so2, mu2) = r.sideout["pr"]
        sk = sorted(r.sideout["skoorid"].items(), key=lambda kv: -kv[1])
        skoorid = ", ".join(f"{k} {_ph(v)}" for k, v in sk[:3])
        return {"title": "Meelelahutuslik ennustus", "items": [
            f"Mudeli hinnang: {r.kodu} võit {_ph(ph)}; {r.kyl} võit {_ph(pg)}.",
            f"Kõige tõenäolisemad lõpptulemused (kodu : võõras): {skoorid}.",
            "See on analüüs ja ei ole kihlveo nõuanne."], "meetod": [
            f"Arvutuse alus: {r.kodu} side-out {so1:.0%} ja murre {mu1:.0%}, {r.kyl} side-out {so2:.0%} ja murre {mu2:.0%} "
            f"({n1} ja {n2} statistikaga mängu enne seda mängu, kõik võistlused). Neist arvutatakse iga palli võidu tõenäosus "
            "mõlema meeskonna servil, sellest seti ja mängu tõenäosus. Mudel ei tea vigastustest, koosseisudest ega mängu tähtsusest.",
            "Tagasivaatavas testis (2026. aasta sügis, 63 mängu, iga mängu ennustus ainult varasemate mängudega) oli täpsus 71% ja "
            "tõenäosused selgelt täpsemad kui tulemustel põhineval tugevusnumbril samadel mängudel. Valim on väike, seega on hinnang ligikaudne."]}

    def _ennustus_osa(self, r: Rec) -> dict:
        if r.mudel == "sideout":
            return self._sideout_osa(r)
        ph, pv, pg = r.pr
        n1, n2 = r.mange_enne
        if min(n1, n2) < MIN_ENNUSTUS:
            return {"title": "Ennustus", "items": [
                f"Ennustust ei tee: selle liiga ({r.liiga}) andmetes on meeskondadel enne seda mängu {n1} ja {n2} tulemust, ennustuseks on vaja vähemalt {MIN_ENNUSTUS}."]}
        parts = [f"{r.kodu} võit {_ph(ph)}"] + ([f"viik {_ph(pv)}"] if r.viigiga else []) + [f"{r.kyl} võit {_ph(pg)}"]
        why = (f"Arvutus kasutab ainult andmestikus olevaid {r.liiga} tulemusi (kodumeeskonnal {n1}, külalisel {n2} mängu enne seda mängu) "
               f"ja kodueelist. See ei tea vigastustest, koosseisudest ega mängu tähtsusest.")
        if min(n1, n2) < 5:
            why += " Mõlema meeskonna tulemusi on veel vähe, seega on ennustus eriti ebakindel."
        if r.sport == "jalgpall":
            test = ("Tagasivaatavas testis (2026. hooaja jalgpalliliigad, iga mängu ennustus ainult varasemate tulemustega) oli Premium liigas täpsus umbes 59%, "
                    "sama mis tabelis kõrgemal oleva valimisel; tõenäosused olid täpsemad kui pikaajalised sagedused 8 liigas 8-st.")
        else:
            test = (f"Selle ala ennustust ei ole testitud: andmestikus on {self.n_tulemusi[r.sport]} tulemust, mis on liiga vähe, et täpsust mõõta. "
                    "Tõenäosused on seetõttu ainult ligikaudsed ja võivad olla eksitavad.")
        def nr(rating: float, n: int) -> str:
            return f"{int(round(rating / 10.0)) * 10} (±{int(round(350 / math.sqrt(max(n, 1)) / 10.0)) * 10})"
        tugevus = f"Tugevusnumber (meie hinnang, algus 1500): {r.kodu} {nr(r.r_enne[0], n1)}, {r.kyl} {nr(r.r_enne[1], n2)}."
        return {"title": "Meelelahutuslik ennustus", "items": ["Mudeli hinnang: " + "; ".join(parts) + ".", tugevus, "See on analüüs ja ei ole kihlveo nõuanne."],
                "meetod": ["Tugevusnumber: mida suurem number, seda tugevam; ± on ligikaudne ebakindlus, lähedased numbrid tähendavad praktiliselt võrdset tugevust.",
                           why, test]}

    def _enne(self, r: Rec) -> dict:
        sections = []
        if r.ennusta:
            sections.append(self._ennustus_osa(r))
        v = self._vorm_osa(r)
        if v:
            sections.append(v)
        for osa in (self._punktid_osa(r), self._puhkus_osa(r), self._statistika_osa(r)):
            if osa:
                sections.append(osa)
        tab = []
        for key, nimi in (("kodu", r.kodu), ("kyl", r.kyl)):
            if key in r.tabel:
                koht, ppg, m = r.tabel[key]
                tab.append(f"{nimi}: {koht}. koht {r.tabel['meeskondi']} meeskonnast ({f'{ppg:.2f}'.replace('.', ',')} punkti mängu kohta, {m} mängu).")
        kaalul = self._kaalul_osa(r)
        if kaalul:
            sections.insert(1 if r.ennusta else 0, kaalul)
        if tab:
            sections.append({"title": "Arvutatud tabelikoht", "items": tab, "meetod": [
                "Tabelit allikates pole: koht on arvutatud tulemustest hinnangulise punktisüsteemiga ja võib tegelikust erineda."]})
        oma = self._omavahel(r)
        sections.append({"title": "Omavahelised mängud", "items": oma or ["Andmestikus pole nende kahe omavahelisi mänge enne seda olnud."]})
        koht = self._koht(r)
        if koht:
            sections.append({"title": "Koht", "items": koht})
        return {"enne": sections, "parast": [], "ennustus": r.ennusta, "meetod": "Arvutatud tulemustest", **self._kokku_enne(r)}

    def _parast(self, r: Rec) -> dict:
        sections = []
        if r.ennusta:
            ph, pv, pg = r.pr
            w = en.tegelik(_Wrap(r.t))
            idx = {"kodu": 0, "viik": 1, "kylaline": 2}[w]
            p_act = r.pr[idx]
            fav = max(range(3), key=lambda i: r.pr[i])
            nimi = {0: f"{r.kodu} võit", 1: "viik", 2: f"{r.kyl} võit"}
            pidas = fav == idx
            if pidas:
                tase = "ootuspärane tulemus"
            elif p_act >= 0.30:
                tase = "väike üllatus"
            elif p_act >= 0.15:
                tase = "üllatus"
            else:
                tase = "suur üllatus"
            enne = f"{r.kodu} võit {_ph(ph)}" + (f", viik {_ph(pv)}" if r.viigiga else "") + f", {r.kyl} võit {_ph(pg)}"
            sections.append({"title": "Kas ennustus pidas?", "items": [
                f"Enne mängu andis mudel: {enne}.",
                f"Tulemus: {nimi[idx]} ({r.t.tekst}). Mudeli kõige tõenäolisem tulemus oli {nimi[fav]} ({_ph(r.pr[fav])}): ennustus {'pidas' if pidas else 'ei pidanud'}.",
                f"Selle tulemuse tõenäosus oli mudeli järgi {_ph(p_act)}: {tase}."],
                "meetod": ([] if r.sport == "jalgpall" else ["Mudel: side-out ja murde protsendid varasemate mängude statistikast; testitud väikesel valimil."]
                   if r.mudel == "sideout" else [f"Selle ala mudelit ei ole testitud: andmestikus on {self.n_tulemusi[r.sport]} tulemust, mis on liiga vähe täpsuse mõõtmiseks, "
                                                    "seega on hinnang ainult ligikaudne."])})
            if r.r_parast and r.mudel != "sideout":
                d1, d2 = r.r_parast[0] - r.r_enne[0], r.r_parast[1] - r.r_enne[1]
                sections.append({"title": "Tugevusnumbri muutus", "items": [
                    f"{r.kodu}: {r.r_enne[0]:.0f} → {r.r_parast[0]:.0f} ({d1:+.0f}); {r.kyl}: {r.r_enne[1]:.0f} → {r.r_parast[1]:.0f} ({d2:+.0f})."], "meetod": [
                    "See on meie arvutatud tugevusnumber (algus 1500), mitte ametlik reiting; see muutub iga tulemusega."]})
        else:
            v = self._vorm_osa(r, kaasa=True)
            if v:
                sections.append(v)
            pt = self._punktid_osa(r, kaasa=True)
            if pt:
                sections.append(pt)
            oma = self._omavahel(r)
            if oma:
                sections.append({"title": "Varasemad omavahelised mängud", "items": oma})
        if r.sport == "vorkpall" and r.id in self.stat:
            st = self.stat[r.id]
            items = self._stat_mang(r, r.kodu, "Mäng")[1:]
            rr = []
            for team, pool in ((r.kodu, "k"), (r.kyl, "v")):
                l_ = rollid.loendid(st, pool)
                j = rollid.jaotus(l_) if l_ else None
                if j:
                    rr.append(rollid.lause(team, j, "see mäng"))
            items += rr
            if items:
                sections.append({"title": "Mängu statistika", "items": items, "meetod": (ROLLIDE_MEETOD if rr else []) + [
                    "Statistika: DataProject, ainult meeskondade kokkuvõtted; kaks arvu on kujul kodu : võõras."]})
        sections.append(self._jargmised(r))
        return {"enne": [], "parast": sections, "ennustus": r.ennusta, "meetod": "Arvutatud tulemustest", **self._kokku_parast(r)}


class _Wrap:
    """`ennustus.tegelik` tahab objekti, millel on `.t`."""

    def __init__(self, t: tul.Tulemus) -> None:
        self.t = t
