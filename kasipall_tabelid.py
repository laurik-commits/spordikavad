"""Käsipalli ametlikud tabelid (baltichandball.eu `…/season/<s>/league/<id>/standings`) „mis on kaalul“ lause jaoks (omanik 2026-12-22,
sama põhimõte kui `vorkpall_tabelid.py`: ametlik tabel, mitte meie arvutatud, sest Balti liigas on meil ainult Eestis peetud mängud).

Lehel võib olla mitu tabelit (meeste liigas „Division I“ ja „Division II“); iga tabel salvestatakse eraldi võtmega „<liiga> / <tabel>“
(üks tabel: võtmeks liiga), väljadega `ala`, `liiga`, `kontrollitud`, `read` ({"nimi", "punkte", "mange", "v", "x", "k"}). Loetakse ainult
meeskonnad, mängud, võidud, viigid, kaotused ja punktid; play-off'i plokid jäetakse välja. Rida peab klappima (v + x + k = mänge,
punktid = 2 × v + x), muidu tabelit ei salvestata. Üks päring liiga kohta, ainult võrguga ehitusel; kui leht tabelit ei anna, jääb eelmine.
robots.txt puudub (404). Viga ei tohi ehitust katki teha.
"""

from __future__ import annotations

import html
import json
import logging
import re
from datetime import date
from pathlib import Path

log = logging.getLogger("kasipall_tabelid")

PATH = Path(__file__).resolve().parent / "data" / "kasipall_tabelid.json"
BASE = "https://baltichandball.eu"

_PAIS = "| Team| G| Games| Wins| Draws| Loses| +/-| Diff| P| Points|"
_ROW = re.compile(r"\| ([^|]+?)\| (\d+)\| (\d+)\| (\d+)\| (\d+)\| (\d+):(\d+) \| (-?\d+)\| (\d+)(?=\|)")


def _tekst(page: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", t)
    t = html.unescape(re.sub(r"\s+", " ", t))
    return re.sub(r"(\| ?)+", "| ", t)


def parse(page: str) -> dict[str, list[dict]]:
    """{tabeli nimi: [read ametlikus järjekorras]}; tühi, kui tabelit pole või read ei klapi."""
    t = _tekst(page)
    osad = t.split(_PAIS)
    out: dict[str, list[dict]] = {}
    for i in range(1, len(osad)):
        nimi = osad[i - 1].rstrip().rsplit("|", 1)[-1].strip()
        read = []
        osa = "|" + osad[i]
        pos = 0
        while True:
            m = _ROW.match(osa, pos)
            if not m:
                break
            pos = m.end()
            g, v, x, k, p = (int(m.group(j)) for j in (2, 3, 4, 5, 9))
            if v + x + k != g or p != 2 * v + x:   # veerud ei klapi: parem mitte midagi kui vale tabel
                return {}
            read.append({"nimi": m.group(1).strip(), "mange": g, "v": v, "x": x, "k": k, "punkte": p})
        if len(read) >= 2 and nimi:
            out[nimi] = read
    return out


def url(comp: dict) -> str:
    return f"{BASE}/season/{comp['season']}/league/{comp['id']}/standings"


def voistlused(cfg: dict) -> list[dict]:
    src = next((s for s in cfg.get("source", []) if s.get("name") == "kasipall_bhl"), None)
    return list((src or {}).get("competitions", []))


def load(path: Path = PATH) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("liigad", {})
    except (OSError, ValueError):
        return {}


def save(data: dict[str, dict], path: Path = PATH) -> None:
    Path(path).write_text(json.dumps({"liigad": dict(sorted(data.items()))}, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                          encoding="utf-8")


def uuenda(cfg: dict, fetcher, today: date, path: Path = PATH) -> int:
    """Toob kõigi liigade tabelid (üks päring liiga kohta); tagastab loetud tabelite arvu."""
    have = load(path)
    uus = dict(have)
    n = 0
    for comp in voistlused(cfg):
        try:
            tabelid = parse(fetcher.get(url(comp)))
        except Exception:  # noqa: BLE001
            log.exception("käsipalli tabeli toomine ebaõnnestus: %s", comp["league"])
            continue
        if not tabelid:
            log.warning("käsipalli tabelit ei leitud: %s", comp["league"])
            continue
        for nimi, read in tabelid.items():
            key = comp["league"] if len(tabelid) == 1 else f"{comp['league']} / {nimi}"
            uus[key] = {"ala": "kasipall", "liiga": comp["league"], "kontrollitud": today.isoformat(), "read": read}
            n += 1
    if uus != have:
        save(uus, path)
    return n
