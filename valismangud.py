"""Eesti meeskondade välismängud telekavast (Delfi TV, ERR, Go3): eraldi osa päeva nimekirja all.

Kalender on „mida saab Eestis kohapeal vaatama minna“. Välismängud on ainult lisa neile, kes tahavad Eesti meeskonnale
ekraanilt kaasa elada, seepärast on need eraldi: oma andmed (`data/valismangud.json`), oma osa lehel, ei sega kaarti,
linnade/tasemete filtreid, Instagrami karusselli, analüüsi ega tabeleid. Kava annab ainult aja, ala, „Kodu – Võõras“
ja kanali: liigat, kohta ega tulemust me ei tea (märkus „Info telekavast: kontrolli algusaega ja toimumiskohta“).

Millal kava rida on „Eesti meeskond välismaal“ (reegel, mitte arvamus):
- ükski meie allika mäng sellega ei seostu (muidu on mäng juba kalendris) ja kodumäng ei ole `[[koduhall]]` kaudu lisatud;
- koondis: üks pool on täpselt „Eesti“ (+ U-vanus, mehed/naised/noored), teine pool ei ole Eesti meeskond;
- klubi: Eesti meeskond (ulekanded.toml `[[valismeeskond]]`) on KÜLALINE ja kodumeeskond ei ole Eesti meeskond (ei ole
  koondis, `[[valismeeskond]]`/`[[koduhall]]` klubi ega meie andmetes Eestis kodumänguga meeskond). Eesti klubi kodumäng,
  mida kalender ei tunne, on andmelünk, mitte välismäng: seda ei näidata.
Kui sama mäng on mitmel kanalil (ERR ja Go3), liidetakse need üheks reaks.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

import ulekanded
from scrapers.model import TALLINN, Event, make_id, new_event

log = logging.getLogger("valismangud")

ROOT = Path(__file__).parent
PATH = ROOT / "data" / "valismangud.json"
SOURCE = "kava_valis"
LEAGUE = "Eesti meeskond välismaal (telekavast)"
KOONDIS = re.compile(r"^eesti(?: u ?\d{2})?(?: (?:naised|mehed|noored))?$")


def _norm(name: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", plain)).strip()


def is_koondis(name: str) -> bool:
    return bool(KOONDIS.match(_norm(name)))


def _clubs(cfg: dict, key: str, sport: str) -> list[set[str]]:
    return [t for t in (ulekanded._tokens(h.get("nimi", "")) for h in cfg.get(key, []) if h.get("sport") == sport) if t]


def _is_club(name: str, sport: str, cfg: dict, keys=("valismeeskond", "koduhall")) -> bool:
    toks = ulekanded._tokens(name)
    return any(c <= toks for key in keys for c in _clubs(cfg, key, sport))


def eesti(name: str, sport: str, cfg: dict, hosts: dict[str, list[set[str]]] | None = None) -> bool:
    """Kas see pool on Eesti meeskond: koondis, valismeeskonna või koduhalli tabeli klubi või meeskond, kes on meie andmetes
    KODUMEESKOND Eestis toimuval mängul (Eesti klubid võõrustavad Eestis; välisklubi kodumäng on välismaal ja jääb andmetest välja)."""
    if is_koondis(name) or _is_club(name, sport, cfg):
        return True
    toks = ulekanded._tokens(name)
    return bool(toks) and any(h <= toks for h in (hosts or {}).get(sport, []))


def valjavota(streams, events, cfg: dict) -> list[dict]:
    """Kava read → välismängud: [{"id", "sport", "start", "home", "away", "by": [kanalid], "url", "also": [{"by","url"}]}]."""
    events = list(events)
    hosts: dict[str, list[set[str]]] = {}
    for e in events:
        t = ulekanded._tokens(e.home)
        if t and e.city:
            hosts.setdefault(e.sport, []).append(t)
    out: dict[str, dict] = {}
    for s in streams:
        if not s.get("away") or ulekanded._candidates(events, s):
            continue
        sport, home, away = s["sport"], s["home"], s["away"]
        kh, ka = is_koondis(home), is_koondis(away)
        if kh or ka:
            ok = not eesti(away if kh else home, sport, cfg, hosts)
        else:
            ok = _is_club(away, sport, cfg, ("valismeeskond",)) and not eesti(home, sport, cfg, hosts)
        if not ok:
            continue
        rid = make_id(SOURCE, s["start"], home, away)
        rec = out.setdefault(rid, {"id": rid, "sport": sport, "start": s["start"].astimezone(TALLINN).isoformat(), "home": home.strip(),
                                   "away": away.strip(), "by": [], "url": s["url"], "also": []})
        if s["by"] not in rec["by"]:
            rec["by"].append(s["by"])
            if len(rec["by"]) > 1:
                rec["also"].append({"by": s["by"], "url": s["url"]})
    return sorted(out.values(), key=lambda r: (r["start"], r["id"]))


def load(path: Path = PATH) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    try:
        return list(json.loads(path.read_text(encoding="utf-8")).get("games", {}).values())
    except ValueError:
        log.warning("%s: vigane fail, alustan tühjalt", path)
        return []


def save(games: list[dict], path: Path = PATH) -> None:
    """Kirjutab ainult siis, kui sisu muutus (ei tekita igapäevast commit'i)."""
    path = Path(path)
    new = {g["id"]: g for g in games}
    if path.exists() and {g["id"]: g for g in load(path)} == new:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"games": new}, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def update(old: list[dict], new: list[dict], today: date, *, refreshed=(), days_back: int = 14) -> list[dict]:
    """Uued mängud vanade peale. Välja lähevad `days_back` päevast vanemad ning tulevased mängud, mis kanalitelt, mille kava
    täna loeti (`refreshed`), kavast kadusid (ülekanne jäi ära). Kui kava lugemine ebaõnnestus, vanad jäävad."""
    refreshed = set(refreshed)
    first = today - timedelta(days=days_back)
    fresh = {g["id"] for g in new}
    out = {}
    for g in [*old, *new]:
        day = datetime.fromisoformat(g["start"]).astimezone(TALLINN).date()
        if day < first:
            continue
        if g["id"] not in fresh and day >= today and set(g["by"]) <= refreshed:
            continue
        out[g["id"]] = g
    return sorted(out.values(), key=lambda r: (r["start"], r["id"]))


def by_day(games: list[dict], days) -> dict[date, list[dict]]:
    days = set(days)
    out: dict[date, list[dict]] = {d: [] for d in days}
    for g in games:
        d = datetime.fromisoformat(g["start"]).astimezone(TALLINN).date()
        if d in out:
            out[d].append({**g, "time": datetime.fromisoformat(g["start"]).astimezone(TALLINN).strftime("%H:%M"), "match": f"{g['home']} – {g['away']}"})
    for lst in out.values():
        lst.sort(key=lambda g: (g["start"], g["id"]))
    return out


def to_events(games: list[dict]) -> list[Event]:
    """Sündmused iCal-voo jaoks (`ics/valismaal.ics`); mängu lehte neil ei ole, link viib kanali kavale."""
    out = []
    for g in games:
        start = datetime.fromisoformat(g["start"])
        out.append(new_event(source=SOURCE, sport=g["sport"], league=LEAGUE, start=start, home=g["home"], away=g["away"], venue="", city="",
                             url=g["url"], level=1, video=g["url"], video_by=", ".join(g["by"]), note=ulekanded.KAVA_NOTE))
    return out


def calendar_rows(games: list[dict], first: date) -> list[dict]:
    """kalender.json: lühikeste võtmetega (site/kalender.js joonistab need päeva lõppu)."""
    rows = []
    for g in games:
        if datetime.fromisoformat(g["start"]).astimezone(TALLINN).date() < first:
            continue
        rows.append({"id": g["id"], "s": g["sport"], "t": g["start"][:16], "h": g["home"], "a": g["away"], "b": ", ".join(g["by"]), "u": g["url"]})
    return rows
