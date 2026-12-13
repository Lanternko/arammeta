"""Cloudflare Web Analytics beacon for every public arammeta.com page.

Every HTML page under ``docs/`` must carry the beacon, or its traffic is
invisible in Cloudflare Web Analytics (the /wrapped launch ran a week with no
beacon, 2026-12).  Page generators get it one of two ways:

- ``cloudflare_beacon_tag()`` -- put the tag in the ``<head>`` yourself;
- ``@tracked_page`` / ``with_beacon()`` -- wrap a function or string that
  returns a whole HTML document; the tag is added before ``</head>``.

``tests/test_site_analytics_coverage.py`` scans ``docs/`` and fails on any page
without the beacon, apart from the structural exemptions in
``beacon_exempt_reason``.
"""

from __future__ import annotations

import functools
import html
import json
import re
from pathlib import Path
from typing import Callable, Iterator, TypeVar

# PUBLIC by design: the token ships in client HTML (view-source), so it lives in
# source, not a secret.
CF_ANALYTICS_TOKEN = "483cb89af9ee4d1da31ce69cee310b49"
BEACON_MARKER = "static.cloudflareinsights.com/beacon.min.js"

_HEAD_CLOSE = re.compile(r"</head\s*>", re.IGNORECASE)
_META_REFRESH = re.compile(r"<meta[^>]+http-equiv=['\"]?refresh", re.IGNORECASE)

# Paths (relative to docs/, forward slashes) that must NOT carry the beacon.
_EXEMPT_PREFIXES: dict[str, str] = {
    "assets/": "fragment loaded into a page that already has the beacon",
    "embed/": "iframe embedded on other sites; would count their visitors as ours",
}

F = TypeVar("F", bound=Callable[..., str])


def cloudflare_beacon_tag(token: str = CF_ANALYTICS_TOKEN) -> str:
    """The beacon ``<script>``; empty string when ``token`` is blank."""
    token = (token or "").strip()
    if not token:
        return ""
    cf_config = html.escape(json.dumps({"token": token}), quote=True)
    return (
        "<script defer src='https://static.cloudflareinsights.com/beacon.min.js' "
        f"data-cf-beacon='{cf_config}'></script>"
    )


def with_beacon(page: str, token: str = CF_ANALYTICS_TOKEN) -> str:
    """Return ``page`` with the beacon before ``</head>`` (no-op if present)."""
    if BEACON_MARKER in page:
        return page
    tag = cloudflare_beacon_tag(token)
    if not tag:
        return page
    match = _HEAD_CLOSE.search(page)
    if match is None:
        raise ValueError("page has no </head>; cannot add the analytics beacon")
    return page[: match.start()] + tag + page[match.start():]


def tracked_page(fn: F) -> F:
    """Decorator for functions that return a whole HTML document."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        return with_beacon(fn(*args, **kwargs))

    return wrapper  # type: ignore[return-value]


def beacon_exempt_reason(relative_path: str, page: str) -> str:
    """Why a docs/ page may lack the beacon, or ``""`` if it must have it."""
    rel = relative_path.replace("\\", "/")
    for prefix, reason in _EXEMPT_PREFIXES.items():
        if rel.startswith(prefix):
            return reason
    if _META_REFRESH.search(page):
        return "redirect stub"
    return ""


def pages_missing_beacon(docs_root: Path) -> Iterator[Path]:
    """Yield every non-exempt ``*.html`` under ``docs_root`` without the beacon."""
    for path in sorted(Path(docs_root).rglob("*.html")):
        page = path.read_text(encoding="utf-8", errors="ignore")
        if BEACON_MARKER in page:
            continue
        if beacon_exempt_reason(path.relative_to(docs_root).as_posix(), page):
            continue
        yield path
