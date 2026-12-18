"""Võrkpalli ametlikud liigatabelid (DataProject `CompetitionStandings.aspx`) „mis on kaalul“ lause jaoks (omaniku otsus 2026-12-18).

Miks ametlik tabel, mitte meie arvutatud: Balti liigas on meil ainult Eestis peetud mängud (meie tabel oleks vale) ja ametlik tabel
arvestab ka liidu otsuseid (tehnilised tulemused, punktide mahaarvamine). Loetakse ainult meeskonna read: tabelikoht ametlikus järjekorras,
punktid, mängud, võidud, kaotused, setid. Mängijaid lehel pole. Robots.txt (`evf-web`, `bvl-web`) lubab kõike.

Päring: üks leht võistluse kohta (`config.toml` `vorkpall_dataproject` `competitions`, ainult tase 1–2, mitte karikas, ainult `pid`-ga
põhiturniir), ainult võrguga ehitusel; salvestus `data/vorkpall_tabelid.json` (liiga → `kontrollitud` (viimane edukas lugemine), `read`),
mille commit'ib töövoog. Võrguta ehitus kasutab salvestatut. Kui leht ei anna tabelit, jääb eelmine alles; mängu leht kasutab tabelit ainult
siis, kui see on kontrollitud viimase `VANIM` päeva jooksul. Viga ei tohi ehitust katki teha.
"""

from __future__ import annotations

import html
import json
import logging
import re
from datetime import date
from pathlib import Path

log = logging.getLogger("vorkpall_tabelid")

PATH = Path(__file__).resolve().parent / "data" / "vorkpall_tabelid.json"
TASEMED = (1, 2)
VANIM = 3   # päeva: vanemat tabelit mängu lehel ei kasutata

# rida: nimi | punktid | mänge | võite | kaotusi | sette võidetud | sette kaotatud | (pallipunktid, tulemuste jaotus …)
_ROW = re.compile(r"\| ([^|\d][^|]*?)\| (\d+)\| (\d+)\| (\d+)\| (\d+)\| (\d+)\| (\d+)\|")


def _tekst(page: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", t)
    t = html.unescape(re.sub(r"\s+", " ", t))
    return re.sub(r"(\| ?)+", "| ", t)


def parse(page: str) -> list[dict]:
    """Esimene tabel ametlikus järjekorras: [{"nimi", "punkte", "mange", "v", "k", "sv", "sk"}]. Tühi, kui tabelit pole (nt ainult play-off)."""
    t = _tekst(page)
    algus = t.find("Standing| Team|")
    if algus < 0:
        return []
    t = t[algus:]
    lopp = t.find("Results Breakdown|", t.find("Penalty|"))
    t = t[: lopp if lopp > 0 else len(t)]
    read, nahtud = [], set()
    for m in _ROW.finditer(t, t.find("Penalty|")):
        nimi = m.group(1).strip()
        if nimi in nahtud:
            break
        nahtud.add(nimi)
        punkte, mange, v, k, sv, sk = (int(m.group(i)) for i in range(2, 8))
        if v + k != mange:   # veerud ei klapi: parem mitte midagi kui vale tabel
            return []
        read.append({"nimi": nimi, "punkte": punkte, "mange": mange, "v": v, "k": k, "sv": sv, "sk": sk})
    return read


def voistlused(cfg: dict) -> list[dict]:
    """Võistlused, mille tabel loetakse: tase 1–2, põhiturniir (`pid`), mitte karikas."""
    src = next((s for s in cfg.get("source", []) if s.get("name") == "vorkpall_dataproject"), None)
    if not src:
        return []
    return [c for c in src.get("competitions", []) if c.get("level", 1) in TASEMED and c.get("pid") and "karikas" not in c["league"].lower()]


def url(comp: dict) -> str:
    return f"https://{comp['host']}.dataproject.com/CompetitionStandings.aspx?ID={comp['id']}&PID={comp['pid']}"


def load(path: Path = PATH) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("liigad", {})
    except (OSError, ValueError):
        return {}


def save(data: dict[str, dict], path: Path = PATH) -> None:
    Path(path).write_text(json.dumps({"liigad": dict(sorted(data.items()))}, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def uuenda(cfg: dict, fetcher, today: date, path: Path = PATH) -> int:
    """Toob kõigi võistluste tabelid (üks päring võistluse kohta); tagastab loetud tabelite arvu."""
    have = load(path)
    uus = dict(have)
    n = 0
    for comp in voistlused(cfg):
        try:
            read = parse(fetcher.get(url(comp)))
        except Exception:  # noqa: BLE001
            log.exception("tabeli toomine ebaõnnestus: %s", comp["league"])
            continue
        if not read:
            log.warning("tabelit ei leitud: %s", comp["league"])
            continue
        n += 1
        uus[comp["league"]] = {"kontrollitud": today.isoformat(), "read": read}
    if uus != have:
        save(uus, path)
    return n
