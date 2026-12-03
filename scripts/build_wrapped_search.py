"""Build the year-in-review search page next to rendered wrapped cards.

Scans a ``render_player_wrapped.py --out`` folder for ``<slug>-<style>-<card>.png``,
reads each player's name and tag from the profile card's HTML, and writes
``index.html`` (from ``templates/wrapped_search.html``) into that folder.  The
page links the PNGs by relative path, so it opens straight from disk.

    python scripts/build_wrapped_search.py outputs/player_wrapped_v13 [--style hextech]

Local only: the cards carry Riot IDs, which never go into the public site.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "scripts" / "templates" / "wrapped_search.html"
OG_TEMPLATE = ROOT / "scripts" / "templates" / "wrapped_og.html"
EMBLEM = ROOT / "scripts" / "templates" / "wrapped_emblem.png"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CARD_ORDER = ("profile", "hero", "classes", "aug", "trivia")
# Preferred style when a player was rendered in several (same order as the renderer's defaults).
STYLE_ORDER = (
    "lilac", "dusk", "frost", "ink", "blueberry", "hextech", "class",
    "glass-a", "glass-shift", "berry", "grape", "raspberry",
)
_STYLES = "|".join(re.escape(s) for s in sorted(STYLE_ORDER, key=len, reverse=True))
PNG = re.compile(r"^(?P<slug>.+)-(?P<style>" + _STYLES + r")-(?P<card>" + "|".join(CARD_ORDER) + r")\.png$")
NAME = re.compile(r'class="pname"[^>]*>([^<]+)<')
TAG = re.compile(r'class="tag"[^>]*>#?([^<]+)<')
PERSONA = re.compile(r'class="(?:persona|chip badge)"[^>]*>([^<]+)<')
HERO = re.compile(r'<div class="card hero">\s*<div class="kick">[^<]*</div>\s*<div class="ttl">([^<]+)<')
CLASS_TITLE = re.compile(r'<div class="card classes">[\s\S]*?<div class="ttl">([^<]+)<')


def collect(folder: pathlib.Path, style: str | None) -> list[dict]:
    found: dict[str, dict[str, dict[str, str]]] = {}
    for png in folder.glob("*.png"):
        m = PNG.match(png.name)
        if m:
            found.setdefault(m["slug"], {}).setdefault(m["style"], {})[m["card"]] = png.name
    players = []
    for slug, styles in sorted(found.items()):
        order = [style] if style else [s for s in STYLE_ORDER if s in styles]
        pick = next((s for s in order if s in styles), None)
        if pick is None:
            continue
        cards = [styles[pick][c] for c in CARD_ORDER if c in styles[pick]]
        name, tag = slug.rsplit("_", 1) if "_" in slug else (slug, "")
        persona = ""
        class_title = ""
        hero = ""
        profile = folder / f"{slug}-{pick}-profile.html"
        if profile.exists():
            text = profile.read_text(encoding="utf-8")
            if (n := NAME.search(text)) and (t := TAG.search(text)):
                name, tag = html.unescape(n[1]).strip(), html.unescape(t[1]).strip()
            if pm := PERSONA.search(text):
                persona = html.unescape(pm[1]).strip()
        classes_html = folder / f"{slug}-{pick}-classes.html"
        if classes_html.exists():
            ctext = classes_html.read_text(encoding="utf-8")
            if cm := CLASS_TITLE.search(ctext):
                class_title = html.unescape(cm[1]).strip()
        hero_html = folder / f"{slug}-{pick}-hero.html"
        if hero_html.exists() and (hm := HERO.search(hero_html.read_text(encoding="utf-8"))):
            hero = html.unescape(hm[1]).strip()
        players.append({
            "name": name,
            "tag": tag,
            "style": pick,
            "persona": persona,
            "class_title": class_title,
            "hero": hero,
            "cards": cards,
        })
    return players


def render_og(folder: pathlib.Path) -> pathlib.Path:
    """Screenshot the link-preview image (og.png, 1200x630) into ``folder``; no player data on it."""
    page = folder / "_og.html"
    page.write_text(OG_TEMPLATE.read_text(encoding="utf-8").replace("{{EMBLEM}}", EMBLEM.as_uri()), encoding="utf-8")
    png = folder / "og.png"
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1200,630",
                        "--virtual-time-budget=8000", f"--screenshot={png}", page.as_uri()],
                       check=True, capture_output=True, timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        page.unlink(missing_ok=True)
    return png


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", type=pathlib.Path, help="render_player_wrapped.py --out folder")
    ap.add_argument("--style", help="use only this card style (default: first available)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    folder = args.folder.resolve()
    players = collect(folder, args.style)
    if not players:
        print(f"[沒有卡片] {folder}", file=sys.stderr)
        return 1
    manifest = json.dumps(players, ensure_ascii=False).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8").replace("{{MANIFEST}}", manifest)
    out = folder / "index.html"
    out.write_text(page, encoding="utf-8")
    print(render_og(folder))
    for p in players:
        print(f"{p['name']}#{p['tag']}  {p['style']}  {len(p['cards'])} 張")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
