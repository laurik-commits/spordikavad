"""„Võtan osa“: üritused, kus inimene ise osaleb (orienteerumine, jooksud, suusavõistlused). Varjatud arendus (config.toml `[features] votan_osa`).

Olek (`state(cfg)`):
- `off` (vaikimisi): ehitust ei tehta, võrgupäringuid ei ole, avalikus ehituses pole midagi.
- `peidetud`: leht `/votan-osa/` ehitatakse, aga `noindex, nofollow`, saidikaardil ja robots.txt-s pole, ühelgi teisel lehel ei ole linki.
- `avalik`: menüülink, saidikaart, indekseeritav.
Kood on olemasolevast mängude mudelist eraldi (`ParticipationEvent`), et praegune leht ei saaks katki minna.
"""

from __future__ import annotations

STATES = ("off", "peidetud", "avalik")


def state(cfg: dict) -> str:
    """Funktsioonilüliti seis `config.toml [features] votan_osa`: off | peidetud | avalik (false/true on vana kuju: false = off, true = peidetud)."""
    v = (cfg.get("features") or {}).get("votan_osa", "off")
    if v is True:
        return "peidetud"
    if v in (False, None, "", "false"):
        return "off"
    if v in STATES:
        return v
    raise ValueError(f"features.votan_osa peab olema {', '.join(STATES)}, saadud {v!r}")
