from __future__ import annotations

import asyncio
import json
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

from .access_log import private_access_log
from .db import count_games, insert_public_games, latest_patch_prefix
from .events import (
    DEFAULT_EVENTS_DB,
    EventValidationError,
    events_rate_limit_per_hour,
    insert_event,
    normalize_event,
)
from .feedback_discord import start_discord_worker
from .feedback import (
    DEFAULT_FEEDBACK_DB,
    FeedbackValidationError,
    feedback_rate_limit_per_hour,
    insert_feedback,
    normalize_feedback,
)
from .meta_pick import (
    InProcessRateLimiter,
    MetaPickError,
    SnapshotUnavailable,
    client_key_from_request,
    default_snapshot_path,
    list_leaderboard,
    load_snapshot,
    rate_limit_per_hour,
    snapshot_patch,
    snapshot_score_version,
    submit_run,
)
from .meta_pick_snapshot import SnapshotMirror
from .payload import build_tier_list_payload, champion_augments


DEFAULT_SITE_DB = Path(os.environ.get("ARAM_SITE_DB", "data/site/games_public.db"))
ADMIN_TOKEN = os.environ.get("ARAM_SITE_ADMIN_TOKEN", "")


try:
    from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
    from fastapi.middleware.cors import CORSMiddleware
except Exception as exc:  # pragma: no cover - import-time guidance for optional web deps
    raise RuntimeError(
        "FastAPI is required for aram_nn.site.api. Install with `python -m pip install -e .`."
    ) from exc


@asynccontextmanager
async def lifespan(app: FastAPI):
    mirror = None
    refresh = None
    if os.environ.get("ARAM_META_PICK_SYNC") == "1":
        path = _snapshot_path().resolve()
        if (not os.environ.get("ARAM_META_PICK_SNAPSHOT", "").strip()
                or path.suffix.lower() != ".json" or path.name.lower() == "tier-list.json"
                or "docs" in {p.lower() for p in path.parts}):
            raise RuntimeError("snapshot sync requires a dedicated JSON file outside the public site")
        mirror = SnapshotMirror(path)
        refresh = asyncio.create_task(mirror.run())
    app.state.snapshot_mirror = mirror
    worker = start_discord_worker(_feedback_db())
    try:
        with private_access_log(app):
            yield
    finally:
        if refresh:
            refresh.cancel()
            with suppress(asyncio.CancelledError):
                await refresh
        if worker:
            stop, thread = worker
            stop.set()
            await asyncio.to_thread(thread.join, 15)


app = FastAPI(title="ARAM Mayhem Database API", version="0.1.0", lifespan=lifespan)

# CORS only when ARAM_SITE_CORS_ORIGINS is set (comma-separated). Production
# typically: ARAM_SITE_CORS_ORIGINS=https://arammeta.com
_cors_raw = os.environ.get("ARAM_SITE_CORS_ORIGINS", "").strip()
if _cors_raw:
    _origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]
    if _origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=_origins,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type"],
        )

# Best-effort single-process submit limiter (not shared across workers).
_submit_limiter = InProcessRateLimiter(rate_limit_per_hour())
_feedback_limiter = InProcessRateLimiter(feedback_rate_limit_per_hour())
_events_limiter = InProcessRateLimiter(events_rate_limit_per_hour())


def _require_admin_token(authorization: str | None) -> None:
    if not ADMIN_TOKEN:
        raise HTTPException(status_code=503, detail="bulk import disabled")
    expected = f"Bearer {ADMIN_TOKEN}"
    if not secrets.compare_digest((authorization or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="invalid admin token")


def _site_db() -> Path:
    return Path(os.environ.get("ARAM_SITE_DB", str(DEFAULT_SITE_DB)))


def _feedback_db() -> Path:
    return Path(os.environ.get("ARAM_FEEDBACK_DB", str(DEFAULT_FEEDBACK_DB)))


def _events_db() -> Path:
    return Path(os.environ.get("ARAM_EVENTS_DB", str(DEFAULT_EVENTS_DB)))


def _snapshot_path() -> Path:
    return default_snapshot_path()


def _http_meta_pick_error(exc: MetaPickError) -> HTTPException:
    headers = {"Cache-Control": "no-store"}
    if isinstance(exc, SnapshotUnavailable):
        headers["Retry-After"] = "30"
    return HTTPException(status_code=exc.status_code, detail=exc.detail, headers=headers)


@app.exception_handler(sqlite3.OperationalError)
async def database_unavailable(_request: Request, _exc: sqlite3.OperationalError) -> Response:
    return Response(
        content='{"detail":"database temporarily unavailable"}',
        status_code=503, media_type="application/json",
        headers={"Retry-After": "5", "Cache-Control": "no-store"},
    )


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, Any]:
    db = _site_db()
    return {"ok": True, "games": count_games(db)}


@app.post("/games/bulk")
@app.post("/api/games/bulk")
def post_games_bulk(
    payload: dict[str, Any],
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _require_admin_token(authorization)
    games = payload.get("games")
    if not isinstance(games, list):
        raise HTTPException(status_code=400, detail="payload.games must be a list")
    try:
        result = insert_public_games(_site_db(), games)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "received": result.received,
        "inserted": result.inserted,
        "skipped": result.skipped,
        "total_games": count_games(_site_db()),
    }


def _resolve_patch(patch: str | None, queue: int) -> str | None:
    if patch and patch != "auto":
        return patch
    return latest_patch_prefix(_site_db(), queue_id=queue)


@app.get("/tier-list")
@app.get("/api/tier-list")
def get_tier_list(
    queue: int = Query(default=2400),
    patch: str | None = Query(default=None),
    min_games: int = Query(default=50, ge=1),
    min_pair_games: int = Query(default=15, ge=1),
) -> dict[str, Any]:
    return build_tier_list_payload(
        db=_site_db(),
        queue_id=queue,
        patch_prefix=_resolve_patch(patch, queue),
        min_games=min_games,
        min_pair_games=min_pair_games,
    )


@app.get("/champion/{champion_id}/augments")
@app.get("/api/champion/{champion_id}/augments")
def get_champion_augments(
    champion_id: int,
    queue: int = Query(default=2400),
    patch: str | None = Query(default=None),
    min_games: int = Query(default=50, ge=1),
    min_pair_games: int = Query(default=15, ge=1),
) -> dict[str, Any]:
    payload = build_tier_list_payload(
        db=_site_db(),
        queue_id=queue,
        patch_prefix=_resolve_patch(patch, queue),
        min_games=min_games,
        min_pair_games=min_pair_games,
    )
    result = champion_augments(payload, champion_id)
    if result is None:
        raise HTTPException(status_code=404, detail="champion not found in current tier-list")
    return result


@app.get("/api/meta-pick/ready")
def meta_pick_ready(response: Response) -> dict[str, Any]:
    """Report the scoring identity without disclosing paths or player data."""
    response.headers["Cache-Control"] = "no-store"
    mirror = getattr(app.state, "snapshot_mirror", None)
    try:
        snapshot = load_snapshot(_snapshot_path(), allow_stale=False)
    except SnapshotUnavailable as exc:
        raise _http_meta_pick_error(exc) from exc
    ok = mirror is None or mirror.ready
    if not ok:
        response.status_code = 503
        response.headers["Retry-After"] = "30"
    return {
        "ok": ok, "patch": snapshot_patch(snapshot),
        "sync": mirror is not None,
        "require_version": os.environ.get("ARAM_META_PICK_REQUIRE_VERSION") == "1",
        "score_version": snapshot_score_version(snapshot),
        "detail_version": snapshot.get("detailVersion", ""),
    }


@app.post("/meta-pick/runs")
@app.post("/api/meta-pick/runs")
def post_meta_pick_run(payload: dict[str, Any], request: Request, response: Response) -> dict[str, Any]:
    """Accept a 5-round Meta Pick run; recompute ranks server-side; upsert best."""
    response.headers["Cache-Control"] = "no-store"
    key = client_key_from_request(request)
    if not _submit_limiter.allow(key):
        raise HTTPException(status_code=429, detail="rate limit exceeded")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="JSON body required")
    try:
        if os.environ.get("ARAM_META_PICK_REQUIRE_VERSION") == "1" and not (
            payload.get("score_version") and payload.get("detail_version")
        ):
            raise MetaPickError("snapshot version mismatch", status_code=409)
        mirror = getattr(app.state, "snapshot_mirror", None)
        if mirror is not None and not mirror.ready:
            raise SnapshotUnavailable()
        snapshot = load_snapshot(_snapshot_path(), allow_stale=mirror is None)
        return submit_run(_site_db(), payload, snapshot)
    except MetaPickError as exc:
        raise _http_meta_pick_error(exc) from exc


@app.post("/feedback")
@app.post("/api/feedback")
def post_feedback(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Accept privacy-aware product feedback without exposing the inbox."""
    key = client_key_from_request(request)
    if not _feedback_limiter.allow(key):
        raise HTTPException(status_code=429, detail="rate limit exceeded")
    try:
        normalized = normalize_feedback(payload)
    except FeedbackValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Honeypot submissions deliberately return a success-shaped response while
    # avoiding a database write, so bots do not learn the spam boundary.
    if normalized is None:
        return {"ok": True, "accepted": False}

    feedback_id = insert_feedback(_feedback_db(), normalized)
    return {
        "ok": True,
        "accepted": True,
        "reference": f"F-{feedback_id:06d}",
    }


@app.post("/events")
@app.post("/api/events")
async def post_event(request: Request) -> Response:
    """Count one allowlisted UI event.

    The site sends these with navigator.sendBeacon as text/plain (a CORS
    simple request, so no preflight), hence the manual body parse.
    """
    key = client_key_from_request(request)
    if not _events_limiter.allow(key):
        raise HTTPException(status_code=429, detail="rate limit exceeded")
    body = await request.body()
    if len(body) > 2048:
        raise HTTPException(status_code=413, detail="event too large")
    try:
        event = normalize_event(json.loads(body or b"null"))
    except (ValueError, EventValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await asyncio.to_thread(insert_event, _events_db(), event)
    return Response(status_code=204)


@app.get("/meta-pick/leaderboard")
@app.get("/api/meta-pick/leaderboard")
def get_meta_pick_leaderboard(
    response: Response,
    patch: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """Global Meta Pick leaderboard for a patch (default = snapshot patch)."""
    response.headers["Cache-Control"] = "no-store"
    use_patch = (patch or "").strip()
    try:
        snapshot = load_snapshot(_snapshot_path(), allow_stale=False)
    except SnapshotUnavailable as exc:
        if not use_patch:
            try:
                use_patch = snapshot_patch(load_snapshot(_snapshot_path()))
            except SnapshotUnavailable:
                raise _http_meta_pick_error(exc) from exc
        snapshot = None
    if snapshot is not None:
        use_patch = use_patch or snapshot_patch(snapshot)
        if use_patch != snapshot_patch(snapshot):
            snapshot = None
    mirror = getattr(app.state, "snapshot_mirror", None)
    if mirror is not None and not mirror.ready:
        snapshot = None
    board = list_leaderboard(_site_db(), patch=use_patch, limit=limit, snapshot=snapshot)
    board["stale"] = snapshot is None
    board["score_version"] = snapshot_score_version(snapshot) if snapshot else None
    board["detail_version"] = snapshot.get("detailVersion", "") if snapshot else None
    return board
