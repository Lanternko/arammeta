"""Static 命定武器 (Weapon of Destiny, augment 3081) page: best first item per champion.

Built from the already-published ``api/tier-list.json`` so shell-only builds can
write it without touching the database.
"""
from __future__ import annotations

import hashlib
import html
import json
from collections import Counter
from pathlib import Path

from aram_nn.site.analytics import tracked_page
from aram_nn.site.item_families import DESTINY_FOLLOWUP_EXCLUSIONS, STACKED_ITEM_IDS
from aram_nn.site.champion_search import (
    ROLE_LABELS,
    ROLE_ORDER,
    champion_search_blob,
)


DESTINY_AUGMENT_ID = "3081"
DESTINY_SLUG = "augments/weapon-of-destiny"
ADSENSE_SITE_ORIGIN = "https://arammeta.com"
ADSENSE_CLIENT_ID = "ca-pub-8593280194977470"
_CF_ANALYTICS_TOKEN = "483cb89af9ee4d1da31ce69cee310b49"
MIN_EXACT_BUILD_GAMES = 150
HEAT_MID = 0.30
HEAT_HIGH = 0.60
_COPY = {
    "zh-Hant": {
        "more": "展開", "m_best": "推薦", "m_alt": "", "m_build": "建議出裝", "m_page": "英雄頁", "h1": "命定武器", "m_item": "裝備", "m_rec": "推薦",
        "prefix": "", "language": "語言", "theme": "切換主題",
        "crumb": "增幅", "title": "命定武器推薦裝備",
        "page_title": "命定武器推薦裝備：每隻英雄第一件出什麼",
        "title_with_patch": "命定武器推薦裝備 — ARAM 大亂鬥 {patch}",
        "title_no_patch": "命定武器推薦裝備 — ARAM 大亂鬥",
        "description": "ARAM 大亂鬥增幅「命定武器」該配哪件裝備？每隻英雄第一件傳說裝備推薦、勝率差與各回合強度。",
        "lede": "以結算裝備欄從左到右第一件合格傳說裝推定首件，每場只計一件。移動裝備可能影響判定。勝率差以該英雄本版整體勝率為基準。",
        "h_champ": "英雄", "h_best": "", "h_alt": "", "h_lift": "勝率差", "h_wr": "勝率", "h_build": "出裝", "h_pick": "選用率",
        "t_pick": "可推定首件的命定武器場次中，此裝備所占比例",
        "t_lift": "相對英雄本版整體勝率的差值", "t_wr": "推定首件的勝率與英雄本版整體勝率差",
        "t_build": "命定武器裝備與後續常見核心出裝",
        "common": "熱門裝備", "champs": "隻", "search": "搜尋英雄",
        "role_group": "依職業篩選",
        "slots_title": "回合勝率", "overall": "整體", "slot_fmt": "第{n}回合",
        "faq_title": "常見問題",
        "nav_home": "英雄排行", "nav_augments": "增幅排行", "nav_pools": "增幅池", "nav_about": "關於", "nav_privacy": "隱私權",
        "footer_nav": "站務連結",
        "disclaimer": "arammeta 並未獲 Riot Games 認可，也不代表 Riot Games 或任何正式參與管理 Riot Games 相關資產者的觀點。Riot Games 及所有相關資產皆為 Riot Games, Inc. 的商標或註冊商標。",
        "or": "", "prev": "上版資料", "version": "版本", "empty": "找不到這隻英雄",
    },
    "zh-Hans": {
        "more": "展开", "m_best": "推荐", "m_alt": "", "m_build": "建议出装", "m_page": "英雄页", "h1": "命定武器", "m_item": "装备", "m_rec": "推荐",
        "prefix": "/zh-cn", "language": "语言", "theme": "切换主题",
        "crumb": "海克斯", "title": "命定武器推荐装备",
        "page_title": "命定武器推荐装备：每个英雄第一件出什么",
        "title_with_patch": "命定武器推荐装备 — 海克斯大乱斗 {patch}",
        "title_no_patch": "命定武器推荐装备 — 海克斯大乱斗",
        "description": "海克斯大乱斗「命定武器」该配哪件装备？每个英雄第一件传说装备推荐、胜率差与各回合强度。",
        "lede": "以结算装备栏从左到右第一件符合条件的传说装备推定首件，每场只计一件。移动装备可能影响判断。胜率差以该英雄本版本整体胜率为基准。",
        "h_champ": "英雄", "h_best": "", "h_alt": "", "h_lift": "胜率差", "h_wr": "胜率", "h_build": "出装", "h_pick": "选用率",
        "t_pick": "可推定首件的命定武器场次中，该装备所占比例",
        "t_lift": "相对英雄本版本整体胜率的差值", "t_wr": "推定首件的胜率与英雄本版本整体胜率差",
        "t_build": "命定武器装备与后续常见核心出装",
        "common": "热门装备", "champs": "个", "search": "搜索英雄",
        "role_group": "按职业筛选",
        "slots_title": "回合胜率", "overall": "整体", "slot_fmt": "第{n}回合",
        "faq_title": "常见问题",
        "nav_home": "英雄排行", "nav_augments": "海克斯排行", "nav_pools": "海克斯池", "nav_about": "关于", "nav_privacy": "隐私权",
        "footer_nav": "站务链接",
        "disclaimer": "arammeta 并未获 Riot Games 认可，也不代表 Riot Games 或任何正式参与管理 Riot Games 相关资产者的观点。Riot Games 及所有相关资产皆为 Riot Games, Inc. 的商标或注册商标。",
        "or": "", "prev": "上版数据", "version": "版本", "empty": "找不到这个英雄",
    },
    "en": {
        "more": "Details", "m_best": "Pick", "m_alt": "", "m_build": "Suggested build", "m_page": "Champion page", "h1": "Weapon of Destiny", "m_item": "Item", "m_rec": "Pick",
        "prefix": "/en", "language": "Language", "theme": "Toggle theme",
        "crumb": "Augments", "title": "Weapon of Destiny: Best Item",
        "page_title": "Weapon of Destiny: Best First Item for Every Champion",
        "title_with_patch": "Weapon of Destiny Best Items — ARAM Mayhem Patch {patch}",
        "title_no_patch": "Weapon of Destiny Best Items — ARAM Mayhem",
        "description": "Best first Legendary item for every champion with the LoL ARAM Mayhem Weapon of Destiny augment, based on popularity and win-rate gain with round-by-round strength.",
        "lede": "We estimate one first item per game from the leftmost eligible Legendary at game end. Moving items can affect this estimate. Differences are measured against the champion’s overall win rate this patch.",
        "h_champ": "Champion", "h_best": "", "h_alt": "", "h_lift": "Diff.", "h_wr": "Win rate", "h_build": "Build", "h_pick": "Pick rate",
        "t_pick": "Share among identifiable first items for this champion with Weapon of Destiny",
        "t_lift": "Difference from champion win rate this patch", "t_wr": "Estimated first-item win rate and difference from champion win rate",
        "t_build": "Destiny item and common core follow-up build",
        "common": "Top items", "champs": "", "search": "Search champion",
        "role_group": "Filter by role",
        "slots_title": "By round", "overall": "All", "slot_fmt": "R{n}",
        "faq_title": "FAQ",
        "nav_home": "Tier List", "nav_augments": "Augments", "nav_pools": "Augment Pools", "nav_about": "About", "nav_privacy": "Privacy",
        "footer_nav": "Site links",
        "disclaimer": "This site isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing League of Legends. League of Legends and Riot Games are trademarks or registered trademarks of Riot Games, Inc. League of Legends © Riot Games, Inc.",
        "or": "", "prev": "previous patch", "version": "Patch", "empty": "No champion found",
    },
}
_LANG_NAMES = ("繁體中文", "简体中文", "English")


def _lift_class(value: float) -> str:
    """Visual bands in displayed percentage points, independent of ranking."""
    points = float(f"{value * 100:.1f}")
    if points == 0:
        return "is-flat"
    if points < 0:
        return "is-neg"
    if points < 3:
        return "is-small"
    return "is-pos" if points < 7 else "is-high"


def _signed(x: float) -> str:
    if _lift_class(x) == "is-flat":
        return "0.0%"
    return f"{'+' if x >= 0 else ''}{x * 100:.1f}%"


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def _safe_float(value) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _display_patch(patch_prefix: str) -> str:
    """Riot's public numbering: internal 16.23 is patch 26.23."""
    major, _, minor = str(patch_prefix or "").partition(".")
    return f"{int(major) + 10}.{minor}" if major.isdigit() and minor else str(patch_prefix or "")


def _cloudflare_beacon_tag() -> str:
    """Return the canonical Cloudflare Web Analytics beacon script."""
    try:
        from aram_nn.site.analytics import cloudflare_beacon_tag
        return cloudflare_beacon_tag()
    except ImportError:
        cf_config = html.escape(json.dumps({"token": _CF_ANALYTICS_TOKEN}), quote=True)
        return (
            "<script defer src='https://static.cloudflareinsights.com/beacon.min.js' "
            f"data-cf-beacon='{cf_config}'></script>"
        )


def render_destiny_adsense_tag(*, site_url: str = "", include_adsense: bool = False) -> str:
    """Return the production-only AdSense script when explicitly enabled.

    Gated behind ``include_adsense=True`` so AdSense is not emitted until page
    quality / UI upgrades are ready, and restricted to the live origin so
    preview or local builds never load live ads.
    """
    if not include_adsense:
        return ""
    if (site_url or "").strip().rstrip("/") != ADSENSE_SITE_ORIGIN:
        return ""
    client = html.escape(ADSENSE_CLIENT_ID, quote=True)
    return (
        "<script async "
        f"src='https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={client}' "
        "crossorigin='anonymous'></script>"
    )


def destiny_summary(data: dict, *, locale: str) -> dict:
    """Extract augment-level decision stats for Weapon of Destiny (no raw game counts)."""
    aug = (data.get("augs") or {}).get(DESTINY_AUGMENT_ID) or {}
    if locale == "en":
        name = aug.get("name_en") or aug.get("name") or "Weapon of Destiny"
        desc = aug.get("desc_en") or aug.get("desc") or ""
    else:
        name = aug.get("name_zh") or aug.get("name") or "命定武器"
        desc = aug.get("desc_zh") or aug.get("desc") or ""

    slots: list[dict] = []
    for idx, entry in enumerate(aug.get("slots") or [], start=1):
        if not isinstance(entry, (list, tuple)) or len(entry) < 3:
            continue
        wr = _safe_float(entry[1])
        lift = _safe_float(entry[2])
        if wr is None or lift is None:
            continue
        # Deliberately omit entry[0] (raw game count) per product policy A2.
        slots.append({
            "slot": idx,
            "win_rate": round(wr, 4),
            "lift": round(lift, 4),
            "positive": lift >= 0,
        })

    return {
        "id": DESTINY_AUGMENT_ID,
        "name": str(name),
        "rarity": str(aug.get("rarity") or ""),
        "icon": str(aug.get("icon") or ""),
        "description": str(desc),
        "patch": _display_patch(data.get("patch_prefix") or ""),
        "win_rate": _safe_float(aug.get("wr")),
        "lift": _safe_float(aug.get("lift")),
        "pick_rate": _safe_float(aug.get("pick")),
        "slots": slots,
    }


def destiny_common_items(rows: list[dict], *, limit: int = 4) -> list[dict]:
    """Return the most frequently recommended first items with average lift."""
    counts = Counter(r["best"]["id"] for r in rows)
    by_id: dict[str, dict] = {}
    lift_sums: dict[str, float] = {}
    for row in rows:
        best = row["best"]
        iid = best["id"]
        by_id.setdefault(iid, best)
        lift_sums[iid] = lift_sums.get(iid, 0.0) + float(best["lift"])

    out: list[dict] = []
    for iid, count in counts.most_common(limit):
        item = by_id[iid]
        out.append({
            "id": iid,
            "name": item["name"],
            "icon": item["icon"],
            "champion_count": count,
            "avg_lift": round(lift_sums[iid] / count, 4),
        })
    return out


def destiny_faqs(summary: dict, *, locale: str) -> list[dict[str, str]]:
    """Build concise, data-grounded FAQ entries for JSON-LD and future UI."""
    slots = summary.get("slots") or []
    s1 = next((s for s in slots if s["slot"] == 1), None)
    s4 = next((s for s in slots if s["slot"] == 4), None)
    wr = summary.get("win_rate")
    lift = summary.get("lift")

    if locale == "en":
        overall_clause = (
            f" Overall it sits at {_pct(wr)} win rate ({_signed(lift)} lift)."
            if wr is not None and lift is not None else ""
        )
        round_answer = (
            f"Round 1 is the strongest slot ({_pct(s1['win_rate'])} win rate, {_signed(s1['lift'])}), "
            f"because you start stacking takedown bonuses immediately. By Round 4 it drops to "
            f"{_pct(s4['win_rate'])} ({_signed(s4['lift'])}), so avoid forcing it late."
            if s1 and s4 else
            "Taking Weapon of Destiny in Round 1 or 2 is strongest because you have more fights to stack takedown bonuses."
        )
        return [
            {
                "question": "How does Weapon of Destiny work in ARAM Mayhem?",
                "answer": (
                    "Your first completed Legendary item becomes your Weapon of Destiny and gains bonus stats "
                    "every time you earn a champion takedown. Buying a core Legendary first matters because "
                    "the upgrade locks onto that first item." + overall_clause
                ),
            },
            {
                "question": "Which round is best to pick Weapon of Destiny?",
                "answer": round_answer,
            },
            {
                "question": "What does the +X.X% number next to each item mean?",
                "answer": (
                    "Subtract the champion’s overall patch win rate from the estimated first-item win rate, in percentage points. "
                    "Final slots cannot confirm the upgrade or causality. Pick rates exclude unidentifiable games. Rare options may be omitted."
                ),
            },
        ]

    if locale == "zh-Hans":
        overall_clause = (
            f"当前整体胜率为 {_pct(wr)}（{_signed(lift)}）。"
            if wr is not None and lift is not None else ""
        )
        round_answer = (
            f"第 1 回合拿到最强（胜率 {_pct(s1['win_rate'])}，{_signed(s1['lift'])}），可以尽早开始叠参与击杀加成；"
            f"到第 4 回合才拿到则降到 {_pct(s4['win_rate'])}（{_signed(s4['lift'])}），通常不建议后期硬拿。"
            if s1 and s4 else
            "前两回合拿到命定武器收益最高，因为有更多团战可以叠加参与击杀的属性加成。"
        )
        return [
            {
                "question": "海克斯大乱斗的「命定武器」怎么生效？",
                "answer": (
                    "你合成的第一件传说装备会成为命定武器，每次参与击杀英雄都会提高这件装备的属性。"
                    "因此第一件尽量直接做核心传说装，避免先出过渡装。" + overall_clause
                ),
            },
            {
                "question": "第几回合拿命定武器最好？",
                "answer": round_answer,
            },
            {
                "question": "装备旁边的 +X.X% 是什么意思？",
                "answer": "推定首件的胜率减去该英雄本版本所有对局的胜率，单位为百分点。结算栏位无法确认实际升级对象，差值也不代表装备造成的提升。选用率排除无法判断的场次，低样本选项不列出。",
            },
        ]

    overall_clause = (
        f"目前整體勝率為 {_pct(wr)}（{_signed(lift)}）。"
        if wr is not None and lift is not None else ""
    )
    round_answer = (
        f"第 1 回合拿到最強（勝率 {_pct(s1['win_rate'])}，{_signed(s1['lift'])}），能盡早累積參與擊殺加成；"
        f"拖到第 4 回合才拿會降到 {_pct(s4['win_rate'])}（{_signed(s4['lift'])}），通常不建議後期硬拿。"
        if s1 and s4 else
        "前兩回合拿到命定武器效益最高，因為有更多會戰能累積參與擊殺的能力值加成。"
    )
    return [
        {
            "question": "ARAM 大亂鬥的「命定武器」怎麼運作？",
            "answer": (
                "你合成的第一件傳說裝備會變成命定武器，每次參與擊殺英雄都會獲得額外能力值加成。"
                "因此第一件應盡量直出核心傳說裝，避免先買過渡裝備鎖死升級目標。" + overall_clause
            ),
        },
        {
            "question": "第幾回合拿命定武器最好？",
            "answer": round_answer,
        },
        {
            "question": "裝備旁邊的 +X.X% 代表什麼？",
            "answer": "推定首件的勝率減去該英雄本版所有對局的勝率，單位為百分點。結算欄位無法確認實際升級對象，差值也不代表裝備造成的提升。選用率排除無法判定的場次，低樣本選項不列出。",
        },
    ]


def destiny_seo_meta(summary: dict, *, locale: str, site_url: str) -> dict:
    """Compute canonical URL, SEO title/description, hreflang and JSON-LD payloads."""
    copy = _COPY[locale]
    origin = site_url.rstrip("/")
    prefix = copy["prefix"]
    path = f"/{DESTINY_SLUG}/"
    canonical = origin + prefix + path
    patch = summary.get("patch") or ""
    page_title = (
        copy["title_with_patch"].format(patch=patch) if patch else copy["title_no_patch"]
    )
    description = copy["description"]
    alternates = [
        {"lang": lang, "href": origin + text["prefix"] + path}
        for lang, text in _COPY.items()
    ] + [{"lang": "x-default", "href": origin + path}]
    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "arammeta", "item": origin + prefix + "/"},
            {"@type": "ListItem", "position": 2, "name": copy["crumb"], "item": origin + prefix + "/augments/"},
            {"@type": "ListItem", "position": 3, "name": copy["title"], "item": canonical},
        ],
    }
    faqs = destiny_faqs(summary, locale=locale)
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": entry["question"],
                "acceptedAnswer": {"@type": "Answer", "text": entry["answer"]},
            }
            for entry in faqs
        ],
    }
    return {
        "canonical": canonical,
        "title": f"{page_title} · arammeta",
        "og_title": page_title,
        "description": description,
        "alternates": alternates,
        "breadcrumb_ld": breadcrumb_ld,
        "faq_ld": faq_ld,
        "faqs": faqs,
    }


def destiny_view_model(
    data: dict,
    cn: dict,
    *,
    locale: str,
    site_url: str = "https://arammeta.com",
    champion_slugs: set[str] | None = None,
    details: dict[str, dict] | None = None,
) -> dict:
    """Canonical data contract for the Weapon of Destiny page (UI-independent)."""
    copy = _COPY[locale]
    summary = destiny_summary(data, locale=locale)
    rows = destiny_rows(data, cn, locale=locale, champion_slugs=champion_slugs, details=details)
    common_items = destiny_common_items(rows, limit=4)
    seo = destiny_seo_meta(summary, locale=locale, site_url=site_url)
    return {
        "locale": locale,
        "prefix": copy["prefix"],
        "path": f"/{DESTINY_SLUG}/",
        "summary": summary,
        "common_items": common_items,
        "rows": rows,
        "roles": [
            {"key": role, "label": ROLE_LABELS[locale][role]}
            for role in ("", *ROLE_ORDER)
        ],
        "faqs": seo["faqs"],
        "seo": seo,
    }


def _load(root: Path) -> tuple[dict, dict]:
    data = json.loads((root / "api" / "tier-list.json").read_text(encoding="utf-8"))
    cn_path = root / "api" / "names-zh-cn.json"
    cn = json.loads(cn_path.read_text(encoding="utf-8")) if cn_path.exists() else {}
    return data, cn


def champion_destiny_details(detail: dict) -> dict:
    """Pull the champion+命定武器 win rate and core build ids from a champion detail JSON."""
    wr = None
    for entry in detail.get("poolAugments") or []:
        if str(entry.get("id")) == DESTINY_AUGMENT_ID:
            wr = _safe_float(entry.get("wr"))
            break
    # Preserve the engine's confidence-aware order for fallback choices.
    def ranked_groups(key: str) -> list[list[str]]:
        return [
            [str(it["id"]) for it in row.get("items") or [] if it.get("id")]
            for row in (detail.get(key) or {}).get("top") or []
        ]

    # Cluster options already pass the engine's pick/uncertainty gates.
    # Require actual three-item observations, not just inferred options.
    triples = []
    for group in (detail.get("itemClusters") or {}).get("groups") or []:
        core = [str(it["id"]) for it in group.get("core") or [] if it.get("id")]
        if len(core) != 2:
            continue
        for option in group.get("options") or []:
            if option.get("id") and (option.get("exactGames") or 0) >= MIN_EXACT_BUILD_GAMES:
                triples.append([*core, str(option["id"])])
    return {
        "win_rate": wr, "triples": triples,
        "pairs": ranked_groups("items"), "singles": ranked_groups("singleItems"),
    }



def _load_details(root: Path, cids) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for cid in cids:
        path = root / "api" / "champions" / f"{cid}.json"
        if not path.exists():
            continue
        try:
            out[str(cid)] = champion_destiny_details(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def destiny_rows(
    data: dict, cn: dict, *, locale: str, champion_slugs: set[str] | None = None,
    details: dict[str, dict] | None = None,
) -> list[dict]:
    """One row per champion with a recommended item, strongest gain first."""
    items = data.get("itemLut") or {}
    ddv = data.get("ddv") or ""
    cn_champs, cn_items = cn.get("champs") or {}, cn.get("items") or {}

    def item(entry: dict) -> dict | None:
        meta = items.get(str(entry.get("id")))
        if not meta:
            return None
        iid = str(entry["id"])
        name = {"en": meta.get("e"), "zh-Hans": cn_items.get(iid) or meta.get("z")}.get(locale, meta.get("z"))
        return {
            "name": name or meta.get("e") or iid,
            "icon": f"https://ddragon.leagueoflegends.com/cdn/{ddv}/img/item/{iid}.png",
            "lift": float(entry.get("lift") or 0),
            "wr": _safe_float(entry.get("wr")),
            "pick": _safe_float(entry.get("pick")),
            "id": iid,
        }

    excluded = {str(i) for i in DESTINY_FOLLOWUP_EXCLUSIONS}
    family = {str(base): str(stacked) for base, stacked in STACKED_ITEM_IDS.items()}
    rows = []
    for cid, champ in (data.get("champs") or {}).items():
        destiny = champ.get("destinyItem") or {}
        best = item(destiny) if destiny.get("id") else None
        if not best:
            continue
        slug = str(champ.get("alias") or "").lower()
        names = [champ.get("name_zh") or "", champ.get("name_en") or "", cn_champs.get(str(cid)) or ""]
        name = {"en": names[1], "zh-Hans": names[2] or names[0]}.get(locale, names[0])
        tags = [str(t) for t in (champ.get("tags") or []) if t]
        keys = champion_search_blob(
            [*names, slug],
            alias=slug,
            t2s=cn.get("t2s") if isinstance(cn, dict) else None,
        )
        alt_item = item(destiny["alt"]) if (destiny.get("alt") or {}).get("id") else None
        detail = (details or {}).get(str(cid)) or {}
        listed = [x for x in (item(e) for e in destiny.get("items") or () if isinstance(e, dict) and e.get("id")) if x]
        # The engine's picks always appear in the table, even when the
        # popularity-led list cut them.
        for rec in (best, alt_item):
            if rec and all(x["id"] != rec["id"] for x in listed):
                listed.append(rec)
        # Keep the first item fixed. Fill any remaining slots from observed
        # builds containing the picks so far, then ranked pairs and singles.
        build = [best]
        seen = {family.get(best["id"], best["id"])}

        def add_items(ids):
            for value in ids:
                if len(build) == 3:
                    break
                bid = str(value)
                identity = family.get(bid, bid)
                if bid in excluded or identity in seen:
                    continue
                extra = item({"id": bid})
                if extra:
                    seen.add(identity)
                    build.append(extra)

        add_items(destiny.get("followups") or [])
        for triple in detail.get("triples") or []:
            if len(build) == 3:
                break
            if seen.issubset(family.get(bid, bid) for bid in triple):
                add_items(triple)
        pairs = detail.get("pairs") or []
        for pair in sorted(pairs, key=lambda pair: best["id"] not in pair):
            add_items(pair)
        for single in detail.get("singles") or []:
            add_items(single)
        rows.append({
            "cid": str(cid), "image": str(champ.get("image") or ""), "name": name or names[1],
            "keys": keys, "tags": tags, "champ_wr": _safe_float(champ.get("wr")),
            "slug": slug if champion_slugs is None or slug in champion_slugs else "",
            "best": best, "alt": alt_item, "listed": listed,
            "item_ids": [best["id"], *([alt_item["id"]] if alt_item else [])],
            "baseline": _safe_float(destiny.get("baseline")),
            "common_only": bool(destiny.get("commonOnly")),
            "prev": bool(destiny.get("prev")),
            # Item-level win rate when the payload has it; older payloads only
            # carry the champion's overall 命定武器 win rate.
            "win_rate": best["wr"] if best["wr"] is not None else detail.get("win_rate"),
            "build": build if len(build) == 3 else [],
        })
    rows.sort(key=lambda r: (-r["best"]["lift"], r["name"]))
    return rows


@tracked_page
def render_destiny_page(
    data: dict, cn: dict, *, locale: str, site_url: str, css_version: str,
    champion_slugs: set[str] | None = None,
    include_adsense: bool = False,
    details: dict[str, dict] | None = None,
    header_html: str = "",
    spa: dict | None = None,
) -> str:
    """``header_html`` is the product header (tierlist_render.static_site_header_html);
    without it the page falls back to the minimal classic-status header."""
    copy = _COPY[locale]
    esc = html.escape
    vm = destiny_view_model(
        data, cn, locale=locale, site_url=site_url, champion_slugs=champion_slugs,
        details=details,
    )
    prefix = vm["prefix"]
    path = vm["path"]
    rows = vm["rows"]
    summary = vm["summary"]
    seo = vm["seo"]
    canonical = seo["canonical"]
    alternatives = "".join(
        f"<link rel='alternate' hreflang='{esc(alt['lang'], quote=True)}' href='{esc(alt['href'], quote=True)}'>"
        for alt in seo["alternates"]
    )
    languages = "".join(
        f"<a href='{text['prefix']}{path}' lang='{lang}'"
        + (" aria-current='page'" if lang == locale else "")
        + f">{name}</a>"
        for (lang, text), name in zip(_COPY.items(), _LANG_NAMES)
    )

    def item_img(it: dict, size: int) -> str:
        # Riot's item art is 64px with a ~3px dark rim baked in (no larger source
        # exists); the clipped box trims it, like the champion portraits.
        return (
            f"<span class='dw-ico' style='width:{size}px;height:{size}px'>"
            f"<img loading='lazy' width='{size}' height='{size}' src='{esc(it['icon'], quote=True)}' "
            f"alt='{esc(it['name'], quote=True)}' title='{esc(it['name'], quote=True)}'></span>"
        )

    def heat_level(share: float) -> int:
        # Pick-rate thirds: in the 16.23 data the recommended item's share splits
        # into roughly equal groups at 30% and 60%.
        return 1 if share < HEAT_MID else 2 if share < HEAT_HIGH else 3

    def row_html(r: dict) -> str:
        name = esc(r["name"])
        alt = (
            "<span class='dw-alt'><span class='dw-or' aria-hidden='true'>/</span>"
            f"<span class='sr-only'>{'or' if locale == 'en' else '或'}</span>"
            f"{item_img(r['alt'], 40)}</span>" if r["alt"]
            else "<span class='dw-alt' aria-hidden='true'></span>"
        )
        pick_v = r["best"]["pick"]
        if pick_v is None:
            heat = "<span class='dw-heat' aria-hidden='true'></span>"
        else:
            level = heat_level(pick_v)
            label = esc(f"{copy['h_pick']} {_pct(pick_v)}", quote=True)
            heat = (
                f"<span class='dw-heat' data-lv='{level}' title='{label}' role='img' "
                f"aria-label='{label}'><i></i><i></i><i></i></span>"
            )
        summary = (
            f"<summary class='dw-sum' title='{name}'>"
            # Same DDragon portrait as the tier list; CSS crops its dark frame the
            # same way (.champ-portrait: 114%, -7%).
            f"<span class='dw-champ'><img loading='lazy' width='40' height='40' "
            f"src='{esc(r['image'], quote=True)}' alt='{name}'></span>"
            f"<span class='dw-best'>{item_img(r['best'], 40)}</span>{alt}"
            f"<span class='dw-gain {_lift_class(r['best']['lift'])}'>{_signed(r['best']['lift'])}</span>"
            f"{heat}"
            "<span class='dw-chev' aria-hidden='true'></span></summary>"
        )
        champ_line = (
            f"<a class='dw-more-champ' href='{prefix}/champions/{r['slug']}/' aria-label='{name} · {copy['m_page']}'>{name}</a>"
            if r["slug"] else f"<span class='dw-more-champ'>{name}</span>"
        )
        prev = f"<span class='dw-prev'>{copy['prev']}</span>" if r["prev"] else ""
        rec_ids = {r["best"]["id"], *([r["alt"]["id"]] if r["alt"] else [])}

        if r["baseline"] is not None:
            champ_line += f"<span>{copy['h_wr']} {_pct(r['baseline'])}</span>"
        if r["common_only"]:
            rec_ids.clear()
            common = {"en": "Common pick", "zh-Hans": "常见首件"}.get(locale, "常見首件")
            champ_line += f"<span>{common}</span>"

        # Compare first items within this champion. Numeric labels and the
        # collapsed meter retain their absolute rates.
        peak = max((it["pick"] or 0 for it in r["listed"]), default=0)
        scale_hint = {
            "en": "Full bar = this champion’s highest pick rate",
            "zh-Hans": "满格为该英雄最高选用率",
        }.get(locale, "滿格為該英雄最高選用率")

        def list_row(it: dict) -> str:
            rec = it["id"] in rec_ids
            tag = f"<span class='dw-tag'>{copy['m_rec']}</span>" if rec else ""
            strong = it["wr"] is not None and it["wr"] >= 0.55 and it["lift"] >= 0
            wr_class = "dw-c-wr is-strong" if strong else "dw-c-wr"
            wr_cell = (
                f"<span class='{wr_class}'><b>{_pct(it['wr'])}</b>" if it["wr"] is not None
                else "<span class='dw-c-wr'>"
            ) + f"<span class='dw-lift {_lift_class(it['lift'])}'>({_signed(it['lift'])})</span></span>"
            width = max(0, it["pick"] or 0) / peak if peak > 0 else 0
            pick_cell = (
                f"<span class='dw-c-pick'><span class='dw-bar' aria-hidden='true'><i style='width:{width * 100:.1f}%'></i></span>"
                f"<span>{_pct(it['pick'])}</span></span>" if it["pick"] is not None else "<span class='dw-c-pick'></span>"
            )
            return (
                f"<li class='dw-it{' is-rec' if rec else ''}'>{item_img(it, 28)}"
                f"<span class='dw-it-name'><span class='dw-it-n'>{esc(it['name'])}</span>{tag}</span>{wr_cell}{pick_cell}</li>"
            )

        lines = [
            f"<div class='dw-more-head'>{champ_line}{prev}</div>",
            f"<div class='dw-it dw-it-head' aria-hidden='true'><span></span><span>{copy['m_item']}</span>"
            f"<span title='{esc(copy['t_wr'], quote=True)}'>{copy['h_wr']}</span>"
            f"<span title='{esc(copy['t_pick'], quote=True)} · {scale_hint}'>{copy['h_pick']}</span></div>",
            f"<ol class='dw-items'>{''.join(list_row(it) for it in r['listed'])}</ol>",
        ]
        if r.get("build"):
            separator = "<span aria-hidden='true'>&gt;</span>"
            steps = "".join(
                f"<li>{item_img(it, 36)}{separator if i < len(r['build']) else ''}</li>"
                for i, it in enumerate(r["build"], 1)
            )
            build_label = copy["m_build"] if not r["common_only"] else copy["h_build"]
            lines.append(f"<div class='dw-sec'>{build_label}</div><ol class='dw-build'>{steps}</ol>")
        return (
            f"<li class='dw-row' data-k='{esc(r['keys'], quote=True)}' "
            f"data-tags='{esc(' '.join(r['tags']), quote=True)}' "
            f"data-item='{esc(r['best']['id'], quote=True)}'><details>{summary}"
            f"<div class='dw-more'>{''.join(lines)}</div></details></li>"
        )

    legend_one = (
        "<div class='dw-legend-cell'>"
        f"<span>{copy['h_champ']}</span><span>{copy['h_best']}</span><span>{copy['h_alt']}</span>"
        f"<span class='dw-th-num' title='{esc(copy['t_lift'], quote=True)}'>{copy['h_lift']}</span>"
        f"<span class='dw-th-heat' title='{esc(copy['t_pick'], quote=True)}'>{copy['h_pick']}</span><span></span></div>"
    )
    thead = f"<div class='dw-legend' aria-hidden='true'>{legend_one * 3}</div>"

    common = "".join(
        f"<li><button type='button' class='dw-common-btn' data-item='{esc(it['id'], quote=True)}' aria-pressed='false' title='{esc(it['name'], quote=True)}'>"
        f"<span class='dw-ico' style='width:40px;height:40px'><img loading='lazy' width='40' height='40' src='{esc(it['icon'], quote=True)}' alt='{esc(it['name'], quote=True)}'></span>"
        f"<span class='dw-common-n'>{it['champion_count']}{(' ' + copy['champs']) if copy['champs'] else ''}</span></button></li>"
        for it in vm["common_items"]
    )
    crumbs = json.dumps(seo["breadcrumb_ld"], ensure_ascii=False)
    faq_ld = json.dumps(seo["faq_ld"], ensure_ascii=False)
    adsense_tag = render_destiny_adsense_tag(site_url=site_url, include_adsense=include_adsense)
    beacon_tag = _cloudflare_beacon_tag()
    og_locale = {"zh-Hant": "zh_TW", "zh-Hans": "zh_CN", "en": "en_US"}[locale]

    slot_cells: list[str] = []
    if summary.get("win_rate") is not None and summary.get("lift") is not None:
        neg = " dw-slot-neg" if summary["lift"] < 0 else ""
        slot_cells.append(
            f"<div class='dw-slot dw-slot-all{neg}'><span class='dw-slot-k'>{esc(copy['overall'])}</span>"
            f"<span class='dw-slot-v'>{_pct(summary['win_rate'])}"
            f"<span class='dw-slot-d {_lift_class(summary['lift'])}'>({_signed(summary['lift'])})</span></span></div>"
        )
    for slot in summary.get("slots") or []:
        neg = " dw-slot-neg" if not slot["positive"] else ""
        label = copy["slot_fmt"].format(n=slot["slot"])
        slot_cells.append(
            f"<div class='dw-slot{neg}'><span class='dw-slot-k'>{esc(label)}</span>"
            f"<span class='dw-slot-v'>{_pct(slot['win_rate'])}"
            f"<span class='dw-slot-d {_lift_class(slot['lift'])}'>({_signed(slot['lift'])})</span></span></div>"
        )
    slots_section = (
        f"<section class='dw-slots' aria-label='{esc(copy['slots_title'], quote=True)}'>"
        f"<h2>{esc(copy['slots_title'])}</h2><div class='dw-slot-grid'>{''.join(slot_cells)}</div></section>"
        if slot_cells else ""
    )

    faq_items = "".join(
        f"<details class='dw-faq-item'><summary>{esc(item['question'])}</summary>"
        f"<p>{esc(item['answer'])}</p></details>"
        for item in vm["faqs"]
    )
    faq_section = (
        f"<section class='dw-faq' aria-label='{esc(copy['faq_title'], quote=True)}'>"
        f"<h2>{esc(copy['faq_title'])}</h2>{faq_items}</section>"
        if faq_items else ""
    )

    footer_html = (
        "<footer class='page-footer dw-footer'><div class='page-footer-inner'>"
        f"<nav aria-label='{esc(copy['footer_nav'], quote=True)}'>"
        f"<a href='{prefix}/'>{esc(copy['nav_home'])}</a>"
        f"<a href='{prefix}/augments/'>{esc(copy['nav_augments'])}</a>"
        f"<a href='{prefix}/augments/pools/'>{esc(copy['nav_pools'])}</a>"
        f"<a href='/about/'>{esc(copy['nav_about'])}</a>"
        f"<a href='/privacy/'>{esc(copy['nav_privacy'])}</a>"
        "</nav>"
        f"<p>{esc(copy['disclaimer'])}</p>"
        "</div></footer>"
    )
    role_labels = ROLE_LABELS[locale]
    role_buttons = "".join(
        f"<button type='button' class='chip role-seg{' active' if not role else ''}' "
        f"data-role='{esc(role, quote=True)}' aria-pressed='{'true' if not role else 'false'}' "
        f"title='{esc(role_labels[role], quote=True)}' aria-label='{esc(role_labels[role], quote=True)}'>"
        f"<span class='role-seg-icon role-seg-{role.lower() or 'all'}' aria-hidden='true'></span>"
        f"<span class='chip-label'>{esc(role_labels[role])}</span></button>"
        for role in ("", *ROLE_ORDER)
    )
    search_icon = (
        "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' "
        "stroke='currentColor' stroke-width='2' stroke-linecap='round' "
        "stroke-linejoin='round' aria-hidden='true'>"
        "<circle cx='11' cy='11' r='7'></circle>"
        "<line x1='21' y1='21' x2='16.5' y2='16.5'></line></svg>"
    )
    icon = f"<img class='dw-aug' width='56' height='56' src='/{esc(summary['icon'], quote=True)}' alt=''>" if summary["icon"] else ""
    patch = summary["patch"]
    body_class = "destiny-page" if header_html else "classic-status-page destiny-page"
    header = header_html or (
        f"""<header class='site-header'><div class='site-header-inner'>
<a class='brand' href='{prefix}/' aria-label='arammeta'><span class='brand-title'><span class='brand-aram'>aram</span><span class='brand-meta'>meta</span></span></a>
<div class='classic-status-controls'>
<nav class='classic-status-languages' aria-label='{copy['language']}'>{languages}</nav>
<button class='classic-status-theme' type='button' aria-label='{copy['theme']}' title='{copy['theme']}'><svg viewBox='0 0 24 24' width='18' height='18' fill='none' stroke='currentColor' stroke-width='1.6' aria-hidden='true'><circle cx='12' cy='12' r='4'></circle><path d='M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4'></path></svg></button>
</div></div></header>"""
    )
    def layout(listing: str) -> str:
        return f"""<p class='dw-crumb'><a href='{prefix}/augments/'>{copy['crumb']}</a><span aria-hidden='true'>›</span>{copy['version']} {esc(patch)}</p>
<div class='dw-head'>{icon}<h1>{esc(copy['h1'])}</h1></div>
<p class='dw-lede'>{esc(copy['lede'])}</p>
{slots_section}
<section class='dw-common' aria-label='{copy['common']}'><h2>{copy['common']}</h2><ul>{common}</ul></section>
<div class='filter-bar dw-toolbar'>
<div class='role-chips'>
<div class='role-seg-bar role-chip-bar' role='group' aria-label='{esc(copy['role_group'], quote=True)}'>{role_buttons}</div>
<span class='shown-count'><span id='dw-shown-n'>{len(rows)}</span> / {len(rows)}</span>
</div>
<label class='search-wrap dw-search-wrap'>{search_icon}<input class='search dw-search' type='search' placeholder='{esc(copy['search'], quote=True)}' aria-label='{esc(copy['search'], quote=True)}' autocomplete='off' spellcheck='false'></label>
</div>
<div class='dw-table'>{thead}<ul class='dw-list'>{listing}</ul></div>
<p class='dw-empty' hidden>{copy['empty']}</p>
{faq_section}
"""

    # Native layout reuses the SEO page's chrome, but no repeated item statistics.
    if spa is not None:
        spa.update(
            version=data.get("detailVersion", ""),
            layout=layout("") + footer_html,
            labels={k: copy[k] for k in ("m_build", "m_page", "m_item", "m_rec", "h_wr",
                                         "h_build", "h_pick", "t_pick", "t_wr", "prev")},
            heat=[HEAT_MID, HEAT_HIGH],
            rows=[[r["cid"], r["keys"], r["slug"], [i["id"] for i in r["build"]]]
                  for r in rows],
        )
    content = layout("".join(row_html(r) for r in rows))
    return f"""<!doctype html>
<html lang='{locale}'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<title>{esc(seo['title'])}</title>
<meta name='description' content='{esc(seo['description'], quote=True)}'>
<link rel='canonical' href='{esc(canonical, quote=True)}'>{alternatives}
<meta property='og:type' content='website'><meta property='og:site_name' content='arammeta'>
<meta property='og:locale' content='{og_locale}'>
<meta property='og:title' content='{esc(seo['og_title'], quote=True)}'>
<meta property='og:description' content='{esc(seo['description'], quote=True)}'>
<meta property='og:url' content='{esc(canonical, quote=True)}'>
<meta name='twitter:card' content='summary'>
<link rel='icon' href='/favicon.svg' type='image/svg+xml'>
<link rel='preload' as='style' href='https://fonts.googleapis.com/css2?family=Barlow:wght@500;700&amp;family=Barlow+Condensed:wght@900&amp;family=Outfit:wght@500;600;700&amp;display=optional' onload="this.onload=null;this.rel='stylesheet'">
<script type="speculationrules">{{"prefetch":[{{"source":"document","where":{{"selector_matches":".site-header a[href]"}},"eagerness":"moderate"}}]}}</script>
<script>try{{document.documentElement.dataset.theme=localStorage.getItem('aram-mayhem-site-theme')==='light'?'light':'dark'}}catch{{}}</script>
<link rel='stylesheet' href='/assets/site.css?v={css_version}'>
{adsense_tag}
<script type='application/ld+json'>{crumbs}</script>
<script type='application/ld+json'>{faq_ld}</script>
{beacon_tag}
</head><body class='{body_class}'>
{header}
<main class='site-main dw-main'>{content}
</main>
{footer_html}
<script>(()=>{{const t=document.querySelector('[data-theme-toggle],.classic-status-theme');if(t)t.addEventListener('click',()=>{{const theme=document.documentElement.dataset.theme==='light'?'dark':'light';document.documentElement.dataset.theme=theme;try{{localStorage.setItem('aram-mayhem-site-theme',theme)}}catch{{}}}});const paths={{zh:'/{DESTINY_SLUG}/','zh-CN':'/zh-cn/{DESTINY_SLUG}/',en:'/en/{DESTINY_SLUG}/'}};for(const b of document.querySelectorAll('.site-header [data-lang]'))b.addEventListener('click',()=>{{try{{localStorage.setItem('aram-mayhem-site-lang',b.dataset.lang)}}catch{{}}location.assign(paths[b.dataset.lang]||paths.zh)}});const close=e=>{{for(const m of document.querySelectorAll('.site-header details[open]'))if(e.type==='keydown'?e.key==='Escape':!m.contains(e.target))m.open=false}};document.addEventListener('click',close);document.addEventListener('keydown',close)}})();
(()=>{{const norm=v=>{{let t=String(v||'');try{{t=t.normalize('NFKC')}}catch{{}}t=t.toLocaleLowerCase();try{{t=t.normalize('NFD')}}catch{{}}return t.replace(/[\\u0300-\\u036f]/g,'').replace(/[\\u200b-\\u200d\\ufeff]/g,'')}};const compact=v=>norm(v).replace(/[^a-z0-9\\u3400-\\u9fff]+/g,'');const tokens=v=>norm(v).replace(/[^a-z0-9\\u3400-\\u9fff]+/g,' ').split(/\\s+/).filter(Boolean);const subseq=(q,c)=>{{let at=0;for(const ch of c){{if(ch===q[at])at+=1;if(at===q.length)return true}}return false}};const editWithin=(a,b,lim)=>{{if(Math.abs(a.length-b.length)>lim)return lim+1;let prev=Array.from({{length:b.length+1}},(_,i)=>i),pp=null;for(let i=1;i<=a.length;i+=1){{const next=[i];for(let j=1;j<=b.length;j+=1){{const cost=a[i-1]===b[j-1]?0:1;let val=Math.min(next[j-1]+1,prev[j]+1,prev[j-1]+cost);if(pp&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])val=Math.min(val,pp[j-2]+1);next.push(val)}}pp=prev;prev=next}}return prev[b.length]}};const tokMatch=(q,c)=>{{if(!q||!c)return false;if(c.includes(q))return true;const min=/[\\u3400-\\u9fff]/.test(q)?4:5;if(q.length<min)return false;if(subseq(q,c))return true;const max=1;if(c.length>=Math.max(3,q.length-max))for(let s=0;s+q.length<=c.length;s+=1)if(editWithin(q,c.slice(s,s+q.length),max)<=max)return true;return c.length>=3&&Math.abs(c.length-q.length)<=max&&editWithin(q,c,max)<=max}};const matchesText=(h,q)=>{{const nq=norm(String(q||'').trim());if(!nq)return false;const nt=norm(h);if(nt.includes(nq))return true;const cq=compact(nq);if(cq&&compact(nt).includes(cq))return true;const qt=tokens(nq),tt=tokens(nt);return Boolean(qt.length&&tt.length&&qt.every(t=>tt.some(c=>tokMatch(t,c))))}};const hasExact=(h,q)=>{{const cq=compact(String(q||'').trim());return Boolean(cq&&tokens(h).includes(cq))}};const q=document.querySelector('.dw-search'),rows=[...document.querySelectorAll('.dw-row')],btns=[...document.querySelectorAll('.dw-common-btn')],roleBtns=[...document.querySelectorAll('.dw-toolbar .role-seg')],shownEl=document.getElementById('dw-shown-n'),empty=document.querySelector('.dw-empty');let activeItem='',activeRole='';const apply=()=>{{const query=q.value.trim();const exact=query?new Set(rows.filter(r=>hasExact(r.dataset.k||'',query))):null;let n=0;for(const r of rows){{const tags=(r.dataset.tags||'').split(' ');const hit=(!activeItem||r.dataset.item===activeItem)&&(!activeRole||tags.includes(activeRole))&&(!query||(exact.size?exact.has(r):matchesText(r.dataset.k||'',query)));r.hidden=!hit;if(hit)n++}}if(shownEl)shownEl.textContent=String(n);empty.hidden=n>0}};q.addEventListener('input',apply);for(const b of btns){{b.addEventListener('click',()=>{{activeItem=activeItem===b.dataset.item?'':b.dataset.item;for(const o of btns)o.setAttribute('aria-pressed',String(o.dataset.item===activeItem));apply()}})}}for(const rb of roleBtns){{rb.addEventListener('click',()=>{{activeRole=rb.dataset.role||'';for(const o of roleBtns){{const on=(o.dataset.role||'')===activeRole;o.classList.toggle('active',on);o.setAttribute('aria-pressed',String(on))}}apply()}})}}}})();</script>
</body></html>
"""


def write_destiny_pages(
    root: Path,
    *,
    site_url: str = "https://arammeta.com",
    include_adsense: bool = False,
    header_html: dict[str, str] | None = None,
) -> list[Path]:
    """Write the three locale pages; no-op when the payload has no destiny data."""
    root = Path(root)
    if not (root / "api" / "tier-list.json").exists():
        return []
    data, cn = _load(root)
    if not any((c.get("destinyItem") or {}).get("id") for c in (data.get("champs") or {}).values()):
        return []
    css = (Path(__file__).resolve().parents[3] / "scripts/templates/site.css").read_text(encoding="utf-8")
    version = hashlib.sha1(css.encode("utf-8")).hexdigest()[:12]
    champ_dir = root / "champions"
    slugs = {p.name for p in champ_dir.iterdir() if p.is_dir()} if champ_dir.is_dir() else set()
    details = _load_details(root, (data.get("champs") or {}).keys())
    written = []
    for locale, copy in _COPY.items():
        path = root / copy["prefix"].lstrip("/") / DESTINY_SLUG / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        spa = {}
        path.write_text(
            render_destiny_page(
                data, cn, spa=spa, locale=locale, site_url=site_url or "https://arammeta.com",
                css_version=version, champion_slugs=slugs,
                include_adsense=include_adsense, details=details,
                header_html=(header_html or {}).get(locale, ""),
            ),
            encoding="utf-8",
        )
        path.with_name("view.json").write_text(
            json.dumps(spa, ensure_ascii=False, separators=(",", ":")), encoding="utf-8",
        )
        if not copy["prefix"]:
            module = Path(__file__).resolve().parents[3] / "scripts/templates/destiny-view.js"
            path.with_name("view.js").write_bytes(module.read_bytes())
        written.append(path)
    return written
