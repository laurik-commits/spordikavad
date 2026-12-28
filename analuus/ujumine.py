"""Ujumise Eesti meistrivõistluste kokkuvõte võistluse lehel (andmed: `data/ujumine.json`, toob `ujumine.py`).

Ainult arvutatud faktid ametlikest tulemustest: klubide medalid (ainult vanuseklass „Open“, s.t Eesti MV medalid),
Eesti rekordid, World Aquaticsi punktide parimad, mitu individuaalset tiitlit ühel ujujal, mitu tiitlit võitsid noored.
Nimi ainult `ujumine.py` nimereegli järgi salvestatud ujujal (kindlasti vähemalt 18-aastane); noorem on „<klubi> ujuja“,
ilma sünniaastata. Seos kalendriga võistluse id järgi (sama võistlus, mille järgi tulemused toodi).
"""

from __future__ import annotations

from collections import Counter
from datetime import date

MARKUS = ("Arvutatud Eesti Ujumisliidu ametlikest tulemustest (live.swimrankings.net), mitte tehisintellekti kirjutatud. "
          "Ujuja nimi on ainult siis, kui ta on kindlasti vähemalt 18-aastane; nooremate juures on ainult klubi. "
          "Medalid ja meistritiitlid on täiskasvanute arvestuses (vanuseklassideta).")
ARV = {2: "kaks", 3: "kolm", 4: "neli", 5: "viis", 6: "kuus"}
ALAL = {1: "ühel", 2: "kahel", 3: "kolmel", 4: "neljal", 5: "viiel", 6: "kuuel"}


def nimetus(r: dict) -> str:
    """{"sugu": "naiste", "ala": "50 m liblikat"} → "naiste 50 m liblikat"; segateade ilma soota."""
    return f"{r['sugu']} {r['ala']}".strip()


def aeg(s: str) -> str:
    """"1:52.82" → "1:52,82"."""
    return s.replace(".", ",")


def _loetelu(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " ja " + xs[-1]


def _omastav(klubi: str) -> str:
    """Klubi nimi omastavas lauses „<klubi> ujuja“: „Kalevi Ujumiskool“ → „Kalevi Ujumiskooli“, muu jääb samaks."""
    for nim, om in (("kool", "kooli"), ("club", "clubi")):
        if klubi.endswith(nim):
            return klubi[: -len(nim)] + om
    return klubi


def kes(r: dict) -> str:
    return r.get("nimi") or f"{_omastav(r['klubi'])} ujuja"


def _medalid(n: int) -> str:
    return "1 medal" if n == 1 else f"{n} medalit"


class Ujumine:
    def __init__(self, data: dict):
        self.v = (data or {}).get("voistlused", {})

    def kirje(self, e) -> dict | None:
        return self.v.get(e.id) if e.sport == "ujumine" else None

    # ---- laused ----
    def _klubid(self, tabel: list[dict]) -> str:
        if not tabel:
            return ""
        a = tabel[0]
        lause = f"Enim Eesti meistritiitleid võitis {a['klubi']} ({a['kuld']} kulda, kokku {_medalid(a['kuld'] + a['hobe'] + a['pronks'])})."
        kokku = max(tabel, key=lambda t: (t["kuld"] + t["hobe"] + t["pronks"], t["kuld"]))
        n = kokku["kuld"] + kokku["hobe"] + kokku["pronks"]
        if kokku["klubi"] != a["klubi"] and n > a["kuld"] + a["hobe"] + a["pronks"]:
            lause += f" Kõige rohkem medaleid kogus {kokku['klubi']} ({n}, neist {kokku['kuld']} kulda)."
        return lause

    def _rekordid(self, rek: dict, lyhendid: dict) -> str:
        alad: dict[tuple, list[dict]] = {}
        for r in rek.get("eesti") or []:
            alad.setdefault((r["sugu"], r["ala"], r["teade"]), []).append(r)
        osad = []
        for (_, _, teade), rr in alad.items():
            viimane = rr[-1]
            klubi = viimane.get("klubi") or lyhendid.get(viimane["klubi_lyh"], viimane["klubi_lyh"])
            kes_ = f"{_omastav(klubi)} nelik" if teade else (viimane.get("nimi") or f"{_omastav(klubi)} ujuja")
            kord = f", parandati {ARV.get(len(rr), len(rr))} korda, lõpuks" if len(rr) > 1 else ","
            osad.append(f"{nimetus(viimane)} ({kes_}{kord} {aeg(viimane['aeg'])})")
        laused = []
        if len(osad) > 1:
            laused.append(f"Eesti rekord sündis {ALAL.get(len(osad), len(osad))} alal: " + "; ".join(osad) + ".")
        elif osad:
            laused.append(f"Eesti rekord sündis alal {osad[0]}.")
        n = rek.get("vanuseklassi") or 0
        if n:
            laused.append(f"Lisaks tuli {n} Eesti vanuseklassi {'rekord' if n == 1 else 'rekordit'}.")
        return " ".join(laused)

    def _parimad(self, parimad: list[dict]) -> str:
        osad = []
        for sugu, sona in (("naiste", "naistest"), ("meeste", "meestest")):
            p = next((r for r in parimad if r["sugu"] == sugu and r["koht"] == 1), None)
            if p:
                osad.append(f"{sona} {kes(p)} ({p['ala']} {aeg(p['aeg'])}, {p['punktid']} punkti)")
        return f"World Aquaticsi punktitabeli järgi olid parimad {_loetelu(osad)}." if osad else ""

    def _mitu(self, medalid: list[dict]) -> str:
        c = Counter(r["nimi"] for r in medalid if r["koht"] == 1 and not r["teade"] and r.get("nimi"))
        if not c:
            return ""
        top = max(c.values())
        if top < 2:
            return ""
        nimed = sorted(n for n, k in c.items() if k == top)
        tiitlit = f"{ARV.get(top, top)} individuaalset meistritiitlit"
        if len(nimed) == 1:
            return f"{nimed[0]} võitis {tiitlit}."
        return f"{tiitlit.capitalize()} võitsid {_loetelu(nimed)}."

    def _noored(self, medalid: list[dict]) -> str:
        osad = []
        for sugu, sona in (("naiste", "Naiste"), ("meeste", "meeste")):
            kuld = [r for r in medalid if r["koht"] == 1 and not r["teade"] and r["sugu"] == sugu]
            alad = {(r["nr"]) for r in kuld}
            noored = {r["nr"] for r in kuld if r.get("noor")}
            if alad:
                osad.append((sona, len(noored), len(alad)))
        if not osad or not any(n for _, n, _ in osad):
            return ""
        a = osad[0]
        lause = f"{a[0]} {a[2]} individuaalalast võitsid {a[1]} kuni 18-aastased ujujad"
        if len(osad) > 1:
            b = osad[1]
            lause += f", {b[0]} {b[2]}-st {b[1]}" if b[1] else f", {b[0]}l mitte ühelgi"
        return lause + "."

    # ---- loetelud ----
    @staticmethod
    def _meistrid(medalid: list[dict]) -> list[str]:
        out = []
        for r in medalid:
            if r["koht"] != 1:
                continue
            kes_ = r["klubi"] if r["teade"] else (f"{r['nimi']} ({r['klubi']})" if r.get("nimi") else f"{_omastav(r['klubi'])} ujuja")
            n = nimetus(r)
            out.append(f"{n[0].upper()}{n[1:]}: {kes_}, {aeg(r['aeg'])}")
        return out

    @staticmethod
    def _tabel(tabel: list[dict], n: int = 8) -> list[str]:
        return [f"{t['klubi']}: kuld {t['kuld']}, hõbe {t['hobe']}, pronks {t['pronks']}" for t in tabel[:n]]

    def for_game(self, e, today: date) -> dict | None:
        v = self.kirje(e)
        if not v or not v.get("medalid"):
            return None
        from ujumine import klubide_tabel   # noqa: PLC0415 - sama arvutus, mis toomisel
        m = v["medalid"]
        tabel = klubide_tabel(m)
        loigud = [x for x in (self._klubid(tabel), self._rekordid(v.get("rekordid") or {}, v.get("lyhendid") or {}), self._parimad(v.get("parimad") or []),
                              self._mitu(m), self._noored(m)) if x]
        osad = [{"title": "Klubide medalid (täiskasvanute arvestus)", "items": self._tabel(tabel)},
                {"title": "Eesti meistrid", "items": self._meistrid(m)}]
        if v.get("url"):
            osad.append({"title": "Allikas", "items": [f"Ametlikud tulemused: {v['url']}"]})
        return {"parast": osad, "lugu": {"pealkiri": "Kuidas läks", "loigud": loigud}, "markus": MARKUS}
