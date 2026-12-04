"""Backfill the Wrapped Riot ID index with several processes, then merge it in.

The service's own background thread shares the GIL with card rendering and runs
about 6x slower than a standalone process.  This splits every game below the
index's current backfill cursor into rowid ranges, indexes each range into its
own shard file in parallel, and merges the shards into the live index.

Rerunning resumes: the plan (ranges) and each shard's cursor are kept on disk.
Run it windowless:  pythonw scripts/backfill_riot_id_index.py --workers 4
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aram_nn.lcu.riot_id_index import RiotIdIndex  # noqa: E402

DEFAULT_DB = ROOT / "data" / "lcu" / "games.db"


def _log(path: pathlib.Path, msg: str) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")


def _work(args: tuple[str, str, int, int, str]) -> str:
    games_db, shard, lo, hi, log_path = args
    log = pathlib.Path(log_path)
    last = [0.0]

    def progress(name: str, cur: int) -> None:
        if time.time() - last[0] > 60:
            last[0] = time.time()
            _log(log, f"{name} cursor={cur} ({(hi - cur) / max(1, hi - lo):.0%} of {lo}..{hi})")

    RiotIdIndex.build_shard(pathlib.Path(games_db), pathlib.Path(shard), lo, hi, log=progress)
    _log(log, f"{pathlib.Path(shard).name} done")
    return shard


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=pathlib.Path, default=DEFAULT_DB)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    index_path = args.db.parent / "wrapped_riot_ids.sqlite"
    work_dir = args.db.parent / "wrapped_riot_ids_backfill"
    work_dir.mkdir(exist_ok=True)
    log = work_dir / "backfill.log"
    plan_path = work_dir / "plan.json"

    index = RiotIdIndex(index_path, args.db)
    if plan_path.exists():
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    else:
        con = index._connect()
        try:
            top = index._meta(con, "lo")
        finally:
            con.close()
        if not top:
            _log(log, "nothing to backfill (lo is 0 or index not started)")
            return 0
        step = -(-top // args.workers)
        plan = {"top": top, "ranges": [[max(0, top - (i + 1) * step), top - i * step] for i in range(args.workers)]}
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
    _log(log, f"start plan={plan}")

    jobs = [(str(args.db), str(work_dir / f"shard_{i}.sqlite"), lo, hi, str(log)) for i, (lo, hi) in enumerate(plan["ranges"])]
    with mp.Pool(len(jobs)) as pool:
        shards = pool.map(_work, jobs)
    # ranges are listed newest first, so earlier shards win name conflicts
    index.merge_shards([pathlib.Path(s) for s in shards], plan["top"])
    _log(log, "merged; backfill complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
