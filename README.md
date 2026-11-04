# SW19 蝦皮旗艦館素材

PLAISIR 代理的韓國香氛品牌 SW19，蝦皮旗艦館（雙11開館）的賣場裝潢素材與產生腳本。

## 資料夾

| 路徑 | 內容 |
|---|---|
| `品牌資料/` | 品牌生圖指南、視覺規格、產品事實、Logo、官方產品照、官網插畫。先讀 `00-品牌生圖指南.md` |
| `樣張/參考圖/` | 生圖時附給模型的產品照與質感參考 |
| `樣張/v2/`、`樣張/v3/` | 各版本成品 PNG、`bg/` 無字底圖、`cut/` 去背產品、`html/` 疊字版面、`prompts/` 實際送出的提示詞 |
| `樣張/*-bg.json` | 各版本底圖的提示詞規格 |
| `樣張/banners.json` | 整張直接生成（含文字）的規格，給 `generate.py` 用 |

`00-品牌生圖指南.md` 裡的 `01-品牌文件/`、`02-官方參考圖/` 等路徑是原工作區的結構，在這個 repo 對應到 `品牌資料/`。

## 流程

```bash
pip install -r 樣張/requirements.txt
```

1. **產底圖**：`python3 樣張/generate_bg.py v3 [id...]`，用 Codex CLI 生成無字底圖到 `樣張/v3/bg/`，已存在的會略過
2. **去背**：`python3 樣張/cutout.py [產品名...]`。產品名就是來源照檔名，先找 `品牌資料/官方產品照/<名>.jpg`，再找 `樣張/參考圖/<名>.png`。只重做來源照有更新的產品，內容相同的照片只算一次。改了 `cutout.py` 裡的座標或參數，加 `--force`；合成時也會自動執行這一步
3. **合成**：`python3 樣張/compose_v3.py [檔名關鍵字...]`，底圖 + 產品 + HTML 疊字，用無頭 Chrome 截成 PNG
4. **上架檔**：`python3 樣張/export.py v3`，轉成不超過 2 MB 的 JPG 到 `樣張/v3/上架/`（不進版控，隨時可重產）

`generate.py` 是早期「整張含文字直接生成」的做法，現行流程是 2→3 的 HTML 疊字。

## 環境

- **Chrome**：依序找環境變數 `CHROME`、macOS 預設安裝位置、PATH 上的 `google-chrome`／`chromium`
- **字型**：HTML 讀 `.context/fonts/NotoSansCJKtc-VF.otf` 與 `Montserrat-VF.ttf`。這個資料夾不進版控，換電腦要自己放；缺字型時 Chrome 會用系統字型代替，字寬會跑掉
- **平行數**：預設 4，可用環境變數 `WORKERS` 調整
- 去背的中間檔（`v3/cut/glass`、`solid`、`trim/擴香.png`）只在來源圖或 `compose_v3.py` 有更新時才重做
- **去背引擎**：macOS 預設用 Vision（`cutout.swift`）；其他系統、或設 `CUTOUT_BACKEND=birefnet`，改用 BiRefNet
  - BiRefNet 不會把瓶影、桌面影切進來，透明玻璃也比較完整，新產品不用另外量座標就能用
  - 需要 `pip install onnxruntime`，模型約 970 MB，放在 `.context/models/birefnet.onnx`，或用 `BIREFNET_MODEL` 指定路徑
  - 下載網址：https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-epoch_244.onnx
  - 用 CPU 跑，每張約 25 秒，需要約 8 GB 記憶體
