"""„Võtan osa“ lehed: `/votan-osa/` (kuude ja nädalate kaupa, kliendipoolsed filtrid) ja iga ürituse oma leht `/votan-osa/<id>/` (schema.org SportsEvent).

`peidetud`: kõigil lehtedel `noindex, nofollow`, saidikaardil ei ole, ühelgi olemasoleval lehel linki pole. `avalik`: nimekirjaleht on indekseeritav ja saidikaardil
(ürituste lehed jäävad praegu `noindex`: SEO hiljem). Oma CSS ja JS on kaustas `/votan-osa/`, nii et avalik `style.css` ei muutu.
Filter näitab ainult üritusi, mille väärtus on TEADA „jah“; teadmata (None) väärtusega üritused jäävad filtrist välja. Omadusi ei arvata.
"""

from __future__ import annotations

import json
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from .model import GROUPS, SPORT_GROUP, SPORTS, ParticipationEvent
from .collect import LABELS

SITE = Path(__file__).resolve().parent.parent / "site"
MONTHS = ["jaanuar", "veebruar", "märts", "aprill", "mai", "juuni", "juuli", "august", "september", "oktoober", "november", "detsember"]
SHORT = ["jaan", "veebr", "märts", "apr", "mai", "juuni", "juuli", "aug", "sept", "okt", "nov", "dets"]
DEADLINE_SOON_DAYS = 7
INTRO = "Valik Eesti harrastusspordiüritustest. Täpne info ja registreerimine korraldaja lehel."


def _d(d: date) -> str:
    return f"{d.day}. {MONTHS[d.month - 1]}"


def when(e: ParticipationEvent) -> str:
    if e.last_date != e.start_date:
        a, b = e.start_date, e.last_date
        return f"{a.day}.–{_d(b)}" if a.month == b.month else f"{_d(a)} – {_d(b)}"
    s = _d(e.start_date)
    if isinstance(e.start, datetime) and (e.start.hour, e.start.minute) != (0, 0):
        s += f" kell {e.start:%H:%M}"
    return s


def fee_text(f: float | None) -> str:
    if f is None:
        return ""
    return (f"{f:.2f}".replace(".", ",").replace(",00", "")) + " € alates"


def row(e: ParticipationEvent, today: date) -> dict:
    deadline = e.registration_deadline
    left = (deadline - today).days if deadline else None
    return {"e": e, "id": e.id, "sport": e.sport, "sport_name": SPORTS.get(e.sport, e.sport), "group": SPORT_GROUP.get(e.sport, ""), "when": when(e), "day": e.start_date.day,
            "mon": SHORT[e.start_date.month - 1], "region": e.region, "distances": ", ".join(e.distances), "fee": fee_text(e.fee_from),
            "deadline": deadline.isoformat() if deadline else "", "deadline_text": f"{deadline.day}.{deadline.month:02d}.{deadline.year}" if deadline else "",
            "deadline_soon": left is not None and 0 <= left <= DEADLINE_SOON_DAYS, "deadline_past": left is not None and left < 0,
            "flags": {k: ("1" if v is True else "0" if v is False else "") for k, v in
                      (("beginner", e.beginner_friendly), ("license", e.license_required), ("kids", e.kids_events))}}


def groups(events: list[ParticipationEvent], today: date) -> list[dict]:
    """[{"title": "Jaanuar 2027", "weeks": [{"title": "Nädal 3 · 18.–24. jaanuar", "rows": [...]}]}] kuude ja ISO nädalate kaupa."""
    out: list[dict] = []
    for e in events:
        d = e.start_date
        mtitle = f"{MONTHS[d.month - 1].capitalize()} {d.year}"
        if not out or out[-1]["title"] != mtitle:
            out.append({"title": mtitle, "weeks": []})
        mon = d - timedelta(days=d.weekday())
        sun = mon + timedelta(days=6)
        wtitle = f"Nädal {d.isocalendar()[1]} · " + (f"{mon.day}.–{_d(sun)}" if mon.month == sun.month else f"{_d(mon)} – {_d(sun)}")
        weeks = out[-1]["weeks"]
        if not weeks or weeks[-1]["title"] != wtitle:
            weeks.append({"title": wtitle, "rows": []})
        weeks[-1]["rows"].append(row(e, today))
    return out


def event_ld(e: ParticipationEvent, url: str) -> str:
    data: dict = {"@context": "https://schema.org", "@type": "SportsEvent", "name": e.name, "url": url,
                  "startDate": e.start.isoformat(timespec="minutes") if isinstance(e.start, datetime) else e.start.isoformat(),
                  "sport": SPORTS.get(e.sport, e.sport), "eventStatus": "https://schema.org/EventScheduled",
                  "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode"}
    if e.end:
        data["endDate"] = e.end.isoformat(timespec="minutes") if isinstance(e.end, datetime) else e.end.isoformat()
    elif e.last_date != e.start_date:
        data["endDate"] = e.last_date.isoformat()
    if e.location or e.region:
        place: dict = {"@type": "Place", "name": e.location or e.region}
        if e.region:
            place["address"] = {"@type": "PostalAddress", "addressRegion": e.region, "addressCountry": "EE"}
        data["location"] = place
    if e.fee_from is not None:
        data["offers"] = {"@type": "AggregateOffer", "lowPrice": e.fee_from, "priceCurrency": "EUR", "url": e.url}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def ehita(out: Path, env, common: dict, events: list[ParticipationEvent], today: date, base_url: str, state: str, urls: list[str] | None = None) -> int:
    """Kirjutab `out/votan-osa/`; tagastab ürituste arvu. `state` = peidetud | avalik."""
    if state not in ("peidetud", "avalik"):
        raise ValueError(f"votan_osa.pages.ehita: olek {state!r}")
    kaust = out / "votan-osa"
    kaust.mkdir(parents=True, exist_ok=True)
    css = (SITE / "votan_osa.css").read_text(encoding="utf-8").rstrip("\n") + "\n" + "".join(
        f".vo-list time.vo-g-{k} {{ background: {g['color']}; }}\n" for k, g in GROUPS.items())
    (kaust / "votan_osa.css").write_text(css, encoding="utf-8")
    shutil.copy(SITE / "votan_osa.js", kaust / "votan_osa.js")
    grp = groups(events, today)
    used = {e.sport for e in events}
    sport_groups = [{"key": gk, "name": g["name"], "sports": [{"key": k, "name": SPORTS[k]} for k in SPORTS if SPORT_GROUP[k] == gk and k in used]}
                    for gk, g in GROUPS.items()]
    sport_groups = [g for g in sport_groups if g["sports"]]
    regions = sorted({e.region for e in events if e.region})
    index = state == "avalik"
    ctx = dict(common, state=state, intro=INTRO, groups=grp, n=len(events), sport_groups=sport_groups, regions=regions, noindex_list=not index, source_labels=list(LABELS.values()))
    (kaust / "index.html").write_text(
        env.get_template("votan_osa.html").render(ctx, root="../", canonical=f"{base_url}votan-osa/"), encoding="utf-8")
    for e in events:
        d = kaust / e.id
        d.mkdir(exist_ok=True)
        page = f"{base_url}votan-osa/{e.id}/"
        (d / "index.html").write_text(
            env.get_template("votan_osa_event.html").render(common, e=e, r=row(e, today), when=when(e), sport_name=SPORTS.get(e.sport, e.sport), root="../../",
                                                           canonical=page, ld=event_ld(e, page), intro=INTRO, state=state), encoding="utf-8")
    if index and urls is not None:
        urls.append(f"{base_url}votan-osa/")
    return len(events)
