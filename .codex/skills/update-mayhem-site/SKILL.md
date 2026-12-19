---
name: update-mayhem-site
description: Refresh, deploy, upload, publish, or 上線 the ARAM Mayhem GitHub Pages tier-list website for this repo. Use for arammeta-web private UI changes, public arammeta releases, and deploy SOP updates.
---

# Update Mayhem Site Adapter

1. Read `../../../runbooks/site-deploy.md` completely before taking any action.
2. Select exactly one site lane from the requested scope: routine data, frontend shell, or generator/schema. If the change is only deploy documentation, skill adapters, tests, or internal publish tooling and does not change live artifacts, use the runbook's repository-only integration rule instead of inventing a site rebuild.
3. Treat an explicit deploy/publish/ship/live-site request as authorization to complete the matching build, verification, commit, and push; do not ask for the same confirmation again. A change/preview request without deploy intent stays local.
4. Follow the runbook's isolated publisher, canonical allowlist, failure routing, and verification.
5. For UI changes, also read `../../../DESIGN.md`.

## 雙倉發布檢查

- 先辨識兩倉和目前分支。只有公開倉 `Lanternko/arammeta` 的 `main` 分支 `/docs` 部署到 GitHub Pages。爬蟲、統計及模型在公開倉，爬蟲服務更新另查 `../../../OPERATIONS.md`。
- UI、模板、CSS、JS 與渲染器在私有倉 `Lanternko/arammeta-web` 修改。若目前 checkout 沒有 `web-revision.txt` 或仍追蹤模板，改從最新公開 `origin/main` 開工作樹，勿沿用分倉前的部署方式。
- UI 上線先推送私有提交，再於乾淨公開 worktree 將其完整 SHA 寫入 `web-revision.txt`，執行 shell-only 與視覺 QA。核對 `.web-ready` 與指定版本一致、公開資料未變，公開提交只含版本指標與相依產物。不得提交私有建置副本。
- 例行資料更新沿用既有 SHA。涉及統計或 schema 時，整合公開程式和必要的私有版本指標後再完整建置。私有版本無法取得或不符時，先排除問題，勿改抓最新版本或複製舊模板。
- 回報部署時列出公開提交、使用的私有 SHA、是否重算資料、Pages 與正式網址驗證結果。只有私有倉推送成功時，仍屬尚未上線。

This skill is an auto-discovery adapter. It owns no duplicate commands or artifact list; `runbooks/site-deploy.md` is authoritative.
