"""Laskesuusatamise MM-i võistluse eelvaade ja kokkuvõte Eesti vaates (andmed: `ibu.py`, `data/ibu.json`).

Kalendri võistlus (`kasitsi.toml`, liiga „Laskesuusatamine“, pealkiri „Laskesuusatamise MM: …“) seotakse IBU võistlusega
algusaja järgi (sama minut UTC-s). Ainult arvutatud faktid IBU ametlikest tulemustest:
  - enne: Eesti sama ala tulemused sel hooajal (MK), hooaja parim koht, rahvaste karikas;
  - pärast: Eesti koht, vahe võitjaga, tiirutöö, võrdlus hooaja sama alaga, esikolmiku riigid, MM-i medalid riikide kaupa.
Nimi ainult `ibu.py` nimereegli järgi (täiskasvanu, vanus teada); muidu „Eesti sportlane“.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from ibu import EST, kood

ALA = {"SP": "sprint", "PU": "jälitussõit", "IN": "individuaalsõit", "MS": "ühisstart", "RL": "teatesõit", "SR": "segapaaride teatesõit",
       "SI": "lühendatud individuaalsõit"}
SUGU = {"M": "meeste", "W": "naiste", "X": ""}
RIIK = {"AUT": "Austria", "BEL": "Belgia", "BUL": "Bulgaaria", "CAN": "Kanada", "CHN": "Hiina", "CZE": "Tšehhi", "EST": "Eesti",
        "FIN": "Soome", "FRA": "Prantsusmaa", "GBR": "Suurbritannia", "GER": "Saksamaa", "ITA": "Itaalia", "JPN": "Jaapan",
        "KAZ": "Kasahstan", "KOR": "Lõuna-Korea", "LAT": "Läti", "LTU": "Leedu", "MDA": "Moldova", "NOR": "Norra", "POL": "Poola",
        "ROU": "Rumeenia", "SLO": "Sloveenia", "SUI": "Šveits", "SVK": "Slovakkia", "SWE": "Rootsi", "UKR": "Ukraina", "USA": "USA",
        "AUS": "Austraalia", "CRO": "Horvaatia", "SRB": "Serbia", "BRA": "Brasiilia", "ESP": "Hispaania", "GRE": "Kreeka"}
KOHT = {"Otepaa": "Otepää", "Nove Mesto na Morave": "Nové Město", "Antholz-Anterselva": "Antholz", "Oestersund": "Östersund",
        "Oslo Holmenkollen": "Holmenkollen", "Le Grand Bornand": "Le Grand-Bornand"}
MARKUS = ("Arvutatud IBU ametlikest tulemustest (biathlonresults.com), mitte tehisintellekti kirjutatud. "
          "Sportlase nimi on ainult täiskasvanud sportlastel.")


def riik(n: str | None) -> str:
    return RIIK.get(n or "", n or "")


def ala_nimi(race_id: str) -> str:
    sugu, ala = kood(race_id)
    if sugu == "X":
        return "segateatesõit" if ala == "RL" else ALA.get(ala, ala)
    return f"{SUGU[sugu]} {ALA.get(ala, ala)}"


def vahe(b: str | None) -> str:
    """"+3:22.1" → "3.22,1"; "+30.0" → "30,0 s"."""
    b = (b or "").lstrip("+")
    if not b or b == "0.0":
        return ""
    if ":" in b:
        m, s = b.rsplit(":", 1)
        return f"{m}.{s.replace('.', ',')}"
    return f"{b.replace('.', ',')} s"


def _aeg(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class Laskesuusatamine:
    def __init__(self, data: dict):
        self.d = data or {}
        self.v = self.d.get("voistlused") or {}
        self.sp = self.d.get("sportlased") or {}

    def race_for(self, e) -> tuple[str, dict] | None:
        if e.sport != "suusatamine" or e.league != "Laskesuusatamine" or e.time_tbc:
            return None
        algus = e.start.astimezone(timezone.utc)
        for rid, v in self.v.items():
            if v.get("mm") and v.get("algus") and _aeg(v["algus"]) == algus:
                return rid, v
        return None

    def kes(self, ibuid: str | None, paev: str) -> str:
        sp = self.sp.get(ibuid or "") or {}
        if sp.get("nimi") and sp.get("taisealine") and sp["taisealine"] <= paev:
            return sp["nimi"]
        return ""

    # ---- hooaja ülevaade ----
    def _mk(self, sugu: str, ala: str | None, enne: str) -> list[tuple[str, dict]]:
        out = []
        for rid, v in self.v.items():
            t = v.get("tulemus")
            if not t or v.get("algus", "") >= enne:
                continue
            s, a = kood(rid)
            if s == sugu and (ala is None or a == ala):
                out.append((rid, v))
        return sorted(out, key=lambda x: x[1]["algus"])

    def _rida(self, rid: str, v: dict) -> str:
        t = v["tulemus"]
        koht = KOHT.get(v.get("koht"), v.get("koht"))
        team = kood(rid)[1] in ("RL", "SR")
        pea = [r for r in t["est"] if "koht" in r]
        if team:
            if not pea or not pea[0].get("koht"):
                return f"{koht}: Eesti ei lõpetanud ({t['n']} võistkonda)."
            r = pea[0]
            lisa = f", võitjast {vahe(r.get('vahe'))} maas" if vahe(r.get("vahe")) else ""
            return f"{koht}: Eesti {r['koht']}. koht {t['n']} võistkonna seas{lisa}, tiirus {tiir_teade(r.get('tiir'))}."
        koh = [r for r in pea if r.get("koht")]
        if not koh:
            return f"{koht}: Eesti sportlasi lõpetanute seas polnud ({t['n']} startijat)."
        b = min(koh, key=lambda r: r["koht"])
        nm = self.kes(b.get("ibuid"), v["algus"][:10])
        return (f"{koht}: parim eestlane {b['koht']}. koht{f' ({nm})' if nm else ''} {t['n']} startija seas; "
                f"Eesti sportlasi {len(pea)}, 40 parema hulka jõudis {sum(1 for r in koh if r['koht'] <= 40)}.")

    def _parim(self, sugu: str, enne: str) -> str | None:
        best = None
        for rid, v in self._mk(sugu, None, enne):
            if kood(rid)[1] in ("RL", "SR"):
                continue
            for r in v["tulemus"]["est"]:
                if r.get("koht") and (best is None or r["koht"] < best[0]):
                    best = (r["koht"], rid, v, r)
        if not best:
            return None
        k, rid, v, r = best
        nm = self.kes(r.get("ibuid"), v["algus"][:10])
        return (f"Eesti {SUGU[sugu]} parim individuaalne koht sel hooajal: {k}. ({ALA.get(kood(rid)[1])}, "
                f"{KOHT.get(v['koht'], v['koht'])}{', ' + nm if nm else ''}).")

    def _karikas(self, sugu: str) -> list[str]:
        out = []
        kar = self.d.get("rahvaste_karikas") or {}
        for s in (("M", "W") if sugu == "X" else (sugu,)):
            k = kar.get(s)
            if k and k.get("koht"):
                out.append(f"Rahvaste karikas ({SUGU[s]}, {k['voistlusi']} võistluse järel): Eesti {k['koht']}. koht {k['n']} riigi seas, "
                           f"{k['punkte']} punkti; esimene {riik(k['liider'])} {k['liidri_punkte']} punktiga.")
        return out

    def enne(self, rid: str, v: dict) -> dict:
        sugu, ala = kood(rid)
        nimi = ala_nimi(rid)
        km = v.get("km") or ""
        km_t = f", {km.replace('x', ' × ').replace('.', ',')} km" if km else ""
        sama = self._mk(sugu, ala, v["algus"])
        loigud = []
        if sama:
            loigud.append(f"Sel hooajal MK-l samal alal ({len(sama)} võistlus{'t' if len(sama) != 1 else ''}): " + " ".join(self._rida(r, x) for r, x in sama))
        else:
            loigud.append(f"Sel hooajal pole MK-l {nimi} veel peetud, seega võrdlust samal alal pole.")
        parimad = [p for p in (self._parim(s, v["algus"]) for s in (("M", "W") if sugu == "X" else (sugu,))) if p]
        loigud += parimad
        kar = self._karikas(sugu)
        osad = [{"title": f"Eesti sel hooajal: {nimi}", "items": [self._rida(r, x) for r, x in sama]},
                {"title": "Rahvaste karikas", "items": kar}]
        return {"enne": osad, "lugu": {"pealkiri": f"Mis on kaalul: {nimi}{km_t}", "loigud": loigud + kar[:1]},
                "markus": MARKUS}

    def parast(self, rid: str, v: dict) -> dict:
        t = v["tulemus"]
        sugu, ala = kood(rid)
        nimi = ala_nimi(rid)
        paev = v["algus"][:10]
        team = ala in ("RL", "SR")
        pea = [r for r in t["est"] if "koht" in r]
        loigud = []
        if team:
            r = pea[0] if pea else None
            if r and r.get("koht"):
                lisa = f", võitjast {vahe(r.get('vahe'))} maas" if vahe(r.get("vahe")) else ""
                pealkiri = f"{nimi.capitalize()}: Eesti {r['koht']}."
                loigud.append(f"Eesti oli {r['koht']}. kohal {t['n']} võistkonna seas{lisa}. Tiirus {tiir_teade(r.get('tiir'))}.")
                vah = [x for x in t["est"] if "vahetus" in x]
                if vah:
                    osad = []
                    for x in sorted(vah, key=lambda x: x.get("vahetus") or 0):
                        nm = self.kes(x.get("ibuid"), paev) or "Eesti sportlane"
                        aeg = f"vahetuse {x['vahetuse_koht']}. aeg, " if x.get("vahetuse_koht") else ""
                        osad.append(f"{x['vahetus']}. {nm} ({aeg}tiir {x.get('tiir')})")
                    loigud.append("Vahetused: " + "; ".join(osad) + ".")
            else:
                pealkiri = f"{nimi.capitalize()}: Eesti ei lõpetanud"
                loigud.append(f"Eesti võistkond ei jõudnud lõpuni ({t['n']} võistkonda).")
        else:
            koh = sorted((r for r in pea if r.get("koht")), key=lambda r: r["koht"])
            if koh:
                b = koh[0]
                pealkiri = f"{nimi.capitalize()}: parim eestlane {b['koht']}."
                read = []
                for r in koh:
                    n2 = self.kes(r.get("ibuid"), paev) or "Eesti sportlane"
                    ml = r.get("tiir")
                    read.append(f"{n2} {r['koht']}. ({ml} möödalask{'u' if ml != '1' else ''})")
                loigud.append(f"Startijaid {t['n']}. Eestlased: " + "; ".join(read) + ".")
            else:
                pealkiri = f"{nimi.capitalize()}: Eesti sportlasi lõpetanute seas polnud"
                loigud.append(f"{t['n']} startija seas Eesti sportlasi lõpetanute hulgas polnud.")
        if t.get("esikolm"):
            e3 = t["esikolm"]
            loigud.append("Medalid: " + ", ".join(f"{k}. {riik(x)}" for k, x in enumerate(e3, 1)) + ".")
        hooaeg = self._mk(sugu, ala, v["algus"])
        vrd = self._vordlus(rid, v, hooaeg)
        if vrd:
            loigud.append(vrd)
        osad = [{"title": "MM-i medalid riikide kaupa (seni)", "items": self._medalid(v["algus"])},
                {"title": f"Eesti sel hooajal: {nimi} (MK)", "items": [self._rida(r, x) for r, x in hooaeg]}]
        return {"parast": osad, "lugu": {"pealkiri": pealkiri, "loigud": loigud}, "markus": MARKUS}

    def _vordlus(self, rid: str, v: dict, hooaeg: list) -> str | None:
        def parim(t: dict) -> int | None:
            k = [r["koht"] for r in t["est"] if r.get("koht")]
            return min(k) if k else None
        see = parim(v["tulemus"])
        varem = [p for p in (parim(x["tulemus"]) for _, x in hooaeg) if p]
        if see is None or not varem:
            return None
        if see < min(varem):
            return f"See on Eesti parim koht sel alal sel hooajal: MK-l oli parim {min(varem)}."
        return f"MK-l oli Eesti parim koht sel alal sel hooajal {min(varem)}."

    def _medalid(self, kuni: str) -> list[str]:
        tabel: dict[str, list[int]] = {}
        for v in self.v.values():
            t = v.get("tulemus")
            if not v.get("mm") or not t or v["algus"] > kuni:
                continue
            for k, n in enumerate(t.get("esikolm") or []):
                tabel.setdefault(n, [0, 0, 0])[k] += 1
        jrk = sorted(tabel.items(), key=lambda kv: (-kv[1][0], -kv[1][1], -kv[1][2], riik(kv[0])))
        return [f"{riik(n)}: kuld {k}, hõbe {h}, pronks {p}" for n, (k, h, p) in jrk]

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


def tiir_teade(t: str | None) -> str:
    """Teatesõidu "0+11" → "0 trahviringi, 11 varupadrunit"."""
    if not t or "+" not in t:
        return f"möödalaske {t}" if t else "andmed puuduvad"
    a, b = t.split("+", 1)
    return f"{a} trahviring{'i' if a != '1' else ''} ja {b} varupadrun{'it' if b != '1' else ''}"
