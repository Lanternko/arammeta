"""Every public page must carry the Cloudflare Web Analytics beacon.

A page without it is invisible in Cloudflare Web Analytics; /wrapped shipped a
week without one (2026-12).  If this fails for a new page, build it through
``aram_nn.site.analytics`` (``cloudflare_beacon_tag`` / ``@tracked_page`` /
``with_beacon``) -- do not add it to the exemptions unless it is a redirect
stub, an HTML fragment or a third-party embed.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from aram_nn.site.analytics import (  # noqa: E402
    BEACON_MARKER,
    CF_ANALYTICS_TOKEN,
    beacon_exempt_reason,
    pages_missing_beacon,
    tracked_page,
    with_beacon,
)

DOCS = ROOT / "docs"


class PublishedPagesTests(unittest.TestCase):
    def test_every_public_page_has_the_beacon(self) -> None:
        missing = [p.relative_to(DOCS).as_posix() for p in pages_missing_beacon(DOCS)]
        self.assertEqual(
            missing,
            [],
            "pages without the Cloudflare beacon; build them via aram_nn.site.analytics",
        )

    def test_exempt_pages_do_not_load_the_beacon(self) -> None:
        # Embeds run inside other sites: a beacon there would count their visitors.
        for path in sorted((DOCS / "embed").rglob("*.html")):
            self.assertNotIn(BEACON_MARKER, path.read_text(encoding="utf-8"), path)


class HelperTests(unittest.TestCase):
    def test_with_beacon_inserts_once_before_head_close(self) -> None:
        page = with_beacon("<html><head><title>x</title></HEAD><body></body></html>")
        self.assertEqual(page.count(BEACON_MARKER), 1)
        self.assertLess(page.index(BEACON_MARKER), page.lower().index("</head>"))
        self.assertIn(CF_ANALYTICS_TOKEN, page)
        self.assertEqual(with_beacon(page), page)

    def test_with_beacon_rejects_page_without_head(self) -> None:
        with self.assertRaises(ValueError):
            with_beacon("<p>fragment</p>")

    def test_tracked_page_decorator(self) -> None:
        @tracked_page
        def render() -> str:
            return "<!doctype html><html><head></head><body></body></html>"

        self.assertIn(BEACON_MARKER, render())

    def test_exemptions_are_structural_only(self) -> None:
        self.assertTrue(beacon_exempt_reason("contact/index.html", "<meta http-equiv='refresh' content='0;url=/'>"))
        self.assertTrue(beacon_exempt_reason("assets/app-shell.html", ""))
        self.assertTrue(beacon_exempt_reason("embed/champion/index.html", ""))
        self.assertEqual(beacon_exempt_reason("column/new-article/index.html", "<html><head></head></html>"), "")
        self.assertEqual(beacon_exempt_reason("lab/secret-page.html", "<meta name='robots' content='noindex'>"), "")


if __name__ == "__main__":
    unittest.main()
