"""Online backups of the three small site databases, independent of games.db."""
from __future__ import annotations

import os
import sqlite3
import tempfile
import time
from contextlib import closing
from datetime import date
from pathlib import Path

from .artifact_io import write_json_atomic

_TABLES = {"meta_pick": "meta_pick_runs", "feedback": "feedback", "events": "ui_events"}


def _copy_verified(source: Path, dest: Path, table: str) -> None:
    deadline = time.monotonic() + 120

    def check_deadline(_status: int, _remaining: int, _total: int) -> None:
        if time.monotonic() > deadline:
            raise TimeoutError("site backup timed out")

    # Use the SQLite online API to include committed WAL rows. Prepare and
    # verify a standalone file on the destination volume before rotation.
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / "snapshot.db"
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)) as src, \
                closing(sqlite3.connect(staged)) as dst:
            src.backup(dst, pages=512, progress=check_deadline)
            dst.execute("PRAGMA journal_mode=DELETE")
            if not dst.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                raise RuntimeError(f"missing {table} table")
            if dst.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise RuntimeError("site backup failed quick_check")
        if any(Path(str(dest) + part).exists() for part in ("-wal", "-shm", "-journal")):
            raise RuntimeError("backup destination is in use")
        os.replace(staged, dest)


def backup_site(site: Path) -> None:
    """Maintain the dated score backups and two weeks of auxiliary snapshots."""
    root = site / "backups"
    root.mkdir(parents=True, exist_ok=True)
    today = date.today()
    files = {}
    failures = []
    for name, table in _TABLES.items():
        suffix = today.isoformat() if name == "meta_pick" else f"slot-{today.toordinal() % 14:02d}"
        dest = root / f"{name}-{suffix}.db"
        try:
            _copy_verified(site / f"{name}.db", dest, table)
            files[name] = {"file": dest.name, "bytes": dest.stat().st_size}
        except (OSError, sqlite3.Error, RuntimeError):
            failures.append(name)
    write_json_atomic(root / "backup-status.json", {
        "date": today.isoformat(), "ok": not failures, "files": files, "failed": failures,
    })
    if failures:
        raise RuntimeError(f"failed site backups: {', '.join(failures)}")
