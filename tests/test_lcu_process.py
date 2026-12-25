"""Tests for LCU lockfile discovery across custom and non-C: install paths."""
from __future__ import annotations

import json
import os
from pathlib import Path

from aram_nn.lcu import process as lcu_process


def test_lockfiles_from_riot_installs_reads_unicode_and_rc_sibling(tmp_path: Path):
    installs = tmp_path / "RiotClientInstalls.json"
    installs.write_text(
        json.dumps({
            "associated_client": {
                "D:/RiotGames/Teamfight Tactics/Live/": "D:/遊戲/Riot Games/Riot Client/RiotClientServices.exe",
                "D:/遊戲/Riot Games/League of Legends/": "D:/遊戲/Riot Games/Riot Client/RiotClientServices.exe",
            },
            "rc_live": "D:/遊戲/Riot Games/Riot Client/RiotClientServices.exe",
            "rc_default": "E:/Riot Games/Riot Client/RiotClientServices.exe",
        }, ensure_ascii=False),
        encoding="utf-8",
    )

    found = lcu_process._lockfiles_from_riot_installs(installs)
    assert found[0] == Path("D:/遊戲/Riot Games/League of Legends/lockfile")
    assert Path("E:/Riot Games/League of Legends/lockfile") in found
    assert all("Teamfight Tactics" not in str(p) for p in found)


def test_lockfiles_from_riot_installs_handles_missing_or_corrupt_json(tmp_path: Path):
    assert lcu_process._lockfiles_from_riot_installs(tmp_path / "missing.json") == []
    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    assert lcu_process._lockfiles_from_riot_installs(corrupt) == []


def test_candidate_lockfile_paths_prioritizes_installs_and_deduplicates(tmp_path: Path):
    installs = tmp_path / "RiotClientInstalls.json"
    installs.write_text(
        json.dumps({
            "associated_client": {
                "C:/Riot Games/League of Legends/": "C:/Riot Games/Riot Client/RiotClientServices.exe",
                "D:/Games/League of Legends/": "C:/Riot Games/Riot Client/RiotClientServices.exe",
            },
            "rc_live": "C:/Riot Games/Riot Client/RiotClientServices.exe",
        }),
        encoding="utf-8",
    )

    candidates = lcu_process._candidate_lockfile_paths(installs_path=installs, extra_drives=False)
    normalized = [os.path.normcase(os.path.normpath(str(p))) for p in candidates]
    assert len(normalized) == len(set(normalized))
    assert os.path.normcase(os.path.normpath(str(Path("D:/Games/League of Legends/lockfile")))) in normalized[:2]


def test_from_lockfile_reads_custom_path_and_preserves_colons_in_token(tmp_path: Path):
    lockfile = tmp_path / "lockfile"
    lockfile.write_text(f"LeagueClient:{os.getpid()}:54321:tok:en:with:colons:https", encoding="utf-8")

    creds = lcu_process._from_lockfile([tmp_path / "nonexistent", lockfile])
    assert creds == lcu_process.LCUCredentials(port=54321, token="tok:en:with:colons")


def test_from_lockfile_ignores_stale_dead_pid(tmp_path: Path, monkeypatch):
    import psutil

    monkeypatch.setattr(psutil, "pid_exists", lambda pid: pid == os.getpid())
    stale = tmp_path / "stale_lockfile"
    stale.write_text("LeagueClient:999999:11111:oldtoken:https", encoding="utf-8")
    live = tmp_path / "live_lockfile"
    live.write_text(f"LeagueClient:{os.getpid()}:22222:newtoken:https", encoding="utf-8")

    creds = lcu_process._from_lockfile([stale, live])
    assert creds == lcu_process.LCUCredentials(port=22222, token="newtoken")
