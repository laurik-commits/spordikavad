"""Võrkpalli mängu meeskonnastatistika (DataProject `MatchStatistics.aspx`): serv, vastuvõtt, rünnak, blokk, setiskoorid, pealtvaatajad.

Lehel on ka mängijate ja treenerite read: neid EI loeta ega salvestata (omaniku otsus 2026-12-12), parser võtab ainult meeskondade
kokkuvõtte (`TOTALS` read). Statistika kogutakse ainult `config.toml [vorkpall_statistika] meeskonnad` nimekirja meeskondade peetud mängude kohta
ja `liigad` nimekirja liigade peetud mängude kohta (omaniku otsus 2026-12-12: kõik taseme 1 liigad), ühe päringuga mängu kohta ja ainult võrguga ehitusel; salvestus `data/vorkpall_statistika.json` (mängu id → arvud),
mille commit'ib töövoog. Võrguta ehitus kasutab salvestatut. Viga ei tohi lehe ehitust katki teha.

Rollid (omaniku otsus 2026-12-13): iga palli käigu kõrvale `"rollid"` (seti kohta üks täht märgi kohta: s sidemängija, d diagonaal,
a nurgaründaja, t tsenter, l libero, - teadmata, . aeg-maha). Roll tuleb klubi koosseisulehe positsioonist särginumbri järgi; numbrid ja
nimed loetakse ainult mälus ega salvestata. Kui klubi pole positsioone täitnud, on roll teadmata.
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
_PBP_FIELD = re.compile(r"RLV_PlayByPlay\$ctrl(\d+)\$(HFSkill|HFTeam|HFRallyType|HFPlayerNumber)$")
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
    return [t for t, _ in _pallid_numbritega(html_text)]


def _pallid_numbritega(html_text: str) -> list[tuple[str, str | None]]:
    """[(märk, tegevuse mängija number)]: number ainult rolli leidmiseks (`rollid`), seda ei salvestata."""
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
            out.append((f"T{team}", None))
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
            out.extend([("k?", None)] * dk + [("v?", None)] * dv)
            prev = cur
            continue
        out.extend([("k-" if dk else "v-", None)] * (max(dk, dv) - 1))
        skill = f.get("HFSkill") or ""
        kood = ""
        if "_" in skill:
            letter, rest = skill.split("_", 1)
            kood = letter[:1] + _KOOD.get(rest, "")
        nr = (f.get("HFPlayerNumber") or "").strip()
        out.append((("k" if cur[0] > prev[0] else "v") + (team if kood else "-") + kood, nr if kood and team in "kv" and nr.isdigit() else None))
        prev = cur
    return out


def _seis(margid: list[str]) -> tuple[int, int]:
    k = sum(1 for t in margid if t[:1] == "k")
    return k, sum(1 for t in margid if t[:1] == "v")


def too_pallid(url: str, stat_html: str, setid: list[list[int]], fetcher) -> list[str] | None:
    """Iga seti pallid (string seti kohta) või None, kui mõni sett ei klapi setiskooriga."""
    kaik = too_kaik(url, stat_html, setid, fetcher)
    return kaik[0] if kaik else None


def too_kaik(url: str, stat_html: str, setid: list[list[int]], fetcher, rollid: dict | None = None) -> tuple[list[str], list[str] | None] | None:
    """(pallid, rollid) või None, kui mõni sett ei klapi setiskooriga. `rollid` = {"k": {number: rollitäht}, "v": {...}} (`koosseisu_rollid`);
    rollide string on seti kohta üks täht märgi kohta (vt ROLLI_TAHED), None, kui ühegi palli rolli ei leitud."""
    if not setid:
        return None
    vorm = _vorm(stat_html)
    vorm.update({"__EVENTTARGET": "ctl00$Content_Main$RTS_MatchInfo", "__EVENTARGUMENT": '{"type":0,"index":"2"}'})
    page = fetcher.get(url, data=vorm)
    out, rr = [], []
    for i, (a, b) in enumerate(setid):
        if i:
            vorm = _vorm(page)
            vorm.update({"__EVENTTARGET": "ctl00$Content_Main$RTS_PlayByPlay", "__EVENTARGUMENT": '{"type":0,"index":"%d"}' % i})
            page = fetcher.get(url, data=vorm)
        paarid = _pallid_numbritega(page)
        margid = [t for t, _ in paarid]
        if _seis(margid) != (a, b):
            log.warning("pallid ei klapi setiskooriga (%s, sett %d)", url, i + 1)
            return None
        out.append(" ".join(margid))
        rr.append("".join(_roll(t, nr, rollid) for t, nr in paarid))
    return out, (rr if any(set(x) - {"-", "."} for x in rr) else None)


def _roll(mark: str, nr: str | None, rollid: dict | None) -> str:
    if mark[0] == "T":
        return "."
    if not nr or not rollid or mark[1] not in "kv":
        return "-"
    return (rollid.get(mark[1]) or {}).get(nr, "-")


# ---- koosseisu rollid (positsioonid) ------------------------------------------------------------------------------------------------
# Omaniku otsus 2026-12-13: rollid ilma nimedeta. Koosseisulehelt (CompetitionTeamDetails.aspx) loetakse ainult särginumber ja positsioon,
# ainult mälus rolli leidmiseks; salvestatakse ainult rolli täht palli kohta. Nimesid ega numbreid ei salvestata.
ROLLI_TAHED = {"s": "sidemängija", "d": "diagonaal", "a": "nurgaründaja", "t": "tsenter", "l": "libero", "-": "teadmata", ".": "aeg-maha"}
_POSITSIOON = {"setter": "s", "opposite": "d", "wing-spiker": "a", "outside-hitter": "a", "outside hitter": "a", "outside-spiker": "a",
               "spiker": "a", "middle-blocker": "t", "middle blocker": "t", "libero": "l"}
_PLAYER_ROW = re.compile(r'PlayerListView_ctrl\d+_PlayerRow(?:_Alt)?"')
_PLAYER_NR = re.compile(r'DIV_PlayerNumber">\s*<p class="p_margin_1">\s*(\d+)\s*</p>')
_BOLD = re.compile(r'<p class="p_margin_1" style="font-weight: bold;">([^<]*)</p>')
_TEAM_ITEM = re.compile(r'TeamListView_ctrl\d+_DIV_Team')
_TEAM_LBL = re.compile(r'id="Content_Main_LBL_(Home|Guest)Team"[^>]*>([^<]*)<')


def parse_koosseis(html_text: str) -> dict[str, str]:
    """Koosseisulehelt {särginumber: rollitäht}; ainult teada positsiooniga mängijad (nimesid ei loeta)."""
    import html as _html
    starts = [m.start() for m in _PLAYER_ROW.finditer(html_text)] + [len(html_text)]
    out = {}
    for a, b in zip(starts, starts[1:]):
        block = html_text[a:b]
        nr = _PLAYER_NR.search(block)
        bold = _BOLD.findall(block)
        # mobiilivaate plokis: 1. paks rida = nimi (jäetakse vahele), 2. = positsioon
        roll = _POSITSIOON.get(_html.unescape(bold[1]).strip().lower()) if len(bold) > 1 else None
        if nr and roll:
            out[nr.group(1)] = roll
    return out


def _nimi(x: str) -> str:
    import html as _html
    return " ".join(_html.unescape(x).split()).casefold()


def meeskondade_id(stat_html: str) -> dict[str, str]:
    """Mängu lehe võistluse meeskondade loendist {"k": kodu TeamID, "v": külalise TeamID} (nime järgi)."""
    ids = {}
    for m in _TEAM_ITEM.finditer(stat_html):
        seg = stat_html[m.start(): m.start() + 3000]
        tid = re.search(r'HF_TeamID" value="(\d+)"', seg)
        nm = re.search(r'(?:title|alt)="([^"]+)"', seg)
        if tid and nm:
            ids.setdefault(_nimi(nm.group(1)), tid.group(1))
    out = {}
    for side, name in _TEAM_LBL.findall(stat_html):
        tid = ids.get(_nimi(name))
        if tid:
            out["k" if side == "Home" else "v"] = tid
    return out


def koosseisu_rollid(url: str, stat_html: str, fetcher, vahemalu: dict) -> dict | None:
    """{"k": {nr: roll}, "v": {...}} mängu meeskondade koosseisulehtedelt; `vahemalu` hoiab ühe ehituse jooksul toodud koosseise."""
    m = re.match(r"(https://[^/]+/)MatchStatistics\.aspx\?.*?\bID=(\d+)", url)
    if not m:
        return None
    base, comp = m.groups()
    out = {}
    for pool, tid in meeskondade_id(stat_html).items():
        key = f"{base}|{comp}|{tid}"
        if key not in vahemalu:
            try:
                vahemalu[key] = parse_koosseis(fetcher.get(f"{base}CompetitionTeamDetails.aspx?TeamID={tid}&ID={comp}"))
            except Exception:  # noqa: BLE001
                log.exception("koosseisu toomine ebaõnnestus: %s", key)
                vahemalu[key] = {}
        out[pool] = vahemalu[key]
    return out if any(out.values()) else None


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
    koosseisud: dict = {}   # ühe ehituse jooksul toodud koosseisud (rollid)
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
                stats.update(_pallid_ohutult(e.url, page, stats["setid"], fetcher, koosseisud))
            have[e.id] = stats
            uued.add(e.id)
            added += 1
    # varem salvestatud mängud ilma iga palli käiguta või rollideta (üks kord: None = proovitud, ei klappinud / rolle ei leitud)
    vanad = [e for e in sorted(events, key=lambda e: e.start, reverse=True)
             if e.id in have and e.id not in uued and ("pallid" not in have[e.id] or (have[e.id]["pallid"] and "rollid" not in have[e.id]))
             and "MatchStatistics.aspx" in (e.url or "")]
    taiendatud = 0
    for e in vanad[: max(0, MAX_PALLID - pallid)]:
        try:
            page = fetcher.get(e.url)
        except Exception:  # noqa: BLE001
            log.exception("statistika toomine ebaõnnestus: %s", e.url)
            continue
        uus = _pallid_ohutult(e.url, page, have[e.id].get("setid") or [], fetcher, koosseisud)
        if uus["pallid"] is None and have[e.id].get("pallid"):
            uus = {"rollid": None}   # varasem käik jääb alles, rolle ei proovi uuesti
        have[e.id].update(uus)
        taiendatud += 1
    if added or taiendatud:
        save(have, path)
    return added


def _pallid_ohutult(url: str, page: str, setid, fetcher, koosseisud: dict | None = None) -> dict:
    try:
        rollid = koosseisu_rollid(url, page, fetcher, koosseisud if koosseisud is not None else {})
        kaik = too_kaik(url, page, setid, fetcher, rollid)
    except Exception:  # noqa: BLE001
        log.exception("iga palli käigu toomine ebaõnnestus: %s", url)
        return {"pallid": None, "rollid": None}   # proovitud; ei proovi igal ehitusel uuesti
    if not kaik:
        return {"pallid": None, "rollid": None}
    return {"pallid": kaik[0], "rollid": kaik[1]}
