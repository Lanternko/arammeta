"""Join local push records to GitHub Pages builds without publishing anything."""
from __future__ import annotations

import datetime as dt
import json
import statistics
import subprocess


def report(reflog: str, builds: list[dict]) -> None:
    pushes = {}
    for line in reflog.splitlines():
        sha, created, selector, message = line.split(" ", 3)
        if not message.startswith("update by push "):
            continue
        pushed = int(selector.split("@{")[1].rstrip("}"))
        subject = message.removeprefix("update by push ")
        lane = ("data" if subject.startswith("Refresh split tier list ") else
                "shell" if subject.startswith("Shell publish:") else "other")
        pushes[sha] = (lane, int(created), pushed)
    rows = {"data": [], "shell": []}
    print("commit        lane   commit_to_push_s  pages_build_s  push_to_built_s")
    for build in builds:
        sha = build["commit"]
        if sha not in pushes or build["status"] != "built":
            continue
        lane, created, pushed = pushes[sha]
        end = dt.datetime.fromisoformat(build["updated_at"].replace("Z", "+00:00")).timestamp()
        values = (pushed - created, build["duration"] / 1000, end - pushed)
        print(f"{sha[:12]}  {lane:5}  " + "  ".join(f"{v:12.1f}" for v in values))
        if lane in rows and min(values) >= 0:
            rows[lane].append(values)
    for lane, data in rows.items():
        if data:
            print(f"{lane} n={len(data)} median " +
                  "  ".join(f"{statistics.median(v):.1f}" for v in zip(*data)))


if __name__ == "__main__":
    def read(*args):
        return subprocess.check_output(args, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).decode()

    report(read("git", "reflog", "origin/main", "--date=unix", "--format=%H %ct %gd %gs %s"),
           json.loads(read("gh", "api", "repos/Lanternko/ARAM-Mayhem-Database/pages/builds?per_page=100")))
