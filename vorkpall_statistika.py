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


# ---- iga palli käik (Play By Play) --------------------------------------------------------------------------------------
# Lehe vaheleht laaditakse ASP.NET vormipäringuga (POST, sama URL; robots.txt lubab kõike): „Play By Play“ näitab ühte setti,
# järgmised setid on vahelehed RTS_PlayByPlay. Iga rea kohta loetakse AINULT seis, tegevus (DataVolley kood, nt A# = rünnakupunkt,
# S= = serviviga) ja meeskond; mängija nime ja numbrit EI loeta (omaniku otsus 2026-12-12).
# Salvestus: "pallid" = iga seti kohta tühikuga eraldatud märgid: palli võitja (k/v) + tegevuse meeskond (k/v/-) + kood,
# nt "kkA#" (kodu võitis, kodu rünnakupunkt), "kvS=" (kodu võitis, külalise serviviga); aeg-maha: "Tk"/"Tv"; "k?" = pall, mille järjekord on teadmata.
MAX_PALLID = 12   # mängu, millele iga palli käik tuuakse ühe ehituse kohta (kuni 1 + setid päringut mängu kohta)

_INPUT = re.compile(r"<input[^>]*>")
_ATTR = re.compile(r'(\w+)="([^"]*)"')
_PBP_FIELD = re.compile(r"RLV_PlayByPlay\$ctrl(\d+)\$(HFSkill|HFTeam|HFRallyType)$")
_PBP_POINTS = re.compile(r'RLV_PlayByPlay_ctrl(\d+)_LBLPoints(Home|Guest)"[^>]*>(\d+)<')
_KOOD = {"Hashtag": "#", "Equal": "=", "Slash": "/", "Exclamation": "!", "Plus": "+", "Minus": "-"}


def _vorm(html_text: str) -> dict[str, str]:
    """Lehe peidetud vormiväljad (ASP.NET olek), ilma palliridade väljadeta."""
    import html as _html
    out = {}
    for tag in _INPUT.findall(html_text):
        a = dict(_ATTR.findall(tag))
        if a.get("type") == "hidden" and a.get("name") and "RLV_PlayByPlay$ctrl" not in a["name"]:
            out[a["name"]] = _html.unescape(a.get("value", ""))
    return out


def parse_pallid(html_text: str) -> list[str]:
    """Lehel näidatud seti pallid ja aeg-mahad märkidena (vt ülal). Tühi list, kui ridu pole."""
    fields: dict[int, dict[str, str]] = {}
    for tag in _INPUT.findall(html_text):
        a = dict(_ATTR.findall(tag))
        m = _PBP_FIELD.search(a.get("name", ""))
        if m:
            fields.setdefault(int(m.group(1)), {})[m.group(2)] = a.get("value", "")
    points: dict[int, dict[str, int]] = {}
    for n, side, val in _PBP_POINTS.findall(html_text):
        points.setdefault(int(n), {})[side] = int(val)
    out, prev = [], (0, 0)
    for n in sorted(set(fields) | set(points)):
        f, p = fields.get(n, {}), points.get(n, {})
        team = {"*": "k", "a": "v"}.get(f.get("HFTeam", ""), "-")
        if f.get("HFRallyType") == "3":
            out.append(f"T{team}")
            continue
        if "Home" not in p or "Guest" not in p:
            continue
        cur = (p["Home"], p["Guest"])
        if cur == prev:
            continue   # vahetus vm, seis ei muutunud
        dk, dv = cur[0] - prev[0], cur[1] - prev[1]
        if min(dk, dv) < 0 or dk + dv > 6:
            return []  # seis vähenes või hüppas palju: lugemisviga, ei salvesta
        # aeg-maha rida peidab mõnikord palle. Ainult üks pool muutus (10:6 → 12:6): vahele jäänud pallid sama võitjaga ("k-").
        # Mõlemad muutusid (16:10 → 17:11): järjekord teadmata, märk "k?"/"v?" (serveerija ahel katkeb, vt sideout.pallid).
        if dk and dv:
            out.extend(["k?"] * dk + ["v?"] * dv)
            prev = cur
            continue
        out.extend((("k-" if dk else "v-"),) * (max(dk, dv) - 1))
        skill = f.get("HFSkill") or ""
        kood = ""
        if "_" in skill:
            letter, rest = skill.split("_", 1)
            kood = letter[:1] + _KOOD.get(rest, "")
        out.append(("k" if cur[0] > prev[0] else "v") + (team if kood else "-") + kood)
        prev = cur
    return out


def _seis(margid: list[str]) -> tuple[int, int]:
    k = sum(1 for t in margid if t[:1] == "k")
    return k, sum(1 for t in margid if t[:1] == "v")


def too_pallid(url: str, stat_html: str, setid: list[list[int]], fetcher) -> list[str] | None:
    """Iga seti pallid (string seti kohta) või None, kui mõni sett ei klapi setiskooriga."""
    if not setid:
        return None
    vorm = _vorm(stat_html)
    vorm.update({"__EVENTTARGET": "ctl00$Content_Main$RTS_MatchInfo", "__EVENTARGUMENT": '{"type":0,"index":"2"}'})
    page = fetcher.get(url, data=vorm)
    out = []
    for i, (a, b) in enumerate(setid):
        if i:
            vorm = _vorm(page)
            vorm.update({"__EVENTTARGET": "ctl00$Content_Main$RTS_PlayByPlay", "__EVENTARGUMENT": '{"type":0,"index":"%d"}' % i})
            page = fetcher.get(url, data=vorm)
        margid = parse_pallid(page)
        if _seis(margid) != (a, b):
            log.warning("pallid ei klapi setiskooriga (%s, sett %d)", url, i + 1)
            return None
        out.append(" ".join(margid))
    return out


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
    added, pallid, uued = 0, 0, set()
    for e in todo[-MAX_UUT:]:
        try:
            page = fetcher.get(e.url)
            stats = parse(page)
        except Exception:  # noqa: BLE001
            log.exception("statistika toomine ebaõnnestus: %s", e.url)
            continue
        if stats:
            stats["kontrollitud"] = (today or date.today()).isoformat()
            if pallid < MAX_PALLID:
                pallid += 1
                stats.update(_pallid_ohutult(e.url, page, stats["setid"], fetcher))
            have[e.id] = stats
            uued.add(e.id)
            added += 1
    # varem salvestatud mängud ilma iga palli käiguta (üks kord: "pallid": None = proovitud, ei klappinud)
    vanad = [e for e in sorted(events, key=lambda e: e.start, reverse=True)
             if e.id in have and e.id not in uued and "pallid" not in have[e.id] and "MatchStatistics.aspx" in (e.url or "")]
    taiendatud = 0
    for e in vanad[: max(0, MAX_PALLID - pallid)]:
        try:
            page = fetcher.get(e.url)
        except Exception:  # noqa: BLE001
            log.exception("statistika toomine ebaõnnestus: %s", e.url)
            continue
        have[e.id].update(_pallid_ohutult(e.url, page, have[e.id].get("setid") or [], fetcher))
        taiendatud += 1
    if added or taiendatud:
        save(have, path)
    return added


def _pallid_ohutult(url: str, page: str, setid, fetcher) -> dict:
    try:
        return {"pallid": too_pallid(url, page, setid, fetcher)}
    except Exception:  # noqa: BLE001
        log.exception("iga palli käigu toomine ebaõnnestus: %s", url)
        return {"pallid": None}   # proovitud; ei proovi igal ehitusel uuesti
