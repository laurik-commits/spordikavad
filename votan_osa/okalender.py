"""EOL O-kalender (https://app.orienteerumine.ee/kalender/index.php?view=nimekiri): orienteerumine.

Serveris renderdatud nimekiri kuude kaupa: päev (+ „..lõpp“), nimi (link ürituse lehele `view=voistlus&id=N`), koht (riik sulgudes), ala ja vorm, korraldaja.
robots.txt keelab ainult `/_inc/`, `/_skin/`, `/_js/`, `/_user/`, `/kaart/db/`, `/kalender/eolxml/`; `/kalender/` on lubatud. RSS (`/rss.php`) vastab HTTP 500, seda ei kasutata.
Distantse, tähtaega, hinda ja algajasõbralikkust nimekirjas pole (jäävad None). Välismaa üritused (riigikood ≠ EST), püsirajad ja treeningud jäävad välja.
"""

from __future__ import annotations

import html
import re
from datetime import date

from .model import ParticipationEvent, make_id
from .util import county_from_text, explicit_county

NAME = "votan_osa_okalender"
LABEL = "Eesti Orienteerumisliidu O-kalender"
URL = "https://app.orienteerumine.ee/kalender/index.php?view=nimekiri"
BASE = "https://app.orienteerumine.ee/kalender/"

_ROW = re.compile(
    r'<tr><td valign=top><b><a href="index\.php\?view=paev&vkp=(\d{4})-(\d{2})-(\d{2})">\d+</a>(?:\.\.(\d+))?</b></td>\s*'
    r'<td valign="top"><b><a href="(index\.php\?view=voistlus&id=\d+)"[^>]*>(.*?)</a></b></td>\s*'
    r"<td valign=top>(.*?)</td><td valign=top nowrap>(.*?)</td><td valign=top nowrap>(.*?)</td>", re.S)
_SKIP_FORMS = ("Püsirada", "Koolitus")


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def parse(page: str, today: date, geo=None) -> list[ParticipationEvent]:
    """Nimekirja leht → üritused alates tänasest (möödunud jäävad välja)."""
    out: list[ParticipationEvent] = []
    # kuu lõpp „..22“ võib olla järgmises kuus ainult siis, kui päev on väiksem kui algus
    for m in _ROW.finditer(page):
        y, mo, d, last, href, name, place, ala, _org = m.groups()
        start = date(int(y), int(mo), int(d))
        end = None
        if last:
            ld = int(last)
            end = date(start.year + (1 if (start.month == 12 and ld < start.day) else 0), start.month % 12 + 1 if ld < start.day else start.month, ld)
        name, place, ala = _text(name), _text(place), _text(ala)
        cm = re.search(r"\(([A-Z]{3})?\)\s*$", place)
        country = cm.group(1) if cm else None
        loc = re.sub(r"\s*\([A-Z]{0,3}\)\s*$", "", place).strip()
        if country and country != "EST":
            continue                                  # välismaa
        if any(f in ala for f in _SKIP_FORMS) or not name:
            continue
        if (end or start) < today:
            continue
        out.append(ParticipationEvent(
            id=make_id("orienteerumine", start, name), sport="orienteerumine", name=name, start=start, end=end, location=loc,
            region=county_from_text(loc, geo) or explicit_county(name), distances=[], registration_deadline=None, fee_from=None, beginner_friendly=None,
            license_required=None, kids_events=None, url=BASE + href.split("?")[0].replace("index.php", "index.php") + "?" + href.split("?", 1)[1],
            source=NAME, links=[]))
    return out


def fetch(fetcher, today: date, geo=None) -> list[ParticipationEvent]:
    return parse(fetcher.get(URL), today, geo)
