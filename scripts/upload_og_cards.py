"""Generate changed champion OG cards and upload them to Cloudflare Pages (og.arammeta.com).

Usage:
    python scripts/upload_og_cards.py --generate --deploy
    python scripts/upload_og_cards.py --generate --dry-run
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for p in (str(SRC), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from aram_nn.site.champion_og import (  # noqa: E402
    DEFAULT_CARDS_DIR,
    DEFAULT_OG_BASE_URL,
    DEFAULT_PAGES_PROJECT,
    write_champion_og_cards,
)
from aram_nn.site.og_upload import deploy_og_cards_pages  # noqa: E402
from tierlist_render import load_champion_page_routes  # noqa: E402


@click.command()
@click.option("--docs-dir", type=click.Path(path_type=Path), default=ROOT / "docs", show_default=True)
@click.option("--cards-dir", type=click.Path(path_type=Path), default=DEFAULT_CARDS_DIR, show_default=True)
@click.option("--site-url", default="https://arammeta.com/", show_default=True)
@click.option("--og-base-url", default=DEFAULT_OG_BASE_URL, show_default=True)
@click.option("--project", default=DEFAULT_PAGES_PROJECT, show_default=True)
@click.option("--generate/--no-generate", default=True, show_default=True,
              help="Render any new/changed champion OG cards before uploading.")
@click.option("--deploy/--no-deploy", default=False, show_default=True,
              help="Upload rendered cards to Cloudflare Pages via Direct Upload.")
@click.option("--dry-run", is_flag=True, help="Print upload command without executing.")
def main(
    docs_dir: Path,
    cards_dir: Path,
    site_url: str,
    og_base_url: str,
    project: str,
    generate: bool,
    deploy: bool,
    dry_run: bool,
) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    api_dir = docs_dir / "api"
    tier_path = api_dir / "tier-list.json"
    if generate:
        if not tier_path.is_file():
            raise click.ClickException(f"Missing tier-list payload: {tier_path}")
        payload = json.loads(tier_path.read_text(encoding="utf-8"))
        champs = payload.get("champs") or {}
        champ_meta = {
            int(cid): {
                "alias": str(row.get("image") or "").rsplit("/", 1)[-1].removesuffix(".png") or str(row.get("alias") or ""),
                "name_zh": str(row.get("name_zh") or row.get("name") or ""),
                "name_en": str(row.get("name_en") or row.get("name") or ""),
            }
            for cid, row in champs.items()
            if str(cid).isdigit() and isinstance(row, dict)
        }
        routes = load_champion_page_routes(docs_dir, champ_meta.keys(), champ_meta)
        total_games = sum(
            int(row.get("g") or 0)
            for row in champs.values()
            if isinstance(row, dict)
        ) // 10 or None
        patch = str(payload.get("patch_prefix") or payload.get("patch") or "")
        urls, written = write_champion_og_cards(
            docs_dir,
            routes,
            api_dir=api_dir,
            total_games=int(total_games) if total_games else None,
            patch=patch,
            site_url=site_url,
            og_base_url=og_base_url,
            cards_dir=cards_dir,
            generate=True,
        )
        click.echo(f"[og-cards] ready: {len(urls)} URLs across {len(routes)} champions; manifest={written}")

    if deploy or dry_run:
        res = deploy_og_cards_pages(cards_dir, project_name=project, dry_run=dry_run)
        if res.skipped_reason:
            click.echo(f"[og-upload] {res.skipped_reason} (cards={res.card_count})")
            if res.command:
                click.echo(f"[og-upload] cmd: {' '.join(res.command)}")
        elif res.ok:
            click.echo(f"[og-upload] deployed {res.card_count} cards to Cloudflare Pages '{res.project}'")
            if res.stdout.strip():
                click.echo(res.stdout.strip())
        else:
            click.echo(res.stderr.strip() or res.stdout.strip(), err=True)
            raise click.ClickException(f"Cloudflare Pages deploy failed for '{res.project}'")


if __name__ == "__main__":
    main()
