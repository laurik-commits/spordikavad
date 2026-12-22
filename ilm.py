"""Ilmaprognoos mängu ajaks ja kohaks (Open-Meteo): temperatuur, sademed, tuul, õhurõhk.

Päring käib ehituse ajal (üks kord päevas, mitu koordinaati korraga), mitte brauserist: serverit pole. Koordinaadid tulevad
`paigad.toml`-ist (paik, mille nimi on mängu `venue`); ilma jaoks piisab kilomeetri täpsusest. Open-Meteo annab kuni 16 päeva ette:
kaugemal ja kellaajata mängul ilma ei näidata. Võrguga ehitus salvestab prognoosi `data/ilm.json`-i ja sama päeva võrguta
ehitused (merge'i järel, 2026-12-22) kasutavad seda; vanemat prognoosi ei näidata.
Ilm on kõigil mängudel (ka siseruumis: ilm mõjutab teekonda, mitte mängu), pärast mängu ei näidata.

Andmed: Open-Meteo.com, CC BY 4.0 (viitamine lehel on kohustus), tasuta mittekommertskasutuseks. Vt SOURCES.md.
Ilma viga ei tohi lehe ehitust katki teha (kutsuja püüab vea kinni).
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path

from scrapers.model import TALLINN

log = logging.getLogger("ilm")

BASE = "https://api.open-meteo.com/v1/forecast"
HOURLY = "temperature_2m,precipitation,weather_code,wind_speed_10m,pressure_msl"
DAYS = 16          # Open-Meteo prognoosi ulatus (täna + 15 päeva)
BATCH = 50         # koordinaati ühes päringus
ATTRIBUTION = "Ilmaandmed: Open-Meteo.com (CC BY 4.0)"
CACHE = Path(__file__).resolve().parent / "data" / "ilm.json"   # sama päeva prognoos võrguta ehitustele (salvesta/lae)

# WMO ilmakood → (sümbol, eestikeelne nimetus)
_CODES = [((0,), "☀️", "selge"), ((1, 2), "🌤️", "vähe pilvi"), ((3,), "☁️", "pilvine"), ((45, 48), "🌫️", "udu"),
          ((51, 53, 55, 56, 57), "🌦️", "uduvihm"), ((61, 63, 65, 66, 67), "🌧️", "vihm"), ((71, 73, 75, 77), "🌨️", "lumi"),
          ((80, 81, 82), "🌧️", "hoovihm"), ((85, 86), "🌨️", "lumesadu"), ((95, 96, 99), "⛈️", "äike")]


def kood(code: int) -> tuple[str, str]:
    for codes, emoji, text in _CODES:
        if code in codes:
            return emoji, text
    return "🌡️", "ilm"


def _num(x: float, digits: int = 0) -> str:
    """Eesti kirjaviis: miinus on „−“, koma kümnendkohana, „−0“ asemel „0“."""
    r = round(float(x), digits)
    s = f"{abs(r):.{digits}f}".replace(".", ",")
    return ("−" + s) if r < 0 else s


def hour_key(start: datetime) -> str:
    """Lähim täistund Tallinna ajas, Open-Meteo kuju: 2026-12-02T19:00."""
    s = start.astimezone(TALLINN) + timedelta(minutes=30)
    return s.strftime("%Y-%m-%dT%H:00")


def parse(text: str) -> list[dict]:
    """Open-Meteo vastus (üks koht = sõnastik, mitu = loend) → [{tund: [temp, sademed, ilmakood, tuul, rõhk]}] päringu järjekorras."""
    data = json.loads(text)
    items = data if isinstance(data, list) else [data]
    out = []
    for it in items:
        h = (it or {}).get("hourly") or {}
        times = h.get("time") or []
        cols = [h.get(k) or [] for k in ("temperature_2m", "precipitation", "weather_code", "wind_speed_10m", "pressure_msl")]
        out.append({t: [c[i] if i < len(c) else None for c in cols] for i, t in enumerate(times)})
    return out


def fetch(fetcher, points: list[tuple[float, float]]) -> dict[tuple[float, float], dict]:
    """{(lat, lon): {tund: väärtused}} kõigile punktidele; ebaõnnestunud pakett jäetakse vahele (ilma ilmata kohad)."""
    out: dict[tuple[float, float], dict] = {}
    for i in range(0, len(points), BATCH):
        chunk = points[i:i + BATCH]
        url = (f"{BASE}?latitude={','.join(str(p[0]) for p in chunk)}&longitude={','.join(str(p[1]) for p in chunk)}"
               f"&hourly={HOURLY}&wind_speed_unit=ms&timezone=Europe%2FTallinn&forecast_days={DAYS}")
        try:
            got = parse(fetcher.get(url))
        except Exception as exc:  # noqa: BLE001 - üks pakett ei tohi katki teha kogu ilma
            log.warning("Open-Meteo pakett %d ebaõnnestus: %s", i // BATCH + 1, exc)
            continue
        if len(got) != len(chunk):
            log.warning("Open-Meteo: vastuseid %d, koordinaate %d, pakett jäetakse vahele", len(got), len(chunk))
            continue
        out.update(zip(chunk, got))
    return out


def kokkuvote(v: list, when: datetime, updated: str) -> dict | None:
    """Näidatav kirje: lühike tekst reale ja pikemad väljad mängu lehele. None, kui andmed puuduvad."""
    if v is None or v[0] is None or v[2] is None:
        return None
    temp, rain, code, wind, pres = v
    emoji, text = kood(int(code))
    rec = {"emoji": emoji, "text": text, "t": _num(temp), "txt": f"{emoji} {_num(temp)}°", "updated": updated,
           "p": _num(rain or 0.0, 1), "w": _num(wind or 0.0, 0) if wind is not None else "", "h": _num(pres, 0) if pres is not None else ""}
    bits = [f"{text.capitalize()}, {_num(temp)} °C"]
    if rain:
        bits.append(f"sademeid {_num(rain, 1)} mm/h")
    if wind is not None:
        bits.append(f"tuul {_num(wind, 0)} m/s")
    rec["title"] = ", ".join(bits)
    return rec


def salvesta(weather: dict[str, dict], today: date, path: Path = CACHE) -> None:
    """Võrguga ehituse prognoos sama päeva võrguta ehitustele (merge'i järel ehitatakse leht salvestatud andmetest)."""
    path.write_text(json.dumps({"paev": today.isoformat(), "mangud": weather}, ensure_ascii=False, sort_keys=True) + "\n",
                    encoding="utf-8")


def lae(today: date, path: Path = CACHE) -> dict[str, dict]:
    """Sama päeva salvestatud prognoos, muidu tühi (vanemat prognoosi ei näidata)."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d.get("mangud") or {} if d.get("paev") == today.isoformat() else {}


def koosta(events, paigad, fetcher, today: date, now: datetime | None = None) -> dict[str, dict]:
    """{mängu id: ilmakirje} mängudele, mis algavad täna kuni 15 päeva pärast, millel on kellaaeg ja teada koht."""
    now = now or datetime.now(TALLINN)
    updated = f"{now.day}.{now.month:02d} kell {now:%H:%M}"
    last = today + timedelta(days=DAYS - 1)
    want = []
    for e in events:
        if e.time_tbc or not (today <= e.start.astimezone(TALLINN).date() <= last):
            continue
        p = paigad.paik_of(e.venue) if (e.venue and paigad.paigad) else None
        if p:
            want.append((e, (round(p.lat, 2), round(p.lon, 2))))
    points = sorted({pt for _, pt in want})
    if not points:
        return {}
    data = fetch(fetcher, points)
    out: dict[str, dict] = {}
    for e, pt in want:
        rec = kokkuvote((data.get(pt) or {}).get(hour_key(e.start)), e.start, updated)
        if rec:
            out[e.id] = rec
    log.info("Ilm: %d mängule (%d kohta, %d päringut)", len(out), len(points), -(-len(points) // BATCH))
    return out
