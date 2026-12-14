from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from aram_nn.site.champion_og import (  # noqa: E402
    AssetFetchError,
    MANIFEST_NAME,
    _noto_candidates,
    card_data,
    champion_ranks,
    content_key,
    needs_redraw,
    render_card,
    resolve_champion_og_urls,
    resolve_og_base_url,
    write_champion_og_cards,
)
from aram_nn.site.champion_shell import champion_shell_html  # noqa: E402
from tierlist_render import write_spa_path_shells  # noqa: E402


ROUTES = [
    {"cid": "103", "slug": "ahri", "name_zh": "阿璃", "name_en": "Ahri", "name_cn": "阿狸"},
    {"cid": "266", "slug": "aatrox", "name_zh": "厄薩斯", "name_en": "Aatrox", "name_cn": "亚托克斯"},
]


def _fake_fetch(url: str) -> Image.Image:
    if "centered" in url:
        return Image.new("RGB", (1215, 717), (40, 60, 110))
    return Image.new("RGB", (120, 120), (180, 140, 90))


def _write_api(root: Path, *, ahri_wr: float = 0.531, aatrox_items: bool = True) -> Path:
    api = root / "api"
    (api / "champions").mkdir(parents=True, exist_ok=True)
    tier = {
        "ddv": "16.21.1",
        "n": 100000,
        "champs": {
            "103": {
                "wr": ahri_wr,
                "g": 12000,
                "image": "https://ddragon.leagueoflegends.com/cdn/16.21.1/img/champion/Ahri.png",
            },
            "266": {
                "wr": 0.468,
                "g": 8000,
                "image": "https://ddragon.leagueoflegends.com/cdn/16.21.1/img/champion/Aatrox.png",
            },
        },
        "augs": {},
        "itemLut": {},
    }
    (api / "tier-list.json").write_text(json.dumps(tier), encoding="utf-8")
    (api / "champions" / "103.json").write_text(json.dumps({
        "itemClusters": {
            "groups": [{
                "wr": 0.54,
                "core": [{"id": 6655}, {"id": 4645}],
                "completion": [{"id": 6655}, {"id": 4645}, {"id": 3089}, {"id": 3135}, {"id": 3157}, {"id": 3020}],
                "routeBoot": {"id": 3020},
                "completionGames": 500,
            }],
        },
    }), encoding="utf-8")
    (api / "champions" / "266.json").write_text(json.dumps({
        "itemClusters": {"groups": [{"wr": 0.48, "core": [{"id": 6610}, {"id": 6692}]}]} if aatrox_items else {"groups": []},
    }), encoding="utf-8")
    return api


def test_resolve_og_base_url():
    assert resolve_og_base_url("https://arammeta.com/") == "https://og.arammeta.com"
    assert resolve_og_base_url("https://arammeta.com/", "https://cdn.example.com/") == "https://cdn.example.com"
    assert resolve_og_base_url("https://preview.example/") == "https://preview.example"
    assert resolve_og_base_url("") == ""


def test_noto_candidates_exclude_windows_proprietary_fonts():
    for lang in ("zh-Hant", "zh-Hans", "en"):
        for axis in (400, 700):
            paths = [str(p).lower() for p in _noto_candidates(lang, axis)]
            assert all("msyh" not in p and "msjh" not in p for p in paths)
            assert any("noto" in p for p in paths)


def test_content_hash_updates_only_when_data_changes(tmp_path):
    root = tmp_path / "docs"
    cards_dir = tmp_path / "cards"
    api = _write_api(root, ahri_wr=0.531)

    calls = 0

    def counting_fetch(url: str):
        nonlocal calls
        calls += 1
        return _fake_fetch(url)

    urls1, written1 = write_champion_og_cards(
        root, ROUTES, api_dir=api, total_games=100000, patch="26.21",
        site_url="https://arammeta.com/", cards_dir=cards_dir, fetch=counting_fetch,
    )
    assert len(urls1) == 6
    assert calls > 0
    assert urls1[("ahri", "zh-Hant")].startswith("https://og.arammeta.com/champions/ahri/og.jpg?v=")
    assert urls1[("ahri", "zh-Hans")].startswith("https://og.arammeta.com/champions/ahri/og-zh-cn.jpg?v=")
    assert urls1[("ahri", "en")].startswith("https://og.arammeta.com/champions/ahri/og-en.jpg?v=")

    # Zero JPEG binaries inside docs/; JPEGs live in cards_dir; _headers is written.
    assert list(root.rglob("*.jpg")) == []
    assert len(list(cards_dir.rglob("*.jpg"))) == 6
    assert (cards_dir / "_headers").is_file()
    assert "immutable" in (cards_dir / "_headers").read_text(encoding="utf-8")

    # Manifest has no local filesystem paths.
    manifest_path = root / "champions" / MANIFEST_NAME
    assert manifest_path in written1
    raw_manifest = manifest_path.read_text(encoding="utf-8")
    assert str(cards_dir) not in raw_manifest
    assert str(root) not in raw_manifest
    assert ":\\" not in raw_manifest
    manifest = json.loads(raw_manifest)
    assert set(manifest["ahri/og.jpg"].keys()) == {"hash", "key", "patch"}

    # Second run with identical data: zero fetches, identical URLs.
    calls = 0
    urls2, _ = write_champion_og_cards(
        root, ROUTES, api_dir=api, total_games=100000, patch="26.21",
        site_url="https://arammeta.com/", cards_dir=cards_dir, fetch=counting_fetch,
    )
    assert calls == 0
    assert urls2 == urls1

    # Mutate Ahri's win rate only: Ahri redraws with a new ?v= hash, Aatrox stays untouched.
    _write_api(root, ahri_wr=0.558)
    calls = 0
    urls3, _ = write_champion_og_cards(
        root, ROUTES, api_dir=api, total_games=100000, patch="26.21",
        site_url="https://arammeta.com/", cards_dir=cards_dir, fetch=counting_fetch,
    )
    assert calls > 0
    assert urls3[("ahri", "zh-Hant")] != urls1[("ahri", "zh-Hant")]
    assert urls3[("aatrox", "zh-Hant")] == urls1[("aatrox", "zh-Hant")]


def test_fault_tolerance_missing_items_and_long_name(tmp_path):
    root = tmp_path / "docs"
    api = _write_api(root, aatrox_items=False)
    tier = json.loads((api / "tier-list.json").read_text(encoding="utf-8"))
    ranks = champion_ranks(tier["champs"])
    route = {
        "cid": "266",
        "slug": "aatrox",
        "name_zh": "奧瑞利安·索爾與睿娜妲·格萊斯克",
        "name_en": "Aurelion Sol & Renata Glasc Deluxe",
        "name_cn": "铸星龙王与炼金男爵",
    }
    for lang in ("zh-Hant", "zh-Hans", "en"):
        data = card_data(route=route, language=lang, tier=tier, shard={}, ranks=ranks, total_games=100000)
        assert data is not None
        assert data["items"] == []
        img = render_card(data, _fake_fetch)
        assert img.size == (1200, 630)


def test_fault_tolerance_ddragon_failure_falls_back_single_card(tmp_path):
    root = tmp_path / "docs"
    cards_dir = tmp_path / "cards"
    api = _write_api(root)

    def flaky_fetch(url: str):
        if "Ahri" in url:
            return None  # Simulate DDragon timeout/404 for Ahri only
        return _fake_fetch(url)

    urls, _ = write_champion_og_cards(
        root, ROUTES, api_dir=api, total_games=100000, patch="26.21",
        site_url="https://arammeta.com/", cards_dir=cards_dir, fetch=flaky_fetch,
    )
    # Ahri is omitted (falls back to site-wide OG), Aatrox still succeeds.
    assert ("ahri", "zh-Hant") not in urls
    assert ("ahri", "en") not in urls
    assert ("aatrox", "zh-Hant") in urls
    assert ("aatrox", "en") in urls
    assert ("aatrox", "zh-Hans") in urls


def test_shell_only_fast_path_skips_rendering_and_network(tmp_path):
    root = tmp_path / "docs"
    manifest_path = root / "champions" / MANIFEST_NAME
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({
        "ahri/og.jpg": {"hash": "abcdef1234", "key": "0123456789abcdef", "patch": "26.21"},
        "ahri/og-en.jpg": {"hash": "1234567890", "key": "fedcba9876543210", "patch": "26.21"},
    }), encoding="utf-8")

    def boom_fetch(url: str):
        raise AssertionError("shell-only must never fetch assets")

    urls, written = write_champion_og_cards(
        root, ROUTES, api_dir=root / "api", total_games=100000, patch="26.21",
        site_url="https://arammeta.com/", generate=False, fetch=boom_fetch,
    )
    assert written == []
    assert urls == {
        ("ahri", "zh-Hant"): "https://og.arammeta.com/champions/ahri/og.jpg?v=abcdef1234",
        ("ahri", "en"): "https://og.arammeta.com/champions/ahri/og-en.jpg?v=1234567890",
    }
    # Aatrox is absent from manifest -> omitted (falls back to site OG).
    assert ("aatrox", "zh-Hant") not in urls


def test_champion_shell_html_replaces_og_tags_and_falls_back():
    base_html = (
        "<!doctype html><html lang='zh-Hant'><head><title>app</title>"
        "<meta property='og:image' content='https://arammeta.com/og-image.png?v=site'>"
        "<meta property='og:image:width' content='512'>"
        "<meta property='og:image:height' content='512'>"
        "<meta name='twitter:card' content='summary'>"
        "<meta name='twitter:image' content='https://arammeta.com/og-image.png?v=site'>"
        "<script>window.__ARAM_BUILD__={\"patchLabel\":\"patch 26.21\",\"buildDate\":\"2026-12-14\"}</script>"
        "</head><body>FULL_SPA</body></html>"
    )
    og_url = "https://og.arammeta.com/champions/ahri/og.jpg?v=deadbeef01"
    with_card = champion_shell_html(
        base_html, route=ROUTES[0], record={"bayes_wr": 0.531, "games": 12000},
        language="zh-Hant", shell_url="assets/app-shell.html", loader_url="assets/champion-shell.js",
        og_image=og_url,
    )
    assert f"property='og:image' content='{og_url}'" in with_card
    assert "property='og:image:width' content='1200'" in with_card
    assert "property='og:image:height' content='630'" in with_card
    assert "property='og:image:type' content='image/jpeg'" in with_card
    assert "name='twitter:card' content='summary_large_image'" in with_card
    assert f"name='twitter:image' content='{og_url}'" in with_card
    assert "og-image.png" not in with_card

    fallback = champion_shell_html(
        base_html, route=ROUTES[0], record={"bayes_wr": 0.531, "games": 12000},
        language="zh-Hant", shell_url="assets/app-shell.html", loader_url="assets/champion-shell.js",
        og_image="",
    )
    assert "https://arammeta.com/og-image.png?v=site" in fallback
    assert "name='twitter:card' content='summary'" in fallback


def test_write_spa_path_shells_wires_manifest_og_urls(tmp_path):
    root = tmp_path / "docs"
    root.mkdir(parents=True, exist_ok=True)
    index = root / "index.html"
    index.write_text(
        "<!doctype html><html lang='zh-Hant'><head><title>app</title>"
        "<meta name='description' content='summary'>"
        "<meta property='og:description' content='summary'>"
        "<meta name='twitter:description' content='summary'>"
        "<link rel='canonical' href='https://arammeta.com/'>"
        "<meta property='og:url' content='https://arammeta.com/'>"
        "<meta property='og:image' content='https://arammeta.com/og-image.png?v=site'>"
        "<meta property='og:image:width' content='512'>"
        "<meta property='og:image:height' content='512'>"
        "<meta name='twitter:card' content='summary'>"
        "<meta name='twitter:image' content='https://arammeta.com/og-image.png?v=site'>"
        "<script>window.__ARAM_BUILD__={\"patchLabel\":\"patch 26.21\",\"buildDate\":\"2026-12-14\"}</script>"
        "</head><body>FULL_SPA</body></html>",
        encoding="utf-8",
    )
    (root / "champions").mkdir(parents=True, exist_ok=True)
    (root / "champions" / MANIFEST_NAME).write_text(json.dumps({
        "ahri/og.jpg": {"hash": "1111111111", "key": "k1", "patch": "26.21"},
        "ahri/og-en.jpg": {"hash": "2222222222", "key": "k2", "patch": "26.21"},
        "ahri/og-zh-cn.jpg": {"hash": "3333333333", "key": "k3", "patch": "26.21"},
    }), encoding="utf-8")

    write_spa_path_shells(
        index,
        site_url="https://arammeta.com/",
        og_image="https://arammeta.com/og-image.png?v=site",
        champion_routes=ROUTES,
        total_games=100000,
        patch_prefix="26.21",
        generate_og_cards=False,
    )
    zh_html = (root / "champions" / "ahri" / "index.html").read_text(encoding="utf-8")
    en_html = (root / "en" / "champions" / "ahri" / "index.html").read_text(encoding="utf-8")
    cn_html = (root / "zh-cn" / "champions" / "ahri" / "index.html").read_text(encoding="utf-8")
    aatrox_html = (root / "champions" / "aatrox" / "index.html").read_text(encoding="utf-8")

    assert "https://og.arammeta.com/champions/ahri/og.jpg?v=1111111111" in zh_html
    assert "https://og.arammeta.com/champions/ahri/og-en.jpg?v=2222222222" in en_html
    assert "https://og.arammeta.com/champions/ahri/og-zh-cn.jpg?v=3333333333" in cn_html
    assert "summary_large_image" in zh_html
    # Aatrox was not in manifest -> falls back to site-wide OG image.
    assert "https://arammeta.com/og-image.png?v=site" in aatrox_html
    assert "name='twitter:card' content='summary'" in aatrox_html


def test_static_publish_og_upload_hook_is_non_fatal(monkeypatch):
    from aram_nn.site.static_publish import upload_champion_og_cards

    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    assert upload_champion_og_cards(dry_run=True) == {"uploaded": False, "reason": "dry-run"}
    assert upload_champion_og_cards(dry_run=False) == {
        "uploaded": False, "reason": "CLOUDFLARE_API_TOKEN not set",
    }

    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "dummy-token")
    import aram_nn.site.og_upload as og_upload

    def boom(*_args, **_kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(og_upload, "deploy_og_cards_pages", boom)
    res = upload_champion_og_cards(dry_run=False)
    assert res["uploaded"] is False
    assert "network down" in res["reason"]

