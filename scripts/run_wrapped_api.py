"""Run the on-demand Mayhem Wrapped JSON + frontend card server."""

from __future__ import annotations

import argparse
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import uvicorn  # noqa: E402

from aram_nn.lcu.riot_id_index import RiotIdIndex  # noqa: E402
from aram_nn.site.wrapped_api import WrappedService, create_wrapped_app  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8793)
    ap.add_argument("--db", type=pathlib.Path, default=None, help="optional read-only games.db or snapshot path")
    # Computes mostly wait on games.db reads (NVMe likes many in flight), not CPU.
    ap.add_argument("--processes", type=int, default=int(os.environ.get("ARAM_WRAPPED_PROCESSES", "16")),
                    help="worker processes that build cards (0 = threads)")
    args = ap.parse_args()

    svc = WrappedService(
        repo_root=ROOT, db_path=args.db, processes=args.processes,
        max_concurrent_computes=args.processes or None,
    )
    # Every Riot ID ever seen in games.db (old names included); built in the background.
    # Kept beside games.db (the data drive): it grows to roughly a GB.
    svc.riot_id_index = RiotIdIndex(svc.db_path.parent / "wrapped_riot_ids.sqlite", svc.db_path)
    svc.riot_id_index.start()
    svc.load_references()
    app = create_wrapped_app(svc)
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
