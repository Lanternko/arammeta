"""Build the public year-in-review page at ``docs/wrapped/`` (arammeta.com/wrapped).

The page is static on GitHub Pages; lookups go to the Wrapped API behind
``api.arammeta.com/api/wrapped/`` (``scripts/run_wrapped_api.py``).  Writes:

- ``docs/wrapped/index.html`` -- ``templates/wrapped_app.html`` with the card CSS
  inlined, the public API origin filled in and the Cloudflare Web Analytics beacon
- ``docs/wrapped/emblem.png`` -- the card emblem
- ``docs/wrapped/og.png`` -- link-preview image (copied from ``--og``)

    python scripts/build_wrapped_page.py [--api https://api.arammeta.com] [--og <png>]

No player data is written: the page only holds the search box and card styles.
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aram_nn.site.static_publish import DEFAULT_CF_ANALYTICS_TOKEN  # noqa: E402
from aram_nn.site.wrapped_cards import extract_card_css  # noqa: E402

TEMPLATES = ROOT / "scripts" / "templates"
OUT = ROOT / "docs" / "wrapped"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--api", default="https://api.arammeta.com", help="public origin serving /api/wrapped/")
    ap.add_argument(
        "--cloudflare-analytics-token",
        default=DEFAULT_CF_ANALYTICS_TOKEN,
        help="Cloudflare Web Analytics token (public); empty string omits the beacon",
    )
    ap.add_argument("--og", type=pathlib.Path, help="1200x630 link-preview PNG (default: keep the existing one)")
    args = ap.parse_args()
    api = args.api.rstrip("/")
    if not api.startswith("https://"):
        raise SystemExit("--api must be an https origin")

    page = (TEMPLATES / "wrapped_app.html").read_text(encoding="utf-8")
    page = page.replace("{{CARD_CSS}}", extract_card_css(TEMPLATES / "player_wrapped.html"))
    page = page.replace("{{WRAPPED_API}}", api)
    token = args.cloudflare_analytics_token.strip()
    beacon = ""
    if token:
        cf_config = html.escape(json.dumps({"token": token}), quote=True)
        beacon = (
            "<script defer src='https://static.cloudflareinsights.com/beacon.min.js' "
            f"data-cf-beacon='{cf_config}'></script>"
        )
    page = page.replace("{{ANALYTICS}}", beacon)
    if "{{" in page:
        raise SystemExit("unfilled placeholder left in wrapped_app.html")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(page, encoding="utf-8", newline="\n")
    shutil.copyfile(TEMPLATES / "wrapped_emblem.png", OUT / "emblem.png")
    if args.og:
        shutil.copyfile(args.og, OUT / "og.png")
    if not (OUT / "og.png").is_file():
        print("[警告] docs/wrapped/og.png 不存在：用 --og 指定預覽圖", file=sys.stderr)
    print(OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
