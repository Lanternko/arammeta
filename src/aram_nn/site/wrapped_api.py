"""FastAPI service that computes per-player Wrapped JSON on demand."""

from __future__ import annotations

import asyncio
import glob
import io
import json
import logging
import math
import multiprocessing
import os
import re
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from multiprocessing.connection import Connection, wait
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from aram_nn.lcu import player_wrapped as pw
from aram_nn.lcu.riot_id_index import RiotIdIndex, RiotIdIndexUnavailable

from .access_log import private_access_log
from .meta_pick import InProcessRateLimiter, client_key_from_request
from .wrapped_cards import (
    DEFAULT_STYLE,
    METAL_KEYS,
    STYLES,
    WrappedNotEnoughGames,
    build_wrapped_payload,
    class_icon_masks,
    extract_card_css,
)

DEFAULT_WRAPPED_RATE_LIMIT_PER_HOUR = 60
DEFAULT_MAX_CONCURRENT_COMPUTES = 10
DEFAULT_MAX_QUEUE_SIZE = 30
DEFAULT_QUEUE_TIMEOUT_SEC = 45.0
DEFAULT_COMPUTE_TIMEOUT_SEC = 45.0
DEFAULT_BUSY_COOLDOWN_SEC = 30.0
DEFAULT_UNAVAILABLE_RETRY_AFTER_SEC = 5
DEFAULT_READY_DB_TIMEOUT_SEC = 1.0
DEFAULT_READY_TIMEOUT_SEC = 2.0
RESULT_CACHE_TTL_SEC = 24 * 3600
# Bump when payload semantics change so cached cards are not served stale.
# v2: profile badge follows the classes-card verdict (pick_role_verdict).
# v4: champion icons switch from loading-screen tiles to the DDragon square.
# v5: omit Poro-Snax / biscuit consumables (2052, 2010) from review-card items.
# v10: badge step-down (85/75/70), 英雄海, 朋友王/出生入死/獨行俠, and <champ>大師 fallback.
# v15: prevent flex-shrink truncation of featured augment capsule names on PNG export.
RESULT_CACHE_VERSION = 15
NEGATIVE_CACHE_TTL_SEC = 600.0
_DD_ALLOWED_RE = re.compile(
    r"^(?:img/champion/(?:tiles|splash)/[A-Za-z0-9_]+\.jpg|[0-9.]+/img/(?:champion|champion-icon|item)/[A-Za-z0-9_]+\.png)$"
)
# `{ddv}/img/champion-icon/{alias}.png` is not a DDragon path: it is the DDragon
# champion square with its baked dark rim cropped off (the site hides the same
# rim by zooming icons to 114%) and upscaled for the 210px profile avatar.
_DD_ICON_RE = re.compile(r"^([0-9.]+)/img/champion-icon/([A-Za-z0-9_]+)\.png$")
DD_ICON_INSET = 0.0614  # 1 - 1/1.14 split over both sides: matches the site's zoom
DD_ICON_SIZE = 240


def _crop_champion_icon(data: bytes) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGB")
        w, h = im.size
        dx, dy = round(w * DD_ICON_INSET), round(h * DD_ICON_INSET)
        im = im.crop((dx, dy, w - dx, h - dy)).resize((DD_ICON_SIZE, DD_ICON_SIZE), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, format="PNG", optimize=True)
        return out.getvalue()


def default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def default_data_root(repo_root: Path) -> Path:
    """Resolve primary checkout when running inside a git worktree."""
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True,
            text=True,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()
        if out:
            return Path(out).parent
    except Exception:
        pass
    return repo_root


def _env_int(name: str, default: int, *, minimum: int = 0) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def _env_float(name: str, default: float, *, minimum: float = 0.1) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, value) if math.isfinite(value) else default


def wrapped_rate_limit_per_hour() -> int:
    return _env_int("ARAM_WRAPPED_RATE_LIMIT_PER_HOUR", DEFAULT_WRAPPED_RATE_LIMIT_PER_HOUR, minimum=0)


_LOG = logging.getLogger("uvicorn.error")


class WrappedBusyError(RuntimeError):
    """Raised when queueing or generation exceeds the service's limits."""


class WrappedUnavailableError(RuntimeError):
    """Raised when SQLite storage, index, or the worker pool is temporarily unavailable."""

    def __init__(
        self,
        message: str = "目前查詢服務暫時無法使用，請稍後再試",
        *,
        retry_after: int = DEFAULT_UNAVAILABLE_RETRY_AFTER_SEC,
    ) -> None:
        super().__init__(message)
        self.retry_after = max(1, int(retry_after))


def _connect_readonly_bounded(db_path: Path, timeout_sec: float) -> sqlite3.Connection:
    timeout = max(0.1, float(timeout_sec))
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=timeout)
    try:
        con.execute("PRAGMA query_only = ON")
        con.execute(f"PRAGMA busy_timeout = {max(1, int(timeout * 1000))}")
    except Exception:
        con.close()
        raise
    return con


def _normalize_query(raw: str) -> str:
    cleaned = pw._clean_riot_id(raw)
    if not cleaned:
        raise ValueError("empty riot id")
    if "#" not in cleaned or cleaned.endswith("#"):
        base = cleaned.rstrip("#").strip()
        if not base:
            raise ValueError("empty riot id")
        return f"{base}#tw2"
    return cleaned


# Public images, cached for a year: always send ACAO.  If the browser first caches a
# copy without it (an <img> loaded without crossorigin), the card saver's CORS
# request reuses that copy and is blocked.
IMMUTABLE_PUBLIC_HEADERS = {
    "Cache-Control": "public, max-age=31536000, immutable",
    "Access-Control-Allow-Origin": "*",
}


class WrappedService:
    """In-memory index, disk/memory caching, and singleflight builder for Wrapped."""

    def __init__(
        self,
        *,
        repo_root: Path | None = None,
        data_root: Path | None = None,
        db_path: Path | None = None,
        cache_dir: Path | None = None,
        result_ttl_sec: float = RESULT_CACHE_TTL_SEC,
        negative_ttl_sec: float = NEGATIVE_CACHE_TTL_SEC,
        allow_db_scan: bool = False,
        riot_id_index: RiotIdIndex | None = None,
        max_concurrent_computes: int | None = None,
        max_queue_size: int | None = None,
        queue_timeout_sec: float | None = None,
        compute_timeout_sec: float | None = None,
        processes: int | None = None,
        busy_cooldown_sec: float | None = None,
    ) -> None:
        self.repo_root = (repo_root or default_repo_root()).resolve()
        self.data_root = (data_root or default_data_root(self.repo_root)).resolve()
        env_db = os.environ.get("ARAM_WRAPPED_DB", "").strip()
        self.db_path = Path(db_path or env_db or (self.data_root / "data" / "lcu" / "games.db"))
        self.cache_dir = Path(cache_dir or (self.data_root / "data" / "cache"))
        self.result_ttl_sec = result_ttl_sec
        self.negative_ttl_sec = negative_ttl_sec
        self.allow_db_scan = allow_db_scan
        self.riot_id_index = riot_id_index
        self.max_concurrent_computes = (
            max(1, max_concurrent_computes)
            if max_concurrent_computes is not None
            else _env_int("ARAM_WRAPPED_MAX_CONCURRENT", DEFAULT_MAX_CONCURRENT_COMPUTES, minimum=1)
        )
        self.max_queue_size = (
            max(0, max_queue_size)
            if max_queue_size is not None
            else _env_int("ARAM_WRAPPED_MAX_QUEUE", DEFAULT_MAX_QUEUE_SIZE, minimum=0)
        )
        self.queue_timeout_sec = (
            max(0.05, float(queue_timeout_sec))
            if queue_timeout_sec is not None
            else _env_float("ARAM_WRAPPED_QUEUE_TIMEOUT_SEC", DEFAULT_QUEUE_TIMEOUT_SEC, minimum=0.1)
        )
        self.compute_timeout_sec = (
            max(0.05, float(compute_timeout_sec))
            if compute_timeout_sec is not None
            else _env_float("ARAM_WRAPPED_COMPUTE_TIMEOUT_SEC", DEFAULT_COMPUTE_TIMEOUT_SEC, minimum=0.1)
        )
        self.busy_cooldown_sec = (
            max(0.0, float(busy_cooldown_sec))
            if busy_cooldown_sec is not None
            else _env_float("ARAM_WRAPPED_BUSY_COOLDOWN_SEC", DEFAULT_BUSY_COOLDOWN_SEC, minimum=0.0)
        )

        # Card building is pure-Python JSON work: threads share one core (GIL), so
        # under load the queue fills while the machine idles.  processes > 0 runs
        # each compute in a worker process with its own copy of the references.
        self.processes = (
            max(0, processes) if processes is not None else _env_int("ARAM_WRAPPED_PROCESSES", 0, minimum=0)
        )
        if self.processes:
            self.max_concurrent_computes = min(self.max_concurrent_computes, self.processes)
        self._idle_workers: list[_ComputeWorker] = []
        self._closed = False
        self._worker_io = (
            ThreadPoolExecutor(self.max_concurrent_computes, thread_name_prefix="wrapped-worker-io")
            if self.processes else None
        )

        self._lock = threading.Lock()
        self._id_index: dict[str, tuple[str, str]] = {}
        self._has_parquet_index = False
        self._neg_cache: dict[str, float] = {}
        self._busy_until: dict[str, float] = {}
        self._mem_results: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}
        self._flight_lock = asyncio.Lock()
        self._in_flight: dict[tuple[str, str], asyncio.Future[dict[str, Any]]] = {}
        self._compute_sem: asyncio.Semaphore | None = None
        self._active_computes = 0
        self._waiting_computes = 0
        self._dd_lock = asyncio.Lock()
        self._dd_flight: dict[str, asyncio.Future[bytes]] = {}

        self.names: dict[str, Any] = {"augs": {}, "champs": {}, "ddv": ""}
        self.hist: dict[int, int] | None = None
        self.role_ref: dict[str, Any] = {"dist": {}, "metrics": {}, "rating": None, "champ": {}, "badges": None}
        self.pool_ref: dict[str, Any] | None = None
        self.everyone_blue: float | None = None
        self.class_wr: dict[str, float] = {}
        self.masks: dict[str, str] = {}
        self.patch_len: dict[str, float] = {}
        self._refs_loaded = False

    def load_references(self, *, with_ids: bool = True) -> None:
        """Load static caches, champion/augment names, and the parquet Riot ID index."""
        tier_path = self.repo_root / "docs" / "api" / "tier-list.json"
        if tier_path.exists():
            current = json.loads(tier_path.read_text(encoding="utf-8"))
        else:
            current = {"augs": {}, "champs": {}, "ddv": ""}

        names_cache = self.cache_dir / "player_wrapped_names.json"
        if names_cache.exists():
            names = json.loads(names_cache.read_text(encoding="utf-8"))
        else:
            names = {"augs": {}}
        augs = dict(names.get("augs") or {})
        for k, v in (current.get("augs") or {}).items():
            augs[k] = {"name": v.get("name_zh") or v.get("name"), "icon": v.get("icon"), "rarity": v.get("rarity")}
        for k, key in METAL_KEYS.items():
            a = augs.get(k)
            if a and a.get("name") and not a["name"].endswith(key):
                augs[k] = {**a, "name": f'{a["name"]} {key}'}
        champ_aug_wr: dict[str, dict[str, float]] = {}
        aug_stats_path = self.repo_root / "docs" / "api" / "champions" / "augment-stats.json"
        if aug_stats_path.exists():
            try:
                raw_as = json.loads(aug_stats_path.read_text(encoding="utf-8"))
                for cid, buckets in (raw_as.get("champs") or raw_as).items():
                    if not isinstance(buckets, dict):
                        continue
                    wr_map: dict[str, float] = {}
                    for rows in buckets.values():
                        if not isinstance(rows, list):
                            continue
                        for row in rows:
                            if isinstance(row, dict) and row.get("id") is not None and row.get("wr") is not None:
                                wr_map[str(row["id"])] = float(row["wr"])
                    if wr_map:
                        champ_aug_wr[str(cid)] = wr_map
            except Exception:
                pass
        self.names = {
            "augs": augs,
            "champs": current.get("champs") or {},
            "ddv": current.get("ddv") or "",
            "champ_aug_wr": champ_aug_wr,
        }

        site_css = self.repo_root / "scripts" / "templates" / "site.css"
        if site_css.exists():
            self.masks = class_icon_masks(site_css)

        hist_path = self.cache_dir / "player_wrapped_games_hist.json"
        if hist_path.exists():
            data = json.loads(hist_path.read_text(encoding="utf-8"))
            self.hist = {int(k): v for k, v in (data.get("hist") or {}).items()}

        role_path = self.cache_dir / "player_wrapped_role_dist.json"
        if role_path.exists():
            self.role_ref = json.loads(role_path.read_text(encoding="utf-8"))
            self.class_wr = {
                t: m["win_rate"]
                for t, m in (self.role_ref.get("metrics") or {}).items()
                if "win_rate" in m
            }

        patch_len_path = self.cache_dir / "player_wrapped_patch_len.json"
        if patch_len_path.exists():
            self.patch_len = json.loads(patch_len_path.read_text(encoding="utf-8")).get("means") or {}

        pool_path = self.cache_dir / "player_wrapped_champ_pool.json"
        if pool_path.exists():
            self.pool_ref = json.loads(pool_path.read_text(encoding="utf-8"))

        blue_path = self.cache_dir / "player_wrapped_blue_wr.json"
        if blue_path.exists():
            self.everyone_blue = float(json.loads(blue_path.read_text(encoding="utf-8"))["blue_win_rate"])

        if with_ids:
            self._load_parquet_index()
        self._refs_loaded = True

    def _load_parquet_index(self) -> None:
        files = sorted(glob.glob(str(self.data_root / "data" / "ratings" / "players__q2400__*.parquet")))
        if not files:
            return
        import pyarrow.parquet as pq

        t = pq.read_table(files[-1], columns=["puuid", "game_name", "tag_line"])
        idx: dict[str, tuple[str, str]] = {}
        for puuid, gname, tag in zip(
            t["puuid"].to_pylist(),
            t["game_name"].to_pylist(),
            t["tag_line"].to_pylist(),
        ):
            if puuid and gname and tag:
                rid = f"{gname}#{tag}"
                idx[pw._norm_riot_id(rid)] = (str(puuid), rid)
        with self._lock:
            self._id_index.update(idx)
            self._has_parquet_index = bool(idx)

    def ensure_loaded(self) -> None:
        if not self._refs_loaded:
            self.load_references()

    def _resolve_sync(self, query: str) -> pw.Resolved:
        self.ensure_loaded()
        normalized_query = _normalize_query(query)
        norm_key = pw._norm_riot_id(normalized_query)

        # Check the live index before any cached miss. A name newly indexed
        # after a rename can resolve immediately, including an exact retry.
        if self.riot_id_index is not None:
            try:
                if isinstance(self.riot_id_index, RiotIdIndex):
                    resolved = self.riot_id_index.lookup(normalized_query, raise_on_error=True)
                else:
                    resolved = self.riot_id_index.lookup(normalized_query)
            except (RiotIdIndexUnavailable, sqlite3.Error, OSError) as exc:
                _LOG.warning("wrapped_index unavailable cause=%s", type(exc.__cause__ or exc).__name__)
                raise WrappedUnavailableError("目前資料索引暫時忙碌，請稍後再試") from exc
            if resolved is not None:
                return resolved

        with self._lock:
            neg_ts = self._neg_cache.get(norm_key)
            if neg_ts is not None and (time.monotonic() - neg_ts) < self.negative_ttl_sec:
                raise pw.PlayerNotFound(normalized_query)
            hit = self._id_index.get(norm_key)
            if hit:
                return pw.Resolved(hit[0], hit[1], "memory-index")

        if self.riot_id_index is not None:
            # The index walks newest games first, so a recent-games scan adds nothing
            # (and costs ~30 s of games.db reads per miss).
            scan = False
        else:
            scan = not self._has_parquet_index or self.allow_db_scan
        if not scan:
            with self._lock:
                self._neg_cache[norm_key] = time.monotonic()
            raise pw.PlayerNotFound(normalized_query)

        con: sqlite3.Connection | None = None
        try:
            con = pw.connect_readonly(self.db_path)
            resolved = pw.resolve_riot_id(con, normalized_query, players_glob=None)
        except pw.PlayerNotFound:
            with self._lock:
                self._neg_cache[norm_key] = time.monotonic()
            raise
        except (sqlite3.Error, OSError) as exc:
            raise WrappedUnavailableError("目前資料庫暫時忙碌，請稍後再試") from exc
        finally:
            if con is not None:
                con.close()

        with self._lock:
            self._id_index[norm_key] = (resolved.puuid, resolved.riot_id)
            self._neg_cache.pop(norm_key, None)
        return resolved

    def busy_cooldown_remaining(self, client_key: str) -> int:
        if self.busy_cooldown_sec <= 0:
            return 0
        now = time.monotonic()
        with self._lock:
            until = self._busy_until.get(client_key)
            if until is None:
                return 0
            if until <= now:
                self._busy_until.pop(client_key, None)
                return 0
            if len(self._busy_until) > 4096:
                self._busy_until = {k: v for k, v in self._busy_until.items() if v > now}
            return max(1, math.ceil(until - now))

    def mark_busy_cooldown(self, client_key: str) -> int:
        if self.busy_cooldown_sec <= 0:
            return 0
        now = time.monotonic()
        with self._lock:
            self._busy_until[client_key] = now + self.busy_cooldown_sec
            if len(self._busy_until) > 4096:
                self._busy_until = {k: v for k, v in self._busy_until.items() if v > now}
        return max(1, math.ceil(self.busy_cooldown_sec))

    def _result_disk_path(self, puuid: str, style: str) -> Path:
        safe_puuid = re.sub(r"[^A-Za-z0-9_-]", "_", puuid)
        safe_style = re.sub(r"[^A-Za-z0-9_-]", "_", style)
        return self.cache_dir / "wrapped_results" / f"{safe_puuid}_{safe_style}_v{RESULT_CACHE_VERSION}.json"

    def _get_cached_result(self, puuid: str, style: str) -> dict[str, Any] | None:
        key = (puuid, style)
        now = time.monotonic()
        with self._lock:
            item = self._mem_results.get(key)
            if item and (now - item[0]) < self.result_ttl_sec:
                return item[1]
        disk_path = self._result_disk_path(puuid, style)
        try:
            if (time.time() - disk_path.stat().st_mtime) < self.result_ttl_sec:
                payload = json.loads(disk_path.read_text(encoding="utf-8"))
                with self._lock:
                    self._mem_results[key] = (now, payload)
                return payload
        except (OSError, ValueError):
            pass
        return None

    def _compute_and_cache_sync(self, resolved: pw.Resolved, style: str) -> dict[str, Any]:
        con = pw.connect_readonly(self.db_path)
        try:
            stats = pw.compute_wrapped(
                con,
                resolved,
                champ_meta=self.names["champs"],
                rating=self.role_ref.get("rating"),
                patch_len=self.patch_len,
            )
        finally:
            con.close()

        percentile = pw.percentile_from_hist(self.hist, stats.games) if self.hist else None
        ddv = self.names.get("ddv") or ""

        def tile_url(alias: str) -> str:
            # The site's champion icon (DDragon square), same art as the tier list.
            # Loading-screen tiles only when the DDragon version is unknown.
            if ddv:
                return f"/api/wrapped/dd/{ddv}/img/champion-icon/{alias}.png"
            return f"/api/wrapped/dd/img/champion/tiles/{alias}_0.jpg"

        def splash_url(alias: str) -> str:
            return f"/api/wrapped/dd/img/champion/splash/{alias}_0.jpg"

        def item_url(iid: str) -> str | None:
            if not ddv:
                return None
            # Keep full ID first (e.g. 226668 Ultra Hydra only exists as 6-digit PNG);
            # get_ddragon_asset falls back to the last 4 digits on 404 for Mayhem variants.
            return f"/api/wrapped/dd/{ddv}/img/item/{iid}.png"

        def aug_url(icon_rel: str) -> str:
            return f"/assets/docs/{icon_rel.lstrip('/')}"

        payload = build_wrapped_payload(
            stats,
            self.names,
            percentile,
            style=style,
            champ_ref=self.role_ref.get("champ"),
            pool_ref=self.pool_ref,
            everyone_blue=self.everyone_blue,
            badge_ref=self.role_ref.get("badges"),
            class_wr=self.class_wr,
            masks=self.masks,
            tile_url=tile_url,
            splash_url=splash_url,
            item_url=item_url,
            aug_url=aug_url,
            emblem_url="/assets/emblem.png",
        )

        disk_path = self._result_disk_path(resolved.puuid, style)
        try:
            disk_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = disk_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, disk_path)
        except OSError:
            pass
        with self._lock:
            self._mem_results[(resolved.puuid, style)] = (time.monotonic(), payload)
        return payload

    def _check_db_ready(self, timeout_sec: float) -> dict[str, Any]:
        if not self.db_path.is_file():
            return {"ok": False, "reason": "missing"}
        con: sqlite3.Connection | None = None
        try:
            con = _connect_readonly_bounded(self.db_path, timeout_sec)
            row = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='games' LIMIT 1"
            ).fetchone()
            if row is None:
                return {"ok": False, "reason": "schema_missing"}
            return {"ok": True}
        except (sqlite3.Error, OSError):
            return {"ok": False, "reason": "unavailable"}
        finally:
            if con is not None:
                con.close()

    def _check_index_ready(self, timeout_sec: float) -> dict[str, Any]:
        idx = self.riot_id_index
        if idx is not None:
            if hasattr(idx, "check_ready"):
                return idx.check_ready(timeout_sec=timeout_sec)
            return {"ok": True, "mode": "custom"}
        with self._lock:
            has_parquet = self._has_parquet_index
        return {"ok": True, "mode": "memory-index" if has_parquet else "db-fallback"}

    def _check_pool_ready(self) -> dict[str, Any]:
        if self._worker_io is None:
            return {"ok": True, "mode": "thread"}
        # Worker processes are started on demand. An idle worker may die while
        # waiting for a request. Never start expensive workers just to probe.
        dead = sum(not worker.alive for worker in tuple(self._idle_workers))
        return {"ok": not self._closed, "mode": "process", "dead_idle": dead}

    def check_ready(self, *, timeout_sec: float = DEFAULT_READY_DB_TIMEOUT_SEC) -> dict[str, Any]:
        """Bounded, PII-free readiness check for data source, index, and worker pool."""
        deadline = time.monotonic() + max(0.1, float(timeout_sec))
        db = self._check_db_ready(max(0.1, deadline - time.monotonic()))
        index = self._check_index_ready(max(0.1, deadline - time.monotonic()))
        pool = self._check_pool_ready()
        ok = bool(db.get("ok") and index.get("ok") and pool.get("ok"))
        return {
            "ok": ok,
            "checks": {
                "db": db,
                "index": index,
                "pool": pool,
            },
        }

    async def _compute(self, resolved: pw.Resolved, style: str) -> dict[str, Any]:
        if self._worker_io is None:
            # The in-process mode is for local use. A running Python thread
            # cannot be stopped safely, so it keeps its slot until it returns.
            try:
                return await asyncio.to_thread(self._compute_and_cache_sync, resolved, style)
            except (sqlite3.Error, OSError) as exc:
                raise WrappedUnavailableError() from exc

        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.compute_timeout_sec
        try:
            for index in range(len(self._idle_workers) - 1, -1, -1):
                if not self._idle_workers[index].alive:
                    self._idle_workers.pop(index).close()
            worker = self._idle_workers.pop() if self._idle_workers else _ComputeWorker(
                self.repo_root, self.data_root, self.db_path, self.cache_dir,
            )
        except OSError as exc:
            raise WrappedBusyError("compute worker could not start") from exc

        reply = loop.run_in_executor(self._worker_io, worker.compute, resolved, style)
        try:
            async with asyncio.timeout_at(deadline):
                ok, payload = await asyncio.shield(reply)
        except (TimeoutError, OSError, EOFError, asyncio.CancelledError) as exc:
            # Keep the slot until the child is stopped and its reader has left
            # the pipe. Other workers and their active requests keep running.
            worker.kill()
            try:
                await asyncio.gather(reply, return_exceptions=True)
            finally:
                worker.close()
            if isinstance(exc, asyncio.CancelledError):
                raise
            reason = "compute timed out" if isinstance(exc, TimeoutError) else "compute worker disconnected"
            raise WrappedBusyError(reason) from exc
        else:
            self._idle_workers.append(worker)

        if not ok:
            if isinstance(payload, (sqlite3.Error, OSError)):
                raise WrappedUnavailableError() from payload
            raise payload
        with self._lock:
            self._mem_results[(resolved.puuid, style)] = (time.monotonic(), payload)
        return payload

    def shutdown(self) -> None:
        self._closed = True
        for worker in self._idle_workers:
            worker.kill()
        for worker in self._idle_workers:
            worker.close()
        self._idle_workers.clear()
        if self._worker_io is not None:
            self._worker_io.shutdown(wait=False, cancel_futures=True)

    async def get_player_payload(self, query: str, style: str = DEFAULT_STYLE) -> dict[str, Any]:
        if style not in STYLES:
            style = DEFAULT_STYLE
        resolved = await asyncio.to_thread(self._resolve_sync, query)
        cached = self._get_cached_result(resolved.puuid, style)
        if cached is not None:
            return cached

        flight_key = (resolved.puuid, style)
        leader = False
        async with self._flight_lock:
            fut = self._in_flight.get(flight_key)
            if fut is None:
                fut = asyncio.get_running_loop().create_future()
                self._in_flight[flight_key] = fut
                leader = True
        if not leader:
            return await asyncio.shield(fut)

        try:
            if self._compute_sem is None:
                self._compute_sem = asyncio.Semaphore(self.max_concurrent_computes)
            queued_at = time.monotonic()
            if self._compute_sem.locked():
                if self._waiting_computes >= self.max_queue_size:
                    _LOG.info("wrapped_compute outcome=queue_full")
                    raise WrappedBusyError("compute queue is full")
                self._waiting_computes += 1
                try:
                    async with asyncio.timeout(self.queue_timeout_sec):
                        await self._compute_sem.acquire()
                except TimeoutError as exc:
                    _LOG.info("wrapped_compute outcome=queue_timeout")
                    raise WrappedBusyError("compute queue timed out") from exc
                finally:
                    self._waiting_computes -= 1
            else:
                await self._compute_sem.acquire()

            self._active_computes += 1
            started_at = time.monotonic()
            outcome = "error"
            try:
                result = await self._compute(resolved, style)
                outcome = "ok"
            except WrappedBusyError as exc:
                outcome = str(exc).replace(" ", "_")
                raise
            finally:
                _LOG.info(
                    "wrapped_compute outcome=%s queue_ms=%.0f compute_ms=%.0f",
                    outcome, (started_at - queued_at) * 1000, (time.monotonic() - started_at) * 1000,
                )
                self._active_computes -= 1
                self._compute_sem.release()
            if not fut.done():
                fut.set_result(result)
            return result
        except BaseException as exc:
            if not fut.done():
                fut.set_exception(exc)
            raise
        finally:
            async with self._flight_lock:
                if self._in_flight.get(flight_key) is fut:
                    self._in_flight.pop(flight_key, None)
            if fut.done() and not fut.cancelled():
                fut.exception()

    async def get_ddragon_asset(self, rel_path: str) -> bytes:
        if not _DD_ALLOWED_RE.match(rel_path):
            raise ValueError("invalid ddragon asset path")
        dest = (self.cache_dir / "wrapped_dd" / rel_path).resolve()
        dd_root = (self.cache_dir / "wrapped_dd").resolve()
        if dd_root not in dest.parents:
            raise ValueError("path outside cache root")
        if dest.is_file():
            return dest.read_bytes()

        leader = False
        async with self._dd_lock:
            fut = self._dd_flight.get(rel_path)
            if fut is None:
                fut = asyncio.get_running_loop().create_future()
                self._dd_flight[rel_path] = fut
                leader = True
        if not leader:
            return await asyncio.shield(fut)

        def _fetch() -> bytes:
            if dest.is_file():
                return dest.read_bytes()
            icon = _DD_ICON_RE.match(rel_path)
            upstream = f"{icon.group(1)}/img/champion/{icon.group(2)}.png" if icon else rel_path
            url = f"https://ddragon.leagueoflegends.com/cdn/{upstream}"
            req = urllib.request.Request(url, headers={"User-Agent": "arammeta-wrapped"})
            try:
                data = urllib.request.urlopen(req, timeout=20).read()
            except urllib.error.HTTPError as exc:
                m_item = re.match(r"^([^/]+/img/item/)(\d{5,})(\.png)$", upstream) if exc.code == 404 else None
                if not m_item:
                    raise
                fb_url = f"https://ddragon.leagueoflegends.com/cdn/{m_item.group(1)}{m_item.group(2)[-4:]}{m_item.group(3)}"
                fb_req = urllib.request.Request(fb_url, headers={"User-Agent": "arammeta-wrapped"})
                data = urllib.request.urlopen(fb_req, timeout=20).read()
            if icon:
                data = _crop_champion_icon(data)
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, dest)
            return data

        try:
            data = await asyncio.to_thread(_fetch)
            if not fut.done():
                fut.set_result(data)
            return data
        except BaseException as exc:
            if not fut.done():
                fut.set_exception(exc)
            raise
        finally:
            async with self._dd_lock:
                if self._dd_flight.get(rel_path) is fut:
                    self._dd_flight.pop(rel_path, None)


class _ComputeWorker:
    """A persistent child with at most one in-flight card generation."""

    def __init__(self, repo_root: Path, data_root: Path, db_path: Path, cache_dir: Path) -> None:
        ctx = multiprocessing.get_context("spawn")
        self._conn, child_conn = ctx.Pipe()
        self._process = ctx.Process(
            target=_worker_main, args=(child_conn, repo_root, data_root, db_path, cache_dir),
            name="wrapped-compute", daemon=True,
        )
        try:
            self._process.start()
        except BaseException:
            self._conn.close()
            raise
        finally:
            child_conn.close()

    def compute(self, resolved: pw.Resolved, style: str) -> tuple[bool, dict[str, Any] | Exception]:
        self._conn.send((resolved, style))
        return self._conn.recv()

    @property
    def alive(self) -> bool:
        try:
            return self._process.is_alive()
        except ValueError:
            return False

    def kill(self) -> None:
        try:
            self._process.kill()
        except ProcessLookupError:
            pass

    def close(self) -> None:
        self._conn.close()
        self._process.join()
        self._process.close()


def _worker_main(
    conn: Connection, repo_root: Path, data_root: Path, db_path: Path, cache_dir: Path,
) -> None:
    with conn:
        _exit_with_parent()
        if os.name == "nt":
            try:  # stay behind the crawler and the main API when every worker is busy
                import ctypes

                ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
            except (AttributeError, OSError):
                pass
        worker = WrappedService(
            repo_root=repo_root, data_root=data_root, db_path=db_path, cache_dir=cache_dir, processes=0,
        )
        worker.load_references(with_ids=False)
        while True:
            try:
                resolved, style = conn.recv()
            except EOFError:
                return
            try:
                result = worker._compute_and_cache_sync(resolved, style)
            except Exception as exc:
                conn.send((False, exc))
            else:
                worker._mem_results.clear()  # the parent keeps the in-memory cache
                conn.send((True, result))


def _exit_with_parent() -> None:
    """On Windows a killed API listener otherwise leaves its workers behind."""
    parent = multiprocessing.parent_process()
    if parent is None:
        return

    def watch() -> None:
        wait([parent.sentinel])
        os._exit(0)

    threading.Thread(target=watch, name="exit-with-parent", daemon=True).start()


def create_wrapped_app(
    service: WrappedService | None = None,
    *,
    rate_limit_per_hour: int | None = None,
) -> FastAPI:
    """Create the FastAPI app serving Wrapped JSON, assets, and frontend."""
    svc = service or WrappedService()
    limiter = InProcessRateLimiter(
        wrapped_rate_limit_per_hour() if rate_limit_per_hour is None else rate_limit_per_hour
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        svc.ensure_loaded()
        try:
            with private_access_log(_app):
                yield
        finally:
            svc.shutdown()

    app = FastAPI(title="ARAM Mayhem Wrapped API", version="0.1.0", lifespan=lifespan)

    cors_raw = os.environ.get("ARAM_SITE_CORS_ORIGINS", "").strip()
    if cors_raw:
        origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
        if origins:
            app.add_middleware(
                CORSMiddleware,
                allow_origins=origins,
                allow_methods=["GET", "OPTIONS"],
                allow_headers=["Content-Type"],
                expose_headers=["Retry-After"],
            )

    templates_dir = svc.repo_root / "scripts" / "templates"
    app_tpl = templates_dir / "wrapped_app.html"
    card_tpl = templates_dir / "player_wrapped.html"
    emblem_path = templates_dir / "wrapped_emblem.png"
    docs_allowed_roots = (
        (svc.repo_root / "docs" / "assets").resolve(),
        (svc.repo_root / "docs" / "img").resolve(),
    )

    def _render_app_html() -> str:
        css = extract_card_css(card_tpl)
        return app_tpl.read_text(encoding="utf-8").replace("{{CARD_CSS}}", css).replace("{{WRAPPED_API}}", "").replace("{{ANALYTICS}}", "")

    @app.get("/", response_class=HTMLResponse)
    @app.get("/index.html", response_class=HTMLResponse)
    def index_page() -> HTMLResponse:
        return HTMLResponse(_render_app_html(), headers={"Cache-Control": "no-cache"})

    @app.get("/og.png")
    def og_image() -> FileResponse:
        for cand in (
            svc.data_root / "outputs" / "player_wrapped_v20" / "og.png",
            svc.repo_root / "outputs" / "player_wrapped_v20" / "og.png",
            svc.cache_dir / "wrapped_og.png",
        ):
            if cand.is_file():
                return FileResponse(cand, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
        raise HTTPException(status_code=404, detail="og image not found")

    @app.get("/api/wrapped/health")
    def health() -> JSONResponse:
        """Cheap liveness probe for the watchdog: no DB query, never rate-limited."""
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    probe: asyncio.Task | None = None
    probe_started = 0.0

    @app.get("/api/wrapped/ready")
    async def ready() -> JSONResponse:
        """Bounded, PII-free readiness probe for data source, index, and worker pool."""
        nonlocal probe, probe_started
        now = time.monotonic()
        # Share a probe among callers, even if the HTTP wait times out before
        # an outstanding OS file operation completes.
        if probe is None or (probe.done() and now - probe_started >= 2):
            probe_started = now
            probe = asyncio.create_task(
                asyncio.to_thread(svc.check_ready, timeout_sec=DEFAULT_READY_DB_TIMEOUT_SEC)
            )
        try:
            report = await asyncio.wait_for(
                asyncio.shield(probe),
                timeout=DEFAULT_READY_TIMEOUT_SEC,
            )
        except TimeoutError:
            return JSONResponse(
                {"ok": False, "reason": "timeout"},
                status_code=503,
                headers={"Cache-Control": "no-store", "Retry-After": str(DEFAULT_UNAVAILABLE_RETRY_AFTER_SEC)},
            )
        if report.get("ok"):
            return JSONResponse(report, headers={"Cache-Control": "no-store"})
        return JSONResponse(
            report,
            status_code=503,
            headers={"Cache-Control": "no-store", "Retry-After": str(DEFAULT_UNAVAILABLE_RETRY_AFTER_SEC)},
        )

    @app.get("/api/wrapped/player")
    async def player_wrapped_endpoint(
        request: Request,
        q: str = Query(..., min_length=1, max_length=128),
        style: str = Query(DEFAULT_STYLE),
    ) -> JSONResponse:
        client_key = client_key_from_request(request)
        rem = svc.busy_cooldown_remaining(client_key)
        if rem > 0:
            return JSONResponse(
                {"detail": f"目前查詢人數較多，請 {rem} 秒後再試", "retry_after": rem},
                status_code=503,
                headers={"Retry-After": str(rem), "Cache-Control": "no-store"},
            )
        if not limiter.allow(client_key):
            raise HTTPException(status_code=429, detail="查詢次數過多，請稍後再試", headers={"Cache-Control": "no-store"})
        try:
            payload = await svc.get_player_payload(q, style=style)
        except WrappedBusyError:
            retry = svc.mark_busy_cooldown(client_key) or 5
            return JSONResponse(
                {"detail": f"目前查詢人數較多，請 {retry} 秒後再試", "retry_after": retry},
                status_code=503,
                headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
            )
        except WrappedUnavailableError as exc:
            retry = max(1, int(exc.retry_after))
            return JSONResponse(
                {"detail": f"目前查詢服務暫時無法使用，請 {retry} 秒後再試", "retry_after": retry},
                status_code=503,
                headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="請輸入正確的 Riot ID（例如 名字#tw2）",
                                headers={"Cache-Control": "no-store"}) from exc
        except (pw.PlayerNotFound, WrappedNotEnoughGames) as exc:
            raise HTTPException(status_code=404, detail="還沒有這位玩家的年度回顧",
                                headers={"Cache-Control": "no-store"}) from exc
        return JSONResponse(payload, headers={"Cache-Control": "private, no-store"})

    @app.get("/assets/emblem.png")
    def emblem_asset() -> FileResponse:
        if not emblem_path.is_file():
            raise HTTPException(status_code=404, detail="emblem not found")
        return FileResponse(
            emblem_path,
            media_type="image/png",
            headers=IMMUTABLE_PUBLIC_HEADERS,
        )

    @app.get("/assets/docs/{asset_path:path}")
    def docs_asset(asset_path: str) -> FileResponse:
        docs_root = (svc.repo_root / "docs").resolve()
        target = (docs_root / asset_path).resolve()
        if not any(root in target.parents for root in docs_allowed_roots) or not target.is_file():
            raise HTTPException(status_code=404, detail="asset not found")
        return FileResponse(target, headers=IMMUTABLE_PUBLIC_HEADERS)

    @app.get("/api/wrapped/dd/{asset_path:path}")
    async def ddragon_proxy(asset_path: str) -> Response:
        try:
            data = await svc.get_ddragon_asset(asset_path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="invalid asset path") from exc
        except urllib.error.HTTPError as exc:
            raise HTTPException(status_code=404, detail="upstream asset not found") from exc
        except OSError as exc:
            raise HTTPException(status_code=502, detail="upstream fetch failed") from exc
        media = "image/jpeg" if asset_path.endswith(".jpg") else "image/png"
        return Response(
            content=data,
            media_type=media,
            headers=IMMUTABLE_PUBLIC_HEADERS,
        )

    return app
