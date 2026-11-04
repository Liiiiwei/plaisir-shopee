# SW19 蝦皮旗艦館素材

PLAISIR 代理的韓國香氛品牌 SW19，蝦皮旗艦館的賣場裝潢素材與產生腳本。目前做到 v3（雙11開館）。

## 資料夾

| 路徑 | 內容 |
|---|---|
| `品牌資料/` | 品牌生圖指南、視覺規格、產品事實、Logo、官方產品照、官網插畫。先讀 `00-品牌生圖指南.md` |
| `樣張/參考圖/` | 生圖時附給模型的產品照與質感參考 |
| `樣張/<版本>-layout.json` | 每一版的內容：主題色、投影預設、每張圖的版型、文字、產品擺位 |
| `樣張/<版本>-bg.json` | 每一版底圖的提示詞 |
| `樣張/<版本>/` | 成品 PNG、`總覽.html`、`bg/` 無字底圖、`html/` 疊字版面、`prompts/` 實際送出的提示詞 |
| `樣張/v2/cut/`、`樣張/v3/cut/` | 去背產品，各版共用；`v2/cut/inputs.json` 記錄每個去背檔當時的輸入，用來判斷要不要重做 |

`00-品牌生圖指南.md` 裡的 `01-品牌文件/`、`02-官方參考圖/` 等路徑是原工作區的結構，在這個 repo 對應到 `品牌資料/`。

## 開新版

### 1. 準備資料

| 資料 | 必要 | 說明 |
|---|---|---|
| 檔期與日期 | ✅ | 例如「雙12（12/1–12/12）」 |
| 優惠內容 | ✅ | 折扣、滿額贈、優惠券，逐字寫好。以官網為準，過期優惠不沿用 |
| 素材清單 | ✅ | 每張圖的編號、用途、尺寸（目前用 2000×1000、1000×1000）、圖上文字、要放的產品 |
| 新產品照 | 有新品才要 | 去背棚拍照放到 `品牌資料/官方產品照/<產品名>.jpg`，背景越乾淨越好；已做過的產品直接沿用 |
| 風格方向 | 選填 | 延續上一版或換方向；換方向就放一兩張參考圖到 `樣張/參考圖/` |
| 沿用底圖 | 選填 | 上一版哪些底圖可以直接用，省下生圖時間 |

### 2. 交給 Claude

新開一個 Claude Code 對話，選這個 repo，填好貼上：

```text
開 v4 素材
檔期：雙12（12/1–12/12）
優惠：全館 85 折；滿 NT$2,500 贈護手霜 5ml；滿 NT$3,000 領券再折 NT$300
風格：延續 v3 ／ 換方向（參考圖：樣張/參考圖/xxx.png）
沿用 v3 底圖：09–12 單香
新產品照：品牌資料/官方產品照/xxx.jpg（沒有就寫無）

素材清單：
00 首頁圖 2000×1000｜主標：…｜副標：…｜產品：midnight-淡香精50ml
01 促銷主視覺 2000×1000｜文字：…｜產品：…
…
```

### 3. 製作步驟

```bash
pip install -r 樣張/requirements.txt
```

1. **建設定檔**：從上一版複製 `v3-layout.json`、`v3-bg.json` 成 `v4-*.json` 再改內容（見下方欄位說明）
2. **產底圖**：`python3 樣張/generate_bg.py v4 [id...]`，用 Codex CLI 生成無字底圖到 `樣張/v4/bg/`，已存在的會略過；不滿意就刪掉重跑
3. **去背新產品**：`python3 樣張/cutout.py [產品名...]`。產品名就是來源照檔名，先找 `品牌資料/官方產品照/<名>.jpg`，再找 `樣張/參考圖/<名>.png`
4. **合成**：`python3 樣張/build.py v4 [檔名關鍵字...]`，輸出 PNG 和 `總覽.html`。調整產品位置、影子就改 JSON 再跑一次
5. **上架檔**：`python3 樣張/export.py v4`，轉成不超過 2 MB 的 JPG 到 `樣張/v4/上架/`（不進版控，隨時可重產）

## `<版本>-layout.json` 欄位

```jsonc
{
  "title": "SW19 雙11開館",                 // 總覽頁標題
  "theme": { "ink": "字色", "sub": "副字色", "paper": "底色", "accent": "促銷色帶與標籤色" },
  "presets": {                               // 投影預設，產品用 "use" 套用，可疊多個
    "BEHIND_R": { "contact": 0.42, "cast": [-72, 0.1, 26, 0.2], "grade": "sepia(.07)" }
  },
  "banners": [{
    "file": "檔名", "size": [2000, 1000], "tpl": "版型",
    "bg": "底圖 id", "bgdir": "../v3/bg",   // bgdir 省略＝本版 bg/；沿用上一版底圖就指過去
    "veil": "可選：疊在底圖上的 HTML 色層",
    "products": [{ "cut": "產品名", "h": 高, "cx": 中心 x, "bottom": 底邊 y, "use": ["BEHIND_R"] }]
    // 其他欄位依版型而定，見下表
  }]
}
```

產品投影欄位：`contact` 接地影濃度、`cast` 斜影 `[傾斜度, 壓扁比例, 模糊, 濃度]`、`wall` 牆面影 `[dx, dy, 模糊, 濃度]`、`grade` CSS 濾鏡調色。

| 版型 `tpl` | 用途 | 文字欄位 |
|---|---|---|
| `home` | 首頁圖 | `title`、`en`、`line`、`note`、`top` |
| `promo` | 促銷主視覺 | `event`、`discount`、`gifts: [{label, text, flex}]`、`coupons: [[門檻, 折抵]]` |
| `lead` | 大標商品圖 | `title`（可用 `<br>`）、`line`、`top` |
| `series` | 系列介紹（拱門） | `title`、`en`、`list`、`note`、`top`、`title_size`、`list_size` |
| `scent` | 單香方圖 | `title`、`line`、`sub`、`colors: [字色, 副字色]` |
| `tile` | 分類入口方圖 | `title`、`en` |
| `guide` | 時刻選香（多款並排＋下方色帶） | `title`、`en`、`items: [{time, line, color, cut, use}]`、`shelf`、`product_h`；樣式 `title_style`、`time_style`、`en_style: kicker` |
| `notes` | 香調介紹（產品＋前中後調） | `title`、`color`、`name`、`story`、`tiers: [[標籤, 香調]]`；樣式 `title_style`、`label_style: block`、`watermark` |
| `grid` | 商品推薦格（拱門卡片） | `title`、`en`、`note`、`items: [{cut, name, price, cta, badge, use, h}]`、`product_h`；樣式 `title_style`、`price_style` |
| `feature` | 主打單品（產品＋賣點） | `tag`、`title`、`price`、`en`、`points: [[項目, 說明]]`；樣式 `tag_style`、`title_style`、`price_style`、`numbered` |

`guide`、`grid` 的產品由版型依 `items` 自動等分擺位，不用填 `cx`／`bottom`；其他版型的產品照常寫在 `products`。文字可以用 `<br>` 指定斷行，中文詞界無法自動判斷，品名、長句建議自己斷。`grid` 沒填 `price` 會顯示 `cta`（預設「查看商品 →」）。

**文字樣式**（`*_style` 欄位）
- 版面類：`plain` 純字、`block` 色塊白字、`marker` 螢光筆底線、`bar` 左側色條、`arch` 拱門框、`ribbon` 斜角色帶
- 材質字：`foil` 霧金箔字、`foilblock` 霧金色塊深字、`stonefill` 洞石紋字、`stone` 洞石紋色塊、`satin` 絲光漸層字、`letterpress` 壓印字、`papercut` 剪紙色塊
- `foil` 對比約 3～4，只用在 100px 以上的大標；`letterpress`、`papercut` 和空心字底紋用到文字陰影或描邊，品牌指南原本不用，上線前先確認
- 裝飾：`kicker` 引線小標、`badge` 圓標、`watermark` 大字底紋（`watermark_style: outline` 為牆上的霧金空心字）、`numbered` 編號、`foil: true` 霧金分隔線

**面板材質**（`material` 欄位）：`paper` 紙卡浮起、`frosted` 霧面玻璃、`plaster` 石膏內凹、`stone` 淺洞石、`none` 半透明淺色。

**材質圖**：霧金、棉紙、洞石、石膏有程式版替代（漸層、SVG 雜訊、從 v3 底圖裁的 `樣張/材質/crop/`），想要更真實的質感就用 Codex 生成：

```bash
python3 樣張/generate_bg.py 材質
```

提示詞在 `樣張/材質-bg.json`，產出到 `樣張/材質/bg/`。生成後重跑 `build.py`，材質字和面板就會自動改用生成的材質圖。

**手機可讀性**：蝦皮 App 上 2000px 寬的圖約縮成 390pt（0.195 倍），46px 的字只剩約 9pt。新版型的設計基準：
- 內文 60px 以上、標題 100px 以上，標題用 Bold 700、內文 SemiBold 600
- 副字用 `sub_strong`（預設 `#4A413A`，對米色底約 8:1），香名色要對淺底 6:1 以上
- 文字不直接壓在有光影的照片上：放在淺色面板、色帶上，或用 `veil` 加漸層
- `theme.min_font` 設定這份 JSON 允許的最小字級，低於就報錯；新版建議 56

四款新版型、各兩種樣式與材質組合的範例在 `樣張/版型範例-layout.json`，執行 `python3 樣張/build.py 版型範例` 就會產出到 `樣張/版型範例/`（不進版控）。範例文字、香調、價格都取自 `品牌資料/產品事實-T013-品牌通用.yaml`，價格上線前要再對官網。

字級低於 `theme.min_font`（沒設就是 46px，v3 沿用）會直接報錯。要新版型就在 `build.py` 加一個函式並登記到 `TEMPLATES`。

`compose.py` 是 v2 的舊版合成，`generate.py` 是早期「整張含文字直接生成」的做法，都只留著參考。

## 環境

- **Chrome**：依序找環境變數 `CHROME`、macOS 預設安裝位置、PATH 上的 `google-chrome`／`chromium`
- **字型**：HTML 讀 `.context/fonts/NotoSansCJKtc-VF.otf` 與 `Montserrat-VF.ttf`。這個資料夾不進版控，換電腦要自己放；缺字型時 Chrome 會用系統字型代替，字寬會跑掉
- **生圖**：Codex CLI 要先登入
- **平行數**：預設 4，可用環境變數 `WORKERS` 調整
- **去背快取**：`cutout.py` 比對 `v2/cut/inputs.json` 裡記下的輸入內容，內容變了才重做，不看檔案時間。改了 `cutout.py` 裡的座標或參數，加 `--force`；`build.py` 合成前也會自動跑一次
- **去背引擎**：macOS 預設用 Vision（`cutout.swift`）；其他系統、或設 `CUTOUT_BACKEND=birefnet`，改用 BiRefNet
  - BiRefNet 不會把瓶影、桌面影切進來，透明玻璃也比較完整，新產品不用另外量座標就能用
  - 需要 `pip install onnxruntime`，模型約 970 MB，放在 `.context/models/birefnet.onnx`，或用 `BIREFNET_MODEL` 指定路徑
  - 下載網址：https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-epoch_244.onnx
  - 用 CPU 跑，每張約 25 秒，需要約 8 GB 記憶體
