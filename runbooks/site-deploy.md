# Site Publish Runbook

## 私有網站原始碼

網站 UI 與渲染器由 [arammeta-web](https://github.com/Lanternko/arammeta-web) 管理。[公開倉](https://github.com/Lanternko/arammeta) 管理爬蟲、統計、模型、建置入口、`web-revision.txt` 與 `docs/`。只有公開倉的 `main` 分支 `/docs` 會發布至 arammeta.com。舊 worktree 仍有追蹤中的 UI 時，勿直接合併或推送舊版來源。

1. 發布 UI 前核對兩倉狀態，在私有倉修改、測試、提交並推送。確認遠端可取得該提交後，從公開倉最新 `origin/main` 建乾淨 worktree，把完整 40 位小寫 SHA 寫入 `web-revision.txt`（ASCII，無 BOM）。僅預覽時不推送兩倉。
2. 執行下方 shell-only 指令會透過 Git 憑證自動載入指定版本。獨立工具或網站測試前可先執行 `python scripts/build_tier_list.py --prepare-web`。沒有私有權限仍可直接使用 tierlist_engine、爬蟲及模型。
3. 公開 worktree 的私有檔案只是建置副本，勿直接編輯或強制加入 Git。切換 SHA 時使用新 worktree。建置後核對 `.web-ready` 與 `web-revision.txt` 一致。若無權限、版本不符或缺檔，先修復再發布，勿改抓私有 main。例行更新沿用既有版本，毋須切換 Pages 或重啟服務。

## Mental model

正式站是 GitHub Pages 的 `main` branch `/docs`。它是靜態檔案發布，不是常駐 website process：deploy 只會 build、commit、push，**不會重啟網站、crawler、watchdog、API、tunnel 或 League client**。不要把「full data build」說成「restart the full website」。

Source of truth 是 `scripts/templates/`、renderer／builder 與 private data；`docs/` 是生成產物。完整 data artifact allowlist 只由 `src/aram_nn/site/static_publish.py::DEFAULT_DOC_PATHS` 擁有，不在文件或 skill 手抄第二份。

## Intent contract — do not ask twice

| 使用者表達 | 行為 | 是否再確認 |
|---|---|---|
| deploy、publish、ship、上線、更新 live site | 選正確 lane，完成 build→驗證→commit→push→live check | 不再問「確定要部署嗎」 |
| frontend-only deploy、CSS／JS／copy 上線 | 固定走 frontend shell lane | 不改成 full data build，也不再確認 |
| refresh data、更新勝率／patch／tier list | 固定走 routine data lane | 不再確認 |
| fix／change／preview，但沒有 live／deploy 語意 | 修改並 local preview／驗證 | 不 push |

只有 lane 無法從需求和 diff 判斷、會夾帶 unrelated WIP、需要額外服務重啟、test／build 失敗或出現 merge conflict 時才停下詢問。若 agent 能從修改範圍判斷，就直接執行，不把可自行回答的問題丟回使用者。

## Choose one lane

| Lane | 何時用 | 公開資料 | 計算量 | Runtime restart |
|---|---|---|---|---|
| 1. Routine data publish | 新 games、勝率、patch、tier／augment／radar／axes 更新 | 更新 | 完整 data build | 無 |
| 2. Frontend shell publish | CSS、JS、copy、layout、HTML shell、SEO metadata | 沿用目前 payload | shell-only，秒級 | 無 |
| 3. Generator／schema publish | public JSON contract、統計邏輯、renderer data assembly 改變 | 可能更新 | tests 後完整 data build | 無 |

Generic「deploy these changes」先看 diff：只有 template／shell UI 就用 lane 2；資料或 payload contract 改動用 lane 1／3。不要因為同一網站就一律跑 full publisher。

Repository-only integration 不是第四條 site lane。若 diff 只有 `AGENTS.md`、runbooks、skill adapters、tests 或內部 publish tooling，而且不改變 live shell、public payload 或 generated artifact contract，就依 `runbooks/git-workflow.md` 完成 tests→commit→push；不要為了把 source 上線而假跑 shell build 或 full data build。回報必須明示 live UI 與資料均未重建。

## 發布前先看哪些檔案

| 要查的問題 | 入口 |
|---|---|
| 版面、互動及三語頁面 | `scripts/templates/`、`scripts/tierlist_render.py` 的 `_run_shell_only` 與兩條流程共用的 `write_spa_path_shells` |
| 資料抽取、重算及生成 | `scripts/build_tier_list.py`、`scripts/tierlist_engine.py`、`src/aram_nn/site/patch_extract.py` |
| 哪些產物可上傳、Git 花多久 | `src/aram_nn/site/static_publish.py`，隔離工作樹的 Git 各步秒數記在 stderr，watch 模式見 `data/site/static_publish.err.log` |
| 搜尋索引、英雄分享圖 | `src/aram_nn/site/search_discovery.py`、`champion_og.py` 與 `og_upload.py`，英雄 JPEG 走獨立 Cloudflare Pages，Direct Upload 先查缺少的內容雜湊 |

Shell 從最新公開快照取 patch 和日期（`detailVersion` 的 YYYYMMDD 前綴），不需要私人 DB。不要用今天的日期覆蓋快照。相同英雄頁不重寫，仍列入 sitemap。改共用 JS 或 CSS 時三語頁首的版本引用可能一起改變，請保留這些相依變更。

用 `git diff --stat -- docs` 和 `git status --short -- docs/api` 核對實際差異。Git 只推遠端缺少的物件，allowlist 不是每次傳輸的檔案清單。要量 Shell 的推送時間，在原本獲准的 push 前後用 Stopwatch 計時，不要額外推空提交。分開記錄 build、git push 和 Pages 生效時間。背景資料建置遇到遠端前進會作廢，密集改版時應盡量合併同一批已驗證的修改。

## Lane 1 — routine data publish

使用者明確要求立即更新 live data 時，直接執行：

```powershell
python scripts/publish_static_site.py --once --force --patch-prefix auto
```

`--force` 只略過 growth threshold；不略過 build、privacy、allowlist、Git conflict 或 verification。Publisher 會從最新 `origin/main` 建 detached disposable worktree，重算 split payload 與相依 artifacts，只 commit `DEFAULT_DOC_PATHS`，再 push `HEAD:main`。

這條 lane 不會帶入 development worktree 的 source WIP，也不會重啟任何 runtime。自動 watch 才使用 10% growth／12 小時門檻；使用者已明確要求 deploy 時，不先跑 `--check-only` 再回來詢問。

## Lane 2 — frontend shell publish

分倉後公開 Git 歷史的 HEAD 不再追蹤模板，依賴 HEAD 模板差異的 `scripts/build_site_assets.py` 不適用。即使只改 CSS 或 JS，也用下方 shell-only 流程。

適用於 `scripts/templates/site.css`、`site.js`、copy／layout 或只影響 HTML shell 的 renderer change。Production-safe shell build 是：

```powershell
python scripts/build_tier_list.py --shell-only --site-url "https://arammeta.com/" --player-history-api-url "https://api.arammeta.com"
```

Production URL 會自動補 canonical split payload、Meta Pick API 與公開 analytics token。Player-history API 沒有 production 預設，必須如上明確帶入（publisher 的 data build 也帶同一個值）；漏帶會把 `/p/player-history/` 的查詢欄位關掉。Shell-only 讀取現有 `docs/api/tier-list.json`，重建 HTML route shells、`docs/assets/site.js` 與 `docs/assets/site.css`（兩者都以 content-hash `?v=` 被 HTML 引用，必須與 shells 同一個 commit；已在 publisher `DEFAULT_DOC_PATHS`，改 allowlist 後要重啟 publisher），跳過勝率、augment、item／affinity 等完整資料計算；它不把 collector 新增 rows 偷渡進公開 snapshot。既有 tier-list JSON 與 champion shards 必須逐位元保留；模型匯出、comp hydration、payload slimming 與 shard migration 只能由 data build 執行，shell-only 不依賴本機模型。

依 `DESIGN.md` 做受影響 viewport、theme、keyboard／touch 與 console QA。若使用者要求 deploy，審核公開倉 staged diff，僅將變更的 `web-revision.txt` 與完整相依 shell 產物一起提交，禁止加入私有來源，再依 `runbooks/git-workflow.md` 整合並 push；這個 deploy scope 已經是 main integration 的授權，不要再問一次。

簡中 URL prefix 是小寫 `/zh-cn`（2026-09 由 `/zh-CN` 改）。Windows 檔案系統不分大小寫，builder 寫 `zh-cn` 會落進既有的 `docs/zh-CN` 目錄、Git index 也保留舊大小寫，所以第一次 deploy 必須在同一個 commit 做 case-only rename：`git mv docs/zh-CN docs/zh-cn-tmp` 再 `git mv docs/zh-cn-tmp docs/zh-cn`，push 前用 `git ls-files docs | Select-String zh-CN` 確認為空。舊的 `/zh-CN/…` 連結由 `404.html` 轉到小寫，不要另建 `docs/zh-CN` redirect stub（Windows 上會和 `docs/zh-cn` 撞成同一個目錄）。

Frontend lane 不得 stage `docs/api/tier-list.json`、champion shards、radar 或 axes。若 shell build 讓 data artifacts 出現實質 diff，停止並調查；不要擴大成 full data deploy 來掩蓋 scope drift。

專欄文章（`docs/column`、`docs/en/column`、`docs/zh-cn/column`）也是 shell 產物：內容 source 在 `scripts/templates/column/`，由 `write_site_info_pages` 生成並自動進 sitemap；`docs/column` 已在 allowlist。搜尋 discovery 也是 shell 產物：兩條 build 路徑都由 `src/aram_nn/site/search_discovery.py` 從本輪明確生成的 HTML 產生 `sitemap.xml` 與 `robots.txt`，排除 noindex、轉址、非 self-canonical 與未列入本輪的舊檔，語系 alternate 只列存在且互相對應的頁面。Sitemap `lastmod` 只取自頁面 `window.__ARAM_BUILD__` 的 `buildDate`（資料快照日期，`YYYY-MM-DD`）；沒有這個欄位的頁面（about、privacy、舊路徑 stub）不輸出 lastmod，格式不符就略過。不要用 shell build 日期、檔案 mtime 或 wall-clock 假造 lastmod，也不要手改生成清單。

英雄網址直接回傳有英雄名稱、Bayesian 勝率、樣本與資料範圍的 HTML，並由建置期從該英雄的 detail shard 寫入稜彩／金色／銀色增幅前 5 名、核心出裝前 3 組、鞋子與召喚師技能前 2 名的靜態排名（三語各自本地化；空資料整段省略），再以 `scripts/templates/champion-shell.js` 原地載入一份共用 `docs/assets/app-shell.html` 取代它，保留英雄 canonical 與三語 alternate。靜態區塊只在互動 UI 接手前存在（loader 會移除），不可與互動內容重複顯示。排名前另有一段由數據生成的分析文字（`src/aram_nn/site/champion_analysis.py`：強度排名、增幅取捨、常見低勝率裝、前後期、陣容適配），loader 一樣會移除；同一份文字由 data build 寫到 `docs/api/champions/analysis/<cid>.json`，在英雄頁「其他」分頁顯示。Shell-only 不寫這個 JSON（`api/` 必須逐位元保留），新英雄或新文案要等下一次 data publish 才進「其他」分頁。這兩個共用檔、英雄 HTML 和 Sitemap 必須 atomic publish；共用 body 檔標記 noindex，不獨立收錄。驗證直接開啟英雄網址不跳首頁、互動詳情可用、關閉 JS 後仍看得到排名數字，以及 `/en/`、`/zh-cn/` 的語言與 canonical。

年度回顧 `/wrapped/` 由 `scripts/build_wrapped_page.py` 獨立產生。兩條 tier-list build 都會把輸出目錄中現有、可索引且指向自身 canonical 的 `wrapped/index.html` 納入 sitemap。

## Lane 3 — generator or schema publish

只有 public payload schema、統計計算、sharding、artifact dependency 或 builder contract 改變才走這條 lane。先 review source、跑相關 tests，再整合公開來源（若涉及私有建置程式，先推送私有提交並同步公開倉的 `web-revision.txt`）；接著用 lane 1 做完整 atomic build，使 generated artifacts 與新 code 同版。

純 CSS／copy／layout 不屬於 lane 3。不要因為碰到 `tierlist_render.py` 就自動判成 full build；看改動是否改變 data contract，shell-only 能完整反映就仍用 lane 2。

## Automation boundary

Watchdog 的 `publish_static_site.py --watch` 只屬於 routine data lane：依 filtered games 成長 10% 或最長 12 小時評估。Frontend change 不等待 data growth，也不靠 watcher 猜測 source scope。

Data publisher 的 Git contract 維持 isolated：fetch latest remote、detached build、push 前再檢查 remote；remote 前進就丟棄舊 build 並重建，不 merge stale artifacts、不 force push。Publisher 只清理自己建立的 temporary worktree，不整理 human／agent task worktree。

## Stop conditions

- Build／tests／visual QA 失敗：修正或回報 evidence；不以 full deploy 繞過。
- Diff 含 DB、cache、logs、credentials、player identifiers 或 unrelated WIP：停止，不 stage。
- Remote／merge conflict：保留 evidence，依 `runbooks/git-workflow.md` 處理；不 force push。
- Shell lane 缺現有 payload：需要一次 routine data build；這是技術 blocker，不是重新詢問 deploy intent。
- Backend API code 真的需要 service restart：不屬於 Pages deploy，先切到 `OPERATIONS.md` 的 service owner，且只在使用者 scope 涵蓋 backend 時執行。

## Verification by lane

推送後在有 GitHub CLI 登入的本機執行 `python scripts/site_publish_timings.py`，以本機 origin/main 的推送紀錄對應最近 100 筆 Pages builds。僅將標準提交標題 `Shell publish:` 和 `Refresh split tier list ` 歸類。三欄依序是提交到推送完成（含等待）、Pages 建置本身、推送完成到 Pages 回報完成（含建置），後兩欄不可相加。這無法證明 CDN 已刷新，仍需檢查正式網址。資料發布 stderr 的 `git push elapsed` 才是實際 Git 指令耗時。

Routine data：確認 live payload patch／timestamp／row count、主要 JSON 200、首頁／英雄／augment／draft／game 可用，commit 只有 atomic allowlist。

Frontend shell：確認 live CSS／JS／HTML change、canonical／OG／analytics metadata、desktop/mobile 與 console；確認公開 payload version 與 data timestamp 沒有因 UI ship 改變。

三語首頁和 `/champions/` 直接輸出排行，與 `docs/assets/home/`、`docs/assets/icons/` 下的頭像、裝備、橫幅、技能及清單、共用 SPA、其餘 HTML 一起發布。保留前版雜湊檔供快取中的頁面引用。

- 冷開六個排行頁，確認不需 tier-list 或外站圖片就能讀取，停用 JS 仍可看到後排頭像。驗證搜尋、篩選、主題、開英雄再返回。
- 直入三語英雄頁，在分片延遲時仍應看到橫幅、勝率和選用率。互動版載入後比對數字與名次。增幅選秀應在選角後讀取該英雄分片。
- 完整資料發布核對所有 HTML 的 tier-list 版本、`/api/meta-pick/ready` 兩個版本及 `docs/api/champions/by-augment/` 分片與主檔一致。只有主檔宣告支援分片後才從單片讀取增幅排行。

功能回饋頁屬於 frontend shell 的 static artifact，`docs/feedback`、`docs/en/feedback` 與 `docs/zh-cn/feedback` 必須和 footer link 一起 atomic publish。表單送出依賴 API 的 `POST /api/feedback`；若只發布 Pages 而 API task 尚未更新，頁面會保留 GitHub Issue fallback，不得宣稱私有回饋已成功收件。

Pages／CDN 可能短暫延遲，但這是 artifact propagation，不是 website restart。回報時列出公開 commit 與實際使用的私有 SHA，並明示本輪是「data publish」或「frontend shell publish」，並說明哪些資料有／沒有重算。
