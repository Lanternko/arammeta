from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .artifact_io import write_bytes_atomic

_SOURCE_NAME = "augment-stats.json"
_SHARDS_DIR_NAME = "by-augment"


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON constant {token!r} is not allowed")


def _validate_aug_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Invalid augment id: {value!r}")
    return value


def _invert_augment_stats(raw: Any) -> dict[int, dict[str, dict[str, list[dict[str, Any]]]]]:
    if not isinstance(raw, dict):
        raise ValueError("augment-stats.json top-level value must be an object")
    inverted: dict[int, dict[str, dict[str, list[dict[str, Any]]]]] = {}
    for cid, buckets in raw.items():
        if not isinstance(cid, str) or not isinstance(buckets, dict):
            raise ValueError(f"Invalid champion bucket for {cid!r}")
        for rarity, rows in buckets.items():
            if not isinstance(rarity, str) or not isinstance(rows, list):
                raise ValueError(f"Invalid rarity bucket {rarity!r} for champion {cid!r}")
            for row in rows:
                if not isinstance(row, dict) or "id" not in row:
                    raise ValueError(f"Invalid augment row for champion {cid!r} rarity {rarity!r}")
                aug_id = _validate_aug_id(row["id"])
                champ_map = inverted.setdefault(aug_id, {})
                rarity_map = champ_map.setdefault(cid, {})
                rarity_map.setdefault(rarity, []).append(row)
    return inverted


def write_augment_shards(champions_dir: Path, detail_version: str) -> list[Path]:
    """Build inverted per-augment shards under ``champions_dir/by-augment/``.

    Reads ``champions_dir/augment-stats.json`` and writes one JSON shard per
    augment ID containing ``detailVersion``, ``id``, and ``champs`` (mapping
    ``championId -> rarity -> [raw rows]`` in original order and precision).

    Returns all shard paths in sorted augment-ID order. Unchanged shards are
    not rewritten, and existing extra files are never deleted.
    """
    if not isinstance(detail_version, str) or not detail_version.strip():
        raise ValueError("detail_version must be a non-empty string")

    base_dir = Path(champions_dir)
    if not base_dir.is_dir():
        raise ValueError(f"champions_dir does not exist or is not a directory: {base_dir}")

    base_root = base_dir.resolve()
    source_path = (base_dir / _SOURCE_NAME).resolve()
    if source_path.parent != base_root or not source_path.is_file():
        raise ValueError(f"Invalid source file path: {source_path}")

    out_dir = base_dir / _SHARDS_DIR_NAME
    out_root = out_dir.resolve()
    if out_root != base_root / _SHARDS_DIR_NAME:
        raise ValueError(f"Invalid shard output directory: {out_dir}")

    raw_text = source_path.read_text(encoding="utf-8")
    raw = json.loads(raw_text, parse_constant=_reject_json_constant)
    inverted = _invert_augment_stats(raw)

    paths: list[Path] = []
    for aug_id in sorted(inverted):
        filename = f"{aug_id}.json"
        target = (out_dir / filename).resolve()
        if target.parent != out_root or target.name != filename:
            raise ValueError(f"Invalid shard path for augment id {aug_id!r}")
        if target.exists() and not target.is_file():
            raise ValueError(f"Shard target exists and is not a file: {target}")

        payload = {
            "detailVersion": detail_version,
            "id": aug_id,
            "champs": inverted[aug_id],
        }
        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")

        if not (target.is_file() and target.read_bytes() == encoded):
            write_bytes_atomic(target, encoded)
        paths.append(target)

    return paths
