"""Build same-origin DDragon item icons with hash-addressed caching."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import httpx

from aram_nn.site.artifact_io import write_bytes_atomic, write_json_atomic

_VERSION_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
_ITEM_ID_RE = re.compile(r"[0-9]+")
_HASH_RE = re.compile(r"[0-9a-f]{12}")
_PREFIX = "assets/icons/items"
_BASE_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/img/item/{item_id}.png"
_LIMIT = 512 * 1024
_DEADLINE_SECONDS = 45.0
_MAX_WORKERS = 4
_log = logging.getLogger(__name__)


def _normalize_item_id(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if value >= 0 else None
    if isinstance(value, str) and _ITEM_ID_RE.fullmatch(value):
        return value
    return None


def _collect_item_ids(payload: dict[str, Any]) -> list[str]:
    ids: set[str] = set()
    item_lut = payload.get("itemLut")
    if isinstance(item_lut, dict):
        for key in item_lut:
            item_id = _normalize_item_id(key)
            if item_id is not None:
                ids.add(item_id)
    item_families = payload.get("itemFamilies")
    if isinstance(item_families, dict):
        for family in item_families.values():
            if not isinstance(family, dict):
                continue
            item_id = _normalize_item_id(family.get("id"))
            if item_id is not None:
                ids.add(item_id)
    return sorted(ids, key=int)


def _validate_png(raw: bytes) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
        if image.width != image.height or not 32 <= image.width <= 512:
            raise ValueError("unexpected DDragon item icon size")
        image.load()
    # Keep verified PNG bytes intact so alpha/transparency is preserved verbatim.
    return raw


def _download(client: httpx.Client, url: str, deadline: float) -> bytes:
    buf = bytearray()
    with client.stream("GET", url) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(chunk_size=65536):
            if len(buf) + len(chunk) > _LIMIT or time.monotonic() > deadline:
                raise ValueError("item icon download exceeded build budget")
            buf.extend(chunk)
    return bytes(buf)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def build_item_icons(
    payload: dict[str, Any],
    docs: Path,
    *,
    allow_network: bool = True,
) -> dict[str, str]:
    """Download and cache verified DDragon item icons under *docs*.

    Only accepts a valid ``d.d.d`` ``payload['ddv']``, numeric IDs from
    ``payload['itemLut']``, and base ``id`` values from ``payload['itemFamilies']``.
    On failure, keeps the same ID's previous verified image or omits it.
    """
    ddv = payload.get("ddv")
    if not isinstance(ddv, str) or not _VERSION_RE.fullmatch(ddv):
        return {}
    item_ids = _collect_item_ids(payload)
    if not item_ids:
        return {}

    out = Path(docs) / _PREFIX
    manifest = out / "manifest.json"
    entries: dict[str, dict[str, str]] = {}
    if manifest.is_file():
        try:
            loaded = json.loads(manifest.read_bytes())
        except ValueError:
            _log.warning("Invalid item icon manifest, rebuilding from source")
            loaded = {}
        if isinstance(loaded, dict):
            entries = loaded

    deadline = time.monotonic() + _DEADLINE_SECONDS

    def build(item_id: str) -> tuple[str, dict[str, str]] | None:
        raw_prev = entries.get(item_id)
        previous: dict[str, str] = raw_prev if isinstance(raw_prev, dict) else {}
        old_hash = previous.get("hash", "")
        if (
            isinstance(old_hash, str)
            and _HASH_RE.fullmatch(old_hash)
            and (old_path := out / f"{item_id}.{old_hash}.png").is_file()
            and _digest(old_path.read_bytes()) == old_hash
        ):
            if previous.get("version") == ddv:
                return item_id, previous
        else:
            previous = {}

        image: bytes | None = None
        if client is not None and time.monotonic() < deadline:
            url = _BASE_URL.format(version=ddv, item_id=item_id)
            try:
                image = _validate_png(_download(client, url, deadline))
            except (OSError, ValueError, httpx.HTTPError) as exc:
                _log.warning("Item icon %s unavailable (%s)", item_id, type(exc).__name__)
        if image is None:
            return (item_id, previous) if previous else None

        digest = _digest(image)
        filename = out / f"{item_id}.{digest}.png"
        if not filename.exists() or filename.read_bytes() != image:
            write_bytes_atomic(filename, image)
        # Retain old content-addressed files for HTML still in edge/browser caches.
        return item_id, {"version": ddv, "hash": digest}

    with (
        (httpx.Client(timeout=5, follow_redirects=False) if allow_network else nullcontext()) as client,
        ThreadPoolExecutor(_MAX_WORKERS) as pool,
    ):
        built = dict(filter(None, pool.map(build, item_ids)))

    if allow_network and built != entries and (built or manifest.exists()):
        write_json_atomic(manifest, dict(sorted(built.items())))
    return {
        item_id: f"/{_PREFIX}/{item_id}.{entry['hash']}.png"
        for item_id, entry in sorted(built.items(), key=lambda kv: int(kv[0]))
    }
