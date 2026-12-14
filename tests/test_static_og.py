from __future__ import annotations

import json
from types import SimpleNamespace

from PIL import Image, ImageDraw

from aram_nn.site import static_og
from aram_nn.site.champion_og import _font


def _docs(tmp_path):
    docs = tmp_path / "docs"
    (docs / "assets" / "champ-icons").mkdir(parents=True)
    (docs / "assets" / "icons").mkdir(parents=True)
    for cid in (1, 2, 3, 4):
        Image.new("RGB", (64, 64), (200, 40 * cid, 90)).save(docs / "assets" / "champ-icons" / f"{cid}.webp")
    Image.new("RGB", (64, 64)).save(docs / "assets" / "champ-icons" / "1-circle.webp")
    Image.new("RGBA", (64, 64), (180, 120, 255, 255)).save(docs / "assets" / "icons" / "a_large.png")
    (docs / "api").mkdir()
    (docs / "api" / "tier-list.json").write_text(json.dumps({"augs": {
        "1": {"icon": "assets/icons/a_large.png", "rarity": "kPrismatic"},
        "2": {"icon": "assets/icons/missing_large.png", "rarity": "kGold"},
        "3": {"icon": "assets/icons/a_large.png", "rarity": "kSilver"},
    }}), encoding="utf-8")
    return docs


HEAD = (
    "<html><head><meta property='og:image' content='https://arammeta.com/og-image.png?v=1'>"
    "<meta property='og:image:width' content='512'><meta property='og:image:height' content='512'>"
    "<meta name='twitter:card' content='summary'>"
    "<meta name='twitter:image' content='https://arammeta.com/og-image.png?v=1'></head><body></body></html>"
)


def test_split_title_moves_text_after_colon_to_subtitle():
    assert static_og._split_title("拔劍吧：誰用最強，怎麼出裝") == ("拔劍吧", "誰用最強，怎麼出裝")
    assert static_og._split_title("Draw Your Sword: who abuses it") == ("Draw Your Sword", "Who abuses it")
    assert static_og._split_title("你以為的滾雪球，不是滾雪球") == ("你以為的滾雪球，不是滾雪球", "")


def test_wrap_never_starts_a_line_with_punctuation():
    draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    font = _font(88, "black")
    for width in range(420, 700, 20):
        lines = static_og._wrap(draw, "你以為的滾雪球，不是滾雪球", font, width, 4)
        assert lines, width
        assert all(line[0] not in static_og._PUNCT for line in lines)
        assert "".join(lines) == "你以為的滾雪球，不是滾雪球"


def test_walls_are_fixed_and_skip_grey_or_missing_icons(tmp_path):
    docs = _docs(tmp_path)
    champs = static_og._wall_sources(docs, "champions", "draft")
    assert champs == static_og._wall_sources(docs, "champions", "draft")
    assert all("circle" not in src for src in champs) and len(champs) == 4
    assert static_og._wall_sources(docs, "augments", "augments") == ["assets/icons/a_large.png"]
    assert static_og._wall_sources(docs, "items", "destiny")[0].startswith("https://ddragon.leagueoflegends.com/cdn/")


def test_card_specs_cover_every_locale_and_article(tmp_path):
    docs = _docs(tmp_path)
    articles = [
        SimpleNamespace(relative_dir="column", html_lang="zh-Hant", title="專欄"),
        SimpleNamespace(relative_dir="en/column/how-to-read", html_lang="en", title="How to read this tier list"),
    ]
    specs = {s["stem"]: s for s in static_og.card_specs(docs, articles=articles)}
    assert len(specs) == len(static_og.PAGES) * 3 + 1
    assert specs["champions"]["html"] == ["index.html", "champions/index.html"]
    assert specs["draft-zh-cn"]["html"] == ["zh-cn/draft/index.html"]
    assert specs["destiny-en"]["html"] == ["en/augments/weapon-of-destiny/index.html"]
    assert specs["column-how-to-read-en"]["html"] == ["en/column/how-to-read/index.html"]
    assert specs["augments"]["dark_tiles"] and not specs["champions"]["dark_tiles"]


def test_render_card_is_1200x630(tmp_path):
    docs = _docs(tmp_path)
    spec = static_og.card_specs(docs)[0]
    img = static_og.render_card(spec, docs, fetch=lambda url: Image.new("RGB", (64, 64)))
    assert img.size == (1200, 630)


def test_apply_swaps_og_tags_and_only_redraws_changed_cards(tmp_path, monkeypatch):
    docs = _docs(tmp_path)
    for rel in ("index.html", "en/draft/index.html"):
        (docs / rel).parent.mkdir(parents=True, exist_ok=True)
        (docs / rel).write_text(HEAD, encoding="utf-8")
    drawn: list[str] = []

    def fake_render(spec, _docs, _fetch=None):
        drawn.append(spec["stem"])
        return Image.new("RGB", (1200, 630), (243, 245, 249))

    monkeypatch.setattr(static_og, "render_card", fake_render)

    written = static_og.apply_static_og_cards(docs, site_url="https://arammeta.com/")
    assert len(drawn) == len(static_og.PAGES) * 3
    html = (docs / "index.html").read_text(encoding="utf-8")
    manifest = json.loads((docs / "og" / "cards.json").read_text(encoding="utf-8"))
    url = f"https://arammeta.com/og/champions.jpg?v={manifest['champions']['hash']}"
    assert f"og:image' content='{url}'" in html and f"twitter:image' content='{url}'" in html
    assert "og-image.png" not in html and "content='512'" not in html
    assert "og:image:width' content='1200'" in html and "summary_large_image" in html
    assert "/og/draft-en.jpg" in (docs / "en" / "draft" / "index.html").read_text(encoding="utf-8")
    assert docs / "og" / "cards.json" in written

    # Second build: nothing redrawn, HTML stays byte-identical.
    drawn.clear()
    assert static_og.apply_static_og_cards(docs, site_url="https://arammeta.com/") == []
    assert drawn == [] and (docs / "index.html").read_text(encoding="utf-8") == html

    # Copy change redraws only that card.
    monkeypatch.setitem(static_og.PAGES["draft"][2], "en", ("ARAM Mayhem", "Draft", "New line"))
    static_og.apply_static_og_cards(docs, site_url="https://arammeta.com/")
    assert drawn == ["draft-en"]


def test_apply_is_a_no_op_for_local_previews(tmp_path):
    docs = _docs(tmp_path)
    (docs / "index.html").write_text(HEAD, encoding="utf-8")
    assert static_og.apply_static_og_cards(docs, site_url="") == []
    assert (docs / "index.html").read_text(encoding="utf-8") == HEAD
    assert not (docs / "og").exists()
