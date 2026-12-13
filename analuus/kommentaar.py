"""Mängu kommentaaride (agent kirjutab faktilehe põhjal) automaatne kontroll.

Kommentaar on fail `kommentaarid/<mängu id>-<enne|parast>.json`:
    {"id", "tyyp", "rasi" (faktilehe sõrmejälg), "fann" (lühike lugu fännile), "treener" (treeneri vaade), "kirjutaja", "kirjutatud"}

Kontroll (`kontrolli`) lubab kommentaari ainult siis, kui:
- iga arv tekstis on faktilehel (protsendid, keskmised, kuupäevad); iga seis „a:b“ on faktilehel (ka teistpidi);
- iga suure algustähega sõna lause keskel on faktilehel (meeskonnad, liiga, koht) või lubatud sõnade loendis: nii ei pääse lehele ühtegi
  mängija, treeneri ega muu nime, mida meie andmetes pole;
- pole keelatud sõnu (panustamine, kihlveod, vigastused, koosseisud, mängijad; rollid ainult siis, kui faktilehel on rollide jaotus);
- pikkus on piirides ja sõrmejälg klapib praeguse faktilehega (muidu on kommentaar vananenud ja lehel on reeglipõhine tekst).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import faktileht as fl

FANN = (150, 700)          # tähemärke
TREENER = (200, 1400)
ARV = re.compile(r"\d+(?:[.,]\d+)?")
SEIS = re.compile(r"\b(\d+)\s*:\s*(\d+)\b")
SONA = re.compile(r"[A-Za-zÕÄÖÜŠŽõäöüšž][\wÕÄÖÜŠŽõäöüšž]*")
LAUSE_ALGUS = re.compile(r"(^|[.!?:;]\s+|\n\s*|[„\"«]\s*)$")
LUBATUD = {"Eesti", "Balti", "Meistriliiga", "Esiliiga", "Mudel", "Mudeli", "Elo", "DataProject", "Side-out", "Küsimus"}
KEELATUD = [r"\bpanus", r"\bpanust", r"\bpanusta", r"kihlve", r"koefitsient", r"\bgarant", r"kindel\s+võit", r"vigastu", r"vigastat",
            r"koosseis", r"\bmängija", r"\bkapten", r"\btreener\s+(ütle|sõna)",
            r"https?://", r"\bkasiino", r"\bpanusemäär", r"\bkindlasti\s+võid"]
# rollid (omaniku otsus 2026-12-13): lubatud ainult siis, kui faktilehel on rollide jaotus (`rollid_hooaeg` või mängu `rollid`)
ROLLI_SONAD = [r"\blibero", r"sidemängija", r"nurgaründaja", r"diagonaal", r"tsenter", r"tsentri"]


def _on_rolle(x) -> bool:
    if isinstance(x, dict):
        return any((k in ("rollid", "rollid_hooaeg") and v) or _on_rolle(v) for k, v in x.items())
    if isinstance(x, list):
        return any(_on_rolle(v) for v in x)
    return False


def _numbrid(x, out: set[str], paarid: set[tuple[str, str]], sonad: set[str]) -> None:
    if isinstance(x, bool) or x is None:
        return
    if isinstance(x, int):
        out.add(str(x))
    elif isinstance(x, float):
        out.add(f"{x:.1f}")
        if x == int(x):
            out.add(str(int(x)))
    elif isinstance(x, str):
        for m in ARV.finditer(x):
            out.add(m.group().replace(",", "."))
        for a, b in SEIS.findall(x):
            paarid.add((a, b))
        sonad.update(SONA.findall(x))
    elif isinstance(x, dict):
        for k, v in x.items():
            _numbrid(k, out, paarid, sonad)
            _numbrid(v, out, paarid, sonad)
    elif isinstance(x, (list, tuple)):
        for v in x:
            _numbrid(v, out, paarid, sonad)


def lubatud(sheet: dict) -> tuple[set[str], set[tuple[str, str]], set[str]]:
    """(arvud, seisud, sõnad) faktilehelt."""
    arvud: set[str] = set()
    paarid: set[tuple[str, str]] = set()
    sonad: set[str] = set()
    _numbrid(sheet, arvud, paarid, sonad)
    return arvud, paarid, sonad


def _norm(n: str) -> str:
    n = n.replace(",", ".")
    if "." in n:
        a, b = n.split(".", 1)
        return f"{int(a)}.{b}"
    return str(int(n))


def kontrolli_tekst(tekst: str, sheet: dict) -> list[str]:
    arvud, paarid, sonad = lubatud(sheet)
    vead = []
    for a, b in SEIS.findall(tekst):
        if (a, b) not in paarid and (b, a) not in paarid:
            vead.append(f"seis {a}:{b} ei ole faktilehel")
    ilma_seisudeta = SEIS.sub(" ", tekst)
    for m in ARV.finditer(ilma_seisudeta):
        n = _norm(m.group())
        if n not in arvud:
            vead.append(f"arv {m.group()} ei ole faktilehel")
    for m in SONA.finditer(tekst):
        w = m.group()
        if not w[0].isupper() or LAUSE_ALGUS.search(tekst[: m.start()]):
            continue
        if w not in sonad and w not in LUBATUD:
            vead.append(f"nimi või sõna „{w}“ ei ole faktilehel")
    low = tekst.lower()
    for k in KEELATUD + ([] if _on_rolle(sheet) else ROLLI_SONAD):
        if re.search(k, low):
            vead.append(f"keelatud sõna või teema ({k})")
    return vead


def kontrolli(k: dict, sheet: dict) -> list[str]:
    """Vigade loend (tühi = kommentaari võib näidata). Tekst kontrollitakse kirjutamise hetke faktilehe (`k["faktileht"]`) vastu;
    praegune faktileht peab sellega klappima tuuma osas (`faktileht.tuum`: mäng, bilansid, tulemus)."""
    vead = []
    if k.get("id") != sheet["id"] or k.get("tyyp") != sheet["tyyp"]:
        vead.append("id või tüüp ei klapi faktilehega")
    alus = k.get("faktileht") if isinstance(k.get("faktileht"), dict) else sheet
    if fl.rasi(alus) != k.get("rasi") or alus.get("id") != sheet["id"]:
        vead.append("faktileht ja sõrmejälg ei klapi (fail on käsitsi muudetud?)")
    if k.get("rasi") != fl.rasi(sheet):
        vead.append("vananenud: mängu põhiandmed on pärast kirjutamist muutunud")
    sheet = alus
    for vali, (lo, hi) in (("fann", FANN), ("treener", TREENER)):
        t = k.get(vali)
        if not isinstance(t, str) or not t.strip():
            vead.append(f"{vali}: tekst puudub")
            continue
        if not lo <= len(t) <= hi:
            vead.append(f"{vali}: pikkus {len(t)} (lubatud {lo}–{hi})")
        vead += [f"{vali}: {v}" for v in kontrolli_tekst(t, sheet)]
    return vead


def fail(gid: str, tyyp: str) -> Path:
    return fl.KAUST / f"{gid}-{tyyp}.json"


def lae(gid: str, tyyp: str) -> dict | None:
    p = fail(gid, tyyp)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def olek(gid: str, sheet: dict) -> str:
    """'puudub' | 'vananenud' | 'vigane' | 'olemas'."""
    k = lae(gid, sheet["tyyp"])
    if k is None:
        return "puudub"
    vead = kontrolli(k, sheet)
    if not vead:
        return "olemas"
    return "vananenud" if any(v.startswith("vananenud") for v in vead) else "vigane"


def kehtiv(gid: str, sheet: dict | None) -> dict | None:
    """Kommentaar, mida võib lehel näidata (kontroll läbitud), muidu None (lehel jääb reeglipõhine tekst)."""
    if not sheet:
        return None
    k = lae(gid, sheet["tyyp"])
    return k if k and not kontrolli(k, sheet) else None


def koosta(sheet: dict, fann: str, treener: str, kirjutaja: str, kuupaev: str) -> dict:
    """Kommentaari kirje koos kirjutamise hetke faktilehega (näitamisel kontrollitakse teksti selle vastu)."""
    return {"id": sheet["id"], "tyyp": sheet["tyyp"], "rasi": fl.rasi(sheet), "kirjutaja": kirjutaja, "kirjutatud": kuupaev,
            "fann": fann.strip(), "treener": treener.strip(), "faktileht": sheet}


def _main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Kontrollib kommentaari faili(d) praeguse faktilehe vastu; --uus kirjutab uue.")
    ap.add_argument("failid", nargs="*", help="kommentaarid/<id>-<tyyp>.json (vaikimisi kõik)")
    ap.add_argument("--paev", help="tänane kuupäev (YYYY-MM-DD)")
    ap.add_argument("--uus", metavar="ID", help="kirjuta kommentaar mängule ID (tekstid failidest --fann ja --treener)")
    ap.add_argument("--fann", help="fänni teksti fail (UTF-8)")
    ap.add_argument("--treener", help="treeneri teksti fail (UTF-8)")
    ap.add_argument("--kirjutaja", default="Claude", help="mudeli nimi")
    a = ap.parse_args(argv)
    from datetime import date
    u = fl.lae_ulevaated(date.fromisoformat(a.paev) if a.paev else None)
    if a.uus:
        sheet = fl.faktileht(u, a.uus)
        if not sheet:
            print(f"VIGA: mängu {a.uus} faktileht puudub")
            return 1
        k = koosta(sheet, Path(a.fann).read_text(encoding="utf-8"), Path(a.treener).read_text(encoding="utf-8"), a.kirjutaja,
                   u.today.isoformat())
        vead = kontrolli(k, sheet)
        if vead:
            print("VIGA, faili ei kirjutatud:")
            for v in vead:
                print(f"  - {v}")
            return 1
        fl.KAUST.mkdir(exist_ok=True)
        p = fail(sheet["id"], sheet["tyyp"])
        p.write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"OK   kirjutatud {p}")
        return 0
    failid = [Path(f) for f in a.failid] or sorted(fl.KAUST.glob("*-*.json"))
    halb = 0
    for p in failid:
        try:
            k = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"VIGA {p}: ei saa lugeda ({exc})")
            halb += 1
            continue
        sheet = fl.faktileht(u, k.get("id", ""))
        if not sheet or sheet["tyyp"] != k.get("tyyp"):
            print(f"VIGA {p}: faktilehte pole (mäng pole kaetud või tüüp muutus)")
            halb += 1
            continue
        vead = kontrolli(k, sheet)
        if vead:
            halb += 1
            print(f"VIGA {p}:")
            for v in vead:
                print(f"  - {v}")
        else:
            print(f"OK   {p}")
    return 1 if halb else 0


if __name__ == "__main__":
    raise SystemExit(_main())
