import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_site_assets import plan, render_site_script, version


def test_versioned_assets_update_hidden_inline_and_nested_app_hash(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    css = "a{}\n/* ===== Player history lookup ===== */\nb{}"
    js = "const ARTICLES = [\n];\nconst ITEM_FILTER_ROLES = __ITEM_ROLES__;"
    bundle = render_site_script(js, payload_expr="", meta_pick_api_url="", item_roles={"1": ["Mage"]})
    (assets / "site.css").write_text("a{}\n")
    (assets / "site.js").write_text(bundle, encoding="utf8")
    app = assets / "app-shell.html"
    app.write_text("assets/site.js?v=" + version(bundle))
    page = tmp_path / "index.html"
    page.write_text("assets/site.css?v=000000000000 assets/app-shell.html?v=111111111111")
    hidden = tmp_path / "p/player-history/index.html"
    hidden.parent.mkdir(parents=True)
    hidden.write_text(f"<style>{css}</style>")
    changes = {"site.css": (css, "x{}" + css), "site.js": (js, "/* edit */" + js)}
    out = plan(tmp_path, changes)
    assert version("x{}a{}\n").encode() in out[page]
    assert hashlib.sha256(out[app]).hexdigest()[:12].encode() in out[page]
    assert b"x{}" in out[hidden]
    assert b"Mage" in out[assets / "site.js"]
    assert not any("api" in p.parts for p in out)
    assert b"x{}" not in hidden.read_bytes()


def test_mismatched_snapshot_fails_before_writing(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    css = "a{}\n/* ===== Player history lookup ===== */"
    (assets / "site.css").write_text("stale")
    with pytest.raises(ValueError, match="HEAD"):
        plan(tmp_path, {"site.css": (css, "b{}" + css)})
    assert (assets / "site.css").read_text() == "stale"


def test_public_css_keeps_win_rate_scale():
    from tierlist_render import _read_site_template, _retire_player_history_css

    css = _retire_player_history_css(_read_site_template("site.css"))
    for tone in ("flat", "small", "pos", "high", "neg"):
        assert any(
            all(selector in line for selector in (".dw-gain", ".dw-slot-d", ".change-delta", ".is-" + tone))
            for line in css.splitlines()
        )
    assert ".aug .awr.wr-6" in css


def test_public_css_keeps_champion_controls_and_mobile_banner():
    from tierlist_render import _read_site_template, _retire_player_history_css

    css = _retire_player_history_css(_read_site_template("site.css"))
    assert '.champ-hero[data-tier="T1"]' in css
    assert '.detail .quick-route-choices button[aria-pressed="true"]' in css
    assert '[data-ad-host="mobile-t3"]' in css
