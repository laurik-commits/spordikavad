"""Kogub „Võtan osa“ üritused kõigist allikatest, salvestab `data/votan_osa.json` (töövoog commit'ib kausta `data/`) ja liidab sama ürituse mitmest allikast.

Iga allikas eraldi `try/except`: viga annab aruandes `failed` (→ GitHub Issue, nagu mängude allikatel) ja allika varasemad andmed jäävad alles, ehitus ei lähe katki.
Võrguta ehitusel loetakse ainult salvestatud andmed.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path

from . import ejl, ekjl, estoloppet, hobi, jooksma, kasitsi, kov, okalender, osport
from .model import ParticipationEvent
from .util import merge

log = logging.getLogger("votan_osa")
ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("VOTAN_OSA_DATA") or ROOT / "data" / "votan_osa.json")   # env: ainult kohalikuks proovimiseks
LABELS = {okalender.NAME: "Eesti Orienteerumisliidu kalender", osport.NAME: "Osport.ee", estoloppet.NAME: "Estoloppet", ejl.NAME: "Eesti Jalgratturite Liit",
          kasitsi.NAME: "korraldajate ametlikud lehed (käsitsi lisatud)", ekjl.NAME: "Eesti Kergejõustikuliit", hobi.NAME: "Eesti Ujumisliit, Eesti Sulgpalliliit ja Eesti Tennise Liit",
          jooksma.NAME: "Jooksma.ee", kov.NAME: "omavalitsuste sündmuste kalendrid"}
ORDER = (okalender.NAME, osport.NAME, estoloppet.NAME, ejl.NAME, kasitsi.NAME, ekjl.NAME, hobi.NAME, jooksma.NAME, kov.NAME)    # liitmisel eelistatud allikas ees


def load(path: Path = DATA) -> tuple[dict[str, list[ParticipationEvent]], dict]:
    path = Path(path)
    if not path.exists():
        return {}, {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return ({k: [ParticipationEvent.from_dict(e) for e in v] for k, v in raw.get("sources", {}).items()}, raw.get("meta", {}))
    except (ValueError, KeyError, TypeError):
        log.warning("%s: vigane fail, alustan tühjalt", path)
        return {}, {}


def save(sources: dict[str, list[ParticipationEvent]], meta: dict, path: Path = DATA) -> None:
    """Kirjutab ainult siis, kui sisu muutus (igapäevast commit'i pole, kui midagi ei muutunud)."""
    path = Path(path)
    data = {"sources": {k: [e.to_dict() for e in sorted(v, key=lambda e: (e.start_date, e.id))] for k, v in sorted(sources.items())}, "meta": meta}
    text = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def merged(sources: dict[str, list[ParticipationEvent]], today: date) -> list[ParticipationEvent]:
    """Kõik allikad üheks loendiks (sama üritus liidetud), alates tänasest, kuupäeva järgi."""
    flat = [e for name in [*ORDER, *[k for k in sources if k not in ORDER]] for e in sources.get(name, [])]
    flat = [e for e in flat if e.last_date >= today]
    return sorted(merge(flat), key=lambda e: (e.start_date, e.name.lower(), e.id))


def collect(fetcher, mangud: list, today: date, geo=None, path: Path = DATA) -> tuple[list[ParticipationEvent], list[dict]]:
    """Võrguga: loe allikad, salvesta, tagasta (liidetud üritused, aruande read). `mangud` = kogutud mängud (EKJL jooksude jaoks)."""
    sources, meta = load(path)
    report = []

    def run(name: str, fn, may_be_empty: bool = False):
        entry = {"source": name, "status": "ok", "fetched": 0, "saved": 0, "error": ""}
        try:
            got = fn()
            entry["fetched"] = entry["saved"] = len(got)
            if not got and may_be_empty:     # hooajaväline: tühi nimekiri ei ole viga (lehe ülesehituse muutus annab erandi)
                sources[name] = []
            elif not got:
                entry["status"] = "empty"
                entry["error"] = "allikas ei andnud ühtegi üritust"
            else:
                sources[name] = got
        except Exception as exc:  # noqa: BLE001 - allika viga ei tohi ehitust katki teha
            entry["status"] = "failed"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            log.exception("%s ebaõnnestus", name)
        report.append(entry)

    prev = lambda name: {e.id: e for e in sources.get(name, [])}      # noqa: E731
    run(okalender.NAME, lambda: okalender.fetch(fetcher, today, geo))
    osport_meta = meta.setdefault("osport", {})
    run(osport.NAME, lambda: osport.fetch(fetcher, today, geo, prev(osport.NAME), osport_meta))
    run(estoloppet.NAME, lambda: estoloppet.fetch(fetcher, today, geo), may_be_empty=True)
    ejl_meta = meta.setdefault("ejl", {})
    run(ejl.NAME, lambda: ejl.fetch(fetcher, today, geo, prev(ejl.NAME), ejl_meta), may_be_empty=True)
    run(kasitsi.NAME, lambda: kasitsi.load(today=today), may_be_empty=True)
    run(ekjl.NAME, lambda: ekjl.from_events(mangud, today, geo), may_be_empty=True)
    run(hobi.NAME, lambda: hobi.from_events(mangud, today, geo), may_be_empty=True)
    jooksma_meta = meta.setdefault("jooksma", {})
    run(jooksma.NAME, lambda: jooksma.fetch(fetcher, today, geo, prev(jooksma.NAME), jooksma_meta))
    run(kov.NAME, lambda: kov.fetch(fetcher, today, geo), may_be_empty=True)   # omavalitsuste kalendrid: spordiüritusi võib hetkel mitte olla
    prune_meta(meta, today)
    save(sources, meta, path)
    return merged(sources, today), report


def prune_meta(meta: dict, today: date, days: int = 400) -> None:
    """Vahemälu kirjed (`osport`, `ejl`: id → loetud kuupäev; `jooksma`: slug → {fetched, date}), mis on vanemad kui `days` päeva, kustutatakse (fail ei kasva lõputult)."""
    limit = (today - timedelta(days=days)).isoformat()
    for key in ("osport", "ejl"):
        d = meta.get(key, {})
        for k in [k for k, v in d.items() if isinstance(v, str) and v[:10] < limit and v[:1].isdigit()]:
            d.pop(k, None)
            d.pop(k + "!", None)
    j = meta.get("jooksma", {})
    for k in [k for k, v in j.items() if (v.get("date") or v.get("fetched") or "9") < limit]:
        j.pop(k, None)


def offline(today: date, path: Path = DATA) -> list[ParticipationEvent]:
    sources = load(path)[0]
    try:
        sources[kasitsi.NAME] = kasitsi.load(today=today)      # käsitsi fail on repos: loetakse alati värskelt
    except Exception:  # noqa: BLE001
        log.exception("votan_osa_kasitsi.toml lugemine ebaõnnestus")
    return merged(sources, today)
