# Weapon of Destiny Page Upgrade — Data, SEO & UI Handoff Guide

> Last updated: 2026-12-14  
> Branch / scope: `src/aram_nn/site/destiny_page.py`, `tests/test_destiny_page.py`  
> Policy references: `AGENTS.md` (Decision A2: no raw sample counts in public UI), `DESIGN.md` (Engineered Calm)

## 1. Why This Upgrade Exists

Google Search Console data (snapshot 2026-12-14) showed two clear signals:

| Page | Clicks | Impressions | CTR | Product decision |
|---|---:|---:|---:|---|
| `/en/augments/weapon-of-destiny/` | 544 | **40,387** | **1.35%** | Highest-impression page on the entire site; huge English search demand, low CTR. Upgrade quality + SEO, then enable AdSense. |
| `/augments/weapon-of-destiny/` | 857 | 7,568 | 11.3% | Strong Chinese demand; share the same quality upgrade + AdSense gate. |
| `/wrapped/` | 5,849 | 14,397 | 40.6% | Seasonal acquisition/sharing page. **Do not add AdSense**; keep clean for sharing (optional quiet donation link later). |

Core doctrine: **upgrade page quality first, then enable AdSense** on `weapon-of-destiny`.

---

## 2. What Is Already Done (Non-UI Layer)

All data extraction, SEO metadata, structured data, and the opt-in AdSense hook are implemented in `src/aram_nn/site/destiny_page.py` with unit tests in `tests/test_destiny_page.py`. **No CSS or body layout was modified.**

### 2.1 Canonical View-Model API (`destiny_view_model`)

UI code can consume `destiny_view_model(data, cn, locale=..., site_url=..., champion_slugs=...)` directly instead of parsing `api/tier-list.json` ad hoc:

```python
{
    "locale": "en",                # "zh-Hant" | "zh-Hans" | "en"
    "prefix": "/en",               # "" | "/zh-cn" | "/en"
    "path": "/augments/weapon-of-destiny/",
    "summary": {
        "id": "3081",
        "name": "Weapon of Destiny",
        "rarity": "kGold",
        "icon": "assets/icons/protagonistssignatureweapon_large.png",
        "description": "Your first Legendary Item becomes the Weapon of Destiny...",
        "patch": "26.23",
        "win_rate": 0.5241,        # float | None
        "lift": 0.0249,            # float | None
        "pick_rate": 0.6956,       # float | None
        "slots": [                 # Round 1..4; raw game count `g` omitted per Policy A2
            {"slot": 1, "win_rate": 0.5273, "lift": 0.0272, "positive": True},
            {"slot": 2, "win_rate": 0.5200, "lift": 0.0198, "positive": True},
            {"slot": 3, "win_rate": 0.5185, "lift": 0.0184, "positive": True},
            {"slot": 4, "win_rate": 0.4906, "lift": -0.0056, "positive": False},
        ],
    },
    "common_items": [
        {
            "id": "3089",
            "name": "Rabadon's Deathcap",
            "icon": "https://ddragon.leagueoflegends.com/cdn/.../3089.png",
            "champion_count": 42,
            "avg_lift": 0.0485,
        },
        ...
    ],
    "rows": [
        {
            "cid": "1",
            "image": "...",
            "name": "Annie",
            "keys": "...",
            "tags": ["Mage"],
            "champ_wr": 0.505,
            "slug": "annie",
            "best": {"id": "3089", "name": "...", "icon": "...", "lift": 0.09},
            "alt": None,           # or same dict shape as `best`
            "item_ids": ["3089"],
            "prev": True,
        },
        ...
    ],
    "roles": [{"key": "", "label": "All"}, {"key": "Fighter", "label": "Fighter"}, ...],
    "faqs": [{"question": "...", "answer": "..."}, ...],
    "seo": {
        "canonical": "...",
        "title": "Weapon of Destiny Best Items — ARAM Mayhem Patch 26.23 · arammeta",
        "og_title": "Weapon of Destiny Best Items — ARAM Mayhem Patch 26.23",
        "description": "...",
        "alternates": [...],
        "breadcrumb_ld": {...},
        "faq_ld": {...},
        "faqs": [...],
    },
}
```

### 2.2 SEO & Metadata Upgrades (Active Now)
- **Titles** now include game mode + public patch number across all three locales:
  - `en`: `Weapon of Destiny Best Items — ARAM Mayhem Patch {patch} · arammeta`
  - `zh-Hant`: `命定武器推薦裝備 — ARAM 大亂鬥 {patch} · arammeta`
  - `zh-Hans`: `命定武器推荐装备 — 海克斯大乱斗 {patch} · arammeta`
- **Descriptions** target high-intent search queries (`LoL ARAM Mayhem Weapon of Destiny`, best first Legendary item, round-by-round strength).
- **Structured data**: emits both `BreadcrumbList` and `FAQPage` JSON-LD (grounded in live `summary["slots"]` numbers).
- **Social metadata**: adds `og:locale` (`zh_TW` / `zh_CN` / `en_US`) and `twitter:card`.

### 2.3 Opt-in AdSense Hook (Dormant by Default)
- `render_destiny_adsense_tag(site_url=..., include_adsense=False)` emits `ca-pub-8593280194977470` **only when both**:
  1. `include_adsense=True`, and
  2. `site_url` matches `https://arammeta.com`.
- `write_destiny_pages(..., include_adsense=False)` defaults to `False` so ads remain off until the UI quality upgrade is merged.

---

## 3. UI Handoff Spec (What Still Needs UI Work)

Whoever implements the UI polish should follow `DESIGN.md` (single-rail `1320px`, hairline dividers instead of card-in-card, dark/light tokens, `--augment-icon-surface` behind the augment icon, tabular figures, **no raw sample counts**):

1. **Augment Decision Strip & Round 1–4 Slot Bar** (`vm["summary"]`)
   - Place directly under the page heading/lede (Answer → Evidence → Trust).
   - Show overall win rate (`52.4%`) and lift (`+2.5%`), plus the 4-round slot strip:
     - Round 1–3 positive vs. Round 4 negative (`-0.6%`) is the key tactical insight.
   - Omit raw `g` counts (Policy A2).

2. **Visible FAQ Block** (`vm["faqs"]`)
   - Render the 3 Q&As from `vm["faqs"]` near the bottom of `<main>` (e.g., hairline-separated list or `<details>`).
   - **Important for SEO**: Google's `FAQPage` structured data guidelines expect the questions/answers in JSON-LD to also be visible on the page.

3. **List Column Labels & Optional Sort** (`vm["rows"]`)
   - Add a subtle header row above `.dw-list` clarifying `Champion` / `Best 1st Item (+Win-Rate Gain)` / `Alternative`.
   - Optional: allow toggling sort between `lift` (default) and `name`.

4. **Standard Navigation & Footer (`.page-footer`)**
   - Add cross-links to `{prefix}/`, `{prefix}/augments/`, `{prefix}/augments/pools/` so Google search visitors explore the rest of the site.
   - Add the standard `.page-footer` with `/about/`, `/privacy/`, and the Riot Games disclaimer (required before enabling AdSense).

---

## 4. Enabling AdSense After UI Polish

Once Section 3 is implemented and visually verified (dark + light themes, desktop + mobile):

1. In `scripts/tierlist_render.py`, pass `include_adsense=True` to `write_destiny_pages(root, site_url=site_url, include_adsense=True)`.
2. Verify:
   - Production build (`site_url="https://arammeta.com"`) includes `ca-pub-8593280194977470` on all 3 locales of `weapon-of-destiny`.
   - Local/preview builds omit it.
   - Privacy link and footer are present on all 3 locales.
3. Optional phase 2: if auto-ads underperform on the data table, add 1 fixed-height responsive `<ins class="adsbygoogle">` slot between the summary/common-items block and the champion filter bar (reserve `min-height` to prevent CLS).

---

## 5. Next Growth Levers (Post-Upgrade)

1. **Replicate the dedicated-page pattern for English long-tail SEO**:
   - `/en/augments/weapon-of-destiny/` alone generated 40,387 impressions because specific mechanic/build-altering augments have high search intent and far less competition than generic tier lists.
   - Candidate next pages: other Mayhem augments whose value strongly depends on champion pairing or itemization.
2. **Low-friction Sponsorship / Donation Entry**:
   - Once the owner registers Ko-fi (for global/EN + TW) and optionally ECPay (for TW), place quiet links in:
     - `.page-footer` (site-wide)
     - `/about/` & `/en/about/`
     - `/wrapped/` result footer (highest goodwill moment; keeps `/wrapped/` ad-free).
