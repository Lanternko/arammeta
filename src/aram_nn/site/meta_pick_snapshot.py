"""Mirror the public scoring input, independently of the publisher's checkout."""
from __future__ import annotations

import asyncio
import logging
import math
import re
import time
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

from .artifact_io import write_bytes_atomic
from .meta_pick import SnapshotUnavailable, parse_snapshot, snapshot_patch, snapshot_score_version

_LOG = logging.getLogger("uvicorn.error")
_URL = "https://arammeta.com/api/tier-list.json"
_MAX_BYTES = 8 * 1024 * 1024
_INTERVAL = 60


def _validate(raw: bytes) -> dict:
    snapshot = parse_snapshot(raw)
    champs = snapshot["champs"]
    score = snapshot.get("team_score")
    config = snapshot.get("recommendation_composition")
    if (not re.fullmatch(r"\d+\.\d+", snapshot_patch(snapshot))
            or not re.fullmatch(r"\d{8}-[a-f0-9]{12}", str(snapshot.get("detailVersion", "")))
            or not isinstance(score, dict) or not isinstance(config, dict)
            or not isinstance(config.get("tables"), dict) or not config["tables"]
            or not isinstance(config.get("table_weights"), dict)
            or not isinstance(config.get("lack_thresholds"), dict)
            or len(champs) < 10):
        raise SnapshotUnavailable()
    # On a new patch the builder can deliberately publish an empty team_score
    # and use the additive model. Never accept a partially trained v2 snapshot.
    if score and (score.get("kind") != "logit_v2" or score.get("trained_patch") != snapshot_patch(snapshot)
                  or not isinstance(score.get("score_version"), str) or not score["score_version"]
                  or not all(math.isfinite(float(score[k])) for k in (
                      "pair_logit_weight", "composition_logit_weight", "pair_prior_games"))):
        raise SnapshotUnavailable()
    for table in [config["table_weights"], config["lack_thresholds"], *config["tables"].values()]:
        if not isinstance(table, dict) or not all(math.isfinite(float(v)) for v in table.values()):
            raise SnapshotUnavailable()
    for cid, champ in champs.items():
        if (not cid.isdigit() or not isinstance(champ, dict)
                or not 0 <= float(champ["wr"]) <= 1
                or not isinstance(champ.get("comp"), dict)
                or not all(math.isfinite(float(v)) for v in champ["comp"].values())
                or not isinstance(champ.get("pairs"), list)
                or any(not isinstance(pair, dict) or not str(pair.get("id")).isdigit()
                       or not math.isfinite(float(pair["lift"]))
                       for pair in champ["pairs"])):
            raise SnapshotUnavailable()
    return snapshot


def _install(path: Path, raw: bytes, *, check_order: bool, older_response: bool = False) -> None:
    snapshot = _validate(raw)
    if path.is_file() and path.stat().st_size == len(raw) and path.read_bytes() == raw:
        # Different Pages deployments/edges can stamp identical scoring data
        # differently. This revalidates the file without replacing it.
        return
    if older_response:
        _LOG.warning("Meta Pick ignored older Pages response with different content")
        raise SnapshotUnavailable()
    if check_order and path.is_file():
        try:
            current = _validate(path.read_bytes())
        except (SnapshotUnavailable, KeyError, ValueError, TypeError):
            current = None
        if current:
            def order(item: dict) -> tuple:
                return (tuple(map(int, snapshot_patch(item).split("."))), item["detailVersion"][:8],
                        int(item["team_score"].get("trained_games", 0)))
            if order(snapshot) < order(current):
                raise SnapshotUnavailable()
    write_bytes_atomic(path, raw)
    _LOG.info("Meta Pick snapshot activated %s %s", snapshot["detailVersion"], snapshot_score_version(snapshot))


class SnapshotMirror:
    """One bounded, conditional fetch per interval. Requests only read local files."""

    def __init__(self, path: Path):
        self.path = path
        self.last_ok: float | None = None
        self._etag = ""
        self._modified = 0.0
        self._identity: tuple[int, int] | None = None

    def _file_id(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return stat.st_mtime_ns, stat.st_size

    @property
    def ready(self) -> bool:
        return (self.last_ok is not None and time.monotonic() - self.last_ok < 3 * _INTERVAL
                and self._identity is not None and self._identity == self._file_id())

    async def refresh(self, client: httpx.AsyncClient) -> None:
        headers = {"Cache-Control": "no-cache", "Accept-Encoding": "identity"}
        if self._etag and self._identity is not None and self._identity == self._file_id():
            headers["If-None-Match"] = self._etag
        # The stable Pages URL can have a ten-minute edge lifetime. Revalidate a
        # fresh key while keeping If-None-Match for the overwhelmingly common 304.
        async with client.stream("GET", _URL, params={"sync": int(time.time()) // _INTERVAL},
                                 headers=headers) as response:
            if response.status_code == 304 and "If-None-Match" in headers:
                self.last_ok = time.monotonic()
                return
            response.raise_for_status()
            stamp = response.headers.get("Last-Modified")
            modified = parsedate_to_datetime(stamp).timestamp() if stamp else None
            if response.status_code != 200:
                raise SnapshotUnavailable()
            data = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                if len(data) + len(chunk) > _MAX_BYTES:
                    raise SnapshotUnavailable()
                data.extend(chunk)
        await asyncio.to_thread(
            _install, self.path, bytes(data), check_order=not self._modified or not modified,
            older_response=modified is not None and modified < self._modified,
        )
        if modified is not None:
            self._modified = max(self._modified, modified)
        self._identity = self._file_id()
        self._etag = response.headers.get("etag", "")
        self.last_ok = time.monotonic()

    async def run(self) -> None:
        async with httpx.AsyncClient(timeout=8, follow_redirects=False) as client:
            retry_delay = 15
            while True:
                started = time.monotonic()
                try:
                    async with asyncio.timeout(20):
                        await self.refresh(client)
                except Exception as exc:
                    # Keep serving the previous verified file. Never log the body.
                    _LOG.warning("Meta Pick refresh failed (%s), retaining snapshot", type(exc).__name__)
                    await asyncio.sleep(retry_delay)
                    retry_delay = min(_INTERVAL, retry_delay * 2)
                else:
                    retry_delay = 15
                    await asyncio.sleep(max(1, _INTERVAL - (time.monotonic() - started)))
