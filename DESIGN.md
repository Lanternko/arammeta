---
name: "arammeta"
description: "Calibrated ARAM and Mayhem intelligence in an engineered-calm interface."
colors:
  canvas-dark: "#050507"
  surface-dark: "#101114"
  surface-raised-dark: "#1a1d21"
  text-dark: "#fbfaff"
  text-muted-dark: "#9aa0a6"
  border-dark: "#ffffff17"
  accent-orchid-dark: "#d5a1ff"
  accent-orchid-soft-dark: "#e2c2ff"
  accent-on: "#1a0b26"
  accent-on-light: "#ffffff"
  canvas-light: "#e6eff8"
  surface-light: "#f8fbfe"
  surface-soft-light: "#d9e6f3"
  text-light: "#0f1f38"
  text-muted-light: "#465b78"
  border-light: "#183e7024"
  accent-orchid-light: "#1d56d8"
  accent-orchid-soft-light: "#1d56d8"
  tier-op: "#d8b8ff"
  tier-t1: "#ff5a3c"
  tier-t2: "#f5c518"
  tier-t3: "#8ec441"
  tier-t4: "#3aa0ff"
  tier-t5: "#7a7f8a"
  role-assassin: "#ef4444"
  role-fighter: "#f97316"
  role-mage: "#3b82f6"
  role-marksman: "#22c55e"
  role-support: "#ec4899"
  role-tank: "#a855f7"
typography:
  wordmark:
    fontFamily: "Outfit, Noto Sans TC, sans-serif"
    fontSize: "22px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "-0.038em"
  headline:
    fontFamily: "Noto Sans TC, Segoe UI, Microsoft JhengHei, sans-serif"
    fontSize: "22px"
    fontWeight: 600
    lineHeight: 1.1
  body:
    fontFamily: "Noto Sans TC, Segoe UI, Microsoft JhengHei, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Noto Sans TC, Segoe UI, Microsoft JhengHei, sans-serif"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1.25
  caption:
    fontFamily: "Noto Serif TC, Source Han Serif TC, PMingLiU, serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  data:
    fontFamily: "Noto Sans TC, Segoe UI, Microsoft JhengHei, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1.2
rounded:
  sm: "8px"
  md: "12px"
  lg: "16px"
  pill: "999px"
spacing:
  xxs: "4px"
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  page-bottom: "64px"
components:
  wordmark:
    textColor: "{colors.text-dark}"
    typography: "{typography.wordmark}"
    height: "26px"
  nav-tab-active:
    backgroundColor: "{colors.surface-raised-dark}"
    textColor: "{colors.text-dark}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
  button-primary:
    backgroundColor: "{colors.accent-orchid-dark}"
    textColor: "{colors.accent-on}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "10px 14px"
  button-quiet:
    backgroundColor: "{colors.surface-raised-dark}"
    textColor: "{colors.text-dark}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
  filter-chip:
    backgroundColor: "{colors.surface-raised-dark}"
    textColor: "{colors.text-muted-dark}"
    typography: "{typography.label}"
    rounded: "2px"
    padding: "7px 10px"
  data-panel:
    backgroundColor: "{colors.surface-dark}"
    textColor: "{colors.text-dark}"
    rounded: "{rounded.md}"
    padding: "16px"
  search-input:
    backgroundColor: "{colors.surface-dark}"
    textColor: "{colors.text-dark}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "10px 12px"
    height: "40px"
  tier-tile:
    backgroundColor: "{colors.surface-raised-dark}"
    textColor: "{colors.text-dark}"
    rounded: "{rounded.sm}"
    padding: "0px"
---

# Design System: arammeta

## Overview

**Creative North Star: "Engineered Calm"**

arammeta 讓玩家在選角前、遊戲中或賽後快速比較選項。預設「流光黑」用近黑底與淡紫色，日間「淺冰藍」用淺藍底、深藍正文與藍色強調色。兩套主題共用資訊層級、資料色階與操作。

資訊順序固定為答案、證據、可信度。畫面先讓玩家看見 tier、選擇或版本變化，再補勝率、lift、patch 與限制；樣本數預設不顯示（判例 A2）。每個 view 可以密集，但不能吵雜；一個平面 panel 以 hairline 分區，比一疊互相包覆的卡片更能呈現資料關係。

視覺重點集中在 M、字標、封面與高階英雄框。表格、勝率和操作說明維持純色，避免大面積霓虹、金屬反光或疊卡。賽事海報只參考配色與排版節奏，不沿用專屬字體、賽事徽記、花紋或爆裂筆觸。

**Key Characteristics:**

- 深色預設、明亮可切換、單一語意 token 系統。
- 高密度、低干擾、數值優先、細節按需載入。
- 每個主題一個操作色，tier 與 role 色只負責分類。
- 1320px 桌面 rail、56px header、24px page gutter。
- 五個主要產品分頁，導覽位置與統計語意跨語系一致。
- 熟悉的 tab、chip、search、panel 與 detail 行為。
- 120ms 至 320ms 的狀態轉場，完整支援 reduced motion。

**The Answer-Evidence-Trust Rule.** 每個資料視圖必須依序回答「該看什麼」、「為什麼」與「能否相信」，不可先堆 metadata 再讓玩家自己找結論。

**The One-Rail Rule.** 所有頁面共用同一條 1320px rail：頁首、頁面標題、主要工具列與內容區的左緣對齊，水平 padding 24px（手機 12px），頁首到內容 24px（手機 16px）。長文（上限 720px）與表單（上限 620px）從 rail 左緣開始限寬，不置中；只有小遊戲這種需要視覺中心的操作區可整組置中（720px）。年度回顧的主視覺例外，但頁首相同。

## Colors

色彩以流光黑、淺冰藍與各自的操作色構成。Dark theme 的核心 token 是 `canvas-dark`、`surface-dark`、`surface-raised-dark`、`text-dark` 與 `accent-orchid-dark`；Light theme 以對應的 light token 保留相同層級，不做機械反相。

### Primary

- **操作色** 深色用淡紫 `#d5a1ff`，淺色用藍 `#1d56d8`。沿用既有 accent token，字標用獨立的品牌漸層。
- **Soft Orchid:** `accent-orchid-soft-dark` 與 `accent-orchid-soft-light` 只用在 accent 文字、次級提示或較安靜的狀態，不作大面積背景。
- **Ink on Orchid:** 操作色填滿元件的前景色一律用 `var(--accent-on)`：dark theme 為深紫 `accent-on`，light theme 為白色 `accent-on-light`。不可在元件裡寫死深色字，否則 light theme 會變成黑字壓深紫。
- **Semantic gold stays gold:** 金色稀有度、金錢池、暴擊分類、S 評級與 T2 tier 是遊戲語意色，不跟著品牌色改變。稜彩稀有度 `#d36bff` 與品牌操作色相近，同時出現時要靠位置與文字區分。

### Secondary

- **Win-rate tiers:** `tier-op`、`tier-t1`、`tier-t2`、`tier-t3`、`tier-t4`、`tier-t5` 只編碼勝率分級。OP 使用靜態藍紫邊框；T1 可使用受控的紅橘漸層邊框；T2 至 T5 使用靜態漸層。
- **Champion roles:** Assassin、Fighter、Mage、Marksman、Support、Tank 分別使用 `role-assassin`、`role-fighter`、`role-mage`、`role-marksman`、`role-support`、`role-tank`。角色色只出現在 chip、dot、細邊框或小型標籤，不能染滿 panel。
- **Augment-pool hues:** 增幅池權重列用低彩度分類色掃讀，不是勝率好壞。`ad` 紅、`ap` 藍、`cd` 天空青、`support` teal、`function` 玫紅、`gold` 琥珀、`tank` 橄欖綠；只出現在權重條、8px swatch 與數值 tint，不染滿列或 panel。通用／未分類維持中性灰。琥珀只編碼金錢池，不能取代品牌操作色選取態。冷卻不用橘、坦克不用紫，以免和金錢琥珀、功能玫紅混讀。輔助偏綠、冷卻偏藍，兩個青要能分開。

### Neutral

- **Charcoal Canvas:** `canvas-dark` 是預設頁面底色；頁尾可加入極淡冷 slate wash，但不能形成紫色 radial glow。
- **Quiet Surfaces:** `surface-dark` 與 `surface-raised-dark` 建立一級與二級 surface。`canvas-light`、`surface-light` 與 `surface-soft-light` 是日間對應層級。
- **Readable Ink:** `text-dark` 與 `text-light` 用於主要答案，muted token 用於 metadata。低對比文字不得承載關鍵勝率或可操作標籤。
- **Hairline Boundaries:** `border-dark` 與 `border-light` 用於 1px 邊界與分隔線。它們建立結構，不製造盒子感。

### Win-rate grading

英雄榜固定使用六級視覺順序：OP、T1、T2、T3、T4、T5。目前 Bayesian 調整後勝率門檻為 OP 至少 55%、T1 至少 52%、T2 至少 50%、T3 至少 48%、T4 至少 46%、T5 低於 46%。增幅榜在同 rarity 內依 percentile 分級，樣本下限與桶比例由 `scripts/tierlist_engine.py` 管理。

色彩文件只定義分級的視覺映射，不能定義統計演算法。任何 threshold、sample floor、shrinkage 或 percentile 修改，都必須先改 engine、測試與說明，再由 renderer 輸出 tier。

**The Accent Rarity Rule.** 品牌操作色在單一畫面保持稀少，常態目標不超過可視面積的 10%。如果所有重點都是紫色，畫面就沒有重點。

**The Classification-Only Rule.** Tier 色、role 色與 augment-pool hue 只作分類，不能兼任 CTA、錯誤訊息或選取狀態。

**The No Traffic-Light Rule.** 正負勝率使用低彩度文字、數值符號與位置共同表達，禁止只以紅綠色宣告好壞。

新增勝率差數字預設使用 `wr-delta` 搭配 `liftToneClass(lift)`，傳入比例值，靜態頁與 `_lift_class` 同步。依顯示到小數一位的百分點分色，負值用珊瑚紅，零用中性灰，正值未滿 3 用天藍，3 到未滿 7 用青綠，7 以上用亮綠粗體。深淺主題共用 `--wr-1`、`--wr-3` 至 `--wr-6`。增幅勝率優先依相對基準的差值著色，缺少差值時才和 50% 比較。此色階只影響呈現，保留原本的排序和 tier 規則。

## Typography

**Display Font:** Outfit，fallback 為 Noto Sans TC 與 sans-serif

**Body Font:** 繁中與英文使用 Noto Sans TC；簡中使用 Noto Sans SC，fallback 為 Microsoft YaHei、PingFang SC 與系統 sans-serif。共用 `--font-ui` 隨 HTML 語言切換，避免簡體字落入繁中字庫後混用字形。

**Caption Font:** Noto Serif TC，簡中使用 Noto Serif SC；共用 `--font-caption` 切換對應的 Source Han Serif、系統字型與 serif fallback。

首頁英文封面採 Archivo Expanded 900（125% 字寬），中文採 Noto Sans TC／SC 及系統 fallback，標題指定 900。排行與篩選使用 Barlow，版本、一般級別用 Barlow Condensed 900。數據保持等寬數字，密集中文介面沿用 Noto Sans。

### Wordmark

使用定稿 Outfit 向量輪廓，保留圓潤的單層 a。一般螢幕顯示完整 SVG，字型下載失敗也不可變成雙層 a。保留可讀文字供輔助技術、列印與強制色彩使用。M-05 B 與小寫 `arammeta` 共用一個回首頁的連結或按鈕，無障礙名稱為 arammeta。M 採原創刀痕輪廓，切口略偏左、兩側平行。保留 100 × 100 畫布和原筆畫，圖示為 1.31em，右側間隔 0.06em。頁首一律以 22px 為基準，整組寬 5.963em、高 1.4em，行高 1、字距 −0.038em。`aram` 500 純色，`meta` 700 四個字共用一道左下至右上的漸層。

| 主題 | M 底色與漸層強度 | aram | meta 強度及合成後色標（0 / 37 / 73 / 100%） |
| --- | --- | --- | --- |
| 流光黑 | #dea6ff · 75% | #eeeaf5 | 45% · #b6a2ff / #d2a1fe / #eda3f1 / #edb3ed |
| 淺冰藍 | #b80870 · 60% | #32142f | 30% · #96108c / #b3087a / #cd176a / #cd2760 |

M 整體共用徑向漸層，中心 (82, 21)、半徑 81，色標位置 0 / 27 / 63 / 100%。深色依序 #ffc2d8、#ffa0df、#c49bfc、#869eff，淺色依序 #ff703a、#fe395d、#a70891、#4822ce。強度指漸層疊在不透明底色的比例，meta 已合成，勿再降低透明度。小尺寸保留靜態輪廓，避免分面、摺帶、白色高光和掃光。

### Favicon

[圖示產生器](src/aram_nn/site/brand_icon.py) 使用深底與流光黑 M，輸出 SVG、PNG、ICO 及 touch icon。搜尋用圓底 PNG 保留舊網址 `mayhem-single-die-icon.png`，縮小圖形避免圓形裁切。驗收 16px、32px 與圓形裁切，確認刀痕可辨。

所有獨立工具頁與主站共用同一個圖示版本。HTML 依序宣告 180px 圓底 PNG、可縮放 SVG 與 Apple touch icon，三者網址都帶 `icon_version()` 的版本值。巢狀路徑從站根引用，避免沿用舊版快取。

### 首頁封面與操作

封面只在手機（≤600px）顯示，桌面不放。凱爾圖像靠右，左側放排行標題與版本。整行標題只用一道雙色過渡（深色 #f0eafb 至 #c5aceb、淺色 #812173 至 #b61662），移除重複斜向高光，窄版分兩行並保留中文字上下筆畫。職業篩選的「全部」沿用四格線框。其餘六個按鈕依序使用短刀、戰斧、法書、弓箭、翼杖、盾牌的原創實心剪影（48 × 48 SVG）。首頁圖示顯示 23px，點擊高度 42px，透過 CSS 遮罩沿用按鈕的文字色與選取狀態。搜尋框高 44px、文字 16px，850px 以下另起一行。地球語言鍵 46px，窄版導覽可橫滑，回顧入口只在繁中顯示。

### Hierarchy

- **Wordmark**，600、22px、1：只用於 global header，內部以 500 與 700 建立 `aram` 和 `meta` 對比。
- **Headline**，600、22px、1.1：頁面標題與主要 panel 標題，句子短、直接回答當前 view。
- **Body**，400、14px、1.5：控制說明、內容摘要與證據文字；長文段落限制在約 65ch 至 75ch。
- **Label**，600、12px、1.25：tab、chip、button、tier 與短 metadata label，不濫用 uppercase。
- **Caption**，400、13px、1.45：僅限 subtitle、detail 小標與 augment lift 或 games 列。
- **Data**，700、12px、1.2：勝率、lift、games、rank 與 tier 數值，必須啟用 tabular figures。

Google Fonts 以非阻塞方式載入 Outfit 500、600、700，Noto Sans TC／SC 400、500、600、700，以及 Noto Serif TC／SC 400、500；瀏覽器只下載實際使用的字型檔。回饋頁只請求對應語言的 Sans 字庫。字型未完成下載時，fallback 仍須保持內容可讀與 layout 穩定。

**The UI Sans Rule.** 任何會被點擊、篩選、排序或快速比較的文字一律使用 sans；serif 只提供少量閱讀停頓。

**The Numeric Column Rule.** 可比較數值必須使用 tabular figures、固定小數語意與穩定對齊，禁止因數字寬度造成列表跳動。

### 文案：少說，直接說重點

- 只留幫助判讀或操作的字。圖表、標籤已說清楚的內容，不再用句子重講。
- 說明預設一句話；誤差與版本用短語，不寫成段落；樣本數不放在主畫面（判例 A2）。手機以一至兩行能讀完為目標。
- 方法、來源與完整限制放可展開的次級說明或研究報告；會影響當下判斷的關鍵限制，保留最短白話。
- 驗收時逐句刪：拿掉後仍能理解、仍不誤導，就刪。三種語言遵守同一標準。

主畫面先放勝率與排名。信賴範圍、研究口徑與版本限制可收進提示，原始場數留在研究報告，依 [A2](PRODUCT.md#a2) 驗收。

## Elevation

arammeta 採 tonal layering 加低透明 hairline 的混合深度。Surface 預設是平的，只有 global overlay、detail panel 或需要與背景分離的主要資料 panel 使用柔和 ambient shadow。深度來自亮度差、邊界與間距，不來自厚重陰影或玻璃模糊。

### Shadow Vocabulary

- **Panel ambient** (`0 14px 36px rgba(0, 0, 0, 0.22)`): Dark theme 的大型資料 panel、detail surface 或浮層。
- **Panel ambient light** (`0 10px 32px rgba(31, 41, 55, 0.10)`): Light theme 對應層級。
- **Overlay** (`0 18px 50px rgba(0, 0, 0, 0.50)`): 只用於真正離開 document flow 的 overlay，不可套在每張資料卡。
- **Overlay light** (`0 18px 50px rgba(31, 41, 55, 0.16)`): Light theme 的 overlay。

圓角依用途固定：按鈕與篩選 2px、輸入框 6px、tile 8px、主要 panel 12px、大型 overlay 16px。Pill 只給不能點的 badge，不可把每個容器做成膠囊。

**The Flat-by-Default Rule.** Resting surface 不使用陰影。只有需要跨越內容層的 panel 或 overlay 才能升高。

**The One-Panel Rule.** 一個功能區使用一個 flat panel，內部以 1px hairline 和 12px 至 24px spacing 分組，禁止 card-in-card-in-card。

## Components

元件的共同氣質是「克制而明確」。控制項在 rest 狀態安靜，hover、focus、selected 才增加對比；狀態轉換採 120ms、180ms、240ms、320ms 四級時間，預設 easing 為 `cubic-bezier(0.16, 1, 0.3, 1)`。禁止 bounce 與 elastic motion。

### Page architecture and navigation

主要產品導覽固定五個分頁，順序不可因語系改變：

1. 英雄 / Champions
2. 增幅 / Augments，簡中標籤為海克斯
3. 選角 / Draft
4. 小遊戲 / Game
5. 版本變動 / Patch Changes

遊戲模式使用 header 右側的次級下拉選單，顯示目前模式並提供 Mayhem／Classic 切換，不計入第六個主要分頁。切換器與 theme、language 同層級：透明底、中性文字、hairline 邊框與 8px 圓角，hover／展開才提高對比；金色只保留給選單內目前模式的小標記及鍵盤 focus，不作常態黃底。Home、About、Privacy、Contact 不加入產品 tab。Articles / 專欄是獨立的靜態文章頁（`/column/`，與關於、隱私權共用主站頁首、配色與 `site.css`），不是 app view：不加入產品 tab，只從頁尾站務連結與資訊頁導覽進入。各產品分頁在 active view 下方有一段該路由自己的說明文字（`.route-intro`），屬於閱讀內容而非 chrome，文字 owner 是 `src/aram_nn/site/route_intro.py`。

Logo 返回首頁（`/`）：點英雄頭像，在同一排下方展開增幅、出裝與增幅池，收合後保留搜尋、篩選與捲動位置。選取金框貼齊頭像原框，角色標籤使用中性文字。展開區提供「查看完整英雄分析」入口。首頁不提供點選方式切換；新分頁由展開區的頭像、英雄名與勝率共用連結或 Ctrl／中鍵點頭像開啟。Champions（`/champions/`）沿用同一套 tier 分組、搜尋與角色篩選，但每張卡放大成資訊卡：頭像（tier 色框）、英雄名、勝率、出場率與兩件推薦核心裝（沿用詳細頁第一組核心，以精簡 shell 設定帶入）；桌面自動填滿欄數，手機固定兩欄。首頁維持小頭像，兩頁外觀刻意不同以對應不同點選行為。點頭像或名稱進入獨立詳細頁（`/champions/<slug>/`），提供完整概覽、出裝、增幅、增幅池與能力分析。英雄詳細頁一律先開概覽，分頁選擇只在同一次瀏覽的英雄之間沿用，不寫入 localStorage。頁首英雄區壓低高度，只放裁切主視覺、名字、總勝率／選用率與名次（`#23/173`），不放需要解讀的小圖，讓出裝在首屏可見。手機隱藏最近英雄，搜尋收成圖示。首頁不選取產品 tab，表格與詳細頁選取 Champions；三語路由、桌面與手機使用相同規則。英雄增幅分頁在窄版將目前排序的前四名排成兩欄兩列，寬版依空間排滿一列三或四張。其餘增幅接續排列，不重複。稜彩框沿用首頁 OP 配色，推薦與避開保留在詳情，不用整張底色標示。

選角（Draft）內含「選角」（Draft）與「分析勝率」（Draft Analysis）兩個 submode。Game 內含 Meta Pick 與 Augment Draft 兩個 submode。增幅內含 增幅榜（`/augments/`）與 增幅池（`/augments/pools/`）。所有 submode 採同一組 tab 語意與 URL/state 規則，不另創一套視覺。

選角側欄、隊伍標題與空白欄位沿用 surface、border 與 text 主題 token，淺色模式不得保留大面積黑底。已選英雄的圖片保留深色遮罩與亮色名稱，確保圖上文字清楚。

桌面 header 高度為 56px，字標在左、主要 tab 在中、theme、language 與其他 utilities 在右。行動版改為兩列、共 94px，主要 tab 可水平捲動且 active item 必須被帶入可視區，不能把五個 tab 壓成無法閱讀的縮寫。

### Display modes

桌面首頁不放橫幅，直接顯示榜單；手機（≤600px）保留 84px 的精簡橫幅。

首頁展開區沿用頁面底色，上下用細線分隔。英雄頭像、名字與勝率共用一個連結，另開完整分析，右邊只留收合鍵。滑鼠懸停、鍵盤焦點與按壓須有回饋。手機展開後若內容超出畫面，允許上方的英雄列捲入頁首下方。使用者已手動捲動時不再自動定位。

手機首頁概覽（≤700px）每列最多五個增幅，保留銀色、金色、彩色標籤，整列直接顯示。圖示最大 56px，底部漸黑襯白色勝率，名稱置下方。五件裝備和鞋子靠左排列，格距 8px。核心裝用單層 2px 框，深色銀白、淺色炭黑，其餘裝備保留原色。召喚師技能圖示 26px，靠左相隔 8px，與右側預估勝率垂直置中。

出裝路線標示選用率。在推定的兩件核心中，取最常共同出現且至少 80 場的第三件，標示為核心三件，樣本不足則明示核心兩件，不宣稱為實測購買順序。鞋子只使用該核心組合的條件樣本，至少 30 場，以平滑勝率的信賴下界加選用率分數選擇，不回退英雄全域鞋子。「推薦出裝」以核心三件為起點，每一步加入同路線中最常與目前這幾件共同出現的裝備，該步至少 30 場才加入，最後補上該路線鞋子；因此範例可能是四到六件，內部場數計算同時持有全部非鞋裝備的對局，不在範例列出。不使用「完全相同的六格背包」當依據：實測中位數只有 6 場，四成路線湊不出來。沒有任何後續裝備過門檻時只呈現核心組合。手機首頁概覽省略裝備間的箭頭。其他版面上的箭頭表示建議搭配順序，並非實測購買順序。空間不足時勝率移至下一行靠右。「預估勝率」使用核心組合的平滑歷史勝率，明示核心件數，依 [A2](PRODUCT.md#a2) 隱藏場數，說明不包含後續裝備與鞋子；不可把範例的少量樣本當勝率依據。未收購買時間線前，不把終局保留的道具標成實測出門裝。

首頁完整分析的外開圖示對應原生新分頁連結，使用 `target="_blank"` 與 `rel="noopener"`，站內路由不可攔截。首屏僅帶各色前三名的必要數字，完整增幅排行和各輪樣本放英雄 shard；增幅推薦英雄與增幅小遊戲需要的全英雄排行用一份帶版本的共用資料按需載入，未就緒時顯示載入或可重試錯誤，不能把三筆摘要當完整候選池。

列表頁不顯示「英雄列表」標題、點選說明或佈局切換，保留讀屏標題。資訊卡切換篩選時寬度與位置不跳動，三語、雙主題與手機都保持同樣操作。

- **Theme:** Dark 是預設，Light 透過相同 semantic token 切換。Theme flip 在一個 tick 內停用 transition，避免中途顏色殘留。
- **Locale:** 繁中使用根路由，英文使用 `/en`，簡中使用 `/zh-cn`。五個主要 view、submode、搜尋索引與 accessible name 一起翻譯。
- **Viewport:** Desktop 使用固定 header 與 1320px rail；Mobile 使用兩列 header、可橫捲 nav、單欄或重排 detail。行動版重排資訊，不能只縮小桌面版。
- **Content density:** 榜單先顯示 summary grid，英雄 detail、次要證據與大型資料按需開啟。Wide view 可使用 side detail，narrow view 改用單欄 detail flow。
- **Motion:** Full motion 只用於狀態連續性；Reduced motion 停用 prism、shine、skeleton sweep 與非必要 view transition。

### Buttons

- **Primary:** Signal Orchid 填滿、Ink on Orchid 文字、2px 圓角、10px 14px padding，只用於當下唯一主要動作。
- **Quiet:** Raised surface、主要文字、1px hairline，用於 theme、language、close 與次要操作。
- **Hover:** 只提高亮度、邊界或輕微位移，不造成 layout shift。
- **Focus:** `focus-visible` 使用 2px accent outline 與足夠 offset，不能只重用 hover。
- **Disabled:** 降低對比並移除 pointer affordance，但文字仍需可讀。

### Chips and segmented controls

- **形狀判準:** 按下去會換掉整塊內容 → 斜角切換板；只是縮小範圍、排序或執行動作 → 2px 方形。同一種操作在每一頁長得一樣。
- **Style:** 篩選 chip（深淺主題共用同一套規則，只換 `--nfx-*` token）用 2px 圓角方形、透明底、hairline 邊框與 13px/500 文字；以 `text-box: trim-both cap alphabetic` 做光學垂直置中。
- **Selected:** 顏色只代表「正在縮小清單」：「全部」選中是白底反白（中性、不上色）；實際篩選是 accent 實心底配 `accent-on` 文字；稀有度用自己的色相。不使用彩色外框。
- **View switches:** 切換頁面或資料集的控制（增幅榜／增幅池、增幅池三個檢視、改版資訊、選角、小遊戲、英雄詳細分頁）共用一套斜角切換板：高 36px、選中段實心填滿，放不下時橫捲並把選中段帶入可視區。英雄詳細分頁與小遊戲結果分頁是次級，字級 14px。稀有度是篩選，用方形 chip。
- **Touch:** 觸控裝置的可點範圍至少 44px，外觀高度維持 36px。
- **Role filters:** 色彩只出現在 dot、細邊或小面積 selected state，label 始終保留。
- **Semantics:** Filter 使用 `aria-pressed`，tab 使用正確 tab 語意與 selected state，不能只靠 class 名稱。

### Panels and containers

- **Shape:** 主要 panel 使用 12px 圓角，內部 tile 或 control 使用 8px，大型 overlay 上限 16px。
- **Background:** 使用 canvas、surface、raised 三層，禁止無限制新增近似灰階。
- **Border:** 1px translucent hairline；禁止左側大於 1px 的裝飾色條。
- **Internal spacing:** 12px、16px、24px 為主要 group spacing，32px 用於大型 section separation。
- **Hierarchy:** 一個 panel 內可以有 section，不得再堆完整卡片 chrome。

### Hover descriptions

道具與增幅共用一個浮動閱讀區：48px 圖示、名稱與價格／稀有度在上，屬性和被動效果按來源文字的段落分組，勝率與差值放在底部，依 [A2](PRODUCT.md#a2) 隱藏樣本數。浮層寬度上限 380px、內距 20px、正文 14px、圓角 8px；採不透明 `--tip-surface`、hairline 與既有 overlay shadow。數值加粗，屬性與傷害類型使用 `--desc-*` 語意色，深淺色各自調整對比；只強調現有文字，不補算缺失數值。左側保留「勝率」，右側顯示「53.6%(-0.6%)」；勝率用主要文字色，括號差值依正負與幅度調整色相及飽和度，不另佔一列。增幅重點卡片、卡片與列表圖示統一使用 8px 圓角方形，保留稀有度邊線及黑底；hover 沿用相同閱讀區與勝率格式。

滑鼠可移入閱讀，鍵盤聚焦顯示、Esc 關閉；獨立說明圖示與快速推薦按鈕支援點擊／觸控固定，再點或點外部關閉。既有導覽與增幅榜點開英雄分析的操作保留。浮層依圖示上下可用空間定位，長文在浮層內捲動，不遮住觸發圖示；增幅圖示在兩種主題仍使用 `--augment-icon-surface`。

### Search and inputs

- **工具頁選角**：大法師模擬器的頁首漏斗與英雄欄開啟同一個選角視窗。留在工具頁，取消或重選原英雄時保留輸入、加點及技能配對。按 Esc 或關閉後，焦點回到原入口。
- **全英雄名單**：用頭像與名稱網格，提供全部、六職業篩選及中英文、別名搜尋。搜尋與篩選可並用，捲動名單時保留控制列。觸控開啟時先顯示英雄，點搜尋框才叫出鍵盤。
- **焦點對齊**：搜尋框由同一元素繪製邊框與 3px 外圈，兩者共用圓角中心，不疊加通用按鈕的 offset outline。深淺色、手機和桌機都要檢查四邊間距一致。

- **Style:** 搜尋框全站同一款：44px 高、6px 圓角、16px 文字、`--rail-*` 霧面底與 1px 邊框。
- **Focus:** Border 切到 `--rail-focus` 並出現 3px focus ring，placeholder 不得變成唯一 label。改英雄搜尋提示時一併檢查 [初始 HTML](scripts/tierlist_render.py) 與 [searchPlaceholderFor](scripts/templates/site.js)，切換語系和窄螢幕後再核對文字與無障礙名稱。
- **States:** Loading、empty、error 與 disabled 均保留同一高度和 layout，避免資料到達時跳動。
- **Search behavior:** Champion、augment 與跨語系 alias 可被索引，結果更新不應阻塞鍵盤輸入。

### Augment category hierarchy

增幅用途分類由 `src/aram_nn/site/augment_taxonomy.py` 共用。增幅裝置保留 AD、AP、暴擊、增傷、防守、輔助、冷卻、經濟、特殊機制的細分類；英雄增幅池將 AD／AP／暴擊／增傷合併為「輸出」，其餘名稱一致。不設「未分類」：每個增幅都要在 `scripts/augment_category_overrides.json` 有用途（含池內但本窗口無戰績者，build 以 `augCategories.poolCats` 一併輸出），漏網者歸入「特殊機制」；「本版新增」是獨立狀態篩選，不作用途分類。細分類可多選，池內採固定優先序指定單一主類，以保留跨英雄一致的去重呈現。池內以用途分類為大標題、最高來源池權重為小標題；分類依固定順序排列，各分類內權重由高到低，同權重按銀／金／彩稀有度排序，同稀有度按該英雄選取率由高到低，缺少統計者置後，同率按名稱排序。稀有度按鈕下方另列用途分類按鈕，兩列篩選可交叉使用；英雄頁與增幅榜共用同一套按鈕樣式（稀有度與用途都是方框 `.aug-cat-chip`，稀有度列另帶 `.aug-rarity-bar`）；所有來源權重保留在增幅提示中。

### Tier tiles and data rows

- **Tier group:** 依 OP 到 T5 固定排序，每組同時顯示 tier label、顏色與門檻或描述。
- **首頁英雄格** 保留舊版英雄頭像，OP、T1 外框 4px，T2、T3 為 3px，T4、T5 為 2px。勝率置於全寬漸黑底，姓名在框外下方。600px 以下每排四格。條列圖示仍用 2px 框。
- **Selected tile:** 以 accent outline、brightness 與 detail state 共同表示，不以放大動畫移動 grid。
- **Data row:** 主要數值靠同一軸對齊，lift、games、patch 與不確定性按「答案、證據、可信度」排列。
- **首頁亮度** OP 文字採純色，OP 和 T1 頭像保留 4px 靜態漸層。禁止自動流光、外發光與白色亮斑。滑鼠移入時可輕微抬升，最大 ±3° 傾斜，局部反光峰值 9%。離開、捲動或失焦清除。觸控不跟隨指標，減少動態時保留靜態框。

### Implementation boundary and packages

網站樣式、互動和渲染器在私有倉 `Lanternko/arammeta-web` 維護。公開倉固定 `web-revision.txt`，依[部署流程](runbooks/site-deploy.md)重建。驗收產出的共用 CSS、三語首頁、深淺色、320／390px 與桌面寬度，確認 M、meta、排行筆畫與 OP 完整可見。

網站不是 React、Vue、Tailwind、Vite 或 Webpack 應用，也沒有 npm component library。Canonical source 是 Python renderer 加原生 HTML、CSS 與 JavaScript：

- `scripts/templates/site.css` 定義 token、layout、components、responsive 與 visual states。
- `scripts/templates/site.js` 管理 routing、theme、locale、filter、lazy detail、a11y state 與 View Transitions fallback。
- `scripts/tierlist_render.py` 定義 HTML topology、五個主要 view、locale shell、payload assembly 與 champion shards。
- `scripts/tierlist_engine.py` 定義 tier、Bayesian ranking、rarity percentile 與統計語意。
- Google Fonts 提供 Archivo、Barlow、Barlow Condensed、Outfit、Noto Sans TC／SC、Noto Serif TC／SC；圖示使用 inline SVG，不引入 icon package。
- Data Dragon 與 CommunityDragon 提供英雄圖像與遊戲資料；瀏覽器端使用 Fetch API、ResizeObserver、View Transitions API、requestIdleCallback、localStorage 與 sessionStorage，所有進階 API 必須有 fallback。
- GitHub Pages 承載生成後 static site。Google Analytics、Cloudflare Analytics 與 AdSense 是可選服務，不是設計系統依賴。

首屏只載入 shell、summary payload 與必要索引。Champion-heavy detail 使用 per-champion shard，shared `site.js` 使用穩定檔名與 content-hash query，圖片 lazy-load，次要資料在 idle phase 載入。UI-only 修改應使用 shell-only build，不重算統計 payload。

分享列遵守[分享操作判例](PRODUCT.md#分享操作)。圓形和方形圖示分別從高清原圖裁切，避免二次裁切失真。過往退回的設計包括單邊粗色條、突兀底線、綠色推薦圖示和刺眼黃色，新增元件沿用現有 token 和控制項。

**The Familiar-Control Rule.** 導覽、搜尋、tab、chip、button 與 detail panel 必須使用玩家熟悉的 affordance，禁止以新奇互動換取辨識成本。

**The Performance-is-Design Rule.** 如果首屏需要等待完整 champion detail 或次要 dataset，設計即不合格，不能用 skeleton 無限延長等待感。

## Do's and Don'ts

### Do:

- **Do** 使用 `Engineered Calm` 作為每個畫面的審核標準：資料密集、低彩度、層級清楚、互動焦點稀少。
- **Do** 維持五個主要產品分頁，資訊頁保持次級入口；Classic 僅保留原網址的停用說明。
- **Do** 保持 M、純色 aram 與漸層 meta 共用一個首頁入口。
- **Do** 用 1320px rail、56px header、24px page gutter，以及 8px、12px、16px radius family 建立一致節奏。
- **Do** 先顯示 tier 或建議，再顯示勝率、lift、games、patch 與限制。
- **Do** 使用 OP、T1、T2、T3、T4、T5 的文字、固定順序與色彩三重線索。
- **Do** 讓 dark、light、繁中、簡中、英文、desktop、mobile 與 reduced motion 共用相同資訊優先順序。
- **Do** 使用 semantic HTML、keyboard flow、`focus-visible`、ARIA state 與至少 40px 的主要輸入高度。
- **Do** 從 template、renderer 與 engine 修改設計，並把 `docs/` 視為可重建的發布產物。
- **Do** 資訊權重依序為：名次＝icon＝勝率 > 名字 > 選用率 > 說明；樣本數、「比平均」、副標題、警語預設不顯示。
- **Do** 新頁面沿用主頁設計系統與品牌字體：小寫 Outfit 字標、劉海、斜線方框 toggle，不另起一套。

### Don't:

- **Don't** 把 arammeta 做成高彩度電競海報、霓虹 cyberpunk 或遊戲商城。
- **Don't** 使用紫色奢華、玻璃擬態、巨大 glow 與裝飾性 gradient text。
- **Don't** 以大型 hero metric 和行銷口號取代可比較資料的 generic SaaS landing page。
- **Don't** 讓每個區塊都包成卡片，形成 card-in-card 的儀表板。
- **Don't** 用紅黃綠交通燈取代數值、tier 與不確定性的實際語意。
- **Don't** 為了動畫而移動內容、彈跳、旋轉或阻塞操作。
- **Don't** 拆開字標、逐字漸層、加描邊或另放骰子。
- **Don't** 讓金色、tier 色或 role 色大面積填滿 panel；金色常態不超過畫面的 10%。
- **Don't** 使用超過 1px 的裝飾 side stripe、厚重短陰影或無功能的 backdrop blur。
- **Don't** 在 CSS、JavaScript 或文案內重新發明勝率門檻；統計語意只由 engine 輸出。
- **Don't** 新增第六個主要 tab，除非產品決策同時更新 `PRODUCT.md`、本文件、renderer、三語路由與測試。
- **Don't** 讓 mobile 只是縮小 desktop，也不要讓可水平捲動的 nav 隱藏目前 active item。


增幅圖示的透明圖案在所有主題都必須使用黑底 `--augment-icon-surface`（`#0b0e13`）。此規則涵蓋 Champions 推薦圖示、增幅重點卡片、清單、增幅池、Draft 與浮動說明；淺色主題只改周圍介面，不把增幅圖示底色改成白色。新增增幅圖示元件必須接共用 token，並驗證深／淺色主題。
