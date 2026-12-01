# SW19 蝦皮旗艦館素材

PLAISIR 代理的韓國香氛品牌 SW19，蝦皮旗艦館的賣場裝潢圖與商品圖，以及產生這些圖的 Python 腳本。這個 repo 沒有網站或服務，產出是圖檔。人讀的完整說明在 `README.md`（各版本狀態、開新版流程、`layout.json` 欄位）。

## 素材製作

製作或修改素材前，先讀 `品牌資料/00-品牌生圖指南.md`，尤其是「已確認的視角與歸檔原則」。

- 背景必須配合產品原照的拍攝角度，統一相機高度、桌面透視、接觸陰影與光向。斜俯拍產品不可直接搭配平視室內背景。
- 變更版位比例時，拆分照片、文字與促銷元素重新排版；圖片等比例取景，不得將整張圖非等比拉伸。
- 延續已確認的系列版型。使用者通過的成品另存 `樣張/<版本>/定稿/`，以歸檔說明標記通過日期、檔名及重製來源。
- V4 5pm 禮盒系列的通過範例：`樣張/v4/定稿/18-5pm禮盒系列/`；後續調整另開修訂版，保留已通過的定稿。
- 腳本與素材不留在 `/tmp`。代理來件放 `品牌資料/客戶來件/`。

## 目錄

| 路徑 | 內容 |
|---|---|
| `品牌資料/` | 品牌生圖指南、視覺規格、產品事實、Logo、官方產品照、`產品尺寸.json`（`measure.py` 讀） |
| `品牌資料/客戶來件/` | 代理寄來的原始需求與改稿單 |
| `樣張/*.py` | 腳本。彼此用 `from common import …` 匯入，所以要在 `樣張/` 底下執行，或用 `python3 樣張/<腳本>.py` |
| `樣張/<版本>-layout.json`、`<版本>-bg.json` | 每一版的版面內容與底圖提示詞 |
| `樣張/<版本>/` | 成品 PNG、`總覽.html`、`bg/` 底圖、`html/` 疊字版面、`prompts/` 送出的提示詞 |
| `樣張/v2/cut/`、`樣張/v3/cut/` | 去背產品，各版共用；`v2/cut/inputs.json` 是去背的輸入雜湊記錄 |
| `tests/` | 單元測試 |
| `.github/workflows/ci.yml` | CI |

不進版控（見 `.gitignore`）：`.context/`（字型、模型、venv、暫存預覽）、`樣張/*/上架/`（上架用 JPG，隨時可重產）、`樣張/*/raw/`、`樣張/*/淘汰/`。

## 安裝與測試

需要 Python 3.12 以上（`build.py` 的 f-string 寫法在 3.11 會語法錯誤）。相依套件只有 numpy 與 Pillow。

```bash
python3 -m venv .context/venv
.context/venv/bin/pip install -r 樣張/requirements.txt
.context/venv/bin/python -m compileall -q 樣張 tests        # 語法檢查
.context/venv/bin/python -m unittest discover -s tests -t . # 單元測試
```

CI（`.github/workflows/ci.yml`）在對 `main` 的 PR 與 push 到 `main` 時跑同樣兩個指令。沒有 lint、型別檢查與 build 設定。

測試涵蓋：所有 `.py` 能編譯、所有 `.json` 能解析、每一版 `layout.json` 的每張圖都能產出 HTML 且引用的底圖／去背圖／Logo 都在 repo、字級下限、`measure.py` 的比例判定、`export.py` 的壓檔、`cutout.py` 的輸入雜湊記錄。

測試沒涵蓋、也無法在 CI 跑的：Chrome 截圖出來的成圖、Codex 生圖、去背、版面目視。改了這些環節，要在本機實跑並看圖。

## 執行

| 指令 | 作用 | 需要 |
|---|---|---|
| `python3 樣張/build.py <版本> [檔名關鍵字…]` | 合成 PNG 與 `總覽.html` | Chrome、字型 |
| `python3 樣張/export.py <版本> [--max-kb N] [關鍵字…]` | PNG 轉成 2 MB 以內的 JPG 到 `<版本>/上架/` | 無 |
| `python3 樣張/generate_bg.py <版本> [id…]` | 用 Codex CLI 生無字底圖，已存在的略過 | 已登入的 Codex CLI |
| `python3 樣張/cutout.py [--force] [產品名…]` | 產品去背 | macOS Vision 或 BiRefNet 模型 |
| `python3 樣張/measure.py <圖檔> <主體> x0,y0,x1,y1 <參照> …` | 對照尺寸表量產品比例 | 無 |
| `python3 樣張/ship.py <版本> <編號…>` | 重排、匯出、版面檢查、預覽、寫讀回指令 | `.context/venv`、Chrome、字型、repo 外的 `~/.claude/scripts/visual-check.py` |

已實跑確認可用：安裝、兩個測試指令、`build.py 商品主圖`、`export.py 商品主圖`（2026-12-01，macOS）。其餘指令照 `README.md` 與腳本檔頭抄錄，未實跑。

`compose.py`、`compose_v4.py`、`generate.py` 是舊做法，只留著參考。

## 環境變數

都是選填，沒有金鑰類的變數。

| 名稱 | 用途 |
|---|---|
| `CHROME` | Chrome 執行檔路徑；沒設就找 macOS 預設位置與 PATH |
| `WORKERS` | 平行數，預設 4 |
| `CUTOUT_BACKEND` | 去背引擎，`vision` 或 `birefnet` |
| `BIREFNET_MODEL` | BiRefNet 模型路徑，預設 `.context/models/birefnet.onnx` |
| `BN` | `bn_sheet.py` 要看的版本資料夾，預設 `情境BN` |

不在 repo 裡、要另外準備的：字型 `.context/fonts/NotoSansCJKtc-VF.otf` 與 `Montserrat-VF.ttf`、Codex CLI 登入、BiRefNet 模型。

## 部署

repo 裡沒有部署設定。交付物是 `樣張/<版本>/上架/` 的 JPG；這些圖怎麼交給代理、怎麼上到蝦皮賣場：未確認。

## 不可以動的東西與危險操作

- `樣張/*/定稿/`：使用者已通過的成品，不改不刪；要調整就另開修訂版。
- `品牌資料/客戶來件/`、`品牌資料/官方產品照/`：代理與品牌方的原始檔，不改內容。
- **沒有字型就不要提交重產的 PNG。** `build.py` 會直接覆蓋成品 PNG；缺 `.context/fonts/` 時 Chrome 改用系統字型，字寬會跑掉（2026-12-01 在沒有字型的工作區實跑 `build.py 商品主圖`，4 張有 3 張被改掉）。
- `build.py 商品主圖` 會覆蓋 Codex 生成的 02 護手霜圖（見 `README.md`）。
- `build.py` 合成前會自動跑去背檢查，輸入照內容變了就重做並改寫 `樣張/v2/cut/`、`樣張/v3/cut/`；這兩個資料夾各版共用。
- `ship.py <版本> --commit "訊息"` 會直接 `git push origin HEAD:main`。agent 不要用，改走下面的 PR 流程。
- `generate_bg.py`、`樣張/商品主圖/codex/run.py` 會呼叫 Codex 生圖，每張最長等 420 秒，用的是擁有者的 Codex 帳號額度。
- 優惠、贈品、價格等圖上文字以官網與代理來件為準，不沿用過期內容，不自己編。
- 不提交金鑰、憑證、`.env`。

## 開發慣例

- 正本是 GitHub `Liiiiwei/plaisir-shopee` 的 `main`。
- 分支名 `vs/{description}`，從 `main` 開，對 `main` 開 PR；CI 要通過。
- Commit 用 Conventional Commits（`feat:`、`fix:`、`docs:`、`chore:`…）。
- 文件與程式碼註解用繁體中文（台灣用語）。
- 合併 PR 與任何對外交付都要擁有者同意，agent 不自行合併。
- `README.md` 寫的「直接在 `main` 修改，收尾提交並推上」是擁有者本人在本機（`/Users/Mac365/Developer/plaisir-shopee`）的做法；agent 一律走分支與 PR。
- 改了腳本的行為，同步補或改 `tests/` 裡對應的測試，並更新 `README.md` 的說明。
- 新版型加在 `build.py` 並登記到 `TEMPLATES`；圖上字級不得低於 46px（`build.py` 會報錯）。
