"""Ühised abid: eesti kuunimed, maakonna tuvastus kohateksti põhjal, distantside normaliseerimine, sama ürituse liitmine mitmest allikast."""

from __future__ import annotations

import re
from datetime import date

from .model import ParticipationEvent, norm

MONTHS = {"jaan": 1, "veebr": 2, "märts": 3, "marts": 3, "apr": 4, "mai": 5, "juuni": 6, "juuli": 7, "aug": 8, "sept": 9, "okt": 10, "nov": 11, "dets": 12}
COUNTIES = ("Harjumaa", "Hiiumaa", "Ida-Virumaa", "Jõgevamaa", "Järvamaa", "Läänemaa", "Lääne-Virumaa", "Põlvamaa", "Pärnumaa", "Raplamaa", "Saaremaa",
            "Tartumaa", "Valgamaa", "Viljandimaa", "Võrumaa")
_EN_COUNTY = {c.replace("maa", "") if c.endswith("maa") and "-" not in c else c: c for c in COUNTIES}
_EN_COUNTY.update({"Ida-Viru": "Ida-Virumaa", "Lääne-Viru": "Lääne-Virumaa", "Harju": "Harjumaa", "Hiiu": "Hiiumaa", "Jõgeva": "Jõgevamaa", "Järva": "Järvamaa",
                   "Lääne": "Läänemaa", "Põlva": "Põlvamaa", "Pärnu": "Pärnumaa", "Rapla": "Raplamaa", "Saare": "Saaremaa", "Tartu": "Tartumaa",
                   "Valga": "Valgamaa", "Viljandi": "Viljandimaa", "Võru": "Võrumaa"})


def county_from_text(text: str, geo=None) -> str:
    """Maakond kohateksti põhjal: otse „<X> maakond“ / „<X>maa“, English „<X> County“, muidu tuntud linn või koht seadistusest (`Geo`). Teadmata = ""."""
    if not text:
        return ""
    m = re.search(r"([A-ZÕÄÖÜ][\wõäöü]+(?:-[A-ZÕÄÖÜ][\wõäöü]+)?)\s+(?:maakond|County)", text)
    if m and m.group(1) in _EN_COUNTY:
        return _EN_COUNTY[m.group(1)]
    for c in COUNTIES:
        if c.lower() in text.lower():
            return c
    if geo is not None:
        low = text.lower()
        for name in sorted(list(geo.cities) + list(geo.places), key=len, reverse=True):
            # terve kohanimi + kuni 4 tähte käändelõppu („Tallinnas“, „Tartus“); „Valgjärve“ ei ole Valga ja „Paidra“ ei ole Paide
            if re.search(r"(?<![\wõäöü])" + re.escape(name.lower()) + r"[a-zõäöü]{0,4}(?![\wõäöü])", low):
                county = geo.county_of(name)
                if county:
                    return county
    return ""


def explicit_county(text: str) -> str:
    """Maakond ainult siis, kui see on tekstis sõnaselgelt kirjas („Pärnumaa neljapäevak“, „Lääne-Virumaa“, „Põlva maakond“); linna nime järgi ei arvata."""
    m = re.search(r"([A-ZÕÄÖÜ][\wõäöü]+(?:-[A-ZÕÄÖÜ][\wõäöü]+)?)\s+maakond", text or "")
    if m and m.group(1) in _EN_COUNTY:
        return _EN_COUNTY[m.group(1)]
    low = (text or "").lower()
    return next((c for c in sorted(COUNTIES, key=len, reverse=True) if c.lower() in low), "")


FOREIGN_WORDS = ("läti", "leedu", "soome", "rootsi", "norra", "poola", "saksamaa", "venemaa", "ukraina", "tšehhi", "taani", "island", "hiina", "türgi", "egiptus",
                 "(lv)", "(lt)", "(fin)", "(swe)", "(nor)", "(pol)", "(cze)", "(ger)", "(den)")


def foreign_hint(text: str, geo=None) -> bool:
    """Kohatekst viitab välismaale (riigi nimi või `config.toml [geo] foreign` linn). Ainult Eestis toimuv: välismaa üritused jäävad välja."""
    low = (text or "").lower()
    if any(re.search(r"(?<![\wõäöü])" + re.escape(w.strip("()")) + r"(?![\wõäöü])", low) for w in FOREIGN_WORDS):
        return True
    if geo is not None:
        return any(re.search(r"(?<![\wõäöü])" + re.escape(c.lower()) + r"(?![\wõäöü])", low) for c in geo.foreign if len(c) >= 4)
    return False


def safe_url(url: str, base: str = "") -> str:
    """Ainult http(s)-link (suhteline lahendatakse `base` järgi); `javascript:` jms ja vigased lingid annavad tühja sõne."""
    from urllib.parse import urljoin, urlsplit
    try:
        full = urljoin(base, (url or "").strip())
        parts = urlsplit(full)
    except ValueError:
        return ""
    return full if parts.scheme in ("http", "https") and parts.netloc else ""


def norm_distance(value: str, unit: str) -> str:
    """„7“, „km“ → „7 km“; „0.3“, „km“ → „300 m“; „21,1“ → „21,1 km“."""
    num = float(value.replace(",", "."))
    unit = unit.lower()
    if unit == "m":
        num, unit = num / 1000.0, "km"
    if num < 1:
        return f"{round(num * 1000)} m"
    s = f"{num:.4f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{s} km"


def distances_from_text(text: str) -> list[str]:
    """Distantsid, mis tekstis sõnaselgelt on („7 km“, „21,1 km“, „300 m“, „poolmaraton“ = 21,1 km, „maraton“ = 42,2 km); muidu tühi."""
    out: list[str] = []
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(km|m)\b", text, re.I):
        d = norm_distance(m.group(1), m.group(2))
        if d not in out:
            out.append(d)
    low = text.lower()
    if "poolmaraton" in low and "21,1 km" not in out:
        out.append("21,1 km")
    elif re.search(r"(?<!pool)maraton", low) and "42,2 km" not in out and re.search(r"\b(jooks|maanteejooks|linnamaraton)\b|\bmaraton\s*42", low):
        out.append("42,2 km")
    return out


def same_event(a: ParticipationEvent, b: ParticipationEvent) -> bool:
    if a.sport != b.sport or a.start_date != b.start_date:
        return False
    if a.region and b.region and a.region != b.region:
        return False                 # sama nimi samal päeval eri maakonnas on eri üritus
    na, nb = norm(a.name), norm(b.name)
    if na == nb:
        return True
    ta, tb = set(na.split()), set(nb.split())
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.6


def merge(events: list[ParticipationEvent]) -> list[ParticipationEvent]:
    """Sama üritus mitmest allikast üheks: puuduvad väljad täidetakse teisest, viited liidetakse; allikate järjekord = eelistus."""
    out: list[ParticipationEvent] = []
    for e in events:
        for o in out:
            if same_event(o, e):
                for f in ("location", "region", "registration_deadline", "fee_from", "beginner_friendly", "license_required", "kids_events"):
                    if getattr(o, f) in (None, "") and getattr(e, f) not in (None, ""):
                        setattr(o, f, getattr(e, f))
                if not o.distances and e.distances:
                    o.distances = list(e.distances)
                if o.end is None and e.end is not None:
                    o.end = e.end
                have = {x["url"] for x in o.links} | {o.url}
                for link in [{"label": e.source, "url": e.url}, *e.links]:
                    if link["url"] not in have:
                        o.links.append(link)
                        have.add(link["url"])
                break
        else:
            out.append(e)
    return out


def infer_year(day: int, month: int, today: date) -> date:
    """Kuupäev ilma aastata: lähim tulevik (kuni 30 päeva minevikku loetakse sama aasta omaks)."""
    d = date(today.year, month, day)
    if (today - d).days > 30:
        d = date(today.year + 1, month, day)
    return d
