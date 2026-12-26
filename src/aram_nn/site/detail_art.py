"""Build same-origin champion detail banners (local cache) and summoner spell icons."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

from aram_nn.site import champion_og
from aram_nn.site.artifact_io import write_bytes_atomic, write_json_atomic
from aram_nn.site.item_icons import _digest, _download, _validate_png

_VERSION_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
_CHAMP_ID_RE = re.compile(r"[0-9]+")
_ALIAS_RE = re.compile(r"[A-Za-z0-9_]+")
_IMAGE_ALIAS_RE = re.compile(
    r"https://ddragon\.leagueoflegends\.com/cdn/[0-9]+(?:\.[0-9]+){1,3}/img/champion/([A-Za-z0-9_]+)\.png"
)
_HASH_RE = re.compile(r"[0-9a-f]{12}")

_BANNER_PREFIX = "assets/icons/banners"
_BANNER_MAX_WIDTH = 896
_BANNER_QUALITY = 80
_BANNER_MIN_BYTES = 1024
_BANNER_MAX_BYTES = 8 * 1024 * 1024
_BANNER_MIN_DIM = 64
_BANNER_MAX_DIM = 4096
_BANNER_MAX_PIXELS = 16_000_000
_BANNER_URL = "https://ddragon.leagueoflegends.com/cdn/img/champion/centered/{alias}_0.jpg"

_SPELL_PREFIX = "assets/icons/spells"
_SPELL_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/img/spell/{key}.png"
_SPELL_KEYS: tuple[str, ...] = (
    "SummonerFlash",
    "SummonerHaste",
    "SummonerSnowball",
    "SummonerBarrier",
    "SummonerBoost",
    "SummonerMana",
    "SummonerDot",
    "SummonerHeal",
)
_SPELL_DEADLINE_SECONDS = 30.0
_SPELL_MAX_WORKERS = 4

_log = logging.getLogger(__name__)


def _normalize_cid(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if value >= 0 else None
    if isinstance(value, str) and _CHAMP_ID_RE.fullmatch(value):
        return value
    return None


def _extract_alias(info: Any) -> str | None:
    if not isinstance(info, dict):
        return None
    alias = info.get("alias")
    if isinstance(alias, str) and _ALIAS_RE.fullmatch(alias):
        return alias
    image = info.get("image")
    if isinstance(image, str):
        match = _IMAGE_ALIAS_RE.fullmatch(image)
        if match:
            return match.group(1)
    return None


def _load_manifest(path: Path, label: str) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_bytes())
    except (OSError, ValueError):
        _log.warning("Invalid %s manifest, rebuilding from source", label)
        return {}
    if not isinstance(loaded, dict):
        return {}
    return {k: v for k, v in loaded.items() if isinstance(k, str) and isinstance(v, dict)}


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _verify_cached_file(out: Path, filename: str, expected_hash: Any) -> bool:
    if not isinstance(expected_hash, str) or not _HASH_RE.fullmatch(expected_hash):
        return False
    path = out / filename
    if not _is_within(path, out) or not path.is_file():
        return False
    try:
        return _digest(path.read_bytes()) == expected_hash
    except OSError:
        return False


def _encode_banner(raw: bytes) -> bytes:
    from PIL import Image

    if not _BANNER_MIN_BYTES <= len(raw) <= _BANNER_MAX_BYTES:
        raise ValueError("unexpected cached splash JPEG size")
    with Image.open(io.BytesIO(raw), formats=["JPEG"]) as source:
        width, height = source.size
        if (
            not _BANNER_MIN_DIM <= width <= _BANNER_MAX_DIM
            or not _BANNER_MIN_DIM <= height <= _BANNER_MAX_DIM
            or width * height > _BANNER_MAX_PIXELS
        ):
            raise ValueError("unexpected cached splash JPEG dimensions")
        source.load()
        image = source.convert("RGB")
        if width > _BANNER_MAX_WIDTH:
            new_height = max(1, round(height * _BANNER_MAX_WIDTH / width))
            image = image.resize((_BANNER_MAX_WIDTH, new_height), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        image.save(buf, format="WEBP", quality=_BANNER_QUALITY, method=6)
        return buf.getvalue()


def _build_banners(champs: dict[str, Any], docs: Path) -> dict[str, str]:
    out = docs / _BANNER_PREFIX
    manifest = out / "manifest.json"
    entries = _load_manifest(manifest, "detail banner")
    cache_dir = champion_og.ASSET_CACHE

    targets: list[tuple[str, str]] = []
    for raw_cid, info in champs.items():
        cid = _normalize_cid(raw_cid)
        alias = _extract_alias(info)
        if cid is not None and alias is not None:
            targets.append((cid, alias))
    targets.sort(key=lambda item: int(item[0]))
    if not targets:
        return {}

    built: dict[str, dict[str, Any]] = {}
    for cid, alias in targets:
        previous = entries.get(cid, {})
        old_hash = previous.get("hash")
        has_verified_prev = (
            isinstance(old_hash, str)
            and _verify_cached_file(out, f"{cid}.{old_hash}.webp", old_hash)
        )
        if not has_verified_prev:
            previous = {}

        splash_alias = champion_og._SPLASH_ALIAS_OVERRIDES.get(alias, alias)
        source_url = _BANNER_URL.format(alias=splash_alias)
        cache_path = cache_dir / (hashlib.sha1(source_url.encode("utf-8")).hexdigest() + ".bin")

        raw: bytes | None = None
        if cache_path.is_file():
            try:
                candidate = cache_path.read_bytes()
                if _BANNER_MIN_BYTES <= len(candidate) <= _BANNER_MAX_BYTES:
                    raw = candidate
                else:
                    _log.warning("Banner cache %s out of size bounds", cid)
            except OSError as exc:
                _log.warning("Banner cache %s unreadable (%s)", cid, type(exc).__name__)

        if raw is None:
            if previous:
                built[cid] = previous
            continue

        src_hash = _digest(raw)
        if (
            previous
            and previous.get("alias") == alias
            and previous.get("src_hash") == src_hash
            and previous.get("max_w") == _BANNER_MAX_WIDTH
            and previous.get("quality") == _BANNER_QUALITY
        ):
            built[cid] = previous
            continue

        try:
            webp = _encode_banner(raw)
        except (OSError, ValueError) as exc:
            _log.warning("Banner %s encode failed (%s)", cid, type(exc).__name__)
            if previous:
                built[cid] = previous
            continue

        digest = _digest(webp)
        filename = out / f"{cid}.{digest}.webp"
        if not _is_within(filename, out):
            continue
        if not filename.is_file() or filename.read_bytes() != webp:
            write_bytes_atomic(filename, webp)
        # Retain old content-addressed files for HTML still in edge/browser caches.
        built[cid] = {
            "alias": alias,
            "src_hash": src_hash,
            "max_w": _BANNER_MAX_WIDTH,
            "quality": _BANNER_QUALITY,
            "hash": digest,
        }

    ordered_built = dict(sorted(built.items(), key=lambda kv: int(kv[0])))
    if ordered_built != entries and (ordered_built or manifest.exists()):
        write_json_atomic(manifest, ordered_built)
    return {
        cid: f"/{_BANNER_PREFIX}/{cid}.{entry['hash']}.webp"
        for cid, entry in ordered_built.items()
    }


def _build_spells(ddv: str, docs: Path, *, allow_network: bool) -> dict[str, str]:
    if not isinstance(ddv, str) or not _VERSION_RE.fullmatch(ddv):
        return {}

    out = docs / _SPELL_PREFIX
    manifest = out / "manifest.json"
    entries = _load_manifest(manifest, "spell icon")
    deadline = time.monotonic() + _SPELL_DEADLINE_SECONDS

    def fetch_one(client: httpx.Client | None, key: str) -> tuple[str, dict[str, str]] | None:
        if key not in _SPELL_KEYS:
            return None
        previous = entries.get(key, {})
        old_hash = previous.get("hash")
        if (
            isinstance(old_hash, str)
            and _verify_cached_file(out, f"{key}.{old_hash}.png", old_hash)
        ):
            if previous.get("version") == ddv:
                return key, {"version": ddv, "hash": old_hash}
            previous = {"version": str(previous.get("version", "")), "hash": old_hash}
        else:
            previous = {}

        image: bytes | None = None
        if client is not None and time.monotonic() < deadline:
            url = _SPELL_URL.format(version=ddv, key=key)
            try:
                image = _validate_png(_download(client, url, deadline))
            except (OSError, ValueError, httpx.HTTPError) as exc:
                _log.warning("Spell icon %s unavailable (%s)", key, type(exc).__name__)

        if image is None:
            return (key, previous) if previous else None

        digest = _digest(image)
        filename = out / f"{key}.{digest}.png"
        if not _is_within(filename, out):
            return (key, previous) if previous else None
        if not filename.is_file() or filename.read_bytes() != image:
            write_bytes_atomic(filename, image)
        # Retain old content-addressed files for HTML still in edge/browser caches.
        return key, {"version": ddv, "hash": digest}

    if allow_network:
        with (
            httpx.Client(timeout=5, follow_redirects=False) as client,
            ThreadPoolExecutor(_SPELL_MAX_WORKERS) as pool,
        ):
            built = dict(filter(None, pool.map(lambda k: fetch_one(client, k), _SPELL_KEYS)))
    else:
        built = dict(filter(None, (fetch_one(None, k) for k in _SPELL_KEYS)))

    ordered_built = dict(sorted(built.items()))
    if allow_network and ordered_built != entries and (ordered_built or manifest.exists()):
        write_json_atomic(manifest, ordered_built)
    return {
        key: f"/{_SPELL_PREFIX}/{key}.{entry['hash']}.png"
        for key, entry in ordered_built.items()
    }


def build_detail_art(
    champs: dict[str, Any],
    ddv: str,
    docs: Path,
    *,
    allow_network: bool = True,
) -> tuple[dict[str, str], dict[str, str]]:
    """Build same-origin champion banners from local cache and DDragon spell icons.

    Banners never hit the network; they are proportionally resized from
    ``champion_og.ASSET_CACHE`` centered splashes (max width 896, WebP q80).
    Spell icons are limited to the 8 ARAM/Mayhem summoner spells and fetched
    once per valid ``d.d.d`` ``ddv`` with bounded download and PNG verification.
    """
    docs_path = Path(docs)
    banners = _build_banners(champs, docs_path) if isinstance(champs, dict) else {}
    spells = _build_spells(ddv, docs_path, allow_network=allow_network)
    return banners, spells
