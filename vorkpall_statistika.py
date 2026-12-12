"""Võrkpalli mängu meeskonnastatistika (DataProject `MatchStatistics.aspx`): serv, vastuvõtt, rünnak, blokk, setiskoorid, pealtvaatajad.

Lehel on ka mängijate ja treenerite read: neid EI loeta ega salvestata (omaniku otsus 2026-12-12), parser võtab ainult meeskondade
kokkuvõtte (`TOTALS` read). Statistika kogutakse ainult `config.toml [vorkpall_statistika] meeskonnad` nimekirja meeskondade peetud mängude kohta
ja `liigad` nimekirja liigade peetud mängude kohta (omaniku otsus 2026-12-12: kõik taseme 1 liigad), ühe päringuga mängu kohta ja ainult võrguga ehitusel; salvestus `data/vorkpall_statistika.json` (mängu id → arvud),
mille commit'ib töövoog. Võrguta ehitus kasutab salvestatut. Viga ei tohi lehe ehitust katki teha.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from pathlib import Path

log = logging.getLogger("vorkpall_statistika")

PATH = Path(__file__).resolve().parent / "data" / "vorkpall_statistika.json"
MAX_UUT = 40   # uut mängu ühe ehituse kohta (ühe päringuga mängu kohta, 3 s vahega)

_ROW = re.compile(r'<tr class="Tabellino_Row_Totals".*?</tr>', re.S)
_SPAN = re.compile(r'<span id="([^"]+)">(.*?)</span>', re.S)
_SETS = re.compile(r'id="Content_Main_LB_SetsPartials"[^>]*>(.*?)</span>', re.S)
_SPECT = re.compile(r'id="Content_Main_LBL_Spectators"[^>]*>[^<]*?Spectators:\s*(\d+)')

# DataProjecti välja id → meie võti
FIELDS = {"PointsTot": "punkte", "Points": "murdepunkte", "ServeTot": "servi", "ServeErr": "serviviga", "ServeAce": "asse",
          "RecTot": "vastuvotte", "RecErr": "vastuvotuviga", "RecPos": "vastuvott_pos", "RecPerf": "vastuvott_tipp",
          "SpikeTot": "runnakuid", "SpikeErr": "runnakuviga", "SpikeHP": "blokeeritud", "SpikeWin": "runnakupunkte",
          "SpikePos": "runnaku_pct", "BlockWin": "blokipunkte"}


def _num(text: str):
    text = re.sub(r"<[^>]+>", "", text).strip()
    if text.endswith("%"):
        text = text[:-1]
    try:
        return int(text)
    except ValueError:
        return None


def parse(html: str) -> dict | None:
    """{"kodu": {...}, "kyl": {...}, "setid": [[25, 22], ...], "pealtvaatajaid": 300 | None} või None, kui lehel statistikat pole (mäng pole peetud)."""
    rows = _ROW.findall(html)
    if len(rows) < 2:
        return None
    teams = []
    for row in rows[:2]:   # esimesed kaks TOTALS rida: kogu mäng (kodu, külaline); järgnevad on setid
        d = {}
        for sid, val in _SPAN.findall(row):
            if sid in FIELDS:
                d[FIELDS[sid]] = _num(val)
        if d.get("punkte") is None:
            return None
        teams.append(d)
    sets = []
    m = _SETS.search(html)
    if m:
        for a, b in re.findall(r"(\d+)\s*/\s*(\d+)", m.group(1)):
            sets.append([int(a), int(b)])
    sp = _SPECT.search(html)
    return {"kodu": teams[0], "kyl": teams[1], "setid": sets, "pealtvaatajaid": int(sp.group(1)) if sp else None}


def load(path: Path = PATH) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("mangud", {})
    except (OSError, ValueError):
        return {}


def save(data: dict[str, dict], path: Path = PATH) -> None:
    Path(path).write_text(json.dumps({"mangud": dict(sorted(data.items()))}, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def tracked(cfg: dict) -> list[str]:
    return list((cfg.get("vorkpall_statistika") or {}).get("meeskonnad", []))


def tracked_leagues(cfg: dict) -> list[str]:
    return list((cfg.get("vorkpall_statistika") or {}).get("liigad", []))


def uuenda(events, teams, meeskonnad: list[str], fetcher, path: Path = PATH, today: date | None = None, liigad: list[str] = ()) -> int:
    """Toob puuduva statistika valitud liigade või meeskondade peetud mängudele; tagastab uute mängude arvu. `teams` = analuus.meeskonnad.Teams."""
    if not meeskonnad and not liigad:
        return 0
    have = load(path)
    want = {teams.canonical("vorkpall", n) for n in meeskonnad}
    todo = [e for e in sorted(events, key=lambda e: e.start)
            if e.sport == "vorkpall" and e.result and e.away and "MatchStatistics.aspx" in (e.url or "") and e.id not in have
            and (e.league in liigad or teams.canonical("vorkpall", e.home) in want or teams.canonical("vorkpall", e.away) in want)]
    added = 0
    for e in todo[-MAX_UUT:]:
        try:
            stats = parse(fetcher.get(e.url))
        except Exception:  # noqa: BLE001
            log.exception("statistika toomine ebaõnnestus: %s", e.url)
            continue
        if stats:
            stats["kontrollitud"] = (today or date.today()).isoformat()
            have[e.id] = stats
            added += 1
    if added:
        save(have, path)
    return added
