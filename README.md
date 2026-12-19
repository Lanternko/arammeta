# arammeta｜英雄聯盟 ARAM Mayhem

**[前往 arammeta.com](https://arammeta.com/)** · [English](https://arammeta.com/en/) · [简体中文](https://arammeta.com/zh-cn/)

選角時隊伍缺什麼？拿到英雄後，哪些增幅和裝備值得選？arammeta 用玩家的實際對局，幫你比較這些選項。

- [英雄榜](https://arammeta.com/) 看英雄強度、推薦增幅與出裝。
- [增幅榜](https://arammeta.com/augments/) 查一個增幅適合哪些英雄。
- [Draft 選角](https://arammeta.com/draft/) 輸入雙方陣容，比較候選英雄與隊伍勝率。

統計來自 League 用戶端收集的 Mayhem（queue 2400）對局樣本。勝率反映該版本的歷史表現，無法保證單場結果。

[Windows 桌面工具](https://arammeta.com/about/#desktop-download) · [貢獻對局資料](CONTRIBUTING.md)

## 給開發者｜程式碼與引用方式

| 想做什麼 | 從哪裡開始 |
| --- | --- |
| 自己收集對局 | [LCU 爬蟲](src/aram_nn/lcu/) 從種子玩家的近期對局找到更多玩家，以 `game_id` 去重。 |
| 計算勝率與排名 | [統計引擎](scripts/tierlist_engine.py) 整理英雄、增幅與裝備的表現，降低小樣本對排名的影響。 |
| 研究陣容勝率 | [模型](src/aram_nn/models/) 與[實驗指南](documents/guides/experiments-and-data.md) 說明如何用不同時間的對局訓練與驗證。 |

**爬蟲、統計引擎與模型**可使用、修改及商用。散布含有這些程式碼或其改作的專案，或用於公開服務時，須在 README、致謝或關於頁標明來源，連結以下任一處。

> 爬蟲與統計方法參考 [Lanternko/arammeta](https://github.com/Lanternko/arammeta)。
>
> 爬蟲與統計方法參考 [arammeta](https://arammeta.com/)。

**網站介面保留權利。** 網站模板與渲染器由私有倉管理，公開倉的 `docs/` 是部署產物。 請自行設計與實作 UI。未經書面同意，不得複製、改作或重新部署本站的前端程式、模板或原創視覺素材。標註來源不等於取得 UI 授權。

複製或散布程式碼時請保留適用的版權、授權與免責聲明。其餘自有程式碼採 MIT。各檔案適用範圍見 [LICENSE](LICENSE)，先前已依 MIT 取得的版本仍適用原授權。

**直接使用網站統計**時，請在數字旁放上可點擊的 [Data: AramMeta](https://arammeta.com/) 並在 README 註明來源。請勿轉發布原始表格或提供匯出。完整條款見下方。

[開發指令](scripts/README.md) · [收集服務維運](OPERATIONS.md)

### Data use terms

The aggregate statistics published on arammeta.com (champion, champion + augment and champion + item games/wins, plus tiers) may be used as an input to your own tools on these terms:

1. **Attribution:** show "Data: AramMeta" with a clickable link wherever our numbers appear, not only in a settings or About page. When possible, link to the matching champion page (for example `https://arammeta.com/en/champions/ahri/?ref=<your-project>`) and add `?ref=<your-project>` to all links. Also credit AramMeta in your README.
2. Don't republish the raw tables or offer them as an export.
3. Don't imply that AramMeta endorses your project.
4. Keep access light: a few requests per patch.

The site's JSON files (`https://arammeta.com/api/tier-list.json` and `https://arammeta.com/api/champions/<championId>.json`) are not a stable API; fields may change without notice, and only the current patch is published. The numbers come from a sample of games collected through the League client, not from Riot's full population.

Changes to these terms will be posted here.

## Disclaimer

This project isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing League of Legends. League of Legends and Riot Games are trademarks or registered trademarks of Riot Games, Inc. League of Legends © Riot Games, Inc.
