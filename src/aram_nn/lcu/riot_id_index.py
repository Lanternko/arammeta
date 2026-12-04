"""Riot ID -> puuid index over every game in games.db, kept in a local SQLite file.

The Wrapped lookup used to resolve names from a stale players parquet plus a
scan of the newest 300k games, so anyone who only appears in neither could not
be found.  This index walks all of ``games.participants_private_json`` once
(backward, in small throttled chunks) and then follows new rows forward.

Every name a puuid has used is kept, so a player who renamed is found under
both the old and the new Riot ID.  The returned display name is the newest one
seen for that puuid.  The index file holds private Riot IDs: it lives beside
games.db (gitignored data dir) and must never be published.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

from aram_nn.lcu import player_wrapped as pw

CHUNK_ROWS = 5_000


class RiotIdIndex:
    def __init__(self, index_path: Path, games_db: Path, *, chunk_rows: int = CHUNK_ROWS, pause_sec: float = 0.5):
        self.index_path = Path(index_path)
        self.games_db = Path(games_db)
        self.chunk_rows = chunk_rows
        self.pause_sec = pause_sec
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS ids (
                    norm TEXT PRIMARY KEY,
                    puuid TEXT NOT NULL
                ) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS latest (
                    puuid TEXT PRIMARY KEY,
                    riot_id TEXT NOT NULL
                ) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v INTEGER NOT NULL) WITHOUT ROWID;
                """
            )
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.index_path, timeout=30)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
        return con

    # ---- state -------------------------------------------------------------
    @staticmethod
    def _meta(con: sqlite3.Connection, key: str) -> int | None:
        row = con.execute("SELECT v FROM meta WHERE k = ?", (key,)).fetchone()
        return None if row is None else int(row[0])

    @staticmethod
    def _set_meta(con: sqlite3.Connection, key: str, value: int) -> None:
        # Progress only moves one way (hi up, lo down), so a separate backfill
        # process (scripts/backfill_riot_id_index.py) that finished first is never undone.
        keep = "max" if key == "hi" else "min"
        con.execute(
            f"INSERT INTO meta(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v = {keep}(v, excluded.v)",
            (key, value),
        )

    # ---- offline backfill (one process per rowid range) ----------------------
    @staticmethod
    def build_shard(games_db: Path, shard_path: Path, lo: int, hi: int, *, chunk_rows: int = CHUNK_ROWS, log=None) -> None:
        """Index games with ``lo < rowid <= hi`` into ``shard_path``, newest first.

        Resumable: the shard keeps its own cursor, so a rerun continues where it stopped.
        """
        shard = RiotIdIndex(shard_path, games_db, chunk_rows=chunk_rows)
        con = shard._connect()
        games = pw.connect_readonly(games_db)
        try:
            cur = shard._meta(con, "cursor")
            cur = hi if cur is None else cur
            while cur > lo:
                bottom = max(lo, cur - chunk_rows)
                rows = games.execute(
                    "SELECT rowid, participants_private_json FROM games WHERE rowid > ? AND rowid <= ? "
                    "AND queue_id = ? AND participants_private_json IS NOT NULL ORDER BY rowid DESC",
                    (bottom, cur, pw.QUEUE_MAYHEM),
                ).fetchall()
                shard._apply(con, rows, newer=False)
                cur = bottom
                con.execute("INSERT INTO meta(k, v) VALUES('cursor', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (cur,))
                con.commit()
                if log:
                    log(shard_path.name, cur)
        finally:
            games.close()
            con.close()

    def merge_shards(self, shards_newest_first: list[Path], covered_from: int) -> None:
        """Fold finished shards in (older names only fill gaps), then mark every game at
        or below ``covered_from`` as indexed."""
        con = self._connect()
        try:
            for path in shards_newest_first:
                con.execute("ATTACH DATABASE ? AS s", (str(path),))
                con.execute("INSERT OR IGNORE INTO ids SELECT norm, puuid FROM s.ids")
                con.execute("INSERT OR IGNORE INTO latest SELECT puuid, riot_id FROM s.latest")
                con.commit()
                con.execute("DETACH DATABASE s")
            if (self._meta(con, "lo") or 0) <= covered_from:
                self._set_meta(con, "lo", 0)
            con.commit()
        finally:
            con.close()

    def backfill_done(self) -> bool:
        con = self._connect()
        try:
            return self._meta(con, "lo") == 0
        finally:
            con.close()

    # ---- lookup ------------------------------------------------------------
    def lookup(self, riot_id: str) -> pw.Resolved | None:
        norm = pw._norm_riot_id(riot_id)
        try:
            uri = self.index_path.resolve().as_uri() + "?mode=ro"
            con = sqlite3.connect(uri, uri=True, timeout=5)
        except sqlite3.OperationalError:
            return None
        try:
            con.execute("PRAGMA query_only = ON")
            row = con.execute(
                "SELECT i.puuid, l.riot_id FROM ids i JOIN latest l ON l.puuid = i.puuid WHERE i.norm = ?",
                (norm,),
            ).fetchone()
        except sqlite3.OperationalError:
            return None
        finally:
            con.close()
        return pw.Resolved(row[0], row[1], "riot-id-index") if row else None

    # ---- indexing ----------------------------------------------------------
    @staticmethod
    def _extract(raw_json: str | None):
        if not raw_json:
            return
        try:
            players = json.loads(raw_json)
        except ValueError:
            return
        for p in players if isinstance(players, list) else ():
            rid = str(p.get("riotId") or "").strip()
            puuid = p.get("puuid")
            if puuid and "#" in rid:
                yield pw._norm_riot_id(rid), str(puuid), rid

    def _apply(self, con: sqlite3.Connection, rows, *, newer: bool) -> None:
        """``newer``: these games are newer than everything indexed, so they overwrite
        (a renamed player's display name, or a name later taken by another account);
        backfilled older games only fill in names not seen yet."""
        verb = "INSERT OR REPLACE" if newer else "INSERT OR IGNORE"
        pairs = [hit for _rowid, raw in rows for hit in self._extract(raw)]
        con.executemany(f"{verb} INTO ids(norm, puuid) VALUES(?, ?)", [(n, pu) for n, pu, _ in pairs])
        con.executemany(f"{verb} INTO latest(puuid, riot_id) VALUES(?, ?)", [(pu, rid) for _, pu, rid in pairs])

    def step(self, games: sqlite3.Connection) -> bool:
        """Index new games (one chunk at most), then one backfill chunk of older games.

        Both happen every step: the crawler adds rows every second, so doing the
        forward pass first-and-only would starve the backfill.  Returns True while
        there is more to do right away (backfill unfinished, or forward chunk full).
        """
        con = self._connect()
        try:
            max_rowid = games.execute("SELECT max(rowid) FROM games").fetchone()[0] or 0
            hi = self._meta(con, "hi")
            lo = self._meta(con, "lo")
            if hi is None or lo is None:
                hi = lo = max_rowid
            more = False
            if hi < max_rowid:
                top = min(max_rowid, hi + self.chunk_rows)
                rows = games.execute(
                    "SELECT rowid, participants_private_json FROM games WHERE rowid > ? AND rowid <= ? "
                    "AND queue_id = ? AND participants_private_json IS NOT NULL ORDER BY rowid",
                    (hi, top, pw.QUEUE_MAYHEM),
                ).fetchall()
                self._apply(con, rows, newer=True)
                hi = top
                more = hi < max_rowid
            if lo > 0:
                bottom = max(0, lo - self.chunk_rows)
                rows = games.execute(
                    "SELECT rowid, participants_private_json FROM games WHERE rowid > ? AND rowid <= ? "
                    "AND queue_id = ? AND participants_private_json IS NOT NULL ORDER BY rowid DESC",
                    (bottom, lo, pw.QUEUE_MAYHEM),
                ).fetchall()
                self._apply(con, rows, newer=False)
                lo = bottom
                more = more or lo > 0
            self._set_meta(con, "hi", hi)
            self._set_meta(con, "lo", lo)
            con.commit()
            return more
        finally:
            con.close()

    def run_forever(self, idle_sec: float = 60.0) -> None:
        while not self._stop.is_set():
            try:
                games = pw.connect_readonly(self.games_db)
                try:
                    while not self._stop.is_set() and self.step(games):
                        self._stop.wait(self.pause_sec)
                finally:
                    games.close()
            except sqlite3.Error:
                pass  # games.db busy or briefly unavailable: try again next round
            self._stop.wait(idle_sec)

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self.run_forever, name="riot-id-index", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
