"""Kergejõustiku võistluste ametlikud tulemused (Eesti Kergejõustikuliit, ekjl.ee) võistluse lehe eelvaate ja kokkuvõtte jaoks.

Allikas: EKJL avaldab tulemuste PDF-id oma lehel `https://www.ekjl.ee/statistika/tulemused/` (aasta kaupa, failid
`wp-content/uploads/…/tul_<nimi>_<AAAAKKPP…>.pdf`). robots.txt lubab (keelab ainult ühe pluginafaili). Ajakavad ja
juhendid on is2020.sportos.eu-s (robots keelab kõik) ja OpenTrackis (keelab ClaudeBoti): neid ei loeta.

Seos kalendriga: `kergejoustik.toml` `[[voistlus]]` (nimi ja algus nagu kalendris). `eelmine` = eelmise korra tulemuste PDF
(eelvaade), tänavune PDF otsitakse pärast võistlust aasta lehelt alguskuupäeva ja nime järgi (või `tulemused` käsitsi).
Toomine ainult võrguga ehitusel, iga PDF üks kord. Viga ei tohi ehitust katki teha (build.py püüab erindid).

Salvestatakse ainult kokkuvõte: ala võitja tulemus, punktid ja klubi, osalejate ja klubide arv, klubide punktiarvestus.
Sünnikuupäeva ei salvestata. **Nimereegel (omanik 2026-12-28):** nimi ainult täiskasvanute Eesti MV-l (`nimed = true`),
täiskasvanute arvestuses (vanuseklassita plokk) ja ainult siis, kui sportlane oli võistluse päeval PDF-i sünnikuupäeva
järgi vähemalt 18-aastane. Muidu jääb alles klubi („<klubi> sportlane“).

PDF-i Calibri font annab vahel „ti“ ligatuuri vale tähena (Ees$, KrisVan, For5s): `parandus` asendab selle.
"""

from __future__ import annotations

import html
import io
import json
import logging
import re
import tomllib
from datetime import date
from pathlib import Path

log = logging.getLogger("kergejoustik")

ROOT = Path(__file__).resolve().parent
PATH = ROOT / "data" / "kergejoustik.json"
CONF = ROOT / "kergejoustik.toml"
TULEMUSED = "https://www.ekjl.ee/statistika/tulemused/"
PAEVI = 45   # nii kaua pärast võistlust otsitakse tänavust PDF-i
TAISKASVANU = 18


# ---- PDF-i tekst ----
def pdf_tekst(data: bytes) -> str:
    from pypdf import PdfReader   # sõltuvus ainult siin
    return "\n".join(p.extract_text(extraction_mode="layout") for p in PdfReader(io.BytesIO(data)).pages)


_LIGATUUR = re.compile(r"(?<=[a-zäöüõšž])[A-Z0-9$](?=[a-zäöüõšž]|$)")


SEGATAHED = {"ViKe"}   # päris nimed, kus suurtäht on sõna sees (Rakvere KJK ViKe): neid ei parandata


def parandus(s: str) -> str:
    """„ti“ ligatuur: väiketähe järel sõna sees suurtäht, number või $ (KrisVan → Kristian, For5s → Fortis, Ees$ → Eesti)."""
    return " ".join(_LIGATUUR.sub("ti", w) if re.search(r"[a-zäöüõšž]", w) and w not in SEGATAHED else w for w in s.split(" "))


def nimi(raw: str) -> str:
    """„Aivar ELLAM“ → „Aivar Ellam“ (perenimi on PDF-is suurtähtedega)."""
    out = []
    for w in parandus(raw).split():
        if w.isupper() and len(w) > 1:
            w = "-".join(p[:1] + p[1:].lower() for p in w.split("-"))
        out.append(w)
    return " ".join(out)


_PLOKK = re.compile(r"^\s{0,8}([MNPT])\s+(\S.*?)\s*$")   # P/T = poisid/tüdrukud (noorte klassid)
_KLASS = re.compile(r"^(U\d\d|T\d\d|F\d\d|[MN]\d\d)$")
_RIDA = re.compile(r"^(?:(\d+)\s+)?(?:(\d+)\s+)?(\S.*?)\s+(\d\d\.\d\d\.\d{4})\s+(\S.*?)\s{2,}(\S+)(?:\s+(\d{2,4})(?=\s|$))?")
_TULEMUS = re.compile(r"^\d[\d.,:]*$")   # 7,06 | 2.39,12 | 5.60 | 5940


def _plokk(m: re.Match) -> dict:
    sugu, rest = m.group(1), m.group(2).split()
    klass = rest.pop(0) if rest and _KLASS.match(rest[0]) else ""
    return {"sugu": sugu, "klass": klass, "ala": parandus(" ".join(rest)), "read": []}


def parse(tekst: str) -> dict:
    """Tulemuste PDF-i tekst → pealkiri ja plokid (ala, vanuseklass, read: koht, nimi, sünd, klubi, tulemus, punktid)."""
    read = tekst.splitlines()
    pealkiri = next((parandus(r.strip()) for r in read if r.strip()), "")
    plokid: list[dict] = []
    punktid: list[dict] = []
    tabel = None
    for r in read:
        s = r.rstrip()
        if not s.strip():
            continue
        if "punktiarvestus" in s.lower():
            tabel = {"nimi": parandus(s.strip()), "read": []}
            punktid.append(tabel)
            continue
        if tabel is not None:
            m = re.match(r"^\s*(\d+)\s+(.+?)\s+((?:\d+\s+)*\d+)\s*$", s)
            if m and not re.search(r"\d\d\.\d\d\.\d{4}", s):
                nums = m.group(3).split()
                tabel["read"].append({"koht": int(m.group(1)), "klubi": parandus(m.group(2)), "punktid": int(nums[-1])})
                continue
            if _PLOKK.match(s) or re.search(r"\d\d\.\d\d\.\d{4}", s):
                tabel = None
            else:
                continue
        m = _RIDA.match(s.strip()) if re.match(r"^\d", s) else None
        if m and plokid:
            koht = int(m.group(1)) if m.group(1) else None
            plokid[-1]["read"].append({"koht": koht, "nimi": nimi(m.group(3)), "synd": m.group(4), "klubi": parandus(m.group(5)),
                                       "tulemus": m.group(6), "punktid": int(m.group(7)) if m.group(7) else None})
            continue
        if re.match(r"^\s+\d+\s+\S", s) and plokid and re.search(r"\d\d\.\d\d\.\d{4}", s):
            continue   # koha ja tulemuseta (väljaspool arvestust, katkestas)
        p = _PLOKK.match(s)
        if p and not re.search(r"\d\d\.\d\d\.\d{4}", s) and len(s.strip()) < 70:
            plokid.append(_plokk(p))
    return {"pealkiri": pealkiri, "plokid": [p for p in plokid if p["read"]], "punktid": [t for t in punktid if t["read"]]}


def _vanus(synd: str, paev: date) -> int | None:
    try:
        d, m, y = (int(x) for x in synd.split("."))
    except ValueError:
        return None
    return paev.year - y - ((paev.month, paev.day) < (m, d))


def _eelvoor(ala: str) -> bool:
    return bool(re.search(r"eeljooks|eelvõistl|poolfinaal|jooks \d|\bjooks\b", ala, re.I))


def kokkuvote(p: dict, paev: date, nimed: bool) -> dict:
    """Salvestatav kokkuvõte: ainult võitja (tulemus, punktid, klubi, nimi nimereegli järgi), osalejate ja klubide arv."""
    kes = {(r["nimi"], r["synd"]) for b in p["plokid"] for r in b["read"]}
    klubid = {r["klubi"] for b in p["plokid"] for r in b["read"]}
    finaal = {(b["sugu"], b["klass"], re.sub(r"\s*finaal\s*$", "", b["ala"], flags=re.I).lower()) for b in p["plokid"] if re.search(r"finaal\s*$", b["ala"], re.I)}
    alad = []
    for b in p["plokid"]:
        if _eelvoor(b["ala"]) and (b["sugu"], b["klass"], re.sub(r"\s*eeljooksud?\s*$", "", b["ala"], flags=re.I).lower()) in finaal:
            continue
        voit = [r for r in b["read"] if r["koht"] == 1]
        if not voit or not _TULEMUS.match(voit[0]["tulemus"]) or not re.search(r"[a-zäöüõšž]{2}", voit[0]["klubi"] + "aa" if voit[0]["klubi"].isupper() else voit[0]["klubi"]):
            continue   # loetamatu rida (PDF-is hõredalt laotud tekst): parem ilma kui vigaselt
        r = voit[0]
        v = {"tulemus": r["tulemus"], "klubi": r["klubi"]}
        if r["punktid"]:
            v["punktid"] = r["punktid"]
        vanus = _vanus(r["synd"], paev)
        if nimed and not b["klass"] and vanus is not None and vanus >= TAISKASVANU:
            v["nimi"] = r["nimi"]
        ala = re.sub(r"\s*finaal\s*$", "", b["ala"], flags=re.I)
        alad.append({"sugu": b["sugu"], "klass": b["klass"], "ala": ala, "osalejaid": len({x["nimi"] for x in b["read"]}), "voitja": v})
    return {"pealkiri": p["pealkiri"], "osalejaid": len(kes), "klubisid": len(klubid), "alad": alad,
            "punktid": [{"nimi": t["nimi"], "read": t["read"][:8]} for t in p["punktid"]]}


# ---- seadistus ja nimekiri ----
def seadistus(path: Path = CONF) -> list[dict]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8")).get("voistlus", [])
    except (OSError, ValueError):
        log.exception("kergejoustik.toml on vigane")
        return []


def leia_seadistus(e, conf: list[dict]) -> dict | None:
    if e.sport != "kergejoustik":
        return None
    for c in conf:
        if c.get("nimi") == e.home and str(c.get("algus")) == e.start.date().isoformat():
            return c
    return None


_PDF = re.compile(r'<a[^>]+href="([^"]+/tul_[^"]+?\.pdf)"[^>]*>(.*?)</a>', re.S)
_PDF_PAEV = re.compile(r"(20\d\d)(\d\d)(\d\d)\d*(?:-[\w-]*)?\.pdf$")


def parse_nimekiri(page: str) -> list[dict]:
    out = []
    for url, tekst in _PDF.findall(page):
        m = _PDF_PAEV.search(url)
        try:
            algus = date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat() if m else ""
        except ValueError:
            algus = ""
        out.append({"url": html.unescape(url), "nimi": html.unescape(re.sub(r"<[^>]+>", "", tekst)).strip(), "algus": algus})
    return out


def aasta_leht(page: str, aasta: int) -> str | None:
    m = re.search(rf'href="(https://www\.ekjl\.ee/statistika/tulemused/{aasta}[^"]*)"', page)
    return m.group(1) if m else None


def _sonad(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-zäöüõšž0-9]+", s.lower()) if len(w) > 2 and not w.isdigit()}


def leia(e, nimekiri: list[dict]) -> str | None:
    paev = e.start.date().isoformat()
    sobivad = [v for v in nimekiri if v["algus"] == paev]
    meie = _sonad(e.home)
    sobivad = [v for v in sobivad if meie & _sonad(v["nimi"])]
    return max(sobivad, key=lambda v: len(meie & _sonad(v["nimi"])))["url"] if sobivad else None


# ---- salvestus ----
def load(path: Path = PATH) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _paev_failist(url: str, vaikimisi: date) -> date:
    m = _PDF_PAEV.search(url)
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else vaikimisi
    except ValueError:
        return vaikimisi


def uuenda(events, fetcher, today: date, path: Path = PATH, conf: list[dict] | None = None) -> int:
    """Toob seadistatud võistluste eelmise korra ja (pärast võistlust) tänavused tulemused; tagastab uute PDF-ide arvu."""
    conf = seadistus() if conf is None else conf
    d = load(path)
    pdfid = d.setdefault("pdf", {})
    voist = d.setdefault("voistlused", {})
    uusi = 0
    nimekirjad: dict[int, list[dict]] = {}

    def too(url: str, paev: date, nimed: bool) -> bool:
        nonlocal uusi
        if url in pdfid:
            return True
        try:
            pdfid[url] = {"url": url, "paev": paev.isoformat(), **kokkuvote(parse(pdf_tekst(fetcher.get_bytes(url))), paev, nimed)}
            uusi += 1
            return True
        except Exception:  # noqa: BLE001 - üks PDF ei tohi teisi peatada
            log.exception("kergejõustiku tulemuste lugemine ebaõnnestus: %s", url)
            return False

    for e in events:
        c = leia_seadistus(e, conf)
        if not c:
            continue
        kirje = voist.setdefault(e.id, {"nimi": e.home})
        nimed = bool(c.get("nimed"))
        if c.get("eelmine") and too(c["eelmine"], _paev_failist(c["eelmine"], e.start.date()), nimed):
            kirje["eelmine"] = c["eelmine"]
        lopp = date.fromisoformat(e.end) if e.end else e.start.date()
        if kirje.get("tulemused") or lopp >= today or (today - lopp).days > PAEVI:
            continue
        url = c.get("tulemused")
        if not url:
            if e.start.year not in nimekirjad:
                try:
                    leht = aasta_leht(fetcher.get(TULEMUSED), e.start.year)
                    nimekirjad[e.start.year] = parse_nimekiri(fetcher.get(leht)) if leht else []
                except Exception:  # noqa: BLE001
                    log.exception("kergejõustiku tulemuste nimekiri ebaõnnestus")
                    nimekirjad[e.start.year] = []
            url = leia(e, nimekirjad[e.start.year])
        if not url:
            log.info("kergejõustiku tulemusi pole veel: %s", e.home)
            continue
        if too(url, e.start.date(), nimed):
            kirje["tulemused"] = url
    if uusi or d != load(path):
        path.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return uusi
