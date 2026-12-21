import json
import re

from aram_nn.site.destiny_page import (
    _lift_class,
    _signed,
    champion_destiny_details,
    destiny_common_items,
    destiny_rows,
    destiny_faqs,
    destiny_summary,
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
        assert [r[0] for r in view["rows"]] == ["1", "10"]
        assert "class='dw-list'></ul>" in view["layout"]
        assert "<script" not in view["layout"]
        assert "class='dw-row'" not in view["layout"]
        assert "destinyItem" not in view
    assert (tmp_path / "augments/weapon-of-destiny/view.js").is_file()
    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "<h1>命定武器</h1>" in zh
    assert zh.count("class='dw-row'") == 2 and "歐拉夫" not in zh
    assert zh.index("安妮") < zh.index("凱爾")  # strongest gain first
    assert "+6.6%" in zh and "上版資料" in zh
    build = zh[zh.index("<ol class='dw-build'>"):]
    steps = build[:build.index("</ol>")]
    assert steps.count("<span aria-hidden='true'>&gt;</span>") == steps.count("<li>") - 1
    assert steps.endswith("</span></li>") and not steps.endswith("&gt;</span></li>")
    assert "href='/champions/kayle/'" in zh and "/champions/annie/" not in zh
    assert "版本 26.23" in zh
    assert "href='https://arammeta.com/augments/weapon-of-destiny/'" in zh
    assert zh.count("rel='alternate'") == 4 and "noindex" not in zh
    assert "class='dw-common-btn'" in zh
    assert "data-item='3089' aria-pressed='false'" in zh
    assert "data-item='3032' aria-pressed='false'" in zh
    assert zh.count("data-item='3089'") >= 2
    assert "role-seg-bar role-chip-bar" in zh
    assert "role-seg-icon role-seg-mage" in zh
    assert "class='search-wrap dw-search-wrap'" in zh
    assert "data-tags='Mage'" in zh
    assert "火女" in zh  # nickname alias included in search keys
    # Column order: champion > first item > alternative > gain > pick-rate meter.
    assert "<span>英雄</span><span></span><span></span>" in zh and "<div class='dw-sec'>建議出裝</div>" in zh
    kayle = zh[zh.rindex("<li class='dw-row'", 0, zh.index("href='/champions/kayle/'")):]
    kayle = kayle[:kayle.index("</details>")]
    # Visible summary is icons in priority order; names and build path sit in the dropdown.
    summary, more = kayle.split("</summary>", 1)
    order = [summary.index(c) for c in ("dw-champ", "dw-best", "dw-alt", "dw-gain", "dw-heat")]
    assert order == sorted(order)
    assert "dw-build" not in summary and "dw-build" in more and "class='dw-more'" in more
    assert "61.2%" not in summary and "61.2%" in more  # full win rate only when opened
    assert "58.3%" not in kayle and "999" not in kayle
    build = more[more.index("<ol class='dw-build'>"):]
    assert build[:build.index("</ol>")].count("<li>") == 3  # duplicate first item skipped, next pair fills slot three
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
    common = destiny_common_items(vm["rows"], limit=2)
    assert len(common) == 2 and common[0]["champion_count"] == 1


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

    write_destiny_pages(tmp_path, site_url="https://arammeta.com", include_adsense=True)
    enabled_en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "ca-pub-8593280194977470" in enabled_en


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


def test_destiny_rows_show_item_win_rate_with_gain_and_pick_rate(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    write_destiny_pages(tmp_path)
    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    # Collapsed row: one colored gain number plus a 3-step pick-rate meter
    # (25.4% is under the 30% cut, so one bar lights); exact rate in the tooltip.
    assert "<span class='dw-gain is-pos'>+6.6%</span>" in zh
    assert "<span class='dw-heat' data-lv='1' title='選用率 25.4%'" in zh
    assert "<span class='dw-heat' aria-hidden='true'></span>" in zh  # no pick data: empty meter
    # Dropdown item table, in payload order; the engine's picks are tagged and the
    # pick-rate bar is drawn to scale.
    kayle = zh[zh.index("data-item='3032'><details>"):]
    assert kayle.split("</summary>", 1)[0].count("width:40px;height:40px") == 2
    assert "<span class='dw-alt'><span class='dw-or' aria-hidden='true'>/</span><span class='sr-only'>或</span>" in kayle
    kayle = kayle[:kayle.index("</details>")]
    assert "› 英雄頁" not in kayle and ">推定首件</div>" not in kayle
    table = kayle[kayle.index("<ol class='dw-items'>"):]
    assert table.index("死亡之帽") < table.index("芮蘭颶風箭")
    assert "<b>55.0%</b><span class='dw-lift is-neg'>(-3.1%)</span>" in table
    assert "style='width:100.0%'" in table and "style='width:41.6%'" in table
    assert ">61.0%</span>" in table and ">25.4%</span>" in table
    assert table.count("class='dw-tag'") == 2
    assert "dw-c-wr is-strong'><b>61.2%" in table
    assert "dw-c-wr'><b>55.0%" in table  # negative lift stays neutral



def test_destiny_page_renders_slots_visible_faq_footer_and_beacon(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "tier-list.json").write_text(json.dumps(_payload()), encoding="utf-8")
    write_destiny_pages(tmp_path)

    en = (tmp_path / "en/augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    # 1. Visible FAQ matches FAQPage JSON-LD
    assert "<section class='dw-faq'" in en
    assert en.count("class='dw-faq-item'") == 3
    assert "How does Weapon of Destiny work in ARAM Mayhem?" in en
    # 2. Standard footer with privacy, about, and Riot disclaimer
    assert "<footer class='page-footer dw-footer'>" in en
    assert "href='/privacy/'" in en and "href='/about/'" in en and "href='/en/augments/'" in en
    assert "Riot Games" in en
    # 3. Cloudflare Web Analytics beacon
    assert "static.cloudflareinsights.com/beacon.min.js" in en
    # 4. Round 1-4 slot strength strip (no raw game counts)
    assert "<section class='dw-slots'" in en
    assert "dw-crumb" not in en and "dw-slot-all" not in en
    assert "Overall win rate" in en and en.index("dw-method") > en.index("dw-table")
    assert ">R1<" in en and "52.7%" in en
    assert "dw-slot-neg" in en and ">R4<" in en and "-0.6%" in en
    assert "3255020" not in en and "1881807" not in en

    zh = (tmp_path / "augments/weapon-of-destiny/index.html").read_text(encoding="utf-8")
    assert "static.cloudflareinsights.com/beacon.min.js" in zh
    assert "第1回合" in zh and "第4回合" in zh and "常見問題" in zh
    assert "<footer class='page-footer dw-footer'>" in zh
    assert "每隻英雄第一件該出什麼" not in zh
    assert "<span>第一件</span>" not in zh and "<span>或</span>" not in zh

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
    assert ">勝率 55.0%</span>" in page and "常見首件" in page
    assert "每場只計一件" in page and "class='dw-tag'" not in page


def test_six_common_items_by_default():
    rows = [{"best": {"id": str(i), "name": str(i), "icon": "", "lift": 0}} for i in range(7)]
    assert len(destiny_common_items(rows)) == 6
