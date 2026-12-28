"""Ujumise Eesti meistrivõistluste ametlikud tulemused (live.swimrankings.net) võistluse lehe kokkuvõtte jaoks.

Allikas: Eesti Ujumisliidu registreeritud Splash Meet Manageri tulemused live.swimrankings.net lehel (sama, millele viitab
ujumisliit). robots.txt keelab ainult `*.json`, `*.php` ja `*.dat` failid; HTML ja PDF on lubatud. Loetakse:
  - `https://live.swimrankings.net/?nation=EST`   Eesti võistluste nimekiri (umbes 2,5 kuud tagasi), üks päring
  - `<id>/MedalsByClub.pdf`                        medalid klubide kaupa (ala, vanuseklass, nimi, sünniaasta, aeg)
  - `<id>/BestPerformance.pdf`                     parimad World Aquaticsi (AQUA) punktide järgi
  - `<id>/RecordsByEvent.pdf`                      võistlusel püstitatud rekordid
  - `<id>/Medals.pdf`                              klubide lühendid (rekordite failis on klubi ainult lühendina)
Toomine ainult võrguga ehitusel, ainult lõppenud ja salvestamata täiskasvanute Eesti MV-l (mitte masters, mitte noored),
üks kord võistluse kohta. Viga ei tohi ehitust katki teha (build.py püüab erindid).

**Nimereegel (omanik 2026-12-28):** täiskasvanute Eesti MV-l võib sportlast nimetada nime ja ametliku tulemusega, kui ta
on vähemalt 18-aastane. Allikas annab ainult sünniaasta, seega nimi salvestatakse ainult siis, kui sünniaasta on
vähemalt 19 aastat enne võistluse aastat (siis on sportlane kindlasti 18 täis). Noorema nime ega sünniaastat ei salvestata:
temast jääb alles ainult klubi, aeg ja märge `noor` (kuni 18-aastane), et saaks lugeda, mitu tiitlit läks noortele.
Splash kirjutab nimed ilma täpitähtedeta (RANDVALI); õige kirjapilt tabelist `KIRJAPILT` (uus nimi lisa sinna).
"""

from __future__ import annotations

import html
import io
import json
import logging
import re
from datetime import date
from pathlib import Path

log = logging.getLogger("ujumine")

PATH = Path(__file__).resolve().parent / "data" / "ujumine.json"
LIVE = "https://live.swimrankings.net"
NIMEKIRI = f"{LIVE}/?nation=EST"
PAEVI = 70   # live-leht hoiab võistlusi umbes 2,5 kuud
NOOR_VANUS = 18
# Täiskasvanute Eesti MV (mitte masters, noorte, lesta-, puuetega inimeste ega veteranide MV)
MV = re.compile(r"\beesti\b.*meistrivõistlus|\bEMV\b", re.I)
MITTE = re.compile(r"master|juunior|noorte|lesta|puudega|para|veteran|avavee|kujund|veepall", re.I)

# Splash'i kirjapilt ilma täpitähtedeta → õige (sõna kaupa: klubid ja täiskasvanud ujujad). Uus nimi lisa siia.
KIRJAPILT = {"Parnu": "Pärnu", "Kohtla-Jarve": "Kohtla-Järve", "Johvi": "Jõhvi", "Voru": "Võru", "Polva": "Põlva",
             "Tuk": "TUK", "Maesepp": "Mäesepp", "Jaarats": "Jäärats", "Parli": "Pärli", "Randvali": "Randväli",
             "Partel": "Pärtel", "Jurisoo": "Jürisoo"}

VIIS = {"Freestyle": "vabalt", "Backstroke": "selili", "Breaststroke": "rinnuli", "Butterfly": "liblikat", "Medley": "kompleksi"}
TEATE = {"Freestyle": "vabalt", "Medley": "kombineeritud"}
SUGU = {"Women": "naiste", "Men": "meeste", "Mixed": ""}
KUU = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def kirjapilt(s: str) -> str:
    return " ".join(KIRJAPILT.get(w, w) for w in s.split())


def nimi(raw: str) -> str:
    """"AHTIAINEN, Alex" → "Alex Ahtiainen"; "PRUUNLEP, Lenna Marii" → "Lenna Marii Pruunlep"."""
    pere, _, ees = raw.partition(",")
    pere = "-".join(p.capitalize() for p in pere.strip().split("-"))
    pere = " ".join(w.capitalize() if w.isupper() else w for w in pere.split())
    return kirjapilt(f"{ees.strip()} {pere}".strip())


def klubi(raw: str) -> str:
    return kirjapilt(raw.strip())


def synniaasta(yb: str, aasta: int) -> int | None:
    """Kahekohaline sünniaasta → täisaasta võistluse aasta järgi ("09" → 2009, "96" → 1996)."""
    if not yb or not yb.isdigit():
        return None
    y = int(yb)
    return 2000 + y if 2000 + y <= aasta else 1900 + y


def taiskasvanu(yb: str, aasta: int) -> bool:
    s = synniaasta(yb, aasta)
    return s is not None and aasta - s >= NOOR_VANUS + 1


def noor(yb: str, aasta: int) -> bool:
    s = synniaasta(yb, aasta)
    return s is not None and aasta - s <= NOOR_VANUS


def ala(sugu: str, kirjeldus: str) -> dict:
    """("Women", "4 x 100m Freestyle") → {"sugu": "naiste", "ala": "4×100 m vabalt teateujumine", "teade": True}; segateade: sugu ""."""
    m = re.match(r"(?:(\d+) x )?(\d+)m (\w+)", kirjeldus.strip())
    if not m:
        return {"sugu": SUGU.get(sugu, sugu), "ala": kirjeldus.strip(), "teade": False}
    n, dist, viis = m.groups()
    if n:
        liik = "segateateujumine" if sugu == "Mixed" else "teateujumine"
        return {"sugu": SUGU.get(sugu, sugu), "ala": f"{n}×{dist} m {TEATE.get(viis, VIIS.get(viis, viis))} {liik}", "teade": True}
    return {"sugu": SUGU.get(sugu, sugu), "ala": f"{dist} m {VIIS.get(viis, viis)}", "teade": False}


def pdf_tekst(data: bytes) -> str:
    from pypdf import PdfReader   # sõltuvus ainult siin: puudumisel kukub ainult ujumise toomine, mitte ehitus
    return "\n".join(p.extract_text(extraction_mode="layout") for p in PdfReader(io.BytesIO(data)).pages)


# ---- PDF-ide tekst → andmed ----
_MEDAL = re.compile(r"^\s*(Gold|Silver|Bronze)?\s+(\d{3})\.\s+(Women|Men|Mixed), (.+?)\s{2,}(.+?)\s{2,}(.+?)\s{2,}(?:(\d\d)\s+)?(\d[\d:.]*)\s*$")
_KOHT = {"Gold": 1, "Silver": 2, "Bronze": 3}


def parse_medalid(tekst: str, aasta: int) -> list[dict]:
    """MedalsByClub → [{nr, sugu, ala, teade, koht, klubi, aeg, nimi, noor}], ainult vanuseklass „Open“ (Eesti MV medalid)."""
    out, club, medal = [], "", None
    for rida in tekst.splitlines():
        if not rida.strip() or rida.startswith(("Splash", "Medalists", "Medal ")):
            continue
        m = _MEDAL.match(rida)
        if not m:
            if not rida.startswith(" "):
                club, medal = klubi(rida), None
            continue
        if m.group(1):
            medal = m.group(1)
        if medal is None or m.group(5).strip() != "Open":
            continue
        nr, sugu, kirj, _, kes, yb, aeg = m.groups()[1:]
        a = ala(sugu, kirj)
        r = {"nr": int(nr), **a, "koht": _KOHT[medal], "klubi": club, "aeg": aeg}
        if not a["teade"]:
            r["nimi"] = nimi(kes) if taiskasvanu(yb or "", aasta) else ""
            r["noor"] = noor(yb or "", aasta)
        out.append(r)
    return sorted(out, key=lambda r: (r["nr"], r["koht"]))


_PARIM = re.compile(r"^\s*(\d+\.)?\s+(\S.*?, .+?)\s{2,}(\d\d)\s+(.+?)\s{2,}(\d+m \w+)\s+(\d[\d:.]*)\s+(\d+)\s*$")


def parse_parimad(tekst: str, aasta: int) -> list[dict]:
    """BestPerformance → [{sugu, koht, nimi, klubi, ala, aeg, punktid}] (koht jagatud kohal sama)."""
    out, sugu, koht = [], "", 0
    for rida in tekst.splitlines():
        s = rida.strip()
        if s in ("Women", "Men"):
            sugu = SUGU[s]
            continue
        m = _PARIM.match(rida)
        if not m or not sugu:
            continue
        nr, kes, yb, kl, kirj, aeg, punktid = m.groups()
        koht = int(nr[:-1]) if nr else koht
        out.append({"sugu": sugu, "koht": koht, "nimi": nimi(kes) if taiskasvanu(yb, aasta) else "", "klubi": klubi(kl),
                    "ala": ala("Women", kirj)["ala"], "aeg": aeg, "punktid": int(punktid)})
    return out


_REK_ALA = re.compile(r"^(Women|Men|Mixed), (.+?)\s*$")
_REK = re.compile(r"^\s*(\d{3})\.\s+(.+?)\s{2,}(.+?)\s{2,}(?:(\d\d)\s+)?(\S+)\s+(\d[\d:.]*)\s+(Eesti (?:vanuseklassi )?rekord)\s+(.+?)\s*$")


def parse_rekordid(tekst: str, aasta: int) -> dict:
    """RecordsByEvent → {"eesti": [{sugu, ala, teade, voor, aeg, nimi, klubi_lyh}], "vanuseklassi": arv eri ujumisi}."""
    eesti, vk, a = [], set(), None
    for rida in tekst.splitlines():
        m = _REK_ALA.match(rida)
        if m:
            a = ala(*m.groups())
            continue
        m = _REK.match(rida)
        if not m or not a:
            continue
        nr, voor, kes, yb, lyh, aeg, liik, _ = m.groups()
        if liik == "Eesti rekord":
            r = {"nr": int(nr), **a, "voor": voor.strip(), "aeg": aeg, "klubi_lyh": lyh}
            r["nimi"] = "" if a["teade"] else (nimi(kes.upper().split(",")[0] + "," + kes.split(",", 1)[1]) if taiskasvanu(yb or "", aasta) and "," in kes else "")
            if a["teade"]:
                r["klubi"] = klubi(kes)
            eesti.append(r)
        else:
            vk.add((nr, kes.casefold(), aeg))
    return {"eesti": eesti, "vanuseklassi": len(vk)}


_LYH = re.compile(r"^\s*\d+\.\s+(.+?)\s{2,}([A-Z0-9]{2,})\s+EST\s")


def parse_lyhendid(tekst: str) -> dict[str, str]:
    """Medals.pdf → {"KUK": "Kalevi Ujumiskool"} (rekordite failis on klubi ainult lühendina)."""
    return {m.group(2): klubi(m.group(1)) for m in map(_LYH.match, tekst.splitlines()) if m}


def klubide_tabel(medalid: list[dict]) -> list[dict]:
    t: dict[str, list[int]] = {}
    for r in medalid:
        t.setdefault(r["klubi"], [0, 0, 0])[r["koht"] - 1] += 1
    return [{"klubi": k, "kuld": v[0], "hobe": v[1], "pronks": v[2]}
            for k, v in sorted(t.items(), key=lambda kv: (-kv[1][0], -kv[1][1], -kv[1][2], kv[0]))]


# ---- võistluste nimekiri ----
_TR = re.compile(r"<tr.*?</tr>", re.S)
_TAG = re.compile(r"<[^>]+>")
_KUUPAEV = re.compile(r"(\d{1,2})(?: ([A-Z][a-z]{2}))?(?: (\d{4}))?\s*-\s*(\d{1,2}) ([A-Z][a-z]{2}) (\d{4})|(\d{1,2}) ([A-Z][a-z]{2}) (\d{4})")


def parse_nimekiri(page: str) -> list[dict]:
    """live.swimrankings.net nimekiri → [{id, algus, nimi}] (ainult Eesti võistlused)."""
    out = []
    for tr in _TR.findall(page):
        m = re.search(r'href="/(\d+)/"', tr)
        tekst = " ".join(html.unescape(_TAG.sub(" ", tr)).split())
        k = _KUUPAEV.search(tekst)
        if not m or not k or "EST" not in tekst:
            continue
        if k.group(7):
            algus = date(int(k.group(9)), KUU[k.group(8).lower()], int(k.group(7)))
        else:
            kuu = k.group(2) or k.group(5)
            algus = date(int(k.group(3) or k.group(6)), KUU[kuu.lower()], int(k.group(1)))
        nm = re.search(r"(?:25m|50m)\s+(.+?)\s+🇪🇪", tekst)
        out.append({"id": m.group(1), "algus": algus.isoformat(), "nimi": nm.group(1) if nm else tekst})
    return out


def _sonad(s: str) -> set[str]:
    return {w for w in re.findall(r"\w+", s.casefold()) if not w.isdigit() and w not in {"sh", "ja", "eesti"}}


def leia(e, nimekiri: list[dict]) -> str | None:
    """Kalendri võistlusele sama alguspäeva ja sarnase nimega võistlus nimekirjast (MV, mitte noorte/masters)."""
    paev = e.start.date().isoformat()
    sobivad = [v for v in nimekiri if v["algus"] == paev and MV.search(v["nimi"]) and not MITTE.search(v["nimi"])]
    if not sobivad:
        return None
    meie = _sonad(e.home)
    return max(sobivad, key=lambda v: len(meie & _sonad(v["nimi"])))["id"]


def sobib(e) -> bool:
    return e.sport == "ujumine" and e.level == 1 and bool(MV.search(e.home or "")) and not re.search(r"master", e.home or "", re.I)


def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def too(fetcher_bytes, meet: str, aasta: int) -> dict:
    get = lambda f: pdf_tekst(fetcher_bytes(f"{LIVE}/{meet}/{f}"))   # noqa: E731
    medalid = parse_medalid(get("MedalsByClub.pdf"), aasta)
    if not any(r["koht"] == 1 for r in medalid):
        raise ValueError(f"medaleid pole: {meet}")
    return {"meet": meet, "url": f"{LIVE}/{meet}/", "aasta": aasta, "medalid": medalid,
            "parimad": parse_parimad(get("BestPerformance.pdf"), aasta), "rekordid": parse_rekordid(get("RecordsByEvent.pdf"), aasta),
            "lyhendid": parse_lyhendid(get("Medals.pdf"))}


def uuenda(events, fetcher, today: date, path: Path = PATH) -> int:
    """Toob lõppenud ja salvestamata Eesti MV tulemused; tagastab uute võistluste arvu. Kirjutab faili ainult muutuse korral."""
    d = load(path)
    voist = d.setdefault("voistlused", {})
    oota, nahtud = [], set()
    for e in events:
        if not sobib(e) or e.id in voist or e.id in nahtud:
            continue
        nahtud.add(e.id)
        lopp = date.fromisoformat(e.end) if e.end else e.start.date()
        if lopp < today and (today - lopp).days <= PAEVI:
            oota.append(e)
    if not oota:
        return 0
    nimekiri = parse_nimekiri(fetcher.get(NIMEKIRI))
    uusi = 0
    for e in oota:
        meet = leia(e, nimekiri)
        if not meet:
            log.info("ujumise tulemusi pole veel: %s", e.home)
            continue
        try:
            voist[e.id] = {"nimi": e.home, **too(fetcher.get_bytes, meet, e.start.year)}
            uusi += 1
        except Exception:  # noqa: BLE001 - üks võistlus ei tohi teisi peatada
            log.exception("ujumise tulemuste lugemine ebaõnnestus: %s", meet)
    if uusi:
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return uusi
