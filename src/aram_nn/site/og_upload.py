"""Cloudflare Pages Direct Upload helper for champion OG cards (og.arammeta.com).

Supports two paths:
1. Pure-Python Cloudflare Pages Direct Upload API (zero Node/Wrangler dependency;
   uses ``CLOUDFLARE_API_TOKEN`` + ``CLOUDFLARE_ACCOUNT_ID``).
2. Local ``wrangler`` / ``npx wrangler`` CLI fallback when no API token env var is set.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import mimetypes
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .champion_og import DEFAULT_CARDS_DIR, DEFAULT_PAGES_PROJECT

log = logging.getLogger(__name__)

DEFAULT_CLOUDFLARE_ACCOUNT_ID = "0b53bbc491d83591eb09c74fcd7f791b"
_CF_API = "https://api.cloudflare.com/client/v4"
_UPLOAD_BATCH_MAX_FILES = 40
_UPLOAD_BATCH_MAX_BYTES = 20 * 1024 * 1024  # 20 MB base64 payload ceiling per batch


@dataclass(frozen=True)
class UploadResult:
    ok: bool
    card_count: int
    project: str
    command: tuple[str, ...] = ()
    uploaded_count: int = 0
    deployment_url: str = ""
    stdout: str = ""
    stderr: str = ""
    skipped_reason: str = ""


def count_rendered_cards(cards_dir: Path) -> int:
    champs_dir = Path(cards_dir) / "champions"
    if not champs_dir.is_dir():
        return 0
    return sum(1 for p in champs_dir.rglob("*.jpg") if p.is_file())


def _collect_pages_assets(cards_dir: Path) -> list[tuple[str, Path, str, str]]:
    """Return [(url_path, file_path, asset_hash, content_type), ...] for Pages Direct Upload."""
    root = Path(cards_dir)
    assets: list[tuple[str, Path, str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name.endswith(".tmp"):
            continue
        rel = "/" + path.relative_to(root).as_posix()
        raw = path.read_bytes()
        ext = path.suffix.lstrip(".").lower()
        asset_hash = hashlib.sha256(raw + b":" + ext.encode("ascii")).hexdigest()[:32]
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.name == "_headers":
            ctype = "text/plain"
        assets.append((rel, path, asset_hash, ctype))
    return assets


def deploy_og_cards_api(
    cards_dir: Path = DEFAULT_CARDS_DIR,
    *,
    project_name: str = DEFAULT_PAGES_PROJECT,
    account_id: str = "",
    api_token: str = "",
    branch: str = "main",
    timeout: float = 120.0,
) -> UploadResult:
    """Pure-Python Cloudflare Pages Direct Upload (incremental via check-missing)."""
    import httpx

    cards_dir = Path(cards_dir)
    n_cards = count_rendered_cards(cards_dir)
    if n_cards == 0:
        return UploadResult(
            ok=False, card_count=0, project=project_name,
            skipped_reason=f"no rendered JPEG cards found under {cards_dir / 'champions'}",
        )
    token = (api_token or os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    acct = (account_id or os.environ.get("CLOUDFLARE_ACCOUNT_ID") or DEFAULT_CLOUDFLARE_ACCOUNT_ID).strip()
    if not token:
        return UploadResult(
            ok=False, card_count=n_cards, project=project_name,
            skipped_reason="CLOUDFLARE_API_TOKEN is not set",
        )

    assets = _collect_pages_assets(cards_dir)
    manifest = {rel: h for rel, _p, h, _ct in assets}
    by_hash = {h: (p, ct) for _rel, p, h, ct in assets}
    all_hashes = list(by_hash.keys())

    auth_hdr = {"Authorization": f"Bearer {token}"}
    try:
        with httpx.Client(timeout=timeout) as client:
            # 1. Fetch short-lived upload JWT.
            r = client.get(f"{_CF_API}/accounts/{acct}/pages/projects/{project_name}/upload-token", headers=auth_hdr)
            r.raise_for_status()
            jwt = r.json()["result"]["jwt"]
            jwt_hdr = {"Authorization": f"Bearer {jwt}"}

            # 2. Ask Cloudflare which content hashes are missing.
            r = client.post(f"{_CF_API}/pages/assets/check-missing", headers=jwt_hdr, json={"hashes": all_hashes})
            r.raise_for_status()
            missing: list[str] = list(r.json().get("result") or [])

            # 3. Upload only missing assets in bounded batches.
            uploaded = 0
            batch: list[dict] = []
            batch_bytes = 0

            def _flush() -> None:
                nonlocal uploaded, batch, batch_bytes
                if not batch:
                    return
                resp = client.post(f"{_CF_API}/pages/assets/upload", headers=jwt_hdr, json=batch)
                resp.raise_for_status()
                uploaded += len(batch)
                batch = []
                batch_bytes = 0

            for h in missing:
                p, ct = by_hash[h]
                b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                if batch and (len(batch) >= _UPLOAD_BATCH_MAX_FILES or batch_bytes + len(b64) > _UPLOAD_BATCH_MAX_BYTES):
                    _flush()
                batch.append({"key": h, "value": b64, "metadata": {"contentType": ct}, "base64": True})
                batch_bytes += len(b64)
            _flush()

            # 4. Upsert full hash list.
            r = client.post(f"{_CF_API}/pages/assets/upsert-hashes", headers=jwt_hdr, json={"hashes": all_hashes})
            r.raise_for_status()

            # 5. Create deployment from manifest.
            r = client.post(
                f"{_CF_API}/accounts/{acct}/pages/projects/{project_name}/deployments",
                headers=auth_hdr,
                files={
                    "manifest": (None, json.dumps(manifest, separators=(",", ":")), "application/json"),
                    "branch": (None, branch),
                },
            )
            r.raise_for_status()
            dep = r.json().get("result") or {}
            return UploadResult(
                ok=True,
                card_count=n_cards,
                project=project_name,
                uploaded_count=uploaded,
                deployment_url=str(dep.get("url") or ""),
            )
    except Exception as exc:
        return UploadResult(ok=False, card_count=n_cards, project=project_name, stderr=str(exc))


def _resolve_wrangler_cmd() -> list[str] | None:
    wrangler = shutil.which("wrangler")
    if wrangler:
        return [wrangler]
    npx = shutil.which("npx")
    if npx:
        return [npx, "--yes", "wrangler"]
    return None


def deploy_og_cards_pages(
    cards_dir: Path = DEFAULT_CARDS_DIR,
    *,
    project_name: str = DEFAULT_PAGES_PROJECT,
    branch: str = "main",
    dry_run: bool = False,
    timeout: float = 300.0,
) -> UploadResult:
    """Upload ``cards_dir`` to Cloudflare Pages via Direct Upload.

    Prefers the pure-Python Direct Upload API when ``CLOUDFLARE_API_TOKEN`` is
    configured; otherwise falls back to ``wrangler pages deploy``.
    """
    cards_dir = Path(cards_dir)
    n_cards = count_rendered_cards(cards_dir)
    if n_cards == 0:
        return UploadResult(
            ok=False,
            card_count=0,
            project=project_name,
            skipped_reason=f"no rendered JPEG cards found under {cards_dir / 'champions'}",
        )

    if os.environ.get("CLOUDFLARE_API_TOKEN", "").strip():
        if dry_run:
            return UploadResult(
                ok=True, card_count=n_cards, project=project_name,
                skipped_reason="dry-run (Cloudflare Direct Upload API)",
            )
        return deploy_og_cards_api(
            cards_dir, project_name=project_name, branch=branch, timeout=timeout,
        )

    base_cmd = _resolve_wrangler_cmd()
    if not base_cmd:
        return UploadResult(
            ok=False,
            card_count=n_cards,
            project=project_name,
            skipped_reason="CLOUDFLARE_API_TOKEN not set and neither 'wrangler' nor 'npx' found on PATH",
        )

    cmd = [
        *base_cmd,
        "pages",
        "deploy",
        str(cards_dir),
        f"--project-name={project_name}",
        f"--branch={branch}",
        "--commit-dirty=true",
    ]
    if dry_run:
        return UploadResult(
            ok=True,
            card_count=n_cards,
            project=project_name,
            command=tuple(cmd),
            skipped_reason="dry-run",
        )

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=os.environ.copy(),
        )
    except Exception as exc:
        return UploadResult(
            ok=False,
            card_count=n_cards,
            project=project_name,
            command=tuple(cmd),
            stderr=str(exc),
        )

    return UploadResult(
        ok=proc.returncode == 0,
        card_count=n_cards,
        project=project_name,
        command=tuple(cmd),
        stdout=proc.stdout,
        stderr=proc.stderr,
    )
