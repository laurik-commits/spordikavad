"""Võrkpall: kõik DataProjecti süsteemis olevad võistlused (Balti liiga, Eesti meistriliigad, karikad).

Võistluste nimekiri on config.toml-is (`competitions`), sest DataProjecti ID-d muutuvad igal hooajal:
    competitions = [{ host = "bvl-web", id = 29, pid = 30, league = "Balti liiga (mehed)" }, ...]

Leht https://<host>.dataproject.com/CompetitionMatches.aspx?ID=..&PID=.. on ASP.NET leht, iga mäng
on plokk, mille elementide id lõpud on püsivad: LB_DataOra (kuupäev "DD/MM/YYYY - HH:MM"),
LB_Palasport (saal), Label6 (kodumeeskond), Label7 (külalismeeskond). Mängu link:
MatchStatistics.aspx?mID=... Kõik saalid on Ida-Euroopa ajavööndis (EET), sama mis Tallinnas.

Väljalangemismängude staadium (karikas, play-off): mängud on lehel staadiumi plokkides (LYR_LegName pealkiri, nt „Veerandfinaal“,
„Aadu Luukase poolfinaal“, „Finaal“). Staadium läheb mängu märkuseks (`note`, inglise pealkirjad eesti keelde), kui pealkirjas on finaal, play-off, koht või pronks;
põhiturniiri plokid („Regular season“ vms) märkust ei anna.
"""

from __future__ import annotations

import html
import re
from datetime import datetime

from .model import Event, new_event

NAME = "vorkpall_dataproject"
SPORT = "vorkpall"

_ROW_START = re.compile(r'id="[^"]*RADLIST_Matches_ctrl\d+_MatchRow"')
_LEG = re.compile(r'LYR_LegName".*?<h3[^>]*>(.*?)</h3>', re.S)
_STAADIUM = re.compile(r"finaal|final|play-?off|pronks|bronze|medal|koht|place", re.I)
# Balti liiga pealkirjad on inglise keeles
_EESTI = {"final": "Finaal", "finals": "Finaal", "semifinal": "Poolfinaal", "semifinals": "Poolfinaal", "semi finals": "Poolfinaal",
          "quarter final": "Veerandfinaal", "quarter finals": "Veerandfinaal", "quarterfinals": "Veerandfinaal",
          "3rd place": "3. koha mäng", "bronze": "3. koha mäng", "3-4.koht": "3. koha mäng", "play-off": "Play-off", "playoff": "Play-off"}


def _staadiumid(page: str) -> list[tuple[int, str]]:
    """[(algus, staadium)] lehe staadiumi plokkidest; staadium tühi, kui plokk pole väljalangemismäng."""
    out = []
    for m in _LEG.finditer(page):
        name = " ".join(html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).split())
        out.append((m.start(), _EESTI.get(name.lower(), name) if _STAADIUM.search(name) else ""))
    return out


def _staadium(legs: list[tuple[int, str]], pos: int) -> str:
    name = ""
    for start, n in legs:
        if start > pos:
            break
        name = n
    return name


def base_url(comp: dict) -> str:
    return f"https://{comp['host']}.dataproject.com/"


def comp_query(comp: dict) -> str:
    return f"ID={comp['id']}" + (f"&PID={comp['pid']}" if comp.get("pid") else "")


def matches_url(comp: dict) -> str:
    return f"{base_url(comp)}CompetitionMatches.aspx?{comp_query(comp)}"


def _field(block: str, suffix: str) -> str:
    m = re.search(r'id="[^"]*RADLIST_Matches_ctrl\d+_' + suffix + r'"[^>]*>(.*?)</span>', block, re.S)
    if not m:
        return ""
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()


def _result(block: str) -> str:
    """Võidetud setid "kodu-võõras" (nt "3-1") rea ENDA nähtavatest väljadest (LB_SetCasa / LB_SetOspiti, väiksel ekraanil Label1 / Label5).
    Mängimata mängul on väljad tühjad või mõlemad 0: tulemus tühi.

    NB: peidetud väljad HF_WonSetHome / HF_WonSetGuest ei sobi: HTML-is on igal plokil lõpus KÕRVAL OLEVA (järgmise) rea peidetud väljad,
    mis andis igale mängule järgmise mängu tulemuse (viga parandatud 2026-11-28)."""
    home = _field(block, "LB_SetCasa") or _field(block, "Label1")
    guest = _field(block, "LB_SetOspiti") or _field(block, "Label5")
    if home.isdigit() and guest.isdigit() and int(home) + int(guest) > 0:
        return f"{int(home)}-{int(guest)}"
    return ""


def parse(page: str, comp: dict) -> list[Event]:
    starts = [m.start() for m in _ROW_START.finditer(page)] + [len(page)]
    legs = _staadiumid(page)
    events: list[Event] = []
    for a, b in zip(starts, starts[1:]):
        block = page[a:b]
        when = _field(block, "LB_DataOra")
        # Label6/Label7 on olemas igas plokis, Label2/Label4 ainult osades
        home = _field(block, "Label6") or _field(block, "Label2")
        away = _field(block, "Label7") or _field(block, "Label4")
        mid = re.search(r"MatchStatistics\.aspx\?mID=(\d+)", block)
        dm = re.match(r"(\d{2}/\d{2}/\d{4})(?:\s*-\s*(\d{1,2}:\d{2}))?", when)
        if not (dm and home and away and mid):
            continue  # edasilükatud või määramata mäng
        start = datetime.strptime(f"{dm.group(1)} {dm.group(2) or '00:00'}", "%d/%m/%Y %H:%M")
        events.append(
            new_event(
                source=NAME, sport=SPORT, league=comp["league"], start=start, home=home, away=away,
                venue=_field(block, "LB_Palasport"), city="",
                url=f"{base_url(comp)}MatchStatistics.aspx?mID={mid.group(1)}&{comp_query(comp)}",
                time_tbc=dm.group(2) is None, level=comp.get("level", 1), result=_result(block), note=_staadium(legs, a),
            )
        )
    return events


def fetch(fetcher, source: dict | None = None) -> list[Event]:
    events: list[Event] = []
    for comp in (source or {}).get("competitions", []):
        events.extend(parse(fetcher.get(matches_url(comp)), comp))
    return events
