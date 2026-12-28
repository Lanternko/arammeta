import json
import re

from aram_nn.site.destiny_page import (
    _lift_class,
    _signed,
    champion_destiny_details,
    destiny_rows,
    destiny_faqs,
    destiny_summary,
    destiny_traps,
    destiny_view_model,
    render_destiny_adsense_tag,
    write_destiny_pages,
)


def _payload():
    return {
        "patch_prefix": "16.23", "ddv": "16.23.1",
        "augs": {
            "3081": {
                "icon": "assets/icons/destiny.png",
                "rarity": "kGold",
                "name_zh": "命定武器",
                "name_en": "Weapon of Destiny",
                "desc_zh": "你的第一個傳說道具會變成命定武器。",
                "desc_en": "Your first Legendary Item becomes the Weapon of Destiny.",
                "wr": 0.5241,
                "lift": 0.0249,
                "pick": 0.6956,
                "g": 3255020,
                "slots": [
                    [1881807, 0.5273, 0.0272, 1],
                    [1230567, 0.5200, 0.0198, 1],
                    [127334, 0.5185, 0.0184, 1],
                    [11502, 0.4906, -0.0056, 1],
                ],
            }
        },
        "itemLut": {"3115": {"e": "Nashor", "z": "Nashor"}, "3089": {"e": "Rabadon's Deathcap", "z": "死亡之帽"}, "3032": {"e": "Yun Tal", "z": "芮蘭颶風箭"}},
        "champs": {
            "10": {"name_zh": "凱爾", "name_en": "Kayle", "alias": "Kayle", "tags": ["Marksman"], "wr": 0.512,
                   "destinyItem": {"id": 3032, "lift": 0.066, "wr": 0.612, "pick": 0.254,
                                   "alt": {"id": 3089, "lift": 0.05},
                                   "items": [{"id": 3089, "lift": -0.031, "wr": 0.55, "pick": 0.61},
                                             {"id": 3032, "lift": 0.066, "wr": 0.612, "pick": 0.254}]}},
            "1": {"name_zh": "安妮", "name_en": "Annie", "alias": "Annie", "tags": ["Mage"], "wr": 0.505,
                  "destinyItem": {"id": 3089, "lift": 0.09, "prev": True}},
            "2": {"name_zh": "歐拉夫", "name_en": "Olaf", "alias": "Olaf", "tags": ["Fighter"], "wr": 0.495},
        },
    }


def _data(page):
    return json.loads(re.search(r"id='dw-data'>(.*?)</script>", page)[1].replace("<\\/", "</"))


def test_destiny_pages_list_each_champion_in_three_locales(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    (tmp_path / "api" / "names-zh-cn.json").write_text(
        json.dumps({"champs": {"10": "凯尔"}, "items": {"3089": "灭世者的死亡之帽"}}), encoding="utf-8")
    (tmp_path / "champions" / "kayle").mkdir(parents=True)
    (tmp_path / "api" / "champions").mkdir()
    (tmp_path / "api" / "champions" / "10.json").write_text(json.dumps({
        "poolAugments": [{"id": 1054, "wr": 0.6}, {"id": 3081, "g": 999, "wr": 0.583}],
        "items": {"top": [{"items": [{"id": 3032}, {"id": 3089}]},
                          {"items": [{"id": 3089}, {"id": 3115}]}]},
    }), encoding="utf-8")

    pages = write_destiny_pages(tmp_path)

    assert len(pages) == 3
    for page in pages:
        view = json.loads(page.with_name("view.json").read_text(encoding="utf-8"))
        assert list(view["champs"]) == ["1", "10"]
        assert "class='dw-page'" in view["layout"] and "<script" not in view["layout"]
    assert (tmp_path / "augments/weapon-of-destiny/view.js").is_file()
    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "<h1>命定武器</h1>" in zh
    assert zh.count("class='dw-tile'") == 2 and "歐拉夫" not in zh
    assert zh.index("安妮") < zh.index("凱爾")  # strongest gain first
    assert "<span class='dw-tile-v is-hot'>+6.6%</span>" in zh
    # The portrait is a real link; view.js opens the comparison sheet over it.
    assert "data-c='10' aria-haspopup='dialog' title='凱爾' href='/champions/kayle/'" in zh
    assert "/champions/annie/" not in zh and "<button type='button' class='dw-tile' data-c='1'" in zh
    assert "href='https://arammeta.com/augments/weapon-of-destiny/'" in zh
    assert zh.count("rel='alternate'") == 4 and "noindex" not in zh
    assert "role-seg-bar role-chip-bar" in zh and "role-seg-icon role-seg-mage" in zh
    assert "class='search-wrap dw-search-wrap'" in zh
    view = _data(zh)
    kayle, annie = view["champs"]["10"], view["champs"]["1"]
    assert "火女" in annie["k"] and annie["t"] == ["Mage"] and annie["prev"] == 1
    assert kayle["r"] == "3032" and kayle["i"][0] == ["3089", 0.55, 0.61, -0.031]
    assert kayle["f"] == ["3089", "3115"]  # duplicate first item skipped, next pair fills slot three
    assert "999" not in json.dumps(kayle) and "0.583" not in json.dumps(kayle)
    cn = (tmp_path / "zh-cn/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "<html lang='zh-Hans'>" in cn and "凯尔" in cn and "灭世者的死亡之帽" in cn
    assert "href='/zh-cn/champions/kayle/'" in cn
    en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "Rabadon&#x27;s Deathcap" in en and "Kayle" in en


def test_destiny_pages_skip_without_payload(tmp_path):
    assert write_destiny_pages(tmp_path) == []


def test_destiny_view_model_extracts_summary_slots_and_omits_raw_counts():
    vm = destiny_view_model(_payload(), {}, locale="en", champion_slugs={"kayle"})
    summary = vm["summary"]
    assert summary["id"] == "3081"
    assert summary["patch"] == "26.23"
    assert summary["rarity"] == "kGold"
    assert summary["win_rate"] == 0.5241
    assert summary["lift"] == 0.0249
    assert summary["pick_rate"] == 0.6956
    assert len(summary["slots"]) == 4
    assert summary["slots"][0] == {"slot": 1, "win_rate": 0.5273, "lift": 0.0272, "positive": True}
    assert summary["slots"][3] == {"slot": 4, "win_rate": 0.4906, "lift": -0.0056, "positive": False}
    # Policy A2: raw sample counts must not leak into view-model summary or FAQs.
    serialized = json.dumps({"summary": summary, "faqs": vm["faqs"]}, ensure_ascii=False)
    assert "3255020" not in serialized and "1881807" not in serialized
    assert vm["rows"][0]["champ_wr"] == 0.505
    assert vm["rows"][1]["item_ids"] == ["3032", "3089"]


def test_destiny_seo_titles_and_faq_jsonld_in_three_locales(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    write_destiny_pages(tmp_path)

    en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "<title>Weapon of Destiny Best Items — ARAM Mayhem Patch 26.23 · arammeta</title>" in en
    assert "og:locale' content='en_US'" in en
    assert "twitter:card' content='summary'" in en
    assert "3255020" not in en and "1881807" not in en

    ld_blocks = re.findall(r"<script type='application/ld\+json'>(.*?)</script>", en)
    assert len(ld_blocks) == 2
    faq_ld = json.loads(ld_blocks[1])
    assert faq_ld["@type"] == "FAQPage"
    assert len(faq_ld["mainEntity"]) == 3
    assert "52.7%" in faq_ld["mainEntity"][1]["acceptedAnswer"]["text"]
    assert "49.1%" in faq_ld["mainEntity"][1]["acceptedAnswer"]["text"]

    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "<title>命定武器推薦裝備 — ARAM 大亂鬥 26.23 · arammeta</title>" in zh
    cn = (tmp_path / "zh-cn/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "<title>命定武器推荐装备 — 海克斯大乱斗 26.23 · arammeta</title>" in cn

    faqs_zh = destiny_faqs(destiny_summary(_payload(), locale="zh-Hant"), locale="zh-Hant")
    assert len(faqs_zh) == 3 and "52.7%" in faqs_zh[1]["answer"]


def test_destiny_adsense_is_opt_in_and_production_only(tmp_path):
    assert render_destiny_adsense_tag(site_url="https://arammeta.com", include_adsense=False) == ""
    assert render_destiny_adsense_tag(site_url="https://preview.example", include_adsense=True) == ""
    tag = render_destiny_adsense_tag(site_url="https://arammeta.com/", include_adsense=True)
    assert "ca-pub-8593280194977470" in tag

    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    write_destiny_pages(tmp_path, site_url="https://arammeta.com")
    default_en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "ca-pub-8593280194977470" not in default_en
    assert "<div class='dw-ad'></div>" in default_en

    write_destiny_pages(tmp_path, site_url="https://arammeta.com", include_adsense=True)
    enabled_en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "ca-pub-8593280194977470" in enabled_en
    # One unit, requested by script when the reader gets near it.
    assert enabled_en.count("data-ad-slot='7781013866'") == 1 and "IntersectionObserver" in enabled_en
    assert enabled_en.index("class='dw-results'") < enabled_en.index("class='dw-ad'") < enabled_en.index("class='dw-board'")


def test_destiny_page_uses_supplied_site_header(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    header = "<header class='site-header'><a class='nav-tab active' aria-current='page' id='nav-destiny'>命定武器</a></header>"
    write_destiny_pages(tmp_path, header_html={"zh-Hant": header})
    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert header in zh and "classic-status-languages" not in zh
    en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "classic-status-languages" in en  # locale without a header keeps the fallback


def test_static_site_header_marks_destiny_tab_active():
    from tierlist_render import static_site_header_html

    zh = static_site_header_html("zh", active_id="nav-destiny")
    assert "class='nav-tab active' aria-current='page' id='nav-destiny'" in zh
    assert "role='tablist'" not in zh and "href='/champions/'" in zh
    en = static_site_header_html("en", active_id="nav-destiny")
    assert "href='/en/augments/weapon-of-destiny/'" in en


def test_traps_start_from_the_most_picked_item(tmp_path):
    data = _payload()
    rows = destiny_rows(data, {}, locale="zh-Hant")
    assert [(t["row"]["cid"], t["most"]["id"]) for t in destiny_traps(rows)] == [("10", "3089")]
    # A rarely built item is never a trap, however badly it does.
    item = data["champs"]["10"]["destinyItem"]
    item["items"][0]["pick"] = .02
    assert destiny_traps(destiny_rows(data, {}, locale="zh-Hant")) == []
    # A small loss is noise, and an endorsed-nothing champion has no better item to show.
    item["items"][0].update(pick=.61, lift=-.004)
    assert destiny_traps(destiny_rows(data, {}, locale="zh-Hant")) == []
    item["items"][0]["lift"] = -.031
    item["commonOnly"] = True
    assert destiny_traps(destiny_rows(data, {}, locale="zh-Hant")) == []

    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    write_destiny_pages(tmp_path)
    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    trap = zh[zh.index("class='dw-trap' data-c='10'"):]
    assert trap.index("<b>55.0%</b><small>61.0%</small>") < trap.index("<b>61.2%</b><small>25.4%</small>")


def test_destiny_page_renders_rounds_faq_footer_and_beacon(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    write_destiny_pages(tmp_path, footer_html={"zh-Hant": "<footer class='directory'>x</footer>"})

    en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    # Three questions match the FAQPage JSON-LD; the fourth fold is the method.
    assert "<section class='dw-faq'" in en and en.count("class='dw-faq-item'") == 4
    assert "How does Weapon of Destiny work in ARAM Mayhem?" in en
    assert "officially involved in" in en
    assert "static.cloudflareinsights.com/beacon.min.js" in en
    assert ">Round 1<" in en and ">52.7%</text>" in en
    assert "class='dw-ln-v is-low'>49.1%</text>" in en  # under 50% is red
    assert "3255020" not in en and "1881807" not in en

    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "static.cloudflareinsights.com/beacon.min.js" in zh
    assert "第1回合" in zh and "第4回合" in zh and "常見問題" in zh
    assert "<footer class='directory'>x</footer><div class='disclaimer'>" in zh
    assert "正式參與製作或管理" in zh


def test_static_footer_speaks_one_language():
    from tierlist_render import static_site_footer_html

    for key, prefix, word in (("zh", "", "英雄排行"), ("zh-CN", "/zh-cn", "海克斯排行"), ("en", "/en", "Champions")):
        footer = static_site_footer_html(key, build_date="2026-12-23", patch="26.24")
        assert f"href='{prefix}/augments/'" in footer and word in footer and "26.24" in footer
        assert "data-i18n" not in footer and "data-href" not in footer
        assert "id='feedback-fab" not in footer and "class='feedback-fab-tip'" in footer


def test_lift_colors_follow_displayed_points():
    assert [_lift_class(v) for v in (-.01, -.0001, 0, .008, .03, .069, .07)] == [
        "is-neg", "is-flat", "is-flat", "is-small", "is-pos", "is-pos", "is-high",
    ]
    assert _signed(-.0001) == _signed(0) == "0.0%"

def test_three_item_build_prefers_destiny_then_matching_core_then_singles():
    data = _payload()
    data["itemLut"]["100"] = {"e": "Other", "z": "Other"}
    pick = data["champs"]["10"]["destinyItem"]
    detail = {"pairs": [["100", "3089"], ["3032", "3115"]], "singles": [["3089"]]}

    def build():
        rows = destiny_rows(data, {}, locale="en", details={"10": detail})
        return [it["id"] for row in rows if row["cid"] == "10" for it in row["build"]]

    assert build() == ["3032", "3115", "100"]
    detail["triples"] = [["3032", "3089", "100"], ["3032", "3115", "3089"]]
    assert build() == ["3032", "3089", "100"]
    pick["followups"] = [3115]
    assert build() == ["3032", "3115", "3089"]
    pick["followups"] = [3089, 3115]
    assert build() == ["3032", "3089", "3115"]
    data["itemLut"]["226668"] = {"e": "Upgrade", "z": "Upgrade"}
    pick["followups"] = [3032, 99999, 226668]
    detail["triples"] = []
    detail["pairs"] = [["3032", "3115"]]
    assert build() == ["3032", "3115", "3089"]
    detail["singles"] = []
    assert build() == []

def test_core_fallback_requires_observed_triple():
    detail = champion_destiny_details({"itemClusters": {"groups": [{
        "core": [{"id": 1}, {"id": 2}],
        "options": [{"id": 3, "exactGames": 149}, {"id": 4, "exactGames": 150}],
    }]}})
    assert detail["triples"] == [["1", "2", "4"]]


def test_estimate_explains_baseline_and_does_not_endorse_common_only(tmp_path):
    data = _payload()
    data["champs"] = {"10": data["champs"]["10"]}
    data["champs"]["10"]["destinyItem"].update(baseline=.5501, commonOnly=True, lift=-.012)
    (tmp_path / "api").mkdir()
    (tmp_path / "api/tier-list.json").write_text(json.dumps(data), encoding="utf-8")
    write_destiny_pages(tmp_path)
    page = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "沒有特別推薦" in page and "每場只計一件" in page
    assert "class='dw-tile-v" not in page  # no number without a suggestion
    assert _data(page)["champs"]["10"]["r"] == "" and _data(page)["champs"]["10"]["b"] == .5501
