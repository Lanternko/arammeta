# OPERATIONS — 本機 harness 總圖

這是「這台 Windows 主機有哪些常駐鏈、誰負責拉起、設定在哪裡、怎麼觀測與重建」的單一入口。Crawler stall、single-writer cutover 與網站 deploy 的精確判斷流程留在 `runbooks/`，不在這裡複製。

## 1. 拓撲

```text
MayhemLCUWatchdogKeepalive（Task Scheduler，每分鐘）
└─ scripts/watchdog_keepalive_hidden.vbs
   └─ scripts/watchdog_keepalive.ps1
      └─ pythonw scripts/mayhem_lcu_watchdog.py
         ├─ lcu_collector.py snowball-workers：一個 SQLite writer + W01／W02 RPC producer + G01 ID-gap producer
         ├─ publish_static_site.py --watch：資料成長門檻發布 GitHub Pages
         └─ refresh_recommender_models.py --watch：成長門檻更新本機推薦模型

ARAMMeta API／Tunnel（Task Scheduler，登入時啟動）
├─ data/site/run_meta_pick_api.py
├─ data/site/run_arammeta_tunnel.py
├─ data/site/run_wrapped_api.py：年度回顧查詢 API（:8793，code 跑 worktrees/wrapped-runtime）
└─ ARAMMeta Watchdog（登入時＋每分鐘）自癒 API、Wrapped API 與 tunnel
   └─ data/site/watch_arammeta.py

ARAMMeta Backup（Task Scheduler，每日 03:15）
└─ data/site/backup_meta_pick_db.py

ArammetaPruneStaleDbSnapshots（Task Scheduler，每日 04:15）
└─ scripts/prune_stale_db_snapshots_run.ps1
   └─ python scripts/prune_stale_db_snapshots.py --apply

Crawler 通知（Task Scheduler）
├─ ArammetaCrawlerStallAlert：每 5 分鐘，只有異常／恢復才送 Discord
└─ ArammetaCrawlerStatusDiscord：每 6 小時送狀態摘要
```

本機 GUI「ARAM Recommender (source)」直接啟動 `pythonw scripts/recommend_gui.py`，不屬於上述常駐鏈。公開 Windows 單檔版的更新與發布依 `runbooks/desktop-release.md`；它不會啟動 crawler。Refresher 的桌面資料發布需明確加入 `--desktop-release-tag`，source 支援不代表既有 daemon 已啟用。

桌面資料發布的 production wrapper 設定為 `--desktop-release-tag latest --desktop-region TW`，由 watchdog 傳給 refresher；每輪解析最新正式桌面 release，無需隨 EXE 改版手改 tag。2026-10-09 已取得使用者確認並切換既有 daemon，保留 collector／static publisher。啟用驗收需核對 live argv、`[desktop-publish]` 成功紀錄、publish-state 與公開 manifest。每輪先發布已有的驗證模型，再進訓練資源門檻；成功重訓後同輪發布新模型。EXE source 進 main 後由 GitHub Actions 自動建置／驗證／發版，網站下載入口與手動恢復流程見桌面 runbook。

## 2. 設定所有權

| 設定 | Source of truth | 現行 production profile |
|---|---|---|
| 排程入口 | `runbooks/task-definitions/MayhemLCUWatchdogKeepalive.xml` | 每分鐘呼叫 hidden VBS |
| Crawler／publisher／model wrapper | `scripts/watchdog_keepalive.ps1` | 一個 `snowball-workers` fleet（2 producer，degraded 1）；adaptive `games-per-player=0`；另加 1 個 G01 ID-gap producer（watchdog `--id-gap-producers`，0 關閉）：沿 TW gameId 序列查 DB 沒有的 ID，只存 2400／450，`seed_family='id_gap'`，落後即時 4h，cursor 在 `crawl_runtime_state` 的 `id_gap:cursor` |
| History 來源 | 同上 | 前 `--sgp-producers` 個 snowball producer（目前 2＝W01＋W02，全部 producer，`--sgp-min-interval-sec 1.0`）直接打 Riot SGP match-history（`apse1-red.pp.sgp.pvp.net`，bearer＝LCU `/entitlements/v1/token` 的 accessToken），一次拿最近 20 場、每場含 10 人完整 detail：不進 LeagueClient match-history 快取、不逐場讀 LCU detail。任何失敗該次造訪退回 LCU；連 3 次失敗或任一 429 開 5 分鐘 breaker（Retry-After 較長以它為準）。G01 用 `--id-gap-source sgp` 逐 ID 打 SGP `TW2_{id}/SUMMARY`（與 LCU `games/{id}` 同樣 404／200 判定，~0.2s vs ~1.5s），同一套 per-ID fallback＋breaker；`--id-gap-rps 6 --id-gap-concurrency 6`（~21.6k ID/h；2026-11-14 由 4 調高，因 4 rps 在晚間尖峰連前進都追不上、回補停住）要快過台服配號 ~13.3k/h，cursor 才追得上 4h 落後線＝全收，餘裕給往回補當版。`[id-gap] cursor=…` 行尾帶 `sgp_200= sgp_404= lcu_fallback= sgp_429=`。LeagueClient 只剩發 token 與 fallback，match-history 快取不再成長。Producer log 每位玩家標 `history=sgp|lcu`，每 200 次造訪印 `[sgp] visits=… fallbacks=… rate_limited=…`；`[sgp] circuit open` 表示正退回 LCU |
| League memory | 同上 | client 記憶體不降載（degrade=restart=4500 MB；leak 是每個新 puuid 固定成本，降載只會變慢）；safe restart 4500 MB（非資源保護造成的 phase 卡住且 45 分沒收場，保留原有重啟例外）；worker start gate 6500 MB |
| System memory | 同上 | commit ≥80% 或 available RAM ≤3072 MB 降為 1 producer；commit ≥90% 或 available RAM ≤1536 MB 暫停收集；連續 3 次 commit ≤70%、available RAM ≥4096 MB 且 client <3500 MB 才恢復 |
| DB 磁碟空間 | `scripts/mayhem_lcu_watchdog.py` defaults | `games.db` 所在磁碟剩 <5 GB 暫停收集（事件 `pause_workers_disk_full`），≥10 GB 才恢復；暫停期間不做零產出／client 重啟。磁碟滿在下游只會表現成 `WRITER_START_FAILED`／`disk I/O error` |
| Frontier | 同上＋watchdog | manual pending cap 120；queue 450／2400／2450／4310；OPGG＋self＋friends；Classic 主動爬取停用（`--classic-claim-percent 0`，含 fallback），其他玩家 history 中的 Classic 對局仍順帶收集 |
| Static publish | wrapper＋`src/aram_nn/site/static_publish.py` | growth 10%；patch `auto`；新 patch 至少 10,000 games |
| Recommender refresh | `scripts/mayhem_lcu_watchdog.py` defaults | growth 25%；目前 patch 至少 15,000 games |
| 生成站台 allowlist | `src/aram_nn/site/static_publish.py::DEFAULT_DOC_PATHS` | atomic build／stage／commit／push |
| ARAMMeta API tasks | `data/site/install_arammeta_tasks.ps1`（本機、gitignored） | API、Tunnel、每分鐘 Watchdog、03:15 Backup |
| Wrapped API（arammeta.com/wrapped 查詢） | 排程 `ARAMMeta Wrapped API` → `data/site/run_wrapped_api.py`（本機、gitignored）；tunnel `~/.cloudflared/config.yml` 的 `path: ^/api/wrapped/` 規則 | uvicorn `127.0.0.1:8793`，每 IP 每小時 60 次；code 跑 detached `aram-winrate-nn-workspace\worktrees\wrapped-runtime`（不動主 API 的 api-runtime），上線後端改動＝前進該 worktree 再殺 8793 的 process；頁面 `docs/wrapped/` 由 `scripts/build_wrapped_page.py` 產生 |

`mayhem_lcu_watchdog.py --help` 顯示的是通用 CLI defaults；這台機器以 `watchdog_keepalive.ps1` 的參數覆寫為準。調整 production profile 時改 wrapper，不要只改 Python default 或備份 XML。

### Meta Pick 回傳 409 或 API 缺少新功能

先分辨程式碼、資料與正在服務的程序。曾發生 runtime 的舊 snapshot 造成 patch mismatch，也曾有殘留子程序佔用連接埠，使新 launcher 反覆出現 10048。

1. 在主機核對本機 `data/site/run_meta_pick_api.py` 與執行環境的 `ARAM_SITE_SOURCE_ROOT`。此機曾釘在獨立 api-runtime worktree，查該目錄的 HEAD、實際程序來源與監聽 PID。不要從 main 的版本推定已載入。
2. 正式 launcher 將 `ARAM_META_PICK_SNAPSHOT` 指向主機的 `data/site/meta_pick_snapshot.json` 並設 `ARAM_META_PICK_SYNC=1`。初次部署先由 `aram_nn.site.meta_pick_snapshot.SnapshotMirror.refresh` 取正式站資料，之後每 60 秒重新驗證。失敗保留前一版，超過 3 分鐘未驗證則暫停送分並標記舊榜。禁止指向 Git 追蹤檔。
   核對 `GET /api/meta-pick/ready` 的 `ok` 和 `sync`，並核對 `score_version`、`detail_version` 與正式站 `api/tier-list.json`。前端送出兩個版本欄位且已完成資料發布驗證後，才在 launcher 設定 `ARAM_META_PICK_REQUIRE_VERSION=1`。異版回 409，不寫入。變更 launcher 時一併重啟 parent，不能只重啟子程序。
3. 查 `meta_pick_api.err.log` 與 parent／child 關係。缺本機 launcher 或 log 就記為待驗。年度回顧另有 wrapped-runtime，勿混用。靜態頁發布不授權重啟服務，診斷時不要終止程序。
4. Wrapped runtime 更新後先跑 `python scripts/build_tier_list.py --prepare-web` 備齊私有模板，再切換服務。以 `/api/wrapped/health` 檢查程序存活，`/api/wrapped/ready` 檢查資料庫、索引與工作程序，禁止用玩家查詢當探針。索引故障回 503 並附 `Retry-After`，不快取成查無玩家。
5. 兩支 API 都要啟用 Uvicorn lifespan。存取紀錄在 lifespan 內以 UTC 時間取代來源 IP，網址只記路由模板，未匹配的路徑記為 `/unmatched`。兩支服務都不使用 WebSocket，省略握手紀錄。重啟後呼叫 health，以程式檢查該筆紀錄的位址欄為 UTC 時間，且路徑沒有查詢字串。舊紀錄可能含玩家查詢字串，僅限本機處理。

### 網站資料備份與回復

原有 `ARAMMeta Backup` 每天 03:15 呼叫 `aram_nn.site.backup.backup_site`。在 `data/site/backups/backup-status.json` 檢查日期及三個資料庫結果。計分沿用每日檔名，回饋及事件各輪替 14 份。每份使用 SQLite 線上備份，檢查必要資料表與 `quick_check` 通過後才替換目標。備份含私人資料，留在本機。

回復前先將所選備份還原到暫存資料庫核對完整性與資料日期。暫停對應 API 及可重啟它的 watchdog，保留原 DB 與 WAL／SHM，再用 SQLite backup API 回寫，驗證後恢復服務並核對探針。這個程序不涉及爬蟲或 `games.db`。批次匯入端點要求設定 `ARAM_SITE_ADMIN_TOKEN`，缺少憑證時停用。

## 3. 狀態與 log

| 範圍 | 位置 |
|---|---|
| Keepalive 啟動／心跳 | `logs/mayhem-lcu-watchdog-keepalive.log` |
| Watchdog stdout／stderr | `logs/mayhem-lcu-watchdog.out.log`、`.err.log` |
| Watchdog recovery events | `data/monitor/mayhem_lcu_watchdog.jsonl` |
| Fleet stdout／stderr | `.codex/logs/mayhem_lcu_watchdog/snowball_fleet_*.{out,err}.log` |
| Producer stdout／stderr | `.codex/logs/mayhem_lcu_watchdog/snowball_W*.log`、`snowball_W*.err`；ID-gap 是 `snowball_G*.log`／`.err` |
| Crawler growth metrics | `data/monitor/crawl_metrics.jsonl` |
| Static publisher | `data/site/static_publish.{out,err}.log`、`static_publish_state.json` |
| Model refresh | `data/site/model_refresh.{out,err}.log`、`model_refresh_state.json` |
| Discord crawler tasks | `logs/crawler-stall-alert.log`、`logs/crawler-status-discord.log` |
| Stale DB snapshot 保留策略 | `logs/prune-stale-db-snapshots.log`（無可刪時不寫 log） |
| ARAMMeta API／tunnel／backup | `data/site/` 下對應 `.log`、`.out.log`、`.err.log` 與 `backups/` |
| Wrapped API | `data/site/wrapped_api.{out,err}.log`；watchdog 動作記在 `data/site/arammeta_watchdog.jsonl` 的 `wrapped_ok` |

State JSON／JSONL 是恢復與門檻判斷依據，不是可隨手清除的 cache。`games.db`、`games.db-wal`、`games.db-shm` 在 collector 執行時絕對不要移動、替換或分開處理。

### 記憶體監控與調節

- League 門檻使用 `max(RSS, Private Bytes)`。RSS 只代表目前駐留 RAM 的頁面，不能代表程序對全系統記憶體承諾額度的占用；state 同時保留兩個數值及所選指標。
- Windows system commit 直接取 `GetPerformanceInfo` 的 CommitTotal／CommitLimit（[Microsoft 欄位定義](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information)）；可用實體 RAM 取系統計數器。每個監控週期取一次，不啟動 WMI／PowerShell 子程序，也不掃描歷史 log。
- 系統壓力先降 worker，嚴重時透過既有 graceful fleet stop 暫停收集；不停止其他應用程式、publisher 或 model refresher。壓力恢復後會自動續跑；worker 數相同時不重建 fleet。
- 恢復採連續健康樣本，避免門檻附近反覆重開。讀值缺失不當成記憶體充足；既有 client 門檻仍有效。資源保護造成的暫停不可當作 client 卡住、進而繞過遊戲狀態保護的證據。
- 這是每分鐘的壓力調節，不是硬性配置額度；其他程式在兩次取樣間突然大量配置記憶體仍可能耗盡系統。Client 重開會回收舊程序記憶體，無法根治其內部持續增長的原因。

一次性任務複製整份 `games.db`（publish snapshot、offline backup）留下的 60 GB 級副本由 `scripts/prune_stale_db_snapshots.py` 收：預設只掃 `data/site`、只動 ≥1 GB 且 ≥7 天、有 SQLite magic header 的檔。`data/lcu` 與 `games.db`／`meta_pick.db` 是 hard-deny，改參數也碰不到。保護是明示的而不是靠檔名或年齡猜——`player_history/service/` 下 API 在服務的 snapshot 與 `games-backup-*` 同日、同命名詞彙，且 API 只在請求時開檔，獨佔開檔測試看起來一樣「空閒」。要新增保護目錄改 `DEFAULT_PROTECT_GLOBS`，或讓 manifest／state JSON 提到該檔名即可。無 `--apply` 時只印計畫。

## 4. 快速觀測

### 背景分析的共同資源保護

`src/aram_nn/heavy_jobs.py` 在 publisher 與 model refresh 的 Python pipeline 入口共用同一個 OS file lock，整輪持有，涵蓋 isolated publisher worktree 與所有分析子程序。等待中的工作不載入分析資料，也不占用共用鎖；`--force` 不略過保護。`--check-only` 與 model refresh 的 `--dry-run` 僅檢查、不占鎖；publisher 的 `--dry-run` 仍會 build，因此受保護。

- 啟動：model refresh（team-column projection＋participant batches）使用 available RAM ≥8 GiB、commit ≤90%、commit 剩餘 ≥6 GiB；site build 使用 available RAM ≥6 GiB、commit ≤95%、commit 剩餘 ≥2 GiB。兩者均連續三次、間隔 30 秒，且取得共用鎖後再確認一次。其他工作保留 `heavy_jobs.Limits` 的 24 GiB／70% 保守預設。計數器缺失則等待；每 10 分鐘在 caller log 說明等待原因。
- 執行：每秒取樣；model refresh 在 available RAM ≤3 GiB、commit ≥96% 或 commit 剩餘 ≤2 GiB 時停止；site build 使用 available RAM ≤2 GiB 或 commit ≥98%。計數器失效也停止該分析程序樹，讓本輪失敗。Watch daemon 依既有 interval 重試，下輪仍須重新通過 admission。Resource abort 不會被 optional radar 的一般 nonzero-exit fallback 吞掉，也不會推送本輪網站或更新成功 watermark。
- 鎖與事件：預設 `%LOCALAPPDATA%/AramMeta/heavy-jobs/{analysis.lock,events.jsonl}`，不同 checkout、不同 state 檔仍互斥。測試／獨立主機可用 `ARAM_HEAVY_JOB_DIR` 指定；同主機的兩條 production 管線必須保持相同值。不可刪除使用中的 lock 檔。
- Event 保存 waiting/admission/abort/release、系統 sample、threshold、command，以及子程序與 descendants 的 PID、PPID、creation time、RSS、Private Bytes；事件含本機路徑，僅留本機。
- 修正啟用需讓兩個既有 daemon 載入新 source；只更新檔案不會改變已啟動的 Python process。此保護只涵蓋這兩條管線；手動直接執行訓練腳本不在範圍內。每秒取樣仍無法保證阻止瞬間大於餘裕的配置，也不修復分析腳本本身的整批載入問題。

```powershell
# 排程狀態
Get-ScheduledTask | Where-Object { $_.TaskName -match 'Mayhem|ARAMMeta|ArammetaCrawler' } | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName MayhemLCUWatchdogKeepalive

# Watchdog、snowball-workers fleet、publisher、model refresher
Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -match 'mayhem_lcu_watchdog|lcu_collector.py snowball|publish_static_site|refresh_recommender_models' } | Select-Object ProcessId,Name,CommandLine | Format-List

# Collector 與最近 harness event
python scripts/lcu_collector.py status
Get-Content data/monitor/mayhem_lcu_watchdog.jsonl -Tail 10
Get-Content logs/mayhem-lcu-watchdog-keepalive.log -Tail 10

# Publisher／model state
Get-Content data/site/static_publish_state.json
Get-Content data/site/model_refresh_state.json
```

不要只用「process 存在」判斷 crawler 健康；workers alive 但 Mayhem 不成長時，依 `runbooks/crawler-stall.md` 先記錄 metrics、查 LCU 與 seed yield。

首次拜訪車道以 `crawl_seen.process_count > 0` 為 canonical 判斷，透過 SQLite triggers 同步 `crawl_queue.has_been_crawled` 與 partial index。Writer 啟動時依 `first_visit_state_v1` 做一次既有 frontier 回填；後續重開不重掃。這避免領取玩家時逐筆探查整個 revisit backlog，阻塞單一 writer 並引發 RPC 逾時。LCU 健康探測失敗時隔 1 秒再確認一次；只有兩次皆失敗才交給原有恢復流程，state 的 `lcu.probes` 保存各次狀態、耗時與錯誤類型，不保存玩家回應內容。

Writer 寫入路徑（`writer_service.py`／`writer_supervisor.py`／`wal_checkpointer.py`）的可調項都是環境變數，改動後要重啟 fleet 才生效：

| 變數 | 預設 | 作用 |
|---|---|---|
| `ARAM_WRITER_CACHE_MB` | 256 | writer 連線的 SQLite page cache |
| `ARAM_WRITER_JOURNAL_LIMIT_MB` | 1024 | checkpoint 追上後，WAL 檔縮回的大小上限 |
| `ARAM_WRITER_MMAP_MB` | 0（關） | 這個 SQLite build 上限約 2 GB，只蓋得到檔案前 1%，預設不開 |
| `ARAM_WRITER_CHECKPOINT_SEC` | 30 | 背景 thread 做 `wal_checkpoint(PASSIVE)` 的週期；0＝退回 SQLite 內建 auto-checkpoint |
| `ARAM_WRITER_GROUP_COMMIT` | 1 | 一輪服務的所有請求共用一次 commit（回應仍在 commit 後才送）；0＝每請求各自 commit |
| `ARAM_WRITER_PENDING_COUNT_TTL_SEC` | 30 | `pending_count` 的快取秒數（只用於進度 log） |
| `ARAM_WRITER_REQUEST_RETENTION_H` | 24 | `writer_requests` 保留時數；writer 閒置時分批刪舊列與已結束的 claim 列，0＝不清 |
| `ARAM_WRITER_PRUNE_MAX_WAL_MB` | 4096 | WAL 檔超過此大小時暫停上述清理（清理是最大的 WAL 來源；WAL 被 reader 釘住時不再加碼），0＝不檢查 |
| `ARAM_WRITER_WAL_ASSIST_MB` | 512 | WAL 檔超過此大小時，writer 約每秒在請求之間自己補完 checkpoint 的尾巴，讓下一筆寫入能把 WAL 從頭寫起（背景 thread 永遠落後幾個 frame，光靠它 WAL 不會歸零），0＝停用 |

`snowball_writer.log` 新增三種訊息：`wal checkpoint ... backlog=N`（單次 >5 秒，或 WAL 積壓 >1 GiB 時每 10 分鐘一行；積壓不降代表有 reader 長時間握著讀取交易）、`wal truncate ... busy=N`（背景 checkpoint 追上後把 WAL 截回 0；`busy=1` 代表有 reader 還在 WAL 裡，30 秒後再試）、`slow batch commit`、`BATCH_LOST`（整批未落盤，該批 producer 都收到 `INTERNAL_ERROR`）。

## 5. Lifecycle 與故障分流

- Keepalive 每分鐘只檢查 watchdog parent；parent 消失會被拉起，parent 再確保 workers、publisher、model refresher 存活。調參後需讓舊 parent 結束並由排程重生，否則仍跑舊 argv。新 parent 不比對既有 fleet 的 argv，所以 fleet 參數（例如 `--sgp-producers`）要另外讓 fleet 重起：在 `data/lcu/.games.db.snowball.stop` 寫入 `stop`，fleet 約 15 秒內優雅退出，新 parent 下一輪以新 argv 重起。
- Watchdog 只在安全 gameflow phase 重啟 League，並記錄 action 時的 League memory、門檻與 LCU status。不要直接啟動 `LeagueClient.exe`；重啟必須經 Riot Client launch／remoting 路徑。
- `workers alive + Mayhem 不成長`、大量 `target_games=0`、LCU auth 或 seed family 問題：用 `runbooks/crawler-stall.md`；需要換 OPGG page window 時再用 `runbooks/opgg-seed-refresh.md`。
- Harness 只擁有 routine data publisher：它在 disposable isolated worktree 依成長門檻更新資料，development worktree dirty 不應阻擋或被覆寫。Frontend shell publish 是 task workflow，不是 watchdog child；兩者都只發布 GitHub Pages 靜態檔案，不會重啟 crawler、API、tunnel 或其他 runtime。失敗先看 `data/site/static_publish.err.log`，lane 與操作依 `runbooks/site-deploy.md`；一般 Git／worktree lifecycle 依 `runbooks/git-workflow.md`。
- `sync_site_backend.py --watch` 是本機 DB → 公開 games backend 的獨立鏈，不由 crawler watchdog 啟動；首次灌資料才使用 `--force`。Public schema 會拒絕 PUUID、summoner name、Riot ID 與 UUID-like PUUID。
- `POST /api/feedback` 是只寫入的功能回饋入口，資料獨立保存於 `ARAM_FEEDBACK_DB`（預設 `data/site/feedback.db`），沒有公開讀取 API。正式 API task 必須保留該路徑在私有資料目錄，並可用 `ARAM_FEEDBACK_RATE_LIMIT_PER_HOUR` 調整每個客戶端的限流；回饋內容需透過受控的本機資料庫流程整理，不直接自動轉成公開 Issue。 Discord 通知由 API lifespan 啟動單一背景 worker；設定 `ARAM_FEEDBACK_DISCORD_WEBHOOK_FILE` 指向 private UTF-8 webhook 檔，或使用 `ARAM_FEEDBACK_DISCORD_WEBHOOK_URL`（不可提交 URL）。每筆新回饋與 `feedback_discord_outbox` 同 transaction 保存；兩秒輪詢、120 秒 lease、10 秒 HTTP timeout，成功紀錄 Discord message ID，失敗依退避／429 retry-after 重試。舊版回饋不自動補送；honeypot 不排入。投遞是 at-least-once，回應遺失或送達後程序崩潰可能重複，依 F 編號辨識。Webhook 與 Discord response body 不進 log；用 outbox 的 `attempts`、`last_error`、`delivered_at` 查狀態。本站不寄 Email，表單 Email 只供站方回覆，會隨已同意的回饋轉送私有 Discord 頻道。Webhook 設定需保存在 API host 的 ignored private path，變更後只重啟 ARAMMeta API。
- OPGG、crawler、publisher 正在跑時，不整理 `data/lcu/`；舊 log 只在 collector 完全停止後移到 `logs/archive/`，SQLite 三件套永遠排除。

## 6. 重建

主 crawler keepalive 可由 tracked XML 重建；目前這台機器上的 ARAMMeta API 四個 tasks 可由本機 installer 重建：

```powershell
schtasks /create /tn MayhemLCUWatchdogKeepalive /xml runbooks\task-definitions\MayhemLCUWatchdogKeepalive.xml
powershell -NoProfile -ExecutionPolicy Bypass -File data/site/install_arammeta_tasks.ps1
```

`data/site/` 整體被 gitignore，因此 ARAMMeta installer／launchers、`ARAM_SITE_ADMIN_TOKEN` 與 `%USERPROFILE%\.cloudflared\config.yml` 都不會隨 clone 回來。`ArammetaCrawlerStallAlert` 與 `ArammetaCrawlerStatusDiscord` 也只有本機 Task Scheduler 定義，repo 尚無 installer／XML。重灌前必須另做安全備份；不能把「目前機器上存在」當成可重建 harness。

## 7. 相關文件

- Repo 全域不變量：`AGENTS.md`
- 實驗、資料 lineage 與 promotion gate：`documents/guides/experiments-and-data.md`
- 網站設計、CSS token 與 visual QA：`DESIGN.md`
- Crawler stall／LCU recovery：`runbooks/crawler-stall.md`
- OPGG seed refresh：`runbooks/opgg-seed-refresh.md`
- Git／worktree workflow：`runbooks/git-workflow.md`
- Tier-list 發布：`runbooks/site-deploy.md`
- 腳本索引：`scripts/README.md`
- 現行模型、資料與實驗決策：`MODEL.md`
- 歷史模型計畫與快照：`documents/archive/PLAN-2026-05-12.md`、`documents/archive/`
