"""Kahevõistluse MK Otepää etapi eelvaade ja kokkuvõte (andmed: `fis_nk.py`, `data/fis_kahevoistlus.json`).

Kalendri võistlus (`kasitsi.toml`, liiga „Kahevõistlus“, pealkiri „Kahevõistluse MK: naiste|meeste <liik> …“) seotakse FIS-i
võistlusega kuupäeva, soo ja liigi järgi (ainult Eestis peetav etapp). Ainult arvutatud faktid FIS-i ametlikest tulemustest:
  - enne: hooaja võidud (enim võite, sama liigi võidud), MK üldarvestuse esikolmik, Eesti sportlased üldarvestuses ja poodiumid,
    mullune sama koha sama liigi võistlus (võitja, teine ja vahe, Eesti parim);
  - pärast: esikolmik vahedega, Eesti kohad, hooaja võitude seis pärast seda võistlust.
Nimi on andmetes ainult täiskasvanul (fis_nk.py); nimeta sportlane on „<riik> sportlane“. Kihlveosõnu ei kasutata.
"""

from __future__ import annotations

from collections import Counter
from datetime import date

from analuus.laskesuusatamine import riik

LIIK = {"MS": "ühisstart", "GU": "Gundersen", "IC": "kompaktvõistlus", "ER": "väljalangemisvõistlus"}
LIIK_SONA = (("ühisstart", "MS"), ("gundersen", "GU"), ("kompakt", "IC"), ("väljalangemis", "ER"))
LIIK_GEN = {"MS": "ühisstardi", "GU": "Gunderseni", "IC": "kompaktvõistluse", "ER": "väljalangemisvõistluse"}
SUGU = {"M": "meeste", "W": "naiste"}
KOHT = {"Otepaa": "Otepää", "Schonach": "Schonach", "Lake Placid": "Lake Placid"}
MARKUS = ("Arvutatud FIS-i ametlikest tulemustest (fis-ski.com), mitte tehisintellekti kirjutatud. "
          "Sportlase nimi on ainult täiskasvanud sportlastel.")


def koht(n: str) -> str:
    return KOHT.get(n, n)


def kes(r: dict) -> str:
    return f"{r['nimi']} ({riik(r['riik'])})" if r.get("nimi") else f"{riik(r['riik'])} sportlane"


def vahe(v: str) -> str:
    """"+1:21.9" → "1.21,9", "+0.5" → "0,5 s"."""
    v = (v or "").lstrip("+")
    if not v:
        return ""
    if ":" in v:
        m, s = v.rsplit(":", 1)
        return f"{m}.{s.replace('.', ',')}"
    return f"{v.replace('.', ',')} s"


class Kahevoistlus:
    def __init__(self, data: dict):
        self.d = data or {}
        self.v = self.d.get("voistlused") or {}

    def race_for(self, e) -> tuple[str, dict] | None:
        if e.sport != "suusatamine" or e.league != "Kahevõistlus" or not e.home.startswith("Kahevõistluse MK:"):
            return None
        h = e.home.lower()
        sugu = "W" if "naiste" in h else "M" if "meeste" in h else ""
        lk = next((k for s, k in LIIK_SONA if s in h), "")
        paev = e.start.date().isoformat()
        for rid, v in self.v.items():
            if v.get("riik") == "EST" and v.get("paev") == paev and v.get("sugu") == sugu and (not lk or v.get("liik") == lk):
                return rid, v
        return None

    def _hooaeg(self, v: dict, enne: str) -> list[tuple[str, dict]]:
        return sorted(((r, x) for r, x in self.v.items() if x.get("hooaeg") == v["hooaeg"] and x.get("sugu") == v["sugu"]
                       and x.get("tulemus") and x["paev"] < enne), key=lambda kv: (kv[1]["paev"], kv[1].get("kell", "")))

    def _voidud(self, v: dict, enne: str) -> list[str]:
        hooaeg = self._hooaeg(v, enne)
        if not hooaeg:
            return []
        voitjad = Counter()
        nimed = {}
        sama = Counter()
        n_sama = 0
        for _, x in hooaeg:
            w = next((r for r in x["tulemus"]["esikolm"] if r["koht"] == 1), None)
            if not w:
                continue
            k = w.get("nimi") or f"?{w['riik']}"
            voitjad[k] += 1
            nimed[k] = w
            if x["liik"] == v["liik"]:
                n_sama += 1
                sama[k] += 1
        out = []
        if voitjad:
            k, n = voitjad.most_common(1)[0]
            jagatud = [x for x, c in voitjad.items() if c == n]
            if len(jagatud) == 1 and nimed[k].get("nimi"):
                lisa = ""
                g = LIIK_GEN[v["liik"]]
                if sama[k] and sama[k] == n_sama and n_sama > 1:
                    lisa = f", nende hulgas kõik {n_sama} {g} võistlust"
                out.append(f"Hooaja {len(hooaeg)} MK-võistlusest on enim võitnud {kes(nimed[k])}: {n} võitu{lisa}.")
            else:
                out.append(f"Hooaja {len(hooaeg)} MK-võistlusel on olnud {len(voitjad)} eri võitjat.")
        return out

    def _yld(self, v: dict) -> list[str]:
        y = (self.d.get("yldarvestus") or {}).get(v["sugu"])
        if not y or not y.get("read"):
            return []
        top = [r for r in y["read"] if r["koht"] <= 3]
        if not top:
            return []
        osad = [f"{r['koht']}. {kes(r)} {r['punkte']} punkti" for r in top]
        return [f"MK üldarvestus ({y['voistlusi']} võistlust {y['kokku']}-st): " + ", ".join(osad) + "."]

    def _eesti(self, v: dict, enne: str) -> list[str]:
        y = (self.d.get("yldarvestus") or {}).get(v["sugu"]) or {}
        out = []
        for r in (x for x in y.get("read", []) if x["riik"] == "EST" and x.get("nimi")):
            podium, parim = [], None
            for _, x in self._hooaeg(v, enne):
                for e in x["tulemus"]["est"]:
                    if e.get("nimi") == r["nimi"] and e.get("koht"):
                        parim = min(parim or 999, e["koht"])
                        if e["koht"] <= 3:
                            podium.append(f"{e['koht']}. ({koht(x['koht'])}, {LIIK[x['liik']]})")
            lause = f"{r['nimi']} on MK üldarvestuses {r['koht']}. ({r['punkte']} punkti)."
            if podium:
                lause += f" Poodiumil sel hooajal {len(podium)} korda: " + ", ".join(podium) + "."
            elif parim:
                lause += f" Parim koht sel hooajal: {parim}."
            out.append(lause)
        return out

    def _mullu(self, v: dict) -> list[str]:
        eelmine = [x for x in self.v.values() if x.get("hooaeg") == v["hooaeg"] - 1 and x.get("riik") == "EST"
                   and x.get("sugu") == v["sugu"] and x.get("tulemus")]
        sama = next((x for x in eelmine if x["liik"] == v["liik"]), None)
        out = []
        if sama:
            t = sama["tulemus"]
            w = next((r for r in t["esikolm"] if r["koht"] == 1), None)
            s2 = next((r for r in t["esikolm"] if r["koht"] == 2), None)
            if w:
                lause = f"Mullu võitis {koht(sama['koht'])} {LIIK_GEN[sama['liik']]} võistluse {kes(w)}"
                if s2:
                    lause += f", teine oli {kes(s2)}" + (f", {vahe(s2['vahe'])} taga" if s2.get("vahe") else "")
                out.append(lause + ".")
        voidud = Counter(next((r.get("nimi") for r in x["tulemus"]["esikolm"] if r["koht"] == 1), "") for x in eelmine)
        if len(eelmine) >= 2 and len(voidud) == 1 and next(iter(voidud)):
            out.append(f"Mullu võitis {next(iter(voidud))} {koht(eelmine[0]['koht'])} etapil kõik {len(eelmine)} {SUGU[v['sugu']]} võistlust.")
        est = {}
        for x in sorted(eelmine, key=lambda x: x["paev"]):
            for r in x["tulemus"]["est"]:
                if r.get("nimi") and r.get("koht"):
                    est.setdefault(r["nimi"], []).append(f"{LIIK[x['liik']]} {r['koht']}.")
        for n, kohad in est.items():
            out.append(f"{n} oli mullu {koht(eelmine[0]['koht'])} etapil: " + ", ".join(kohad[:-1] + [kohad[-1][:-1]]) + ".")
        return out

    def enne(self, rid: str, v: dict) -> dict:
        nimi = f"{SUGU[v['sugu']]} {LIIK[v['liik']]}"
        loigud = self._voidud(v, v["paev"]) + self._yld(v) + self._eesti(v, v["paev"]) + self._mullu(v)
        if not loigud:
            return None
        hooaeg = [self._rida(x) for _, x in self._hooaeg(v, v["paev"])]
        return {"enne": [{"title": f"Hooaja MK-võistlused ({SUGU[v['sugu']]})", "items": hooaeg}],
                "lugu": {"pealkiri": f"Mis on kaalul: {nimi}", "loigud": loigud}, "markus": MARKUS}

    def _rida(self, x: dict) -> str:
        t = x["tulemus"]
        w = next((r for r in t["esikolm"] if r["koht"] == 1), None)
        est = [r for r in t["est"] if r.get("koht")]
        e = min(est, key=lambda r: r["koht"]) if est else None
        lisa = f"; parim eestlane {e['koht']}.{' (' + e['nimi'] + ')' if e.get('nimi') else ''}" if e else ""
        return f"{koht(x['koht'])}, {LIIK[x['liik']]}: võitis {kes(w) if w else '?'}{lisa}."

    def parast(self, rid: str, v: dict) -> dict:
        t = v["tulemus"]
        nimi = f"{SUGU[v['sugu']]} {LIIK[v['liik']]}"
        w = next((r for r in t["esikolm"] if r["koht"] == 1), None)
        suur = nimi[0].upper() + nimi[1:]
        pealkiri = f"{suur}: võitis {kes(w)}" if w else suur
        poodium = []
        for r in sorted(t["esikolm"], key=lambda r: r["koht"]):
            poodium.append(f"{r['koht']}. {kes(r)}" + (f", {vahe(r['vahe'])} taga" if r.get("vahe") else ""))
        loigud = [f"Võistlejaid {t['n']}. " + "; ".join(poodium) + "."]
        est = [r for r in t["est"] if r.get("koht")]
        if est:
            loigud.append("Eestlased: " + "; ".join(f"{r.get('nimi') or 'Eesti sportlane'} {r['koht']}."
                                                     + (f", {vahe(r['vahe'])} taga" if r.get("vahe") else "") for r in est) + ".")
        loigud += self._voidud(v, "9999")
        return {"parast": [{"title": f"Hooaja MK-võistlused ({SUGU[v['sugu']]})",
                            "items": [self._rida(x) for _, x in self._hooaeg(v, "9999")]}],
                "lugu": {"pealkiri": pealkiri, "loigud": loigud}, "markus": MARKUS}

    def for_game(self, e, today: date | None = None) -> dict | None:
        m = self.race_for(e)
        if not m:
            return None
        rid, v = m
        if v.get("tulemus"):
            return self.parast(rid, v)
        if today and e.start.date() < today:
            return None
        return self.enne(rid, v)
