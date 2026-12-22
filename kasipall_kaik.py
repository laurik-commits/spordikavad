"""Käsipalli mängu käik (Balti liiga ja naiste Eesti-Läti liiga, baltichandball.eu `…/game/<id>/play-by-play`).

Omaniku otsus 2026-12-22: mängu kokkuvõte käsipallis nagu võrkpallis (`analuus/kokkuvote.py`). Lehel on iga sündmus: aeg, sündmuse ikoon
(värav, möödavise, 7 m, 2 min, tehniline viga, aeg-maha, kaardid), meeskond ja seis. Mängijate nimesid EI loeta ega salvestata
(lehel `<strong># Nimi</strong>`): parser võtab ainult ikooni, aja, meeskonna (seisu kõrval olevate logode järjekorrast tuletatud
kodu/külaline) ja seisu. Poolaja seis tuleb päisest „26:26 (7:16)“.

Salvestus `data/kasipall_kaik.json` (mängu id → {"poolaeg": [k, v], "kaik": ["sekund k|v kood seis", …], "kontrollitud": kuupäev}),
kood: V värav, M möödavise, 7V 7 m värav, 7M 7 m möödavise, 2 kahe minuti karistus, T tehniline viga, A aeg-maha, K kollane kaart,
P punane kaart; seis on lehel näidatud seis pärast sündmust. **Väravate ajajoon tuleb seisust, mitte sündmuse meeskonnast**: allikas
on mõni värav vale meeskonna all või seis hüppab tagasi (parandus), seis on usaldusväärsem. Käik salvestatakse ainult siis, kui lõppseis klapib tulemusega (muidu `"kaik": None`, ei proovi uuesti).
Ühe päringuga mängu kohta, ainult võrguga ehitusel, kuni `MAX_UUT` mängu ehituse kohta. robots.txt puudub (404). Viga ei tohi ehitust katki teha.
"""

from __future__ import annotations

import html as html_mod
import json
import logging
import re
from datetime import date
from pathlib import Path

log = logging.getLogger("kasipall_kaik")

PATH = Path(__file__).resolve().parent / "data" / "kasipall_kaik.json"
MAX_UUT = 40
SOURCE = "kasipall_bhl"

IKOON = {"goal": "V", "missed": "M", "7m_goal": "7V", "7m_missed": "7M", "2min": "2", "technical_fault": "T", "timeout": "A",
         "yellowCard": "K", "redCard": "P"}

_BLOCK = '<div class="border-bottom py-3">'
_ICON = re.compile(r"game_events/([\w-]+)\.svg\"[^>]*>\s*<span[^>]*>\s*([\d:]+)?\s*</span>")
_ALT = re.compile(r'<img[^>]*alt="([^"]*)"')
_SCORE = re.compile(r'<span class="px-3">\s*(\d+):(\d+)\s*</span>')
_TEAM = re.compile(r"<a[^>]*>([^<]+)</a>")
_HEADER = re.compile(r">\s*(\d+):(\d+)\s*</[^>]+>\s*<[^>]+>\s*\((\d+):(\d+)\)")


def kaigu_url(url: str) -> str | None:
    m = re.match(r"(https://baltichandball\.eu/season/\d+/league/\d+/game/\d+)", url or "")
    return m.group(1) + "/play-by-play" if m else None


def _sek(aeg: str | None) -> int | None:
    if not aeg:
        return None
    osad = [int(x) for x in aeg.split(":")]
    return osad[0] * 60 + osad[1] if len(osad) == 2 else osad[0]


def parse(page: str) -> dict | None:
    """{"poolaeg": [k, v], "lopp": [k, v], "kaik": [[sek, "k"|"v", kood, k, v], …]} või None, kui käiku pole (mäng pole peetud)."""
    hdr = _HEADER.search(page)
    kaik: list[list] = []
    eelmine = 0
    for blk in page.split(_BLOCK)[1:]:
        ic = _ICON.search(blk)
        if not ic or ic.group(1) not in IKOON:
            continue
        alts = _ALT.findall(blk)
        sisu = re.sub(r"<strong>.*?</strong>", "", blk, flags=re.S)   # mängija nimi välja enne meeskonna otsimist
        tm = _TEAM.search(sisu)
        if len(alts) < 2 or not tm:
            continue
        nimi = html_mod.unescape(tm.group(1)).strip()
        kodu, kyl = (html_mod.unescape(a).strip() for a in alts[:2])
        if nimi not in (kodu, kyl) or kodu == kyl:
            continue
        sc = _SCORE.search(blk)
        if not sc:
            continue
        sek = _sek(ic.group(2))
        if sek is None:
            sek = eelmine
        eelmine = sek
        kaik.append([sek, "k" if nimi == kodu else "v", IKOON[ic.group(1)], int(sc.group(1)), int(sc.group(2))])
    if not kaik or not hdr:
        return None
    return {"lopp": [int(hdr.group(1)), int(hdr.group(2))], "poolaeg": [int(hdr.group(3)), int(hdr.group(4))], "kaik": kaik}


def seis(kaik: list) -> tuple[int, int]:
    """Lõppseis lehel näidatud seisust (sündmuse meeskond on allikas mõnikord vale, seis on usaldusväärsem)."""
    return (kaik[-1][3], kaik[-1][4]) if kaik else (0, 0)


def kontrolli(d: dict | None, tulemus: str) -> dict | None:
    """Käik on usaldusväärne ainult siis, kui viimane näidatud seis = päise seis = kalendri tulemus."""
    if not d:
        return None
    try:
        a, b = (int(x) for x in tulemus.split("-"))
    except ValueError:
        return None
    if list(seis(d["kaik"])) != [a, b] or d["lopp"] != [a, b]:
        return None
    return {"poolaeg": d["poolaeg"], "kaik": d["kaik"]}


def load(path: Path = PATH) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("mangud", {})
    except (OSError, ValueError):
        return {}


def save(data: dict[str, dict], path: Path = PATH) -> None:
    rida = {gid: {**d, "kaik": None if d.get("kaik") is None else [f"{s} {t} {c} {a}:{b}" for s, t, c, a, b in d["kaik"]]} for gid, d in data.items()}
    Path(path).write_text(json.dumps({"mangud": dict(sorted(rida.items()))}, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                          encoding="utf-8")


def _loe(d: dict) -> dict:
    """Salvestatud rida ("sek t kood") → [sek, t, kood]."""
    if d.get("kaik") and isinstance(d["kaik"][0], str):
        d = {**d, "kaik": [[int(s), t, c, *map(int, ab.split(":"))] for s, t, c, ab in (x.split() for x in d["kaik"])]}
    return d


def lae(path: Path = PATH) -> dict[str, dict]:
    """Kasutamiseks analüüsis: ainult klappinud käiguga mängud, käik listidena."""
    return {gid: _loe(d) for gid, d in load(path).items() if d.get("kaik")}


def uuenda(events, fetcher, path: Path = PATH, today: date | None = None) -> int:
    """Toob käigu peetud Balti liiga mängudele, millel seda veel pole; tagastab uute mängude arvu."""
    have = load(path)
    todo = [e for e in sorted(events, key=lambda e: e.start)
            if e.source == SOURCE and e.result and e.away and e.id not in have and kaigu_url(e.url)]
    added = 0
    for e in todo[-MAX_UUT:]:
        try:
            d = kontrolli(parse(fetcher.get(kaigu_url(e.url))), e.result)
        except Exception:  # noqa: BLE001
            log.exception("käsipalli käigu toomine ebaõnnestus: %s", e.url)
            continue
        have[e.id] = {**(d or {"kaik": None}), "kontrollitud": (today or date.today()).isoformat()}
        added += 1
    if added:
        save(have, path)
    return added
