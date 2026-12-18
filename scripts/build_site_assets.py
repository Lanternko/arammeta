"""Publishable asset-only rebuild on a clean production snapshot with template edits."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tierlist_render import _retire_player_history_css, render_site_script


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ).decode("utf-8").replace("\r\n", "\n")


def version(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:12]


def plan(root: Path, changes: dict[str, tuple[str, str]]) -> dict[Path, bytes]:
    """Validate the baseline and compute all outputs before touching any file."""
    outputs = {}
    refs = {}
    inline = None
    for name, (old, new) in changes.items():
        asset = root / "assets" / name
        current = asset.read_text(encoding="utf-8")
        if name == "site.css":
            before, after = map(_retire_player_history_css, (old, new))
            inline = (f"<style>{old}</style>", f"<style>{new}</style>")
        else:
            match = re.search(r"const ITEM_FILTER_ROLES = (\{[^\n]*\});", current)
            if not match:
                raise ValueError("missing published item roles")
            args = dict(payload_expr="await loadSitePayload(__BUILD.payload || 'api/tier-list.json')",
                        meta_pick_api_url="https://api.arammeta.com", item_roles=json.loads(match[1]))
            before, after = (render_site_script(template, **args) for template in (old, new))
        if before != current:
            raise ValueError(f"{name} does not match HEAD. Use --shell-only.")
        if after != before:
            outputs[asset] = after.replace("\n", os.linesep).encode()
            refs[f"assets/{name}?v=".encode()] = version(after).encode()

    def update(raw: bytes) -> bytes:
        for prefix, value in refs.items():
            raw = re.sub(re.escape(prefix) + rb"[0-9a-f]{12}\b", prefix + value, raw)
        return raw

    app = root / "assets/app-shell.html"
    raw = app.read_bytes()
    updated = update(raw)
    if raw != updated:
        outputs[app] = updated
        refs[b"assets/app-shell.html?v="] = hashlib.sha256(updated).hexdigest()[:12].encode()
    for page in root.rglob("*.html"):
        if page == app:
            continue
        original = page.read_bytes()
        result = update(original)
        if inline and (page.parent.name in {"feedback", "player-history"} and page.name == "index.html"):
            text = result.decode().replace("\r\n", "\n")
            if inline[0] not in text:
                raise ValueError(f"unexpected inline CSS in {page}. Use --shell-only.")
            result = text.replace(*inline).replace("\n", os.linesep).encode()
        if original != result:
            outputs[page] = result
    return outputs


def main() -> None:
    started = time.perf_counter()
    paths = set(git("diff", "--name-only", "HEAD").splitlines())
    if not paths or not paths <= {"scripts/templates/site.css", "scripts/templates/site.js"}:
        raise SystemExit("Requires only uncommitted site.css/site.js changes. Otherwise use --shell-only.")
    if git("ls-files", "--others", "--exclude-standard", "--", "docs", "scripts/templates").strip():
        raise SystemExit("Unexpected untracked files in docs or templates")
    changes = {Path(p).name: (git("show", f"HEAD:{p}"), Path(p).read_text(encoding="utf-8")) for p in paths}
    outputs = plan(Path("docs"), changes)
    for path, content in outputs.items():
        path.write_bytes(content)
    print(f"[assets] {len(outputs)} changed in {time.perf_counter()-started:.2f}s")


if __name__ == "__main__":
    main()
