"""Kergejõustiku võistluse lehe eelvaade (eelmine kord) ja kokkuvõte (tänavu) EKJL-i ametlikest tulemustest.

Andmed: `data/kergejoustik.json` (kirjutab `kergejoustik.uuenda` võrguga ehitusel), seos `kergejoustik.toml` kaudu.
Ainult arvutatud faktid: osalejate ja klubide arv, alade võitjate tulemused ja klubid, mitmevõistluse kokkuvõte,
klubide punktiarvestus (karikavõistlused), klubide alavõidud. Nimi ainult siis, kui see on salvestatud (nimereegel:
täiskasvanute Eesti MV, vähemalt 18-aastane, vt `kergejoustik.py`).
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

MARKUS = ("Arvutatud Eesti Kergejõustikuliidu ametlikest tulemustest (ekjl.ee), mitte tehisintellekti kirjutatud. "
          "Sportlase nimi on ainult täiskasvanute Eesti meistrivõistlustel vähemalt 18-aastastel sportlastel.")
KUUL = ["jaanuaril", "veebruaril", "märtsil", "aprillil", "mail", "juunil", "juulil", "augustil", "septembril", "oktoobril",
        "novembril", "detsembril"]
SUGU = {"M": "mehed", "N": "naised", "P": "poisid", "T": "tüdrukud"}
RIIK = {"LAT": "Läti", "LTU": "Leedu", "FIN": "Soome", "SWE": "Rootsi", "NOR": "Norra", "DEN": "Taani", "GER": "Saksamaa",
        "POL": "Poola", "UKR": "Ukraina", "POR": "Portugal", "SGP": "Singapur", "USA": "USA", "GBR": "Suurbritannia",
        "FRA": "Prantsusmaa", "ESP": "Hispaania", "ITA": "Itaalia", "NED": "Holland", "BEL": "Belgia", "CZE": "Tšehhi",
        "SVK": "Slovakkia", "HUN": "Ungari", "SUI": "Šveits", "AUT": "Austria", "ISL": "Island", "IRL": "Iirimaa"}
_KOKKU = re.compile(r"^\d+-võistlus$", re.I)
MITMEV = {"3": "kolmevõistlus", "4": "nelivõistlus", "5": "viievõistlus", "6": "kuuevõistlus", "7": "seitsmevõistlus", "10": "kümnevõistlus"}


def paev(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day}. {KUUL[d.month - 1]} {d.year}"


def klubi(k: str) -> str:
    return RIIK.get(k, k)


def ala(a: dict) -> str:
    nimi = " ".join(w for w in a["ala"].split() if "/" not in w)            # tõkete kõrgus ja vahe välja
    if _KOKKU.match(nimi):
        nimi = MITMEV.get(nimi.split("-")[0], nimi)
    nimi = re.sub(r"(\d)m\b", r"\1 m", nimi)
    nimi = re.sub(r"(\d)kg\b", r"\1 kg", nimi)
    kes = SUGU.get(a["sugu"], a["sugu"])
    if a.get("klass"):
        kes = f"{kes} {a['klass']}"
    return f"{kes.capitalize()}, {nimi[:1].lower()}{nimi[1:]}"


def tulemus(a: dict) -> str:
    v = a["voitja"]
    t = v["tulemus"]
    if _KOKKU.match(a["ala"]):
        t = f"{t} punkti"
    elif v.get("punktid"):
        t = f"{t} ({v['punktid']} p)"
    kes = f"{v['nimi']} ({klubi(v['klubi'])})" if v.get("nimi") else klubi(v["klubi"])
    return f"{t}, {kes}"


def _loetelu(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " ja " + xs[-1]


class Kergejoustik:
    def __init__(self, data: dict):
        data = data or {}
        self.pdf = data.get("pdf", {})
        self.v = data.get("voistlused", {})

    # ---- laused ----
    @staticmethod
    def _osalejad(k: dict, eelmine: bool) -> str:
        riike = {a["voitja"]["klubi"] for a in k["alad"]} & set(RIIK)
        kust = "klubist ja riigist" if riike else "klubist"
        algus = f"Eelmisel korral ({paev(k['paev'])})" if eelmine else "Tänavu"
        return f"{algus} võistles {k['osalejaid']} sportlast {k['klubisid']} {kust}."

    @staticmethod
    def _kokku(alad: list[dict]) -> str:
        osad = []
        for a in alad:
            v = a["voitja"]
            kes = v.get("nimi") or f"{klubi(v['klubi'])} sportlane"
            n = a["ala"].split("-")[0]
            nimetus = MITMEV[n][:-1] + "se" if n in MITMEV else a["ala"]
            klass = f" {a['klass']}" if a.get("klass") else ""
            sugu = {"M": "meeste", "N": "naiste", "P": "poiste", "T": "tüdrukute"}.get(a["sugu"], "")
            osad.append(f"{sugu}{klass} {nimetus} {kes}" + (f" ({klubi(v['klubi'])})" if v.get("nimi") else "") + f" {v['tulemus']} punktiga")
        return f"Võitsid {_loetelu(osad)}." if osad else ""

    @staticmethod
    def _punktid(tabelid: list[dict]) -> str:
        osad = []
        for t in tabelid:
            if not t["read"]:
                continue
            a = t["read"][0]
            arvestus = t["nimi"].split()[0].lower()
            lause = f"{arvestus} arvestuses {a['klubi']} ({a['punktid']} punkti"
            if len(t["read"]) > 1:
                b = t["read"][1]
                lause += f", teine {b['klubi']} {b['punktid']}"
            osad.append(lause + ")")
        return f"Klubide punktiarvestuse võitis {_loetelu(osad)}." if osad else ""

    @staticmethod
    def _alavoidud(alad: list[dict]) -> tuple[str, list[str]]:
        c = Counter(klubi(a["voitja"]["klubi"]) for a in alad)
        if not c:
            return "", []
        top = c.most_common()
        parimad = [k for k, n in top if n == top[0][1]]
        if len(parimad) == 1:
            lause = f"{len(alad)} alast võitis kõige rohkem {parimad[0]} ({top[0][1]})."
        else:
            lause = f"{len(alad)} alast võitsid kõige rohkem ({top[0][1]}) {_loetelu(parimad)}."
        return lause, [f"{k}: {n}" for k, n in top[:8]]

    # ---- leht ----
    def _osad(self, k: dict, eelmine: bool) -> tuple[list[str], list[dict]]:
        alad = k.get("alad", [])
        kokku = [a for a in alad if _KOKKU.match(a["ala"])]
        taisk = [a for a in alad if not a.get("klass")]
        loigud = [self._osalejad(k, eelmine)]
        osad: list[dict] = []
        if kokku:
            loigud.append(self._kokku(kokku))
            osad.append({"title": "Mitmevõistluse võitjad", "items": [f"{ala(a)}: {tulemus(a)}" for a in kokku]})
        if k.get("punktid"):
            loigud.append(self._punktid(k["punktid"]))
            for t in k["punktid"]:
                osad.append({"title": t["nimi"], "items": [f"{r['koht']}. {r['klubi']}: {r['punktid']}" for r in t["read"][:5]]})
        if not kokku and taisk and not k.get("punktid"):   # karikavõistlusel on tähtsam klubide arvestus
            osad.append({"title": "Alade võitjad (täiskasvanud)", "items": [f"{ala(a)}: {tulemus(a)}" for a in taisk]})
        if not kokku and not taisk and alad:
            lause, tabel = self._alavoidud(alad)
            loigud.append(lause)
            osad.append({"title": "Klubide alavõidud", "items": tabel})
        osad.append({"title": "Allikas", "items": [f"Ametlikud tulemused: {k['url']}"]})
        return [x for x in loigud if x], osad

    def for_game(self, e, today: date) -> dict | None:
        if e.sport != "kergejoustik":
            return None
        kirje = self.v.get(e.id)
        if not kirje:
            return None
        tana = self.pdf.get(kirje.get("tulemused", ""))
        if tana:
            loigud, osad = self._osad(tana, eelmine=False)
            return {"parast": osad, "lugu": {"pealkiri": "Kuidas läks", "loigud": loigud}, "markus": MARKUS}
        eel = self.pdf.get(kirje.get("eelmine", ""))
        if eel:
            loigud, osad = self._osad(eel, eelmine=True)
            return {"enne": osad, "lugu": {"pealkiri": "Eelmine kord", "loigud": loigud}, "markus": MARKUS}
        return None
