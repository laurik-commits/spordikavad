"""iCalendar (.ics) vood: tellimus telefoni ja arvuti kalendrisse (RFC 5545), genereeritakse koos ülejäänud lehega.

Failid (ehituse väljund):
    ics/meeskond/<ala>/<nimi>.ics   võistkonna kõik mängud (ka madalamad liigad)
    ics/hall/<nimi>.ics             halli kõik mängud
    ics/liiga/<ala>/<liiga>.ics     liiga mängud (ainult nähtavad tasemed, nagu lehel)
    ics/ala/<ala>.ics               ala mängud (nähtavad tasemed)
    ics/linn/<linn>-tipp.ics        linna tipp- ja esiliigad ning koondised (tase 1, 2, 5)
    ics/linn/<linn>-koik.ics        linna kõik nähtavad tasemed (lisaks noored)
    m/<id>/mang.ics                 üksik eelseisev mäng

Reeglid:
- Aeg on UTC-s (`…Z`), nii et suve- ja talveaja nihe on õige. Kellaajata mäng ja mitmepäevane üritus on terve päeva sündmus.
- Kestus on ala vaikimisi (allikad lõppaega ei anna).
- UID = `<mängu-id>@<host>`. Mängu id sõltub kuupäevast ja võistkondadest, mitte kellaajast: kellaaja muutus uuendab sama sündmust,
  kuupäeva muutus annab uue sündmuse (tellimuse puhul kaob vana voost, allalaaditud faili puhul võib jääda duplikaat).
- `GEO` ainult täpse asukohaga paikadel (ligikaudse koha koordinaat võiks juhatada valesse kohta); aadressi andmetes pole.
- `SEQUENCE` = muudatuste arv arhiivist.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

CRLF = "\r\n"
PRODID = "-//elakaasa.ee//Ela kaasa//ET"
# mängu vaikimisi kestus minutites (allikad lõppaega ei anna)
KESTUS = {"jalgpall": 120, "saalijalgpall": 90, "korvpall": 120, "vorkpall": 120, "kasipall": 90, "jaahoki": 150, "saalihoki": 90}
KESTUS_MANG = 120       # muu meeskonnamäng
KESTUS_URITUS = 180     # kellaajaga üritus ilma lõpuajata
TIPP_TASEMED = (1, 2, 5)
AKEN_PAEVI_TAGASI = 1   # voos on mängud alates eilsest


def esc(text: str) -> str:
    """TEXT-väärtuse põgenemine (RFC 5545 §3.3.11)."""
    return (text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n"))


def fold(line: str) -> str:
    """Rida murtakse 75 baidi (UTF-8) juures; jätkurida algab tühikuga. Mitmebaidist märki ei lõigata pooleks."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, cur, size, limit = [], [], 0, 75
    for ch in line:
        b = len(ch.encode("utf-8"))
        if size + b > limit:
            parts.append("".join(cur))
            cur, size, limit = [], 1, 74          # jätkurida: algustühik võtab ühe baidi
        cur.append(ch)
        size += b
    parts.append("".join(cur))
    return (CRLF + " ").join(parts)


def utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ymd(d: date) -> str:
    return d.strftime("%Y%m%d")


def host_of(base_url: str) -> str:
    return urlsplit(base_url).netloc or "elakaasa.ee"


def webcal(base_url: str) -> str:
    """https://elakaasa.ee/ → webcal://elakaasa.ee/ (tellimuse link)."""
    return base_url.replace("https://", "webcal://", 1).replace("http://", "webcal://", 1)


def paev_terve(e) -> bool:
    return bool(e.time_tbc or e.end)


def kestus(e) -> timedelta:
    if e.away:
        return timedelta(minutes=KESTUS.get(e.sport, KESTUS_MANG))
    return timedelta(minutes=KESTUS_URITUS)


def asukoht(e) -> str:
    if e.venue and e.city and e.city != e.venue:
        return f"{e.venue}, {e.city}"
    return e.venue or e.city or ""


def vevent(e, *, base_url: str, sport_name: str, geo=None, seq: int = 0, dtstamp: datetime) -> list[str]:
    """Ühe sündmuse VEVENT (reavahetuste ja murdmiseta read)."""
    title = f"{e.home} – {e.away}" if e.away else e.home
    own = e.source != "kava_valis"   # välismängul (telekavast) pole oma lehte: link viib kanali kavale
    page = f"{base_url}m/{e.id}/" if own else e.url
    desc = [e.league, sport_name]
    if e.result:
        desc.append("Tulemus: " + e.result.replace("-", ":"))
    if e.note:
        desc.append(e.note)
    desc += (["Allikas: " + e.url, "Ela kaasa: " + page] if own else ["Telekava: " + e.url]) + ["Enne kohaleminekut kontrolli kellaaega."]
    out = ["BEGIN:VEVENT", f"UID:{e.id}@{host_of(base_url)}", f"DTSTAMP:{utc(dtstamp)}", f"SEQUENCE:{seq}"]
    if paev_terve(e):
        out.append(f"DTSTART;VALUE=DATE:{ymd(e.start.date())}")
        out.append(f"DTEND;VALUE=DATE:{ymd(e.last_day + timedelta(days=1))}")
    else:
        out.append(f"DTSTART:{utc(e.start)}")
        out.append(f"DTEND:{utc(e.start + kestus(e))}")
    out.append("SUMMARY:" + esc(title))
    loc = asukoht(e)
    if loc:
        out.append("LOCATION:" + esc(loc))
    pos = geo(e) if geo else None
    if pos:
        out.append(f"GEO:{pos[0]:.5f};{pos[1]:.5f}")
    out += ["DESCRIPTION:" + esc("\n".join(desc)), "URL:" + page, "CATEGORIES:" + esc(sport_name), "TRANSP:TRANSPARENT", "END:VEVENT"]
    return out


def calendar(name: str, events, *, base_url: str, sports: dict, geo=None, seqs: dict | None = None, dtstamp: datetime, desc: str = "",
             feed: bool = True) -> str:
    """Kogu .ics tekst (CRLF-ridadega, murtud). feed=False: üksik mäng (ilma tellimuse vihjeteta)."""
    seqs = seqs or {}
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:" + esc(name),
             "X-WR-TIMEZONE:Europe/Tallinn"]
    if desc:
        lines.append("X-WR-CALDESC:" + esc(desc))
    if feed:
        lines += ["REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H"]
    for e in sorted(events, key=lambda x: (x.start, x.id)):
        lines += vevent(e, base_url=base_url, sport_name=sports.get(e.sport, e.sport), geo=geo, seq=seqs.get(e.id, 0), dtstamp=dtstamp)
    lines.append("END:VCALENDAR")
    return CRLF.join(fold(x) for x in lines) + CRLF


def koosta(events, *, today: date, base_url: str, sports: dict, listed, region_of, team_keys, team_slugs: dict, leagues: dict, slugify,
           geo=None, seqs: dict | None = None, now: datetime | None = None) -> dict:
    """Koostab kõik .ics failid. Tagastab {"files": {tee: tekst}, "paths": {võti: tee}, "overview": {...}} (tühje voogusid ei tehta).

    listed(e): sündmus on nähtaval tasemel; region_of(city) → Region või None (ainult kind == "city" saab linnavoo);
    team_keys(e) → [(ala, võistkond)]; team_slugs/leagues: nagu lehtedel (sama kaustanimi)."""
    now = now or datetime.now(timezone.utc)
    first = today - timedelta(days=AKEN_PAEVI_TAGASI)
    cur = [e for e in events if e.last_day >= first]
    files: dict[str, str] = {}
    paths: dict[tuple, str] = {}
    counts: dict[tuple, int] = {}

    def add(key: tuple, path: str, name: str, evs: list, desc: str = "") -> None:
        if not evs:
            return
        files[path] = calendar(name, evs, base_url=base_url, sports=sports, geo=geo, seqs=seqs, dtstamp=now, desc=desc)
        paths[key] = path
        counts[key] = len(evs)

    # võistkonnad
    by_team: dict[tuple, list] = defaultdict(list)
    for e in cur:
        for k in team_keys(e):
            by_team[k].append(e)
    for (sport, team), evs in by_team.items():
        sl = team_slugs.get((sport, team))
        if sl:
            add(("team", sport, team), f"ics/meeskond/{sport}/{sl}.ics", f"{team} ({sports.get(sport, sport)})", evs)
    # hallid (slug: nimi, kokkupõrke korral järjenumber)
    by_venue: dict[str, list] = defaultdict(list)
    for e in cur:
        if e.venue:
            by_venue[e.venue].append(e)
    taken: set[str] = set()
    for venue in sorted(by_venue):
        sl, n = slugify(venue), 2
        while sl in taken:
            sl, n = f"{slugify(venue)}-{n}", n + 1
        taken.add(sl)
        add(("venue", venue), f"ics/hall/{sl}.ics", venue, by_venue[venue])
    # liigad ja alad (nähtavad tasemed)
    vis = [e for e in cur if listed(e)]
    for (sport, league), sl in leagues.items():
        add(("league", sport, league), f"ics/liiga/{sport}/{sl}.ics", f"{league} ({sports.get(sport, sport)})",
            [e for e in vis if e.sport == sport and e.league == league])
    for sport, name in sports.items():
        add(("sport", sport), f"ics/ala/{sport}.ics", f"Ela kaasa: {name}", [e for e in vis if e.sport == sport])
    # linnad: tipp ja esiliigad (+ koondised) / kõik nähtavad
    cities: dict[str, tuple[str, list]] = {}
    for e in vis:
        r = region_of(e.city) if e.city else None
        if r is not None and r.kind == "city":
            cities.setdefault(r.slug, (r.name, []))[1].append(e)
    for slug, (name, evs) in cities.items():
        add(("city", slug, "tipp"), f"ics/linn/{slug}-tipp.ics", f"Ela kaasa: {name}, tipp- ja esiliigad",
            [e for e in evs if e.level in TIPP_TASEMED])
        add(("city", slug, "koik"), f"ics/linn/{slug}-koik.ics", f"Ela kaasa: {name}, kõik nähtavad tasemed", evs)
    # ülevaade lehele /kalendrid/
    ylevaade = {
        "linnad": [{"slug": slug, "name": name, "tipp": paths.get(("city", slug, "tipp")), "koik": paths.get(("city", slug, "koik")),
                    "n_tipp": counts.get(("city", slug, "tipp"), 0), "n_koik": counts.get(("city", slug, "koik"), 0)}
                   for slug, (name, _) in sorted(cities.items(), key=lambda kv: kv[1][0])],
        "alad": [{"key": k, "name": sports[k], "path": paths[("sport", k)], "n": counts[("sport", k)]} for k in sports if ("sport", k) in paths],
        "liigad": [{"key": k, "name": sports[k], "items": sorted(
            ({"name": key[2], "path": paths[key], "n": counts[key]} for key in paths if key[0] == "league" and key[1] == k), key=lambda x: x["name"])}
            for k in sports if any(key[0] == "league" and key[1] == k for key in paths)],
        "hallid": [],
    }
    venue_city = {v: next((x.city for x in evs if x.city), "") for v, evs in by_venue.items()}
    grouped: dict[str, list] = defaultdict(list)
    for key, path in paths.items():
        if key[0] == "venue":
            grouped[venue_city.get(key[1]) or "Muu"].append({"name": key[1], "path": path, "n": counts[key]})
    ylevaade["hallid"] = [{"city": c, "items": sorted(items, key=lambda x: x["name"])} for c, items in sorted(grouped.items())]
    # üksikmängud (ainult eelseisvad)
    for e in cur:
        if e.last_day >= today:
            path = f"m/{e.id}/mang.ics"
            files[path] = calendar(f"{e.home} – {e.away}" if e.away else e.home, [e], base_url=base_url, sports=sports, geo=geo, seqs=seqs,
                                   dtstamp=now, feed=False)
            paths[("game", e.id)] = path
    return {"files": files, "paths": paths, "counts": counts, "overview": ylevaade}


def kirjuta(out: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="")   # CRLF säilib
