import json
import sqlite3
from pathlib import Path

import pytest

from aram_nn.lcu import player_wrapped as pw
from aram_nn.lcu.riot_id_index import RiotIdIndex
from aram_nn.site.wrapped_api import WrappedService


def _games_db(path: Path, games: list[list[dict]]) -> None:
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE IF NOT EXISTS games (game_id TEXT PRIMARY KEY, queue_id INTEGER, participants_private_json TEXT)")
    n = con.execute("SELECT count(*) FROM games").fetchone()[0]
    for i, parts in enumerate(games):
        con.execute("INSERT INTO games VALUES (?, 2400, ?)", (f"g{n + i}", json.dumps(parts) if parts else None))
    con.commit()
    con.close()


def _drain(idx: RiotIdIndex, db: Path) -> None:
    games = pw.connect_readonly(db)
    try:
        while idx.step(games):
            pass
    finally:
        games.close()


def test_old_and_new_names_both_resolve_to_newest_display(tmp_path: Path) -> None:
    db = tmp_path / "games.db"
    _games_db(db, [
        [{"puuid": "p1", "riotId": "舊名字#TW2"}, {"puuid": "p2", "riotId": "Other#tw2"}],
        [],  # game without private data
        [{"puuid": "p1", "riotId": "新名字#KKR"}],
    ])
    idx = RiotIdIndex(tmp_path / "ids.sqlite", db, chunk_rows=1)
    _drain(idx, db)
    assert idx.backfill_done()
    new = idx.lookup("新名字#kkr")
    old = idx.lookup(" 舊名字 # tw2 ")
    assert new and old and new.puuid == old.puuid == "p1"
    assert old.riot_id == "新名字#KKR"  # show the current name
    assert idx.lookup("Nobody#tw2") is None


def test_follows_new_games_after_backfill(tmp_path: Path) -> None:
    db = tmp_path / "games.db"
    _games_db(db, [[{"puuid": "p1", "riotId": "A#1"}]])
    idx = RiotIdIndex(tmp_path / "ids.sqlite", db)
    _drain(idx, db)
    _games_db(db, [[{"puuid": "p9", "riotId": "Newbie#tw2"}]])
    assert idx.lookup("Newbie#tw2") is None
    _drain(idx, db)
    assert idx.lookup("Newbie#tw2").puuid == "p9"


def test_service_uses_index_even_with_stale_parquet(tmp_path: Path) -> None:
    db = tmp_path / "games.db"
    _games_db(db, [[{"puuid": "p1", "riotId": "Late#tw2"}]])
    idx = RiotIdIndex(tmp_path / "ids.sqlite", db)
    _drain(idx, db)
    svc = WrappedService(repo_root=tmp_path, data_root=tmp_path, db_path=db, cache_dir=tmp_path / "c", riot_id_index=idx)
    svc._refs_loaded = True
    svc._has_parquet_index = True  # the stale players list that used to block DB lookups
    assert svc._resolve_sync("Late#tw2").puuid == "p1"
    with pytest.raises(pw.PlayerNotFound):
        svc._resolve_sync("Missing#tw2")


def test_offline_shards_match_inline_backfill(tmp_path: Path) -> None:
    db = tmp_path / "games.db"
    _games_db(db, [
        [{"puuid": "p1", "riotId": "Old#1"}],
        [{"puuid": "p2", "riotId": "Two#2"}],
        [{"puuid": "p1", "riotId": "Mid#1"}],
        [{"puuid": "p3", "riotId": "Three#3"}],
        [{"puuid": "p1", "riotId": "New#1"}],
    ])
    idx = RiotIdIndex(tmp_path / "ids.sqlite", db, chunk_rows=1)
    games = pw.connect_readonly(db)
    try:
        idx.step(games)  # rowid 5 only: lo stops at 4
    finally:
        games.close()
    assert not idx.backfill_done()
    shards = [tmp_path / "s0.sqlite", tmp_path / "s1.sqlite"]
    RiotIdIndex.build_shard(db, shards[0], 2, 4, chunk_rows=1)
    RiotIdIndex.build_shard(db, shards[1], 0, 2, chunk_rows=1)
    idx.merge_shards(shards, 4)
    assert idx.backfill_done()
    for name in ("Old#1", "Mid#1", "New#1"):
        assert idx.lookup(name).riot_id == "New#1"
    assert idx.lookup("Two#2").puuid == "p2" and idx.lookup("Three#3").puuid == "p3"
    # the service thread's stale cursor never pulls lo back up
    con = idx._connect()
    idx._set_meta(con, "lo", 3)
    con.commit()
    con.close()
    assert idx.backfill_done()
