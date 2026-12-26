"""Shell rebuilds must preserve the complete published data snapshot."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tierlist_render as render


class ShellPayloadPreservationTests(unittest.TestCase):
    def test_table_core_summary_reuses_primary_build_without_mutating_snapshot(self):
        payload = {"champs": {
            "1": {"itemClusters": {"groups": [{"core": [{"id": 3161}, {"id": 3042}, {"id": 6333}]}]}},
            "2": {"items": {"top": [{"items": [{"id": 3074}, {"id": 2517}]}]}},
            "3": {}, "4": {},
        }}
        before = json.dumps(payload)
        with tempfile.TemporaryDirectory() as tmp:
            detail_dir = Path(tmp)
            shard = detail_dir / "3.json"
            shard.write_text('{"itemClusters":{"groups":[{"core":[{"id":3089},{"id":3137}]}]}}')
            shard_before = shard.read_bytes()
            self.assertEqual(render.champion_table_core_items(payload, detail_dir), {
                "1": [3161, 3042], "2": [3074, 2517], "3": [3089, 3137],
            })
            self.assertEqual(shard.read_bytes(), shard_before)
        self.assertEqual(json.dumps(payload), before)

    @patch("aram_nn.site.static_og.apply_static_og_cards", new=lambda *a, **kw: [])
    @patch("aram_nn.site.detail_art.build_detail_art", new=lambda *a, **kw: ({}, {}))
    @patch("aram_nn.site.item_icons.build_item_icons", new=lambda *a, **kw: {})
    @patch("aram_nn.site.home_shell.build_portraits", new=lambda *a, **kw: {})
    def test_shell_build_does_not_read_model_or_rewrite_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            api = out / "api"
            (api / "champions").mkdir(parents=True)
            snapshot = json.loads((ROOT / "docs/api/tier-list.json").read_text(encoding="utf-8"))
            snapshot["detailVersion"] = "20260912-012345abcdef"
            (api / "tier-list.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
            (api / "champions/1.json").write_bytes(b'{"sentinel":true}\n')
            before = {p.relative_to(api): p.read_bytes() for p in api.rglob("*") if p.is_file()}
            wrapped = out / "wrapped" / "index.html"
            wrapped.parent.mkdir()
            wrapped_html = (ROOT / "docs/wrapped/index.html").read_bytes()
            wrapped.write_bytes(wrapped_html)
            with patch.object(render, "load_draft_composition_lr_payload", side_effect=AssertionError("local model read")), patch.object(render, "hydrate_draft_champion_profiles", side_effect=AssertionError("profile recompute")), patch.object(render, "write_champion_detail_shards", side_effect=AssertionError("shard write")):
                render._run_shell_only(
                    out_path=out / "index.html", db=out / "missing.db",
                    queue_id=2400, patch_prefix="wrong-local-patch", payload_out=None,
                    payload_url="api/tier-list.json", site_url="https://arammeta.com/",
                    og_image="", build_date="", cloudflare_analytics_token="",
                    ga_measurement_id="", min_pair_games=5, min_synergy_games=5,
                )
            self.assertEqual(before, {p.relative_to(api): p.read_bytes() for p in api.rglob("*") if p.is_file()})
            from xml.etree import ElementTree as ET
            from aram_nn.site.search_discovery import SITEMAP_NS
            locations = {
                node.text for node in ET.parse(out / "sitemap.xml").findall(f".//{{{SITEMAP_NS}}}loc")
            }
            self.assertIn("https://arammeta.com/augments/pools/", locations)
            self.assertIn("https://arammeta.com/champions/ahri/", locations)
            self.assertIn("https://arammeta.com/wrapped/", locations)
            self.assertEqual(wrapped.read_bytes(), wrapped_html)
            self.assertNotIn("https://arammeta.com/p/player-history/", locations)
            self.assertTrue((out / "robots.txt").exists())
            index_html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('"buildDate":"2026-09-12"', index_html)
            site_js = (out / "assets/site.js").read_text(encoding="utf-8")
            payload_ref = f"api/tier-list.json?v={snapshot['detailVersion']}"
            # Ranking pages render from HTML. Their versioned payload is used
            # on interaction, and the shared script remains build-independent.
            self.assertNotIn(f"<link rel='preload' href='{payload_ref}'", index_html)
            self.assertIn(f'"payload":"{payload_ref}"', index_html)
            self.assertNotIn(snapshot["detailVersion"], site_js)
            self.assertNotIn("2026-09-12", site_js)


if __name__ == "__main__":
    unittest.main()
