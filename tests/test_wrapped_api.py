import asyncio
import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from aram_nn.lcu import player_wrapped as pw
from aram_nn.site.wrapped_api import (
    RESULT_CACHE_VERSION,
    WrappedService,
    create_wrapped_app,
)
from aram_nn.site.wrapped_cards import extract_card_css


def _seed_workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    repo_root = tmp_path / "repo"
    (repo_root / "docs" / "api").mkdir(parents=True)
    (repo_root / "docs" / "assets" / "icons").mkdir(parents=True)
    (repo_root / "docs" / "assets" / "icons" / "aug7.png").write_bytes(b"PNG7")
    tier_list = {
        "ddv": "16.1.1",
        "champs": {
            "10": {"alias": "Yasuo", "name": "犽宿", "tags": ["Fighter"], "g": 1000, "rawWr": 0.50},
            "20": {"alias": "Lux", "name": "拉克絲", "tags": ["Mage"], "g": 1000, "rawWr": 0.52},
        },
        "augs": {
            "7": {"name": "質變：稜鏡", "name_zh": "質變：稜鏡", "icon": "assets/icons/aug7.png"},
        },
    }
    (repo_root / "docs" / "api" / "tier-list.json").write_text(json.dumps(tier_list), encoding="utf-8")

    # Symlink or copy templates from actual worktree so extract_card_css & wrapped_app.html are real.
    real_templates = Path(__file__).resolve().parents[1] / "scripts" / "templates"
    tpl_dir = repo_root / "scripts" / "templates"
    tpl_dir.mkdir(parents=True)
    for fname in ("player_wrapped.html", "wrapped_app.html", "site.css", "wrapped_emblem.png"):
        src = real_templates / fname
        if fname.endswith(".png"):
            (tpl_dir / fname).write_bytes(src.read_bytes())
        else:
            (tpl_dir / fname).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    db_path = tmp_path / "games.db"
    con = sqlite3.connect(db_path)
    con.execute(
        "CREATE TABLE games (game_id TEXT PRIMARY KEY, blue_wins INTEGER, duration_sec INTEGER,"
        " participants_private_json TEXT)"
    )
    con.execute(
        "CREATE TABLE game_participants (puuid TEXT, created_ms INTEGER, game_id TEXT, queue_id INTEGER,"
        " PRIMARY KEY (puuid, created_ms, game_id)) WITHOUT ROWID"
    )
    t = pw.DEFAULT_SINCE_MS + 10_000
    for i in range(4):
        parts = [
            {
                "puuid": "bush-puuid",
                "riotId": "Hide on bush#tw2",
                "teamId": 100,
                "championId": 10,
                "augments": [7],
                "items": [3089],
                "stats": {
                    "kills": 10 + i,
                    "deaths": 3,
                    "assists": 12,
                    "total_damage_dealt_to_champions": 25000,
                    "total_damage_taken": 12000,
                    "damage_self_mitigated": 5000,
                    "total_heal": 1500,
                    "total_minions_killed": 40,
                    "neutral_minions_killed": 0,
                    "time_ccing_others": 15,
                    "largest_multi_kill": 3,
                    "first_blood_kill": i == 0,
                },
            },
            {"puuid": "mate-puuid", "riotId": "Mate#tw2", "teamId": 100, "championId": 20},
            {"puuid": "foe-puuid", "riotId": "Foe#tw2", "teamId": 200, "championId": 20},
        ]
        con.execute("INSERT INTO games VALUES (?,?,?,?)", (f"g{i}", 1, 900, json.dumps(parts)))
        for p in parts:
            con.execute("INSERT INTO game_participants VALUES (?,?,?,?)", (p["puuid"], t + i, f"g{i}", 2400))
    con.commit()
    con.close()

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    (cache_dir / "player_wrapped_games_hist.json").write_text(
        json.dumps({"since_ms": pw.DEFAULT_SINCE_MS, "hist": {"1": 50, "10": 50}}), encoding="utf-8"
    )
    (cache_dir / "player_wrapped_role_dist.json").write_text(
        json.dumps({"dist": {"Fighter": [0.2, 0.5]}, "metrics": {"Fighter": {"win_rate": 0.5}}, "rating": None, "champ": {}, "badges": {}}),
        encoding="utf-8",
    )
    (cache_dir / "player_wrapped_blue_wr.json").write_text(
        json.dumps({"blue_win_rate": 0.52}), encoding="utf-8"
    )
    return repo_root, db_path, cache_dir


def test_extract_card_css_scopes_rules_under_wcard():
    tpl = Path(__file__).resolve().parents[1] / "scripts" / "templates" / "player_wrapped.html"
    css = extract_card_css(tpl)
    assert ".wcard{" in css
    assert ".wcard.profile .profile" in css
    assert "\nbody{" not in css and not css.startswith("body{")


def test_wrapped_api_resolves_inputs_caches_and_serves_assets(tmp_path):
    repo_root, db_path, cache_dir = _seed_workspace(tmp_path)
    svc = WrappedService(repo_root=repo_root, data_root=tmp_path, db_path=db_path, cache_dir=cache_dir)
    app = create_wrapped_app(svc, rate_limit_per_hour=50)
    client = TestClient(app)

    assert client.get("/api/wrapped/health").json() == {"ok": True}

    # The backend preview points search and sharing at the public landing page.
    home = client.get("/")
    assert home.status_code == 200
    assert '<link rel="canonical" href="https://arammeta.com/wrapped/">' in home.text
    assert 'property="og:url" content="https://arammeta.com/wrapped/"' in home.text
    assert ".wcard.profile .profile" in home.text

    # Query with missing space, uppercase, full-width #, and omitted #tw2
    for q in ("Hideonbush", "HIDE ON BUSH＃TW2", "\u2066Hide on bush\u2069#"):
        res = client.get("/api/wrapped/player", params={"q": q})
        assert res.status_code == 200, (q, res.text)
        data = res.json()
        assert data["riot_id"] == "Hide on bush#tw2"
        assert data["hero"] == "犽宿"
        assert len(data["cards"]) == 5
        assert data["art_url"] == "/api/wrapped/dd/img/champion/splash/Yasuo_0.jpg"

    # Disk cache file created and reused
    cached_file = cache_dir / "wrapped_results" / f"bush-puuid_lilac_v{RESULT_CACHE_VERSION}.json"
    assert cached_file.is_file()

    # Unknown player -> 404 and negative-cached
    miss = client.get("/api/wrapped/player", params={"q": "NoSuchPlayer#tw2"})
    assert miss.status_code == 404
    assert "NoSuchPlayer#tw2".casefold() in svc._neg_cache

    # Same-origin asset serving & traversal rejection
    emb = client.get("/assets/emblem.png")
    assert emb.status_code == 200
    # ACAO even without an Origin header, so a browser-cached copy also passes CORS checks
    assert emb.headers.get("access-control-allow-origin") == "*"
    assert "immutable" in emb.headers.get("cache-control", "")

    aug = client.get("/assets/docs/assets/icons/aug7.png")
    assert aug.status_code == 200
    assert aug.content == b"PNG7"

    bad_doc = client.get("/assets/docs/api/tier-list.json")
    assert bad_doc.status_code == 404

    bad_dd = client.get("/api/wrapped/dd/../../secret.txt")
    assert bad_dd.status_code in (400, 404)


def test_wrapped_api_singleflight_and_rate_limit(tmp_path, monkeypatch):
    repo_root, db_path, cache_dir = _seed_workspace(tmp_path)
    svc = WrappedService(repo_root=repo_root, data_root=tmp_path, db_path=db_path, cache_dir=cache_dir)
    svc.load_references()

    calls = 0
    orig = svc._compute_and_cache_sync

    def counted(resolved, style):
        nonlocal calls
        calls += 1
        return orig(resolved, style)

    monkeypatch.setattr(svc, "_compute_and_cache_sync", counted)

    async def burst():
        return await asyncio.gather(*[svc.get_player_payload("Hide on bush#tw2") for _ in range(8)])

    results = asyncio.run(burst())
    assert calls == 1
    assert all(r["riot_id"] == "Hide on bush#tw2" for r in results)

    # Rate limit enforcement
    app = create_wrapped_app(svc, rate_limit_per_hour=2)
    client = TestClient(app)
    assert client.get("/api/wrapped/player", params={"q": "Hideonbush"}).status_code == 200
    assert client.get("/api/wrapped/player", params={"q": "Hideonbush"}).status_code == 200
    assert client.get("/api/wrapped/player", params={"q": "Hideonbush"}).status_code == 429


def test_wrapped_api_skips_db_scan_when_parquet_index_loaded(tmp_path, monkeypatch):
    repo_root, db_path, cache_dir = _seed_workspace(tmp_path)
    svc = WrappedService(repo_root=repo_root, data_root=tmp_path, db_path=db_path, cache_dir=cache_dir)
    svc.load_references()
    svc._id_index["hideonbush#tw2"] = ("bush-puuid", "Hide on bush#tw2")
    svc._has_parquet_index = True

    def forbid_scan(*_args, **_kwargs):
        raise AssertionError("DB scan must not run when parquet index is loaded")

    monkeypatch.setattr(pw, "resolve_riot_id", forbid_scan)
    app = create_wrapped_app(svc, rate_limit_per_hour=50)
    client = TestClient(app)
    assert client.get("/api/wrapped/player", params={"q": "Hideonbush"}).status_code == 200
    assert client.get("/api/wrapped/player", params={"q": "NoSuchPlayer#tw2"}).status_code == 404


def test_champion_icon_crop_strips_ddragon_rim_and_upscales():
    import io

    from PIL import Image

    from aram_nn.site import wrapped_api as wa

    # 120px DDragon-style square: dark 6px rim around a bright centre.
    im = Image.new("RGB", (120, 120), (10, 10, 10))
    im.paste((200, 150, 60), (7, 7, 113, 113))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    out = Image.open(io.BytesIO(wa._crop_champion_icon(buf.getvalue())))
    assert out.size == (wa.DD_ICON_SIZE, wa.DD_ICON_SIZE)
    for xy in [(0, 0), (wa.DD_ICON_SIZE - 1, 0), (0, wa.DD_ICON_SIZE // 2)]:
        assert sum(out.getpixel(xy)) > 300, xy  # rim gone: edges are the art, not the frame
    assert wa._DD_ALLOWED_RE.match("16.23.1/img/champion-icon/Yasuo.png")
    assert wa._DD_ICON_RE.match("16.23.1/img/champion-icon/Yasuo.png").groups() == ("16.23.1", "Yasuo")


def test_review_card_omits_biscuit_and_poro_snax_consumables():
    from aram_nn.site.wrapped_cards import _review_card

    g = {
        "champion_id": "875",
        "win": True,
        "seconds": 976,
        "created_ms": 1791900000000,
        "kills": 19,
        "deaths": 9,
        "assists": 27,
        "damage": 48361,
        "rating": 9.1,
        "items": [3084, 3111, 2052, 2010, 222052, 222010, 220001],
        "augments": [],
    }
    out = _review_card(
        g,
        {"name": "賽特", "tags": ["Fighter"]},
        {"augs": {}},
        {},
        item_url=lambda iid: f"/item/{iid}.png",
        aug_url=lambda icon: f"/aug/{icon}",
    )
    assert "/item/3084.png" in out
    assert "/item/3111.png" in out
    for skipped in ("2052", "2010", "222052", "222010", "220001"):
        assert f"/item/{skipped}.png" not in out


def test_rank_pct_never_reads_100() -> None:
    from aram_nn.site.wrapped_cards import _rank_pct

    assert _rank_pct(0.99995) == "99.99"
    assert _rank_pct(0.99522) == "99.52"
    assert _rank_pct(1.0) == "99.99"
    assert _rank_pct(0.99) == "99"
    assert _rank_pct(0.95582) == "95"


def test_wrapped_api_fifo_queue_and_overload_503(tmp_path, monkeypatch):
    import threading
    import time

    repo_root, db_path, cache_dir = _seed_workspace(tmp_path)
    svc = WrappedService(
        repo_root=repo_root,
        data_root=tmp_path,
        db_path=db_path,
        cache_dir=cache_dir,
        max_concurrent_computes=1,
        max_queue_size=5,
        queue_timeout_sec=5.0,
    )
    svc.load_references()
    for i in range(4):
        svc._id_index[f"player{i}#tw2"] = (f"puuid-{i}", f"Player{i}#tw2")

    lock = threading.Lock()
    active = 0
    max_active = 0
    order: list[str] = []

    def fake_compute(resolved, _style):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
            order.append(resolved.riot_id)
        time.sleep(0.04)
        with lock:
            active -= 1
        return {"riot_id": resolved.riot_id, "cards": []}

    monkeypatch.setattr(svc, "_compute_and_cache_sync", fake_compute)

    async def run_fifo():
        tasks = [asyncio.create_task(svc.get_player_payload(f"Player{i}#tw2")) for i in range(4)]
        return await asyncio.gather(*tasks)

    out = asyncio.run(run_fifo())
    assert max_active == 1
    assert order == [f"Player{i}#tw2" for i in range(4)]
    assert [r["riot_id"] for r in out] == [f"Player{i}#tw2" for i in range(4)]
    assert svc._active_computes == 0
    assert svc._waiting_computes == 0

    # Queue overflow returns HTTP 503 with Retry-After and does not wedge the service.
    gate = threading.Event()
    svc_full = WrappedService(
        repo_root=repo_root,
        data_root=tmp_path,
        db_path=db_path,
        cache_dir=cache_dir,
        max_concurrent_computes=1,
        max_queue_size=0,
        queue_timeout_sec=5.0,
        busy_cooldown_sec=30.0,
    )
    svc_full.load_references()
    svc_full._id_index["first#tw2"] = ("p1", "First#tw2")
    svc_full._id_index["second#tw2"] = ("p2", "Second#tw2")

    def blocking_compute(resolved, _style):
        if resolved.puuid == "p1":
            gate.wait(timeout=2)
        return {"riot_id": resolved.riot_id, "cards": []}

    monkeypatch.setattr(svc_full, "_compute_and_cache_sync", blocking_compute)
    app = create_wrapped_app(svc_full, rate_limit_per_hour=50)
    client = TestClient(app)
    assert client.get("/api/wrapped/health").json() == {"ok": True}

    t1_res: list[int] = []
    t1 = threading.Thread(
        target=lambda: t1_res.append(client.get("/api/wrapped/player", params={"q": "First#tw2"}).status_code)
    )
    t1.start()
    for _ in range(50):
        if svc_full._active_computes == 1:
            break
        time.sleep(0.01)
    assert svc_full._active_computes == 1
    r2 = client.get("/api/wrapped/player", params={"q": "Second#tw2"})
    assert r2.status_code == 503
    assert int(r2.headers["retry-after"]) == 30
    assert r2.json()["retry_after"] == 30
    assert "秒後再試" in r2.json()["detail"]

    gate.set()
    t1.join(timeout=3)
    assert t1_res == [200]
    # Same IP remains in 30s cooldown even after the blocking request finishes.
    r2_cd = client.get("/api/wrapped/player", params={"q": "Second#tw2"})
    assert r2_cd.status_code == 503
    assert 1 <= r2_cd.json()["retry_after"] <= 30

    # Once cooldown expires (simulated via busy_cooldown_sec=0 / clearing), requests succeed again.
    svc_full._busy_until.clear()
    assert client.get("/api/wrapped/player", params={"q": "Second#tw2"}).status_code == 200
    assert svc_full._active_computes == 0
    assert svc_full._waiting_computes == 0


def test_wrapped_api_prefers_live_riot_id_index_over_stale_parquet(tmp_path):
    class _StubIndex:
        def lookup(self, riot_id: str):
            if pw._norm_riot_id(riot_id) == pw._norm_riot_id("賴清德#8964"):
                return pw.Resolved("new-owner-puuid", "賴清德#8964", "riot-id-index")
            return None

    repo_root, db_path, cache_dir = _seed_workspace(tmp_path)
    svc = WrappedService(
        repo_root=repo_root,
        data_root=tmp_path,
        db_path=db_path,
        cache_dir=cache_dir,
        riot_id_index=_StubIndex(),
    )
    svc.load_references()
    svc._id_index[pw._norm_riot_id("賴清德#8964")] = ("old-owner-puuid", "賴清德#8964")
    svc._id_index[pw._norm_riot_id("OldOnly#tw2")] = ("legacy-puuid", "OldOnly#tw2")

    assert svc._resolve_sync("賴清德#8964").puuid == "new-owner-puuid"
    assert svc._resolve_sync("OldOnly#tw2").puuid == "legacy-puuid"


def test_wrapped_api_worker_pool_path(tmp_path, monkeypatch):
    """processes > 0 sends computes to the pool; a thread pool stands in for processes here."""
    import pickle
    from concurrent.futures import ThreadPoolExecutor

    from aram_nn.site import wrapped_api as wa

    repo_root, db_path, cache_dir = _seed_workspace(tmp_path)
    monkeypatch.setattr(wa, "ProcessPoolExecutor", ThreadPoolExecutor)
    svc = WrappedService(repo_root=repo_root, data_root=tmp_path, db_path=db_path, cache_dir=cache_dir, processes=2)
    client = TestClient(create_wrapped_app(svc, rate_limit_per_hour=50))
    res = client.get("/api/wrapped/player", params={"q": "Hide on bush#tw2"})
    assert res.status_code == 200, res.text
    assert res.json()["hero"] == "犽宿"
    assert svc._pool is not None and wa._WORKER is not None
    assert not wa._WORKER._id_index  # workers skip the name index
    assert (cache_dir / "wrapped_results" / f"bush-puuid_lilac_v{RESULT_CACHE_VERSION}.json").is_file()
    assert ("bush-puuid", "lilac") in svc._mem_results  # parent keeps the memory cache
    r = svc._resolve_sync("Hide on bush#tw2")
    assert pickle.loads(pickle.dumps(r)) == r  # crosses the process boundary
    svc.shutdown()
    assert svc._pool is None
