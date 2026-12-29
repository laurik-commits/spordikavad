"""Põhja suusaalade juunioride ja U23 MM (Otepää 2027) tulemused FIS-ist: võistluse lehe eelvaade ja kokkuvõte.

robots.txt (fis-ski.com) lubab `/DB/`. Loetakse serveris renderdatud HTML (sama, mida `fis_nk.py`):
  - `general/event-details.html?sectorcode=<CC|JP|NK>&eventid=<id>&seasoncode=<s>`  ala võistlused (kuupäev, nimetus, klass, sugu)
  - `general/results.html?sectorcode=<ala>&raceid=<id>`                            võistluse tulemus (üks kord, kui on ridu)
Mullune MM (Lillehammer 2026) loetakse üks kord eelvaate jaoks, tänavune alates esimesest võistluspäevast.

**Nimesid ei salvestata üldse**: juunioride MM ei ole täiskasvanute tippvõistlus ja suur osa sportlasi on alaealised
(CLAUDE.md nimereegel). Salvestatakse ainult koht ja riik: võistlejate (võistkondade) arv, esikolmiku riigid, Eesti kohad.
Kvalifikatsioonid (SPJQ, SPUQ) ja proovihüpped (PR) jäetakse välja. Viga ei tohi ehitust katki teha.
"""

from __future__ import annotations

import html
import json
import logging
import re
from datetime import date
from pathlib import Path

from fis_nk import DB, EST, KUUD, _read

log = logging.getLogger("fis_jmm")

PATH = Path(__file__).resolve().parent / "data" / "fis_jmm.json"
# MM-id: aasta → (koht, algus, {ala: eventid}); FIS-i kalendrist (calendar-results.html, kategooria WJC)
MM = {2027: ("Otepää", "2027-01-19", {"CC": "63103", "JP": "63104", "NK": "63105"}),
      2026: ("Lillehammer", "2026-03-02", {"CC": "62427", "JP": "62428", "NK": "62429"})}
KLASSID = ("WJC", "U23")


def _tekst(s: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def parse_event(page: str, aasta: int) -> list[dict]:
    """[{"id", "paev", "kell", "pealkiri", "klass": WJC|U23, "sugu": M|W|A}]; kvalifikatsioonid ja proovihüpped välja."""
    out = []
    for blk in page.split('<div class="table-row reset-padding ')[1:]:
        m = re.search(r"raceid=(\d+)", blk)
        L = _read(blk)
        d = next((x for x in L if re.fullmatch(r"\d{1,2} [A-Z][a-z]{2}(?: \d{4})?", x)), None)
        if not m or not d:
            continue
        i = L.index(d)
        kell = L[i + 1] if i + 1 < len(L) and re.fullmatch(r"\d{2}:\d{2}", L[i + 1]) else ""
        j = next((k for k in range(i + 1, len(L) - 1) if L[k] in KLASSID + ("SPJQ", "SPUQ", "PR") and L[k + 1] in ("M", "W", "A")), None)
        if j is None or L[j] not in KLASSID:
            continue
        p, k, *y = d.split()
        paev = date(int(y[0]) if y else aasta, KUUD[k], int(p))
        pea = next((x for x in L[i + 1:j] if not re.fullmatch(r"\d{2}:\d{2}|\d{3,5}", x)), "")
        out.append({"id": m.group(1), "paev": paev.isoformat(), "kell": kell, "pealkiri": pea, "klass": L[j], "sugu": L[j + 1]})
    return out


def parse_results(page: str) -> dict | None:
    """{"n", "voistkond", "esikolm": [[koht, riik]], "est": [kohad]}; None, kui tulemust pole. Nimesid ei loeta."""
    rows = []
    for r in re.findall(r'<a class="table-row[^"]*"[^>]*>(.*?)</a>', page, re.S):
        r = re.sub(r"<!--.*?-->", "", r, flags=re.S)
        nat = re.search(r'country__name-short">\s*([A-Z]{3})\s*<', r)
        if not nat:   # päis, homologeerimise rida, võistkonna liikmed (riigita read)
            continue
        c = [x for x in (_tekst(y) for y in re.findall(r"<div[^>]*>(.*?)</div>", r, re.S)) if x]
        k = c[0] if c else ""
        rows.append((int(k) if k.isdigit() else None, nat.group(1), not any(re.fullmatch(r"(19|20)\d\d", x) for x in c)))
    if not rows:
        return None
    return {"n": len(rows), "voistkond": all(t for _, _, t in rows),
            "esikolm": sorted([k, n] for k, n, _ in rows if k and k <= 3),
            "est": sorted(k if k else 0 for k, n, _ in rows if n == EST)}


def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def uuenda(fetcher, today: date, path: Path = PATH) -> int:
    """Toob puuduvad tulemused (mullune MM üks kord, tänavune alates algusest); tagastab uute tulemuste arvu."""
    old = load(path)
    d = json.loads(json.dumps(old))
    voist = d.setdefault("voistlused", {})
    uusi = 0
    for aasta, (koht, algus, alad) in MM.items():
        if algus > today.isoformat():
            continue
        valmis = d.setdefault("valmis", [])
        if aasta in valmis:
            continue
        koik = True
        for ala, eid in alad.items():
            try:
                races = parse_event(fetcher.get(f"{DB}/general/event-details.html?sectorcode={ala}&eventid={eid}&seasoncode={aasta}"), aasta)
            except Exception:  # noqa: BLE001 - üks ala ei tohi teisi peatada
                log.warning("ala võistlused puuduvad: %s %s", aasta, ala)
                koik = False
                continue
            for r in races:
                v = voist.setdefault(r["id"], {})
                v.update({**r, "ala": ala, "aasta": aasta, "koht": koht})
                if v.get("tulemus"):
                    continue
                if r["paev"] > today.isoformat():
                    koik = False
                    continue
                try:
                    res = parse_results(fetcher.get(f"{DB}/general/results.html?sectorcode={ala}&raceid={r['id']}"))
                except Exception:  # noqa: BLE001
                    log.warning("tulemus puudub: %s", r["id"])
                    res = None
                if res:
                    v["tulemus"] = res
                    uusi += 1
                else:
                    koik = False
        if koik:
            valmis.append(aasta)
    if d != old:
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return uusi
