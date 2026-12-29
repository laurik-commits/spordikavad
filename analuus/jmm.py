"""Põhja suusaalade juunioride ja U23 MM-i (Otepää 2027) võistluse eelvaade ja kokkuvõte (andmed: `fis_jmm.py`, `data/fis_jmm.json`).

Kalendri võistlus (`kasitsi.toml`, pealkiri „Juunioride ja U23 MM, <ala>: …“, liiga Murdmaasuusatamine | Suusahüpped |
Kahevõistlus) seotakse FIS-i võistlus(t)ega kuupäeva, ala, klassi (juuniorid / U23), soo ja liigi järgi. Ühel kalendri real võib
olla kaks FIS-i võistlust (juunioride sprint: mehed ja naised). Ainult arvutatud faktid FIS-i ametlikest tulemustest, **ilma
nimedeta** (juunioride MM, palju alaealisi):
  - enne: mullune MM (Lillehammer 2026) samal alal: esikolmiku riigid, Eesti parim koht ja võistlejate arv; ala medalid riikide kaupa;
  - pärast: esikolmiku riigid, Eesti kohad, võrdlus mullusega, tänavuse MM-i medalid riikide kaupa (kõik alad).
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from analuus.laskesuusatamine import riik

ALA = {"Murdmaasuusatamine": "CC", "Suusahüpped": "JP", "Kahevõistlus": "NK"}
ALA_NIMI = {"CC": "murdmaasuusatamises", "JP": "suusahüpetes", "NK": "kahevõistluses"}
LIIK = (("tiimisprint", r"^Team Sprint"), ("sprint", r"Sprint Final"), ("eraldistardist", r"Interval"),
        ("ühisstardist", r"Mass Start"), ("teatesõit", r"Relay"), ("normaalmägi", r"^Individual Normal Hill"),
        ("gundersen", r"Gundersen"), ("võistkon", r"^Team Normal Hill"))
SUGU = {"M": "mehed", "W": "naised", "A": ""}
TEHNIKA = {"Classic": "klassikas", "Free": "vabatehnikas"}
KOHAS = {"Lillehammer": "Lillehammeris", "Otepää": "Otepääl"}
PREFIKS = "Juunioride ja U23 MM, "
MARKUS = ("Arvutatud FIS-i ametlikest tulemustest (fis-ski.com), mitte tehisintellekti kirjutatud. "
          "Juunioride MM-il sportlaste nimesid ei näidata.")


def kirjeldus(pealkiri: str) -> str:
    """"20km Mass Start Free" → "20 km vabatehnikas"; muul alal tühi."""
    km = re.match(r"([\d.]+)km", pealkiri)
    t = "" if "/" in pealkiri else next((v for k, v in TEHNIKA.items() if pealkiri.endswith(k)), "")
    return " ".join(x for x in ((km.group(1).replace(".", ",") + " km") if km else "", t) if x)


def kohad(est: list[int]) -> str:
    k = [f"{x}." for x in est if x]
    if not k:
        return ""
    return k[0] if len(k) == 1 else ", ".join(k[:-1]) + " ja " + k[-1]


def medalid(rows: list[list]) -> list[str]:
    """[[koht, riik]] mitmest võistlusest → ["Norra: kuld 2, hõbe 1, pronks 0", ...] (jagatud koht annab mõlemale medali)."""
    c: dict[str, list[int]] = {}
    for k, n in rows:
        if 1 <= k <= 3:
            c.setdefault(n, [0, 0, 0])[k - 1] += 1
    jrk = sorted(c.items(), key=lambda kv: (-kv[1][0], -kv[1][1], -kv[1][2], riik(kv[0])))
    return [f"{riik(n)}: kuld {a}, hõbe {b}, pronks {p}" for n, (a, b, p) in jrk]


class Jmm:
    def __init__(self, data: dict):
        self.d = data or {}
        self.v = self.d.get("voistlused") or {}

    @staticmethod
    def tunnused(e) -> dict | None:
        """Kalendri rea ala, klass, sugu (None = mõlemad) ja liigi muster pealkirjast."""
        if e.sport != "suusatamine" or e.league not in ALA or not e.home.startswith(PREFIKS):
            return None
        h = e.home.lower()
        sugu = "A" if "sega" in h else "W" if ("neidude" in h or "naiste" in h) else "M" if "meeste" in h else None
        muster = next((m for s, m in LIIK if s in h), None)
        if not muster:
            return None
        return {"ala": ALA[e.league], "klass": "U23" if "u23 " in h.split(":", 1)[-1] else "WJC", "sugu": sugu, "muster": muster}

    def leia(self, t: dict, aasta: int, paev: str | None = None) -> list[tuple[str, dict]]:
        out = [(rid, v) for rid, v in self.v.items()
               if v.get("aasta") == aasta and v.get("ala") == t["ala"] and v.get("klass") == t["klass"]
               and (t["sugu"] is None or v.get("sugu") == t["sugu"]) and re.search(t["muster"], v.get("pealkiri", ""))
               and (paev is None or v.get("paev") == paev)]
        return sorted(out, key=lambda kv: kv[1].get("sugu", ""))

    @staticmethod
    def _nimi(e) -> str:
        """"Juunioride ja U23 MM, murdmaa: juunioride sprint klassikas (…)" → "juunioride sprint klassikas (murdmaa)"."""
        ala, _, n = e.home[len(PREFIKS):].split(" (")[0].partition(": ")
        return f"{n} ({ala})"

    @staticmethod
    def _sugu(v: dict, mitu: bool) -> str:
        return f"{SUGU[v['sugu']].capitalize()}: " if mitu and SUGU.get(v.get("sugu")) else ""

    @staticmethod
    def _seas(t: dict) -> str:
        return f"{t['n']} {'võistkonna' if t.get('voistkond') else 'võistleja'} seas"

    @staticmethod
    def _esikolm(t: dict) -> str:
        return ", ".join(f"{k}. {riik(n)}" for k, n in t["esikolm"])

    def _mullu_lause(self, v: dict) -> str:
        t = v["tulemus"]
        kirj = kirjeldus(v.get("pealkiri", ""))
        k = v.get("koht", "")
        s = f"Mullu {KOHAS.get(k, k)}{' (' + kirj + ')' if kirj else ''}: {self._esikolm(t)}."
        if not t["est"]:
            return s + " Eesti võistlejaid polnud."
        k = [x for x in t["est"] if x]
        return s + (f" Eesti parim koht {k[0]}. ({self._seas(t)})." if k else " Eesti ei lõpetanud.")

    def enne(self, e, t: dict, tana: list) -> dict | None:
        mullu = [(r, v) for r, v in self.leia(t, 2026) if v.get("tulemus")]
        if not mullu:
            return None
        mitu = len(mullu) > 1
        loigud = [self._sugu(v, mitu) + self._mullu_lause(v) for _, v in mullu]
        ala_med = medalid([x for v in self.v.values() if v.get("aasta") == 2026 and v.get("ala") == t["ala"]
                           for x in (v.get("tulemus") or {}).get("esikolm", [])])
        koht = mullu[0][1].get("koht", "")
        kuld = Counter(n for v in self.v.values() if v.get("aasta") == 2026 and v.get("ala") == t["ala"]
                       for k, n in (v.get("tulemus") or {}).get("esikolm", []) if k == 1)
        if kuld:
            a = max(kuld.values())
            parimad = sorted(riik(n) for n, x in kuld.items() if x == a)
            kes = parimad[0] if len(parimad) == 1 else ", ".join(parimad[:-1]) + " ja " + parimad[-1]
            loigud.append(f"Mullu {KOHAS.get(koht, koht)} võitis {ALA_NIMI[t['ala']]} kõige rohkem kuldmedaleid "
                          f"{kes} ({a}{', kumbki' if len(parimad) == 2 else ', igaüks' if len(parimad) > 2 else ''}).")
        return {"enne": [{"title": f"Mullune MM ({koht}) {ALA_NIMI[t['ala']]}: medalid riikide kaupa", "items": ala_med}],
                "lugu": {"pealkiri": f"Mis on kaalul: {self._nimi(e)}", "loigud": loigud},
                "markus": MARKUS}

    def parast(self, e, t: dict, tana: list) -> dict:
        mitu = len(tana) > 1
        loigud, parim = [], []
        for _, v in tana:
            r = v["tulemus"]
            s = f"{self._sugu(v, mitu)}{self._esikolm(r)}."
            k = kohad(r["est"])
            if not r["est"]:
                s += " Eesti võistlejaid polnud."
            elif k:
                s += f" Eesti: {k} koht ({self._seas(r)})."
                parim.append(min(x for x in r["est"] if x))
            else:
                s += " Eesti ei lõpetanud."
            mullu = [x for x in self.leia({**t, "sugu": v.get("sugu")}, 2026) if x[1].get("tulemus")]
            if mullu and k:
                mk = [x for x in mullu[0][1]["tulemus"]["est"] if x]
                if mk:
                    s += f" Mullu oli Eesti parim {mk[0]}."
            loigud.append(s)
        paev = tana[0][1]["paev"]
        med = medalid([x for v in self.v.values() if v.get("aasta") == 2027 and v.get("paev", "") <= paev
                       for x in (v.get("tulemus") or {}).get("esikolm", [])])
        nimi = self._nimi(e)
        pea = f"{nimi[0].upper() + nimi[1:]}: " + (f"Eesti parim {min(parim)}." if parim else f"võitis {riik(tana[0][1]['tulemus']['esikolm'][0][1])}"
                                     if tana[0][1]["tulemus"]["esikolm"] else "tulemused")
        return {"parast": [{"title": "MM-i medalid riikide kaupa (seni, kõik alad)", "items": med}],
                "lugu": {"pealkiri": pea, "loigud": loigud}, "markus": MARKUS}

    def for_game(self, e, today: date | None = None) -> dict | None:
        t = self.tunnused(e)
        if not t:
            return None
        tana = self.leia(t, e.start.year, e.start.date().isoformat())
        if tana and all(v.get("tulemus") for _, v in tana):
            return self.parast(e, t, tana)
        if today and e.start.date() < today:
            return None
        return self.enne(e, t, tana)
