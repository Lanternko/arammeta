"""Public statistics imports and pinned private website build entry point."""
from pathlib import Path
import os
import re
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://github.com/Lanternko/arammeta-web.git"
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]


def prepare_web():
    revision = (ROOT / "web-revision.txt").read_text("ascii").strip()
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Invalid private website revision")
    marker = ROOT / ".web-ready"
    if marker.exists():
        if marker.read_text("ascii").strip() != revision:
            raise RuntimeError("Website revision changed. Build in a fresh worktree.")
        return
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=tmp, text=True, timeout=120,
                env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        git("init", "-q")
        git("fetch", "--quiet", "--depth=1", SOURCE, revision)
        git("read-tree", revision)
        paths = git("ls-files", "scripts", "src").splitlines()
        for name in paths:
            target = ROOT / name
            if (not target.resolve().is_relative_to(ROOT) or target.exists()
                    or target.is_symlink()):
                raise RuntimeError(f"Unsafe or existing website path: {name}")
        ignored = subprocess.run(
            ["git", "check-ignore", "--", *paths], cwd=ROOT,
            text=True, check=True,
            stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.splitlines()
        if ignored != paths:
            raise RuntimeError("Private paths must be in .gitignore before building")
        git("checkout-index", f"--prefix={ROOT.as_posix()}/", "--", *paths)
        marker.write_text(revision + "\n", "ascii")


if __name__ == "__main__":
    prepare_web()
    if sys.argv[1:] != ["--prepare-web"]:
        runpy.run_path(str(ROOT / "scripts/_web_build.py"), run_name="__main__")
elif (ROOT / ".web-ready").exists():
    import _web_build as _builder
    globals().update({k: v for k, v in vars(_builder).items() if not k.startswith("__")})
else:
    import tierlist_engine as _engine
    globals().update({k: v for k, v in vars(_engine).items() if not k.startswith("__")})
