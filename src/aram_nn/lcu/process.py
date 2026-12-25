"""Locate the running League Client and read its auth credentials.

Two strategies, tried in order:
  1. Parse LeagueClientUx command-line args (reliable on Windows/macOS, same-user processes).
     Args are read from the list directly — no join-then-regex, so tokens with special
     chars work correctly.
  2. Read the lockfile at the default install path, verify the PID is still alive.
     Lockfile format: LeagueClient:PID:PORT:PASSWORD:https
     PASSWORD may contain ':'; we split with maxsplit=4 to handle that.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import string
import sys

_LOCKFILE_PATHS = [
    Path("/Applications/League of Legends.app/Contents/LoL/lockfile"),
    Path(r"C:\Riot Games\League of Legends\lockfile"),
    Path(r"C:\Program Files\Riot Games\League of Legends\lockfile"),
    Path(r"C:\Program Files (x86)\Riot Games\League of Legends\lockfile"),
]


def _riot_installs_json_path() -> Path:
    program_data = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
    return Path(program_data) / "Riot Games" / "RiotClientInstalls.json"


def _lockfiles_from_riot_installs(installs_path: Path | None = None) -> list[Path]:
    """Read RiotClientInstalls.json to locate custom/non-C: League installs."""
    path = installs_path or _riot_installs_json_path()
    try:
        if not path.is_file():
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(data, dict):
        return []

    found: list[Path] = []
    associated = data.get("associated_client")
    if isinstance(associated, dict):
        # Prioritize League of Legends entries before any other Riot title.
        keys = sorted(
            (str(k) for k in associated.keys() if k),
            key=lambda k: ("league of legends" not in k.lower(), k.lower()),
        )
        for install_dir in keys:
            if "league of legends" in install_dir.lower():
                found.append(Path(install_dir) / "lockfile")

    # Sibling of Riot Client (e.g. D:\Games\Riot Games\Riot Client\RiotClientServices.exe
    # -> D:\Games\Riot Games\League of Legends\lockfile).
    rc_candidates: list[object] = [data.get("rc_live"), data.get("rc_default")]
    patchlines = data.get("patchlines")
    if isinstance(patchlines, dict):
        rc_candidates.extend(patchlines.values())
    for rc_exe in rc_candidates:
        if isinstance(rc_exe, str) and rc_exe.strip():
            rc_path = Path(rc_exe.strip())
            found.append(rc_path.parent.parent / "League of Legends" / "lockfile")
    return found


def _candidate_lockfile_paths(
    *,
    installs_path: Path | None = None,
    extra_drives: bool = True,
) -> list[Path]:
    """Return ordered, deduplicated candidate lockfile paths."""
    raw: list[Path] = []
    if sys.platform == "win32" or installs_path is not None:
        raw.extend(_lockfiles_from_riot_installs(installs_path))
    raw.extend(_LOCKFILE_PATHS)
    if extra_drives and sys.platform == "win32":
        for drive in string.ascii_uppercase:
            if drive == "C":
                continue
            root = Path(f"{drive}:\\")
            try:
                if root.exists():
                    raw.append(root / "Riot Games" / "League of Legends" / "lockfile")
            except OSError:
                continue

    deduped: list[Path] = []
    seen: set[str] = set()
    for candidate in raw:
        key = os.path.normcase(os.path.normpath(str(candidate)))
        if key not in seen:
            seen.add(key)
            deduped.append(candidate)
    return deduped


@dataclass
class LCUCredentials:
    port: int
    token: str


def _from_cmdline() -> LCUCredentials | None:
    try:
        import psutil
    except ImportError:
        return None

    try:
        for proc in psutil.process_iter(["name", "cmdline"]):
            try:
                name = proc.info["name"] or ""
                if name.lower() not in {"leagueclientux.exe", "leagueclientux"}:
                    continue
                port_val: str | None = None
                token_val: str | None = None
                for arg in (proc.info["cmdline"] or []):
                    # Parse each arg directly from the list — avoids join-then-regex issues
                    # with tokens that contain spaces, quotes, or other special characters.
                    if arg.startswith("--app-port="):
                        port_val = arg.split("=", 1)[1]
                    elif arg.startswith("--remoting-auth-token="):
                        token_val = arg.split("=", 1)[1].strip("\"'")
                if port_val and token_val:
                    return LCUCredentials(int(port_val), token_val)
            except Exception:
                continue
    except (PermissionError, psutil.AccessDenied, Exception):
        # macOS environments may block process enumeration; treat as "not available"
        # and fall back to lockfile probing.
        return None
    return None


def _from_lockfile(paths: list[Path] | None = None) -> LCUCredentials | None:
    try:
        import psutil
        _has_psutil = True
    except ImportError:
        _has_psutil = False

    for path in (paths if paths is not None else _candidate_lockfile_paths()):
        try:
            if not path.exists():
                continue
            # Format: LeagueClient:PID:PORT:PASSWORD:https
            # Split the first 3 fields from the left and strip the trailing
            # :protocol from the right so passwords containing ':' stay intact.
            parts = path.read_text(encoding="utf-8", errors="replace").strip().split(":", 3)
            if len(parts) < 4:
                continue
            pid = int(parts[1])
            port = int(parts[2])
            rest = parts[3]
            password = rest.rsplit(":", 1)[0] if ":" in rest else rest
            # Verify the process is still alive — avoids returning stale credentials
            # from a leftover lockfile after League crashes.
            if _has_psutil and not psutil.pid_exists(pid):
                continue
            return LCUCredentials(port, password)
        except Exception:
            continue
    return None


def get_credentials() -> LCUCredentials | None:
    """Return LCU credentials if the League client is running, else None."""
    return _from_cmdline() or _from_lockfile()
