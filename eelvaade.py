"""Varjatud eelvaate ehitus (`python build.py --eelvaade`): sama leht, aga otsingumootoritele nähtamatu.

Kõigil HTML-lehtedel `<meta name="robots" content="noindex, nofollow">` (olemasolev robots-silt asendatakse), `robots.txt` keelab kõik, saidikaarti ei ole,
`_headers` (Cloudflare Pages) annab ka HTTP-päise `X-Robots-Tag`. Eelvaate aadressi ei lingita avalikult lehelt ega panda saidikaardile.
Avalik ehitus ei kasuta seda moodulit: selle väljund ei muutu.
"""

from __future__ import annotations

import re
from pathlib import Path

META = '<meta name="robots" content="noindex, nofollow">'
_ROBOTS = re.compile(r"<meta\s+name=[\"']robots[\"'][^>]*>\s*", re.I)
_HEAD = re.compile(r"(<head[^>]*>)", re.I)


def peida_html(text: str) -> str:
    """Üks HTML: eemalda olemasolevad robots-sildid ja lisa noindex, nofollow `<head>` algusesse."""
    text = _ROBOTS.sub("", text)
    if _HEAD.search(text):
        return _HEAD.sub(lambda m: m.group(1) + "\n" + META, text, count=1)
    return META + "\n" + text


def tee_peidetuks(out: Path) -> int:
    """Muudab ehitatud kausta eelvaateks; tagastab muudetud HTML-lehtede arvu."""
    out = Path(out)
    n = 0
    for p in out.rglob("*.html"):
        p.write_text(peida_html(p.read_text(encoding="utf-8")), encoding="utf-8")
        n += 1
    (out / "sitemap.xml").unlink(missing_ok=True)
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (out / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")
    return n
