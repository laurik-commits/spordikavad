"""Iganädalane Instagrami karussell: Tallinna mängud järgmiseks 7 päevaks (E–P), PNG 1080×1350 (4:5) + caption.txt.

Kihid (et sama andmeid ja stiili saaks hiljem taaskasutada nt video jaoks):
1. `nadala_mangud` / `koosta`: andmed → slaidide mudel (lihtsad sõnastikud: kaas, päeva slaid, lõpp) + postituse tekst.
2. `renderda`: slaidi mudel → PNG baiti (Pillow). Kujundus on ainult tekst, kujundid ja ala värvid (sports.toml); logod ja fotod on keelatud.
Font Inter (OFL, `site/fonts/inter/`) on repos, et renderdus oleks igal pool sama; Pillow on niigi OG-piltide sõltuvus
(brauserit ei ole vaja, Actionsis pole midagi lisaks paigaldada).

Käsitsi: `python -m instagram --out kataloog [--week 2026-W49] [--offline]` (andmed samast andmestikust, mis lehte toidab).
"""

from __future__ import annotations

import argparse
import functools
import io
import logging
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

log = logging.getLogger("instagram")
from analuus import ulevaade
from scrapers.model import TALLINN

FONTS = Path(__file__).resolve().parent / "site" / "fonts" / "inter"
W, H = 1080, 1350
SS = 2                      # renderdus 2× suuruses ja vähendus: sujuvamad servad
MIN_MANGE = 3               # alla selle karusselli ei tehta (hooajavaheaeg)
READS_PER_SLIDE = 7         # mänge ühel päeva slaidil
MAX_SLIDES = 10
TASAVAHE = 0.20             # esiliigamäng on „tasavägine“, kui kodu- ja külalisvõidu tõenäosuse vahe ≤ see
LEVELS = (1, 2, 5)          # tipp, esiliigad, koondised (noored ja madalamad jäävad välja)
SITE = "elakaasa.ee"

NAVY = "#14457a"            # lehe päise sinine
NAVY_DARK = "#0d2f56"
PAPER = "#f6f4ee"
INK = "#14202e"
MUTED = "#566272"
SOFT = "#c8daf0"            # teisene tekst sinisel (kontrast ≥ 7:1)
LINE = "#e3dfd3"

WEEKDAYS = ["Esmaspäev", "Teisipäev", "Kolmapäev", "Neljapäev", "Reede", "Laupäev", "Pühapäev"]
MONTHS = ["jaanuar", "veebruar", "märts", "aprill", "mai", "juuni", "juuli", "august", "september", "oktoober", "november", "detsember"]
SHORT_MONTHS = ["jaan", "veebr", "märts", "apr", "mai", "juuni", "juuli", "aug", "sept", "okt", "nov", "dets"]


# ---- andmed -> slaidide mudel ---------------------------------------------------------------------------------------

def week_id(monday: date) -> str:
    y, w, _ = monday.isocalendar()
    return f"{y}-W{w:02d}"


def parse_week(text: str) -> date:
    """„2026-W49“ → esmaspäev."""
    y, w = text.split("-W")
    return date.fromisocalendar(int(y), int(w), 1)


def next_monday(today: date) -> date:
    """Esmaspäeval sama päev, muul päeval järgmine esmaspäev."""
    return today + timedelta(days=(7 - today.weekday()) % 7)


def date_range(monday: date) -> str:
    sunday = monday + timedelta(days=6)
    if monday.month == sunday.month:
        return f"{monday.day}.–{sunday.day}. {MONTHS[monday.month - 1]}"
    return f"{monday.day}. {SHORT_MONTHS[monday.month - 1]} – {sunday.day}. {SHORT_MONTHS[sunday.month - 1]}"


def nadala_mangud(events, monday: date, *, city: str = "Tallinn", levels=LEVELS) -> list:
    end = monday + timedelta(days=6)
    return sorted((e for e in events if e.city == city and e.level in levels and monday <= e.start.date() <= end),
                  key=lambda e: (e.start.date(), e.time_tbc, e.start, e.level, e.id))


def _rida(e, sports: dict, colors: dict) -> dict:
    away = e.away
    return {"time": "" if e.time_tbc else f"{e.start:%H:%M}", "sport": e.sport, "sport_name": sports.get(e.sport, e.sport),
            "color": colors.get(e.sport, NAVY), "title": f"{e.home} – {away}" if away else e.home,
            "place": e.venue or e.city, "level": e.level, "id": e.id}


def eesti_valik(events, overview, monday: date, *, max_vahe: float = TASAVAHE) -> list:
    """Kogu Eesti nädala valik: kõik tipp- ja koondisemängud + esiliigamängud, kus mudeli hinnangul on kodu- ja külalisvõidu
    tõenäosus lähedal (vahe ≤ max_vahe). Esiliigamängu, millele mudel ennustust ei anna (alla 3 mängu või ala pole lubatud), ei võeta."""
    end = monday + timedelta(days=6)
    out = []
    for e in events:
        if not (monday <= e.start.date() <= end):
            continue
        if e.level in (1, 5):
            out.append(e)
        elif e.level == 2:
            r = overview.recs.get(e.id)
            if r and r.ennusta and not r.t and min(r.mange_enne) >= ulevaade.MIN_ENNUSTUS and abs(r.pr[0] - r.pr[2]) <= max_vahe:
                out.append(e)
    return sorted(out, key=lambda e: (e.start.date(), e.time_tbc, e.start, e.level, e.id))


def koosta(events, monday: date, *, sports: dict, colors: dict, city: str = "Tallinn", base: str = SITE, games=None, title: str | None = None):
    """Tagastab {"week", "slides": [mudel], "caption", "count"} või None, kui mänge on alla MIN_MANGE.
    `games` + `title`: valmis valik (nt `eesti_valik`), muidu linna tase 1, 2 ja koondised."""
    if games is None:
        games = nadala_mangud(events, monday, city=city)
    if len(games) < MIN_MANGE:
        log.info("Instagrami karusselli ei tehta: %s %s mänge %d (vähemalt %d)", city, week_id(monday), len(games), MIN_MANGE)
        return None
    days: dict[date, list[dict]] = defaultdict(list)
    for e in games:
        days[e.start.date()].append(_rida(e, sports, colors))
    full = sum(math.ceil(len(r) / READS_PER_SLIDE) for r in days.values())
    split = full + 2 <= MAX_SLIDES
    slides: list[dict] = [{"kind": "cover", "title": title or f"Nädala mängud {_in_city(city)}", "range": date_range(monday), "count": len(games),
                           "sports": _sports_present(games, sports, colors), "site": base}]
    for d, rows in days.items():
        label = f"{WEEKDAYS[d.weekday()]}, {d.day}. {MONTHS[d.month - 1]}"
        if split:
            parts = math.ceil(len(rows) / READS_PER_SLIDE)
            size = math.ceil(len(rows) / parts)
            chunks = [rows[i:i + size] for i in range(0, len(rows), size)]
            for n, chunk in enumerate(chunks, 1):
                slides.append({"kind": "day", "date": d.isoformat(), "label": label, "part": (n, len(chunks)), "rows": chunk, "more": 0, "site": base})
        else:
            keep = sorted(sorted(rows, key=lambda r: (r["level"], r["time"] or "99"))[:READS_PER_SLIDE], key=lambda r: r["time"] or "99")
            slides.append({"kind": "day", "date": d.isoformat(), "label": label, "part": (1, 1), "rows": keep, "more": len(rows) - len(keep), "site": base})
    slides.append({"kind": "outro", "site": base})
    return {"week": week_id(monday), "slides": slides, "caption": caption(games, monday, sports, city, base, valik=title is not None), "count": len(games)}


def _in_city(city: str) -> str:
    return {"Tallinn": "Tallinnas", "Eesti": "Eestis"}.get(city, city)


def _sports_present(games, sports: dict, colors: dict) -> list[dict]:
    seen: dict[str, int] = {}
    for e in games:
        seen[e.sport] = seen.get(e.sport, 0) + 1
    return [{"sport": k, "name": sports.get(k, k), "color": colors.get(k, NAVY), "n": n} for k, n in sorted(seen.items(), key=lambda kv: -kv[1])]


def esiletostetud(games, n: int = 3) -> list:
    """Kuni n mängu, igalt alalt kõige kõrgem tase (tippliiga ees), ajalises järjekorras."""
    picked: dict[str, object] = {}
    for e in sorted(games, key=lambda e: (e.level, e.start)):
        picked.setdefault(e.sport, e)
    best = sorted(picked.values(), key=lambda e: (e.level, e.start))[:n]
    return sorted(best, key=lambda e: e.start)


def caption(games, monday: date, sports: dict, city: str, base: str, valik: bool = False) -> str:
    lines = [f"Nädala mängud {_in_city(city)} ({date_range(monday)}): {len(games)} mängu."]
    if valik:
        lines.append("Valik: kõik tippliigade mängud ja need esiliigamängud, kus meie arvutuse järgi on kumbki pool sama tugev (mudeli hinnang, mitte ennustus ega kihlveo nõuanne).")
    hl = []
    for e in esiletostetud(games):
        when = f"{WEEKDAYS[e.start.weekday()].lower()}" + ("" if e.time_tbc else f" {e.start:%H:%M}")
        name = f"{e.home} – {e.away}" if e.away else e.home
        hl.append(f"{name} ({sports.get(e.sport, e.sport).lower()}, {when})")
    if hl:
        lines.append("Esile: " + "; ".join(hl) + ".")
    lines.append(f"Kõik mängud ja täpsed ajad: {base}")
    lines.append("Ajad võivad muutuda, kontrolli enne kohaleminekut.")
    tags = [city.lower(), "eestisport"] + [sports.get(k, k).lower().replace(" ", "") for k in dict.fromkeys(e.sport for e in games)]
    tags = list(dict.fromkeys(tags))[:9] + ["elakaasa"]
    return "\n".join(lines) + "\n\n" + " ".join("#" + t for t in tags[:10]) + "\n"


# ---- renderdus ------------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def _font(weight: str, size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / f"Inter-{weight}.otf"), size * SS)


def _rgb(c: str) -> tuple[int, int, int]:
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


class Canvas:
    """Joonistab 1080×1350 koordinaatides, tegelik pilt on SS× suurem."""

    def __init__(self, bg: str):
        from PIL import Image, ImageDraw
        self.img = Image.new("RGB", (W * SS, H * SS), _rgb(bg))
        self.d = ImageDraw.Draw(self.img)

    def rect(self, x0, y0, x1, y1, fill, r=0):
        box = [x0 * SS, y0 * SS, x1 * SS, y1 * SS]
        (self.d.rounded_rectangle(box, radius=r * SS, fill=_rgb(fill)) if r else self.d.rectangle(box, fill=_rgb(fill)))

    def circle(self, cx, cy, r, fill):
        self.d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=_rgb(fill))

    def text(self, x, y, s, weight, size, fill, anchor="la"):
        self.d.text((x * SS, y * SS), s, font=_font(weight, size), fill=_rgb(fill), anchor=anchor)

    def width(self, s, weight, size) -> float:
        return self.d.textlength(s, font=_font(weight, size)) / SS

    def fit(self, s, weight, size, maxw, minsize=None):
        """Suurim suurus ≤ size (≥ minsize), mille juures tekst mahub; muidu lõigatakse „…“-ga. Tagastab (tekst, suurus)."""
        minsize = minsize or size
        for sz in range(size, minsize - 1, -2):
            if self.width(s, weight, sz) <= maxw:
                return s, sz
        while s and self.width(s + "…", weight, minsize) > maxw:
            s = s[:-1]
        return s.rstrip() + "…", minsize

    def wrap(self, s, weight, size, maxw, lines: int) -> list[str]:
        words, out, cur = s.split(), [], ""
        for w in words:
            t = f"{cur} {w}".strip()
            if self.width(t, weight, size) <= maxw or not cur:
                cur = t
            else:
                out.append(cur)
                cur = w
        out.append(cur)
        if len(out) > lines:
            out = out[:lines]
            out[-1] = self.fit(out[-1] + " …", weight, size, maxw)[0]
        return out

    def png(self) -> bytes:
        from PIL import Image
        small = self.img.resize((W, H), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        small.save(buf, "PNG", optimize=True)
        return buf.getvalue()


M = 72   # välimine ääris


def _footer(c: Canvas, dark: bool, left: str = ""):
    fg = SOFT if dark else MUTED
    c.text(M, H - 64, SITE, "SemiBold", 34, fg, "ls")
    if left:
        c.text(W - M, H - 64, left, "Medium", 30, fg, "rs")


def _cover(s: dict) -> bytes:
    c = Canvas(NAVY)
    c.rect(0, 0, W, 18, "#ffffff")
    c.text(M, 120, "ELA KAASA", "Bold", 34, SOFT, "ls")
    # pealkiri: kuni 3 rida, suur
    y = 300
    for line in c.wrap(s["title"], "Bold", 124, W - 2 * M, 3):
        c.text(M, y, line, "Bold", 124, "#ffffff", "ls")
        y += 138
    c.text(M, y + 30, s["range"], "SemiBold", 66, SOFT, "ls")
    # mängude arv
    c.text(M, 1010, str(s["count"]), "Bold", 230, "#ffffff", "ls")
    nx = M + c.width(str(s["count"]), "Bold", 230) + 30
    c.text(nx, 1010, _mangu_sona(s["count"]), "SemiBold", 58, SOFT, "ls")
    # alade värvilised täpid (oma graafika, sama värv mis lehel)
    x = M
    for sp in s["sports"][:12]:
        c.circle(x + 18, 1112, 18, sp["color"])
        x += 52
    _footer(c, True)
    return c.png()


def _mangu_sona(n: int) -> str:
    return "mäng" if n == 1 else "mängu"


def _day(s: dict) -> bytes:
    c = Canvas(PAPER)
    c.rect(0, 0, W, 214, NAVY)
    weekday, rest = s["label"].split(", ", 1)
    c.text(M, 98, weekday, "Bold", 72, "#ffffff", "ls")
    c.text(M, 172, rest, "Medium", 44, SOFT, "ls")
    n, tot = s["part"]
    if tot > 1:
        c.text(W - M, 98, f"{n}/{tot}", "SemiBold", 40, SOFT, "rs")
    rows = s["rows"]
    top, bottom = 250, H - 140
    big = len(rows) <= 4        # vähe mänge: suuremad read, et slaid ei jääks tühjaks
    h = min(210 if big else 150, (bottom - top) // max(len(rows), 1))
    tw = 230 if big else 200
    ts, ms, ss = (64, 50, 34) if big else (52, 42, 30)
    for i, r in enumerate(rows):
        y = top + i * h
        pad = 12
        by0, by1 = y + pad, y + h - pad
        c.rect(M, by0, M + tw, by1, r["color"], 22)
        c.text(M + tw / 2, (by0 + by1) / 2 + 2, r["time"] or "—:—", "Bold", ts, "#ffffff", "mm")
        x = M + tw + 30
        maxw = W - M - x
        # pealkiri: üks rida, kui mahub; muidu kuni 2 rida veidi väiksemas kirjas (pikad nimed ei lõigata ära)
        if c.width(r["title"], "Bold", ms) <= maxw:
            tl, sz = [r["title"]], ms
        else:
            sz = ms - 6
            if " – " in r["title"]:      # katkesta kodu- ja võõrasmeeskonna vahelt, mitte keset nime
                home, away = r["title"].split(" – ", 1)
                tl = [c.fit(home + " –", "Bold", sz, maxw, sz - 8)[0], c.fit(away, "Bold", sz, maxw, sz - 8)[0]]
                if max(c.width(x, "Bold", sz) for x in tl) > maxw:
                    sz -= 8
            else:
                tl = c.wrap(r["title"], "Bold", sz, maxw, 2)
        sub, sz2 = c.fit(f"{r['sport_name']} · {r['place']}" if r["place"] else r["sport_name"], "Medium", ss, maxw, 26)
        lh = int(sz * 1.18)
        block = lh * len(tl) + (ss + 14)
        ty = (by0 + by1) / 2 - block / 2 + sz * 0.92
        for k, line in enumerate(tl):
            c.text(x, ty + k * lh, line, "Bold", sz, INK, "ls")
        c.text(x, ty + (len(tl) - 1) * lh + ss + 14, sub, "Medium", sz2, MUTED, "ls")
        if i < len(rows) - 1:
            c.rect(M, y + h - 1, W - M, y + h + 1, LINE)
    if s["more"]:
        c.text(M, bottom + 52, f"+{s['more']} {_mangu_sona(s['more'])} veel {SITE}-s", "SemiBold", 38, NAVY, "ls")
    _footer(c, False)
    return c.png()


def _outro(s: dict) -> bytes:
    c = Canvas(NAVY)
    c.rect(0, 0, W, 18, "#ffffff")
    c.text(M, 120, "ELA KAASA", "Bold", 34, SOFT, "ls")
    y = 470
    for line in c.wrap("Kõik mängud ja täpsed ajad", "Bold", 104, W - 2 * M, 3):
        c.text(M, y, line, "Bold", 104, "#ffffff", "ls")
        y += 120
    c.text(M, y + 70, SITE, "Bold", 96, "#ffffff", "ls")
    c.rect(M, y + 120, M + 160, y + 130, "#ffffff")
    for i, line in enumerate(c.wrap("Ajad võivad muutuda, kontrolli enne kohaleminekut.", "Medium", 46, W - 2 * M, 3)):
        c.text(M, y + 230 + i * 62, line, "Medium", 46, SOFT, "ls")
    return c.png()


def renderda(slide: dict) -> bytes:
    return {"cover": _cover, "day": _day, "outro": _outro}[slide["kind"]](slide)


def kirjuta(result: dict, out: Path) -> list[Path]:
    """Kirjutab `slaid-01.png` … ja `caption.txt` kausta `out`; tagastab failid."""
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for i, s in enumerate(result["slides"], 1):
        p = out / f"slaid-{i:02d}.png"
        p.write_bytes(renderda(s))
        files.append(p)
    cap = out / "caption.txt"
    cap.write_text(result["caption"], encoding="utf-8")
    return files + [cap]


# ---- avaldamine lehe alla (mitteindekseeritud) ----------------------------------------------------------------------

_HEAD = ('<!doctype html><html lang="et"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
         '<meta name="robots" content="noindex, nofollow, noarchive"><title>{title}</title>'
         '<style>body{{font:16px/1.5 system-ui,sans-serif;margin:0;padding:16px;background:#f6f4ee;color:#14202e}}'
         'main{{max-width:900px;margin:0 auto}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;margin:16px 0}}'
         '.g img{{width:100%;height:auto;border-radius:8px;border:1px solid #e3dfd3}}a{{color:#14457a}}'
         'pre{{white-space:pre-wrap;background:#fff;padding:12px;border-radius:8px;border:1px solid #e3dfd3}}</style></head><body><main>')


def _page(result: dict, files: list[Path], zipname: str) -> str:
    from html import escape
    imgs = "".join(f'<a href="{p.name}" download><img src="{p.name}" alt="{escape(p.stem)}" loading="lazy"></a>' for p in files if p.suffix == ".png")
    return (_HEAD.format(title=f"Instagram {result['week']}") + f"<h1>Instagrami karussell {result['week']}</h1>"
            f'<p>{result["count"]} mängu, {len(result["slides"])} slaidi. Vajuta pildile, et see alla laadida. <a href="{zipname}">Kõik ühes ZIP-is</a> · <a href="caption.txt">caption.txt</a></p>'
            f'<div class="g">{imgs}</div><h2>Postituse tekst</h2><pre>{escape(result["caption"])}</pre>'
            '<p><a href="../">Kõik nädalad</a></p></main></body></html>\n')


def weeks_for(today: date) -> list[date]:
    """Järgmine postitatav nädal (esmaspäeval see nädal) ja sellele järgnev."""
    first = next_monday(today)
    return [first, first + timedelta(days=7)]


def _kirjuta_nadal(res: dict, d: Path) -> None:
    import zipfile
    files = kirjuta(res, d)
    zipname = f"karussell-{res['week']}.zip"
    with zipfile.ZipFile(d / zipname, "w", zipfile.ZIP_STORED) as z:
        for p in files:
            z.write(p, p.name)
    (d / "index.html").write_text(_page(res, files, zipname), encoding="utf-8")


def eesti_karussell(events, history, monday: date, today: date, *, sports: dict, colors: dict):
    """Kogu Eesti valik (`eesti_valik`); mudeli jaoks kasutab ka arhiivi (`history`). None, kui valikus on alla MIN_MANGE mängu."""
    from analuus.meeskonnad import Teams
    have = {e.id for e in events}
    allev = list(events) + [e for e in history if e.id not in have]
    overview = ulevaade.Ulevaated(allev, Teams.load().fit(allev), today)
    return koosta(events, monday, sports=sports, colors=colors, city="Eesti", games=eesti_valik(events, overview, monday), title="Nädala tipumängud")


def avalda(events, today: date, out: Path, *, sports: dict, colors: dict, history=()) -> list[str]:
    """Kirjutab kausta `out/instagram/<nädal>/` (Tallinn) ja `<nädal>-eesti/` (kogu Eesti valik) slaidid, caption.txt, ZIP-i ja lehe
    ning `out/instagram/index.html` (kõik noindex). Tagastab tehtud kaustade nimed. Vigu ei püüa kinni: kutsuja (build.py) logib ja
    ehitus läheb edasi; Eesti valiku viga ei takista Tallinna karusselli."""
    root = out / "instagram"
    done: list[str] = []
    err = None
    for monday in weeks_for(today):
        res = koosta(events, monday, sports=sports, colors=colors)
        if res is not None:
            _kirjuta_nadal(res, root / res["week"])
            done.append(res["week"])
        try:
            res = eesti_karussell(events, history, monday, today, sports=sports, colors=colors)
        except Exception as exc:  # noqa: BLE001
            log.exception("Eesti valiku karussell ebaõnnestus")
            err = err or exc
            continue
        if res is not None:
            name = f"{res['week']}-eesti"
            _kirjuta_nadal(res, root / name)
            done.append(name)
    root.mkdir(parents=True, exist_ok=True)
    items = "".join(f'<li><a href="{w}/">{w}</a></li>' for w in done) or "<li>Sel perioodil karusselli ei ole (mänge alla künnise).</li>"
    (root / "index.html").write_text(_HEAD.format(title="Instagram") + f"<h1>Instagrami karussellid</h1><ul>{items}</ul></main></body></html>\n", encoding="utf-8")
    if err:
        raise err
    return done


# ---- käsurida -------------------------------------------------------------------------------------------------------

def _load_events(offline: bool):
    import archive
    import build
    from scrapers import config as cfgmod
    from scrapers.http import Fetcher
    from scrapers.venues import Venues
    cfg = cfgmod.load()
    today = datetime.now(build.TALLINN).date()
    http = cfg.get("http", {})
    fetcher = None if offline else Fetcher(cfgmod.user_agent(cfg), delay=http.get("delay", 3.0), host_delays=http.get("host_delays", {}),
                                           timeout=http.get("timeout", 20.0), retries=http.get("retries", 3))
    events, _ = build.collect(cfg, Venues.load(), fetcher, today)
    have = {e.id for e in events}
    events += [e for e in archive.past_events(today, 14) if e.id not in have]
    events, _ = build.dedupe(events)
    return events, today


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist/instagram-kasitsi")
    ap.add_argument("--week", help="ISO nädal, nt 2026-W49 (vaikimisi: täna, kui esmaspäev, muidu järgmine esmaspäev)")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--eesti", action="store_true", help="kogu Eesti valik: tipp- ja koondisemängud + tasavägised esiliigamängud (mudeli järgi)")
    ap.add_argument("--target-week", action="store_true", help="trüki ainult nädala id, mille karussell on järgmine postitada (töövoo jaoks)")
    a = ap.parse_args(argv)
    if a.target_week:
        print(week_id(next_monday(datetime.now(TALLINN).date())))
        return 0
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from scrapers import sports as sp
    events, today = _load_events(a.offline)
    monday = parse_week(a.week) if a.week else next_monday(today)
    names = {s["key"]: s["name"] for s in sp.SPORT_LIST}
    if a.eesti:
        from analuus.meeskonnad import Teams
        from analuus import ulevaade as uv
        overview = uv.Ulevaated(events, Teams.load().fit(events), today)
        res = koosta(events, monday, sports=names, colors=sp.COLORS, city="Eesti", games=eesti_valik(events, overview, monday), title="Nädala tipumängud")
    else:
        res = koosta(events, monday, sports=names, colors=sp.COLORS)
    if res is None:
        print("Karusselli ei tehtud (mänge alla künnise).")
        return 0
    files = kirjuta(res, Path(a.out))
    print(f"{res['week']}: {res['count']} mängu, {len(res['slides'])} slaidi → {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
