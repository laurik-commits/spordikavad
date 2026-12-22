"""Saalihoki mängu käik (saalihoki.ee `Protokoll.aspx`, omaniku kinnitatud järjekord 2026-12-22: käsipalli järel saalihoki).

Protokolli logis on iga sündmus: aeg („33:29“), tüüp (värav, omavärav, karistus koos minutitega), meeskond ja värava järel seis.
Mängijate ja söötjate nimesid EI loeta ega salvestata: parser võtab ainult aja, tüübi, meeskonna (paksus kirjas, võrreldakse päise
nimedega) ja seisu. Omaväraval meeskonda pole: värava saaja tuleb seisu muutusest (`analuus/kasipall_lugu.varavad`).
Päises „LA“ = lisaaeg (salvestatakse `"lisa": "LA"`).

Salvestus `data/saalihoki_kaik.json`, sama kuju kui `kasipall_kaik.py`: "sekund k|v kood k:v", kood: V värav, O omavärav
(meeskond = kes punkti sai), 2 kahe minuti karistus (ka 2+10: meeskond on 2 min vähemuses), 5 viie minuti karistus, P muu karistus.
Karistuse real on seis eelmisest väravast. Käik ainult siis, kui lõppseis klapib tulemusega. robots.txt lubab (keelatud ainult tehnilised kaustad).
"""

from __future__ import annotations

import html as html_mod
import logging
import re
from datetime import date
from pathlib import Path

import kasipall_kaik

log = logging.getLogger("saalihoki_kaik")

PATH = Path(__file__).resolve().parent / "data" / "saalihoki_kaik.json"
MAX_UUT = 40
SOURCE = "saalihoki_meistriliiga"

_LI = re.compile(r"<li>\s*(\d+):(\d\d)\s*-\s*<span[^>]*>([^<]*)</span>(.*?)</li>", re.S)
_TEAM = re.compile(r'<span style="font-weight:bold;">([^<]*)</span>')
_SEIS = re.compile(r'Seis\s*<span style="font-weight:bold">\s*(\d+)\s*-\s*(\d+)\s*</span>')
_MIN = re.compile(r"(\d+)(?:\+(\d+))?\s*min")
_H2 = re.compile(r"<h2[^>]*>\s*(.*?)\s*<span", re.S)
_SCORE = re.compile(r'id="score"[^>]*>(.*?)Seis:\s*<span id="score-home">\s*(\d+)\s*</span>.*?score-visitor">\s*(\d+)', re.S)


def _nimi(x: str) -> str:
    return " ".join(html_mod.unescape(x).split())


def parse(page: str) -> dict | None:
    """{"lopp": [k, v], "lisa": "LA"|"", "kaik": [[sek, "k"|"v", kood, k, v], …]} või None."""
    h2, sc = _H2.search(page), _SCORE.search(page)
    if not h2 or not sc:
        return None
    teams = _nimi(re.sub(r"<[^>]+>", "", h2.group(1))).split(" vs ")
    if len(teams) != 2:
        return None
    kodu, kyl = teams
    kaik, seis = [], (0, 0)
    for mm, ss, tyyp, rest in _LI.findall(page):
        sek = int(mm) * 60 + int(ss)
        tyyp = tyyp.strip().lower()
        s = _SEIS.search(rest)
        if tyyp in ("värav", "omavärav"):
            if not s:
                continue
            uus = (int(s.group(1)), int(s.group(2)))
            pool = "k" if uus[0] > seis[0] else "v"
            seis = uus
            kaik.append([sek, pool, "V" if tyyp == "värav" else "O", *seis])
        elif tyyp.startswith("karistus"):
            tm = _TEAM.search(rest)
            nimi = _nimi(tm.group(1)) if tm else ""
            if nimi not in (kodu, kyl) or kodu == kyl:
                continue
            m = _MIN.search(re.sub(r"<[^>]+>", "", rest))
            kood = "2" if m and m.group(1) == "2" else "5" if m and m.group(1) == "5" and not m.group(2) else "P"
            kaik.append([sek, "k" if nimi == kodu else "v", kood, *seis])
    return {"lopp": [int(sc.group(2)), int(sc.group(3))], "lisa": _nimi(re.sub(r"<[^>]+>", "", sc.group(1))), "kaik": kaik}


def kontrolli(d: dict | None, tulemus: str) -> dict | None:
    """Käik ainult siis, kui viimane väravaseis = päise seis = kalendri tulemus (ka 0:0 mängul)."""
    if not d:
        return None
    try:
        a, b = (int(x) for x in tulemus.split("-"))
    except ValueError:
        return None
    goals = [x for x in d["kaik"] if x[2] in ("V", "O")]
    if len(goals) >= 3 and all(x[2] == "O" for x in goals):
        return None   # tehniline tulemus (protokollis ainult omaväravad)
    lopp = (goals[-1][3], goals[-1][4]) if goals else (0, 0)
    if list(lopp) != [a, b] or d["lopp"] != [a, b]:
        return None
    out = {"kaik": d["kaik"]}
    if d.get("lisa"):
        out["lisa"] = d["lisa"]
    return out


def load(path: Path = PATH) -> dict[str, dict]:
    return kasipall_kaik.load(path)


def save(data: dict[str, dict], path: Path = PATH) -> None:
    kasipall_kaik.save(data, path)


def lae(path: Path = PATH) -> dict[str, dict]:
    return kasipall_kaik.lae(path)


def uuenda(events, fetcher, path: Path = PATH, today: date | None = None) -> int:
    """Toob protokolli peetud mängudele (tase 1–2), millel käiku veel pole; tagastab uute mängude arvu."""
    have = load(path)
    todo = [e for e in sorted(events, key=lambda e: e.start)
            if e.source == SOURCE and e.result and e.away and e.level in (1, 2) and e.id not in have and "Protokoll.aspx" in (e.url or "")]
    added = 0
    for e in todo[-MAX_UUT:]:
        try:
            d = kontrolli(parse(fetcher.get(e.url)), e.result)
        except Exception:  # noqa: BLE001
            log.exception("saalihoki protokolli toomine ebaõnnestus: %s", e.url)
            continue
        have[e.id] = {**(d or {"kaik": None}), "kontrollitud": (today or date.today()).isoformat()}
        added += 1
    if added:
        save(have, path)
    return added
