# Documents Index

`documents/` 保存可閱讀的研究輸出、架構說明、指南、報告與歷史文件；它不是網站 `docs/` 生成目錄。這是 `documents/` 唯一的索引，子目錄不再各自放 README。大型簡報 workspace、node_modules、圖片與匯出檔仍是 local-only，不納入主要 repository 文件圖。

Current owners：產品決策在 [`../PRODUCT.md`](../PRODUCT.md)，網站設計在 [`../DESIGN.md`](../DESIGN.md)，模型與資料決策在 [`../MODEL.md`](../MODEL.md)，live operation 在 [`../OPERATIONS.md`](../OPERATIONS.md)。放置、命名與歸檔規則見 [`../runbooks/repo-hygiene.md`](../runbooks/repo-hygiene.md)。

新增、搬移或歸檔文件時，在同一個 commit 更新本索引；`tests/test_repo_layout.py` 會檢查每個文件都有列在這裡。

## Handoff

接續工作先看本節。每個進行中項目保留日期、已確認的版本或證據、阻塞、下一步與待驗項。只更新自己負責的列，完成後移除或轉入報告。這裡不追蹤每次資料刷新，也不取代即時狀態。

| 範圍與確認日期 | 已確認 | 阻塞與下一步 |
|---|---|---|
| 命定武器，2026-12-18 | [12 月 14 日指南](guides/destiny-page-upgrade.md)含當時的 SEO 觀察和提案。現況以 [renderer](../src/aram_nn/site/destiny_page.py) 和 [測試](../tests/test_destiny_page.py) 為準。 | 指南不代表已發布或已授權投放廣告。接續時先比對提案與現行頁面，再依 [A2](../PRODUCT.md#a2) 驗收。 |
| 正式環境，2026-12-18 | 檢查基準為 02b28a91a9。主 checkout、發布 worktree、Meta Pick 和年度回顧的程式來源可能不同。 | 未驗證執行中版本。接手故障時先查 [操作手冊](../OPERATIONS.md) 的程序、快照與 log，再決定是否需要變更。 |
| 推薦研究，2026-12-18 | [SYNERGY-01](../MODEL.md#推薦排序的負結果) 保留現有 ML 排序。 | 舊跨版輸出尚未核實。只有符合重開條件才用新時間窗評估。 |

交接前查 `git status --short --branch`、`git worktree list --porcelain` 和目標分支最近變更。不要把其他工作樹當成自己的進度。文件新增或搬移後，在交付前執行 `python -m pytest -q tests/test_repo_layout.py -k 't6 or t7'`，確認索引與相對連結測試有執行且通過。

## 常用查詢

- 英雄搜尋提示與分享按鈕見 [設計規範](../DESIGN.md)，樣本數與追蹤例外見 [產品判例](../PRODUCT.md#decisions)。
- 固定 OG 圖卡由 [renderer](../scripts/tierlist_render.py) 呼叫 [apply_static_og_cards](../src/aram_nn/site/static_og.py)。檢查[卡片測試](../tests/test_static_og.py)和 [DEFAULT_DOC_PATHS](../src/aram_nn/site/static_publish.py)，是否發布依[操作手冊](../runbooks/site-deploy.md)。
- 年度回顧漏計流量先查 [build_wrapped_page](../scripts/build_wrapped_page.py) 的 beacon 注入和[覆蓋測試](../tests/test_site_analytics_coverage.py)。查詢失敗另查 API 執行版本。

## Architecture

- [`architecture/backend-frontend.md`](architecture/backend-frontend.md) — 公開站、private collector、optional backend 與 privacy boundary。

## Guides

- [`guides/destiny-page-upgrade.md`](guides/destiny-page-upgrade.md) — 命定武器資料、SEO 與 UI 的歷史交接提案，現況見上方 Handoff。
- [`guides/experiments-and-data.md`](guides/experiments-and-data.md) — 實驗 manifest、變因控制、evaluation 與 promotion gate 的執行模板。

## Reports

依日期新到舊。報告內的數字只適用於其標示的 dataset、patch 與日期；現行 modeling policy 見 [`../MODEL.md`](../MODEL.md)，網站設計見 [`../DESIGN.md`](../DESIGN.md)。

- [`reports/2026-11-10-repo-reorganization.md`](reports/2026-11-10-repo-reorganization.md) — 一次性 repository 整理 spec 與執行紀錄；長期規則在 [`../runbooks/repo-hygiene.md`](../runbooks/repo-hygiene.md)。
- [`reports/2026-10-15-crawler-throughput.md`](reports/2026-10-15-crawler-throughput.md) — Crawler 降速診斷與修正（單一 SQLite writer 與 LCU 探測重啟行為）。
- [`reports/2026-10-09-recommender-release.md`](reports/2026-10-09-recommender-release.md) — Windows 自動更新版 recommender 的發布與驗證結果。
- [`reports/2026-10-09-augment-encounter-bound.md`](reports/2026-10-09-augment-encounter-bound.md) — 增幅整場出現上界的模型與決策範圍。
- [`reports/2026-10-03-augment-weight-expansion.md`](reports/2026-10-03-augment-weight-expansion.md) — 增幅池權重是否等於發放機率倍數（16.18＋16.19，約 2 倍量級；歷史存檔）。
- [`reports/2026-10-03-search-discovery.md`](reports/2026-10-03-search-discovery.md) — arammeta 搜尋曝光與收錄基礎。
- [`reports/2026-09-30-workspace-consolidation.md`](reports/2026-09-30-workspace-consolidation.md) — 2026-09-30 工作區整合與發布紀錄；內文描述當時狀態，路徑可能已過期。
- [`reports/2026-08-10-issue-16-analysis.md`](reports/2026-08-10-issue-16-analysis.md) — Issue #16 的研究分析（玩家專精與動態海克斯資料）；結論需和 `MODEL.md` 的現行 policy 一起解讀。
- [`reports/2026-06-14-final-project-report.md`](reports/2026-06-14-final-project-report.md) — 現行 final project report；引用當時 dataset 與結果時以此版為準。
- [`reports/2026-06-11-composition-analysis-handoff.md`](reports/2026-06-11-composition-analysis-handoff.md) — composition 分析 handoff；保留實驗證據與限制，不是現行 policy owner。
- [`reports/2026-05-15-personal-data-audit.md`](reports/2026-05-15-personal-data-audit.md) — repository 個資／secret audit 快照（skill 格式的審計流程說明）。

## Archive

本區只保存歷史背景、被否決的方向與可追溯快照；沒有任何檔案可以自稱 current canonical。被新版取代的報告在檔頭標示 `Superseded by`。

- [`archive/PLAN-2026-05-12.md`](archive/PLAN-2026-05-12.md) — 原根目錄 `PLAN.md`：2026-05-12 的 historical plan（standard ARAM、queue 450）；現行模型決策只看 `MODEL.md`。
- [`archive/MODEL_NOTES-2026-05-20.md`](archive/MODEL_NOTES-2026-05-20.md) — 2026-05 模型方向快照（含併入的舊 `MODEL_NOTES.md`）；已被 `MODEL.md` 取代。
- [`archive/PRODUCT.md`](archive/PRODUCT.md) — 舊產品敘事；已被根目錄 `PRODUCT.md` 取代。
- [`archive/DESIGN.md`](archive/DESIGN.md) — 舊 design system；已被根目錄 `DESIGN.md` 取代。
- [`archive/TODO.md`](archive/TODO.md) — 2026-05 dataset 與實驗 backlog 快照；不是現行工作清單。
- [`archive/article-cover-banners.md`](archive/article-cover-banners.md) — 尚未發布 Articles feature 的 cover convention。
- [`archive/design-experiments/z7k-washoku.md`](archive/design-experiments/z7k-washoku.md) — 和色 Zen preview 的設計實驗。
- [`archive/2026-05-31-final-project-text-report.md`](archive/2026-05-31-final-project-text-report.md) — 被 2026-06-14 final report 取代的文字草稿。
- [`archive/2026-06-28-site-redesign-handoff.md`](archive/2026-06-28-site-redesign-handoff.md) — 歷史 redesign handoff；現行設計以根目錄 `DESIGN.md` 為準。

## Local workspaces

- `open-slide-ethereal-items/`
- `open-slide-final-project/`

這兩個目錄是各自有 `AGENTS.md`、dependencies 與 build contract 的獨立 Open Slide workspace，只是暫存在 `documents/`；不屬於根專案文件階層，也不應被根專案的 Markdown audit 遞迴納入。
