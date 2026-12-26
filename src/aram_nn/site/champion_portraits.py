"""Build same-origin 120px DDragon portraits. Keep the original artwork and framing."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from aram_nn.site.artifact_io import write_bytes_atomic, write_json_atomic

_SOURCE = re.compile(
    r"https://ddragon\.leagueoflegends\.com/cdn/([0-9]+(?:\.[0-9]+){1,3})/img/champion/([a-zA-Z0-9_]+)\.png"
)
_PREFIX = "assets/icons/champions"
_LIMIT = 2 * 1024 * 1024
_log = logging.getLogger(__name__)


def _encode(raw: bytes) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(raw), formats=["PNG"]) as source:
        if source.width != source.height or not 96 <= source.width <= 512:
            raise ValueError("unexpected DDragon portrait size")
        buf = io.BytesIO()
        image = source.convert("RGB").resize((120, 120), Image.Resampling.LANCZOS)
        image.save(buf, format="WEBP", quality=85, method=6)
        return buf.getvalue()


def _download(client: httpx.Client, url: str, deadline: float) -> bytes:
    buf = bytearray()
    with client.stream("GET", url) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(chunk_size=65536):
            if len(buf) + len(chunk) > _LIMIT or time.monotonic() > deadline:
                raise ValueError("portrait download exceeded build budget")
            buf.extend(chunk)
    return bytes(buf)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def build_portraits(champs: dict, docs: Path, *, fallback_dir: Path | None = None,
                    allow_network: bool = True) -> dict[str, str]:
    """Reuse verified images. A failed refresh keeps the same champion's last good
    image, or leaves the existing HTML image URL alone. Retry upgrades next build.
    """
    out = docs / _PREFIX
    out.mkdir(exist_ok=True, parents=True)
    manifest = out / "manifest.json"
    entries = json.loads(manifest.read_bytes()) if manifest.exists() else {}
    # Bound a first build during an upstream outage, not just individual requests.
    deadline = time.monotonic() + 45

    def build(item):
        cid, info = str(item[0]), item[1]
        url = info.get("image", "") or ""
        match = _SOURCE.fullmatch(url)
        if not match or not re.fullmatch("[0-9]+", cid):
            return None
        version, alias = match.groups()
        previous = entries.get(cid, {})
        old = previous.get("hash", "")
        if (previous.get("alias") == alias and re.fullmatch("[0-9a-f]{12}", old)
                and (path := out / f"{cid}.{old}.webp").is_file()
                and _digest(path.read_bytes()) == old):
            if previous.get("version") == version:
                return cid, previous
        else:
            previous = {}

        image = None
        if allow_network and time.monotonic() < deadline:
            try:
                image = _encode(_download(client, url, deadline))
            except (OSError, ValueError, httpx.HTTPError) as exc:
                _log.warning("Portrait %s unavailable (%s)", cid, type(exc).__name__)
        if image is None and previous:
            return cid, previous
        if image is None and fallback_dir:
            for path in sorted(fallback_dir.glob(f"*-{alias}.png"), reverse=True):
                version, _, _ = path.name.partition("-")
                if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version):
                    continue
                try:
                    if path.stat().st_size <= _LIMIT:
                        image = _encode(path.read_bytes())
                        break
                except (OSError, ValueError):
                    continue
        if image is None:
            return None
        digest = _digest(image)
        filename = out / f"{cid}.{digest}.webp"
        if not filename.exists() or filename.read_bytes() != image:
            write_bytes_atomic(filename, image)
        # Retain old content-addressed files for HTML still in edge/browser caches.
        return cid, {"alias": alias, "version": version, "hash": digest}

    with httpx.Client(timeout=5, follow_redirects=False) as client, ThreadPoolExecutor(4) as pool:
        built = dict(filter(None, pool.map(build, champs.items())))
    if built != entries:
        write_json_atomic(manifest, dict(sorted(built.items())))
    return {cid: f"/{_PREFIX}/{cid}.{entry['hash']}.webp" for cid, entry in built.items()}
