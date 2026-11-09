# SW19 V4 分類改版｜2026-11-09

本批為待確認稿：11 張 1000 × 1000 分類方圖，另有髮香噴霧與護手霜各 1 張 2000 × 1000 橫幅。已通過的 V4 5pm 禮盒定稿保留，本批另排方形延伸版。

- [總覽](總覽.html)：可點開各張原尺寸 PNG 與上架 JPG
- [列表縮圖預覽](縮圖預覽.html)：使用相同 11 張分類方圖，88px 縮圖展示
- [交付清單](交付清單.csv)
- PNG 在本資料夾；JPG 在 `新增系列、縮圖/`，每張小於 2 MB
- `SW19_V4_分類改版_13張JPG_20261109.zip` 為上架 JPG、清單及本說明的交付包

## 使用者已指定的商品

- 新品上市：Midnight 淡香精 50ml ＋ Midnight 護手霜 50ml
- 髮香噴霧橫幅：3pm、5pm、Midnight，皆為 75ml
- 護手霜橫幅／方圖：3pm、5pm、Midnight，皆為 50ml
- 空間噴霧：8am、3pm、Midnight，皆為 50ml
- 身體保養：Midnight 潔淨露 275ml ＋潤膚乳 275ml

## 風格與製作

方圖沿用需求表範例的「產品情境＋深棕資訊帶＋箭頭」，各分類均使用相同字型、字級與色帶位置，列表縮圖不再使用只剩拱門文字的橫幅裁圖。橫幅延續 V4 拱門與置中文字。

新增 4 張情境照由內建 imagegen 以官網產品照為參考製作，產品與背景保持相容視角：

- [Midnight 新品雙品提示詞](prompts/midnight-new.txt)
- [髮香三款提示詞](prompts/hair-trio.txt)
- [護手霜三款提示詞](prompts/hand-trio.txt)
- [身體保養雙品提示詞](prompts/body-duo.txt)

官網護手霜原照部分含擠壓器促銷圖示，僅取產品作為參考，成品不帶入促銷小物、加號或價格。生成情境中的產品標籤屬圖像呈現；分類名稱、容量與品牌 Logo 由 HTML 輸出。

其餘分類沿用 V4 的情境底圖與官方照去背分層合成；禮盒、車香、線香採既有無字情境圖重新取景，保留完整主體。新品、身體保養與護手霜已統一套版。

## 來源與重製

- 新產品原照及來源：`品牌資料/官方產品照/分類補圖-來源-20261109.json`（相對專案根目錄）
- [髮香官網分類](https://sw19official.com/category/hair-parfum-mist/140/)
- [護手霜官網分類](https://sw19official.com/category/hand-cream/174/)
- 設定：`layout.json`；合成腳本：`樣張/build_categories_v4.py`
- 在專案根目錄安裝 `樣張/requirements.txt` 後執行 `python3 樣張/build_categories_v4.py`
- 單張重建範例：`python3 樣張/build_categories_v4.py C07 B01`
- 未覆寫原先已通過的定稿，這批尚未標成定稿或上架
