"""Iluuisutamise võistluse lehe eelvaade ja kokkuvõte (andmed: `iluuisutamine.toml`, käsitsi ametlikest allikatest).

Kalendri võistlus (`uisutamine_eul`, ala „uisutamine“) seotakse kirjega nime ja alguskuupäeva järgi. Ainult arvutatud
faktid kirjest: võitja ja punktid, vahe teisega, lühikava järel olnud koht vs lõppkoht, poodium, sportlaste ISU
tiitlivõistluste kohad ja ajakava kellaaegadega. Enne võistlust: ajakava, teadaolevate osalejate (`osalejad`)
hooaja parimad ISU võistlustel (`[[sportlane]] hooaja_parim`, ainult enne võistluse algust) ja ISU tiitlid. Nimi ainult `[[sportlane]]` all olevatel sportlastel (vanus
kontrollitud, nimereegel faili päises); muidu „N. koht“ ilma nimeta.
"""

from __future__ import annotations

import re
import tomllib
from datetime import date
from pathlib import Path

FAIL = Path(__file__).resolve().parent.parent / "iluuisutamine.toml"
MARKUS = ("Arvutatud uisuliidu ja ISU ametlikest tulemustest, mitte tehisintellekti kirjutatud. "
          "Sportlase nimi on ainult täiskasvanute tippvõistlusel vähemalt 17-aastastel sportlastel.")
MARKUS_NOORED = ("Koostatud Eesti Uisuliidu juhendi ja teadete põhjal, mitte tehisintellekti kirjutatud. "
                 "Noorte võistlusel sportlaste nimesid ei näidata.")
KUUD = ["jaanuar", "veebruar", "märts", "aprill", "mai", "juuni", "juuli", "august", "september", "oktoober", "november", "detsember"]
# Nimed ainult täiskasvanute tippvõistlusel (CLAUDE.md nimereegel; iluuisutamises omanik 2026-12-28 lisaks Tallink Hotels Cup
# ja Crystal Skate Spring täiskasvanute klassis). Noorte võistlustel mitte kunagi.
TIPP = re.compile(r"meistriv|maailma|euroopa|tallink hotels cup|crystal skate spring", re.I)
NOORED = re.compile(r"noorte|juunior|novice|kids|interclub", re.I)


def nimed_lubatud(nimi: str) -> bool:
    return bool(TIPP.search(nimi or "")) and not NOORED.search(nimi or "")


PAEVAD = ["esmaspäev", "teisipäev", "kolmapäev", "neljapäev", "reede", "laupäev", "pühapäev"]


def p(x: float) -> str:
    """220.38 → "220,38"."""
    return f"{x:.2f}".replace(".", ",")


def load(path: Path = FAIL) -> dict:
    if not path.exists():
        return {}
    with path.open("rb") as f:
        return tomllib.load(f)


def _paev(s: str) -> str:
    d = date.fromisoformat(s)
    return f"{PAEVAD[d.weekday()].capitalize()}, {d.day}. {KUUD[d.month - 1]}"


def _paeval(s: str) -> str:
    """"2027-01-23" → "Laupäeval, 23. jaanuaril"."""
    d = date.fromisoformat(s)
    kuu = {"mai": "mail"}.get(KUUD[d.month - 1], KUUD[d.month - 1] + "il")
    return f"{PAEVAD[d.weekday()].capitalize()}al, {d.day}. {kuu}"


class Iluuisutamine:
    def __init__(self, data: dict):
        self.d = data or {}
        self._nimed = False
        self.lubatud = {s["nimi"]: s for s in self.d.get("sportlane", []) if s.get("nimi") and s.get("isu") and s.get("vanus_kontrollitud")}

    def kirje(self, e) -> dict | None:
        if e.sport != "uisutamine" or e.away:
            return None
        paev = e.start.date().isoformat()
        for v in self.d.get("voistlus", []):
            if v.get("algus") == paev and v.get("nimi", "").casefold() == (e.home or "").casefold():
                return v
        return None

    def nimi(self, r: dict) -> str:
        n = r.get("nimi") or ""
        return n if n in self.lubatud and self._nimed else ""

    # ---- kokkuvõte ----
    def _klassi_lause(self, k: dict, mv: bool) -> list[str]:
        t = sorted(k.get("tulemused", []), key=lambda r: r["koht"])
        if not t or t[0]["koht"] != 1:
            return []
        v = t[0]
        voitja = self.nimi(v)
        if not voitja:
            algus = f"{k['nimi']}: võitja sai"
        elif mv:
            algus = f"{k['nimi']}: Eesti meistriks tuli {voitja}"
        else:
            algus = f"{k['nimi']}: võitis {voitja}"
        osad = [f"{algus} {p(v['kokku'])} {'punkti' if not voitja else 'punktiga'}"]
        kavad = []
        if v.get("lk") is not None:
            kavad.append(f"lühikava {p(v['lk'])}")
        if v.get("vk") is not None:
            kavad.append(f"vabakava {p(v['vk'])}")
        lause = osad[0] + (f" ({', '.join(kavad)})" if kavad else "") + "."
        out = [lause]
        if len(t) > 1 and t[1]["koht"] == 2 and t[1].get("kokku") is not None:
            out.append(f"Vahe teisega oli {p(v['kokku'] - t[1]['kokku'])} punkti.")
        lk = v.get("lk_koht")
        if lk == 1 and v.get("vk") is not None and v.get("lk") is not None:
            out.append("Ta oli esimene juba pärast lühikava.")
        elif lk and lk > 1:
            out.append(f"Pärast lühikava oli ta {lk}. kohal, vabakavaga tõusis ta esimeseks.")
        for r in t[1:]:
            if r.get("lk_koht") and r["lk_koht"] != r["koht"]:
                kes = self.nimi(r) or f"{r['koht']}. koha sportlane"
                out.append(f"{kes} oli pärast lühikava {r['lk_koht']}., lõpuks {r['koht']}.")
        return out

    def _poodium(self, k: dict) -> str:
        t = [r for r in sorted(k.get("tulemused", []), key=lambda r: r["koht"]) if r["koht"] <= 3 and r.get("kokku") is not None]
        if not t:
            return ""
        osad = [f"{r['koht']}. {self.nimi(r) or '(nimeta)'} {p(r['kokku'])}" for r in t]
        return f"{k['nimi']}: " + "; ".join(osad) + " punkti."

    def _taust(self, v: dict) -> list[str]:
        return self._taust_nimed([self.nimi(r) for k in v.get("klass", []) for r in sorted(k.get("tulemused", []), key=lambda r: r["koht"])])

    def _taust_nimed(self, nimed: list[str]) -> list[str]:
        out = []
        for n in dict.fromkeys(x for x in nimed if x):
            tiitlid = self.lubatud[n].get("tiitlid") or []
            kuld = [t["voistlus"].rsplit(" ", 1)[1] for t in tiitlid if t["koht"] == 1 and t["voistlus"].startswith("Euroopa")]
            muud = [t for t in tiitlid if not (t["koht"] == 1 and t["voistlus"].startswith("Euroopa"))]
            if kuld:
                out.append(f"{n} on Euroopa meister ({', '.join(kuld)}).")
            for t in muud:
                out.append(f"{n}: {t['voistlus']}, {t['koht']}. koht.")
        return out

    def _ajakava(self, v: dict) -> dict | None:
        rid = v.get("ajakava") or []
        if not rid:
            return None
        items = [f"{_paev(a['paev'])}, {a['algus']}–{a['lopp']}: {a['osa']}" for a in rid]
        return {"title": "Ajakava", "items": items}

    def _hooaja_parimad(self, v: dict) -> list[str]:
        """Teadaolevate osalejate (`osalejad`) hooaja parimad ISU võistlustel enne seda võistlust, klasside kaupa."""
        out = []
        for o in v.get("osalejad", []):
            n = self.nimi(o)
            hp = (self.lubatud.get(n) or {}).get("hooaja_parim") if n else None
            if not hp or hp.get("kuupaev", "9999") >= v.get("algus", ""):
                continue
            d = date.fromisoformat(hp["kuupaev"])
            out.append((o.get("klass", ""), -hp["kokku"], f"{o.get('klass', '')}: {n} {p(hp['kokku'])} ({hp['voistlus']}, {d.day}.{d.month}.{d.year})"))
        return [x[2] for x in sorted(out)]

    def _eelvaade(self, v: dict, aj: dict | None) -> dict | None:
        osad, loigud = [], []
        if aj:
            if v.get("markus"):
                aj["items"].append(v["markus"])
            osad.append(aj)
            esimene = v["ajakava"][0]
            loigud.append(f"Võistlus algab {_paev(esimene['paev']).lower()} kell {esimene['algus']} ({esimene['osa'].lower()}).")
        elif v.get("kava"):   # juhendi päevakava ilma kellaaegadeta
            osad.append({"title": "Päevakava (kellaajad lisanduvad, kui korraldaja need avaldab)",
                         "items": [f"{_paev(k['paev'])}: {k['osa']}" for k in v["kava"]]})
            loigud.append(" ".join(f"{_paeval(k['paev'])} on {k['osa']}." for k in v["kava"]))
        if v.get("sissejuhatus"):
            loigud.insert(0, v["sissejuhatus"])
        for pealkiri, voti in (("Järgud ja alad", "kategooriad"), ("Kuidas võistlus käib", "kaik"),
                               ("Osalemiseks vajalik tehniline hinne (juhendi järgi)", "miinimumid")):
            if v.get(voti):
                osad.append({"title": pealkiri, "items": list(v[voti])})
        hp = self._hooaja_parimad(v)
        if hp:
            osad.append({"title": "Eesti uisutajate hooaja parimad ISU võistlustel (punktid kokku)", "items": hp})
            loigud.append(f"Osalejate seas on {len(hp)} Eesti uisutajat, kelle hooaja parim ISU tulemus on teada.")
        taust = self._taust_nimed([self.nimi(o) for o in v.get("osalejad", [])])
        if taust:
            osad.append({"title": "Taust: ISU tiitlivõistlused", "items": taust})
        if not osad:
            return None
        return {"enne": osad, "lugu": {"pealkiri": "Mis toimub", "loigud": loigud or [f"{v['nimi']}: eelvaade."]},
                "markus": MARKUS if self._nimed else MARKUS_NOORED}

    def for_game(self, e, today: date) -> dict | None:
        v = self.kirje(e)
        if not v:
            return None
        self._nimed = nimed_lubatud(v.get("nimi", ""))
        lopp = date.fromisoformat(e.end) if getattr(e, "end", None) else e.start.date()
        klassid = [k for k in v.get("klass", []) if k.get("tulemused")]
        osad = []
        aj = self._ajakava(v)
        if lopp >= today or not klassid:
            return self._eelvaade(v, aj)
        mv = "meistriv" in v["nimi"].casefold()
        loigud = [" ".join(self._klassi_lause(k, mv)) for k in klassid]
        loigud = [x for x in loigud if x]
        poodium = [x for x in (self._poodium(k) for k in klassid) if x]
        if poodium:
            osad.append({"title": "Kolm paremat (punktid kokku)", "items": poodium})
        taust = self._taust(v)
        if taust:
            osad.append({"title": "Taust: ISU tiitlivõistlused", "items": taust})
        if aj:
            osad.append(aj)
        return {"parast": osad, "lugu": {"pealkiri": "Kuidas läks", "loigud": loigud}, "markus": MARKUS}
