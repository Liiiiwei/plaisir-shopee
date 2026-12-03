# 用法：python3 樣張/情境BN-v2/prep.py
# 從選圖表取首選官方情境照：縮到長邊 2400 存 參考/NN.jpg；直接裁切的品項（CROP）裁成底圖存 bg/NN-w.png、NN-s.png
# 再寫出 樣張/情境BN-v2-bg.json，交給 generate_bg.py 用 Codex 生成其餘底圖
import json
from pathlib import Path
import re
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DRIVE = ROOT / "品牌資料/客戶來件/drive-情境素材-20261113"
P = "品牌資料/官方產品照/"
CROP = {"18-w"}  # 直接裁切的底圖（編號-尺寸）


def open_rgb(path):
    """開啟原照並依 EXIF 方向轉正後轉為 RGB"""
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def load_rows():
    rows = {}
    for line in (HERE / "選圖/選圖表.md").read_text(encoding="utf-8").splitlines():
        c = [x.strip() for x in line.strip("|").split("|")]
        if len(c) == 8 and re.fullmatch(r"\d\d", c[0]):
            rows[c[0]] = dict(name=c[1], pick=c[2], w=[int(v) for v in c[4].split(",")], s=[int(v) for v in c[5].split(",")])
    return rows

# 每項：產品參考圖、產品指示；None＝照片裡已有正確產品，只需重構圖或延伸
SPEC = {
 "01": ([P+"8am-迷你淡香精0.8ml.png"], None),
 "02": ([P+"3pm-迷你淡香精0.8ml.png"], "在紅茶玻璃杯旁加入一支 3pm 迷你淡香精 0.8ml 針管小瓶（圖 2），大小符合真實比例（約杯高的一半），自然站立或斜躺在桌面"),
 "03": ([P+"5pm-迷你淡香精0.8ml.png"], "在花瓣旁加入一支 5pm 迷你淡香精 0.8ml 針管小瓶（圖 2），斜躺在粉色紙面上，與花瓣同光向"),
 "04": ([P+"midnight-迷你淡香精0.8ml.png"], "鏡頭往桌面拉近：畫面以大理石桌面為主，保留大理石燈柱的下半段、葉形托盤與托盤裡的金色首飾和黑色細繩、前景一角的床單，同樣的青灰牆面與暖色檯燈光；移除桌上原本的霧面玻璃瓶，改放一支 Midnight 迷你淡香精 0.8ml 針管小瓶（圖 2）斜躺在桌面上、托盤與燈柱之間，黑色瓶蓋與 SW19 Midnight 標籤朝上清楚可辨，有柔和接觸陰影。小瓶尺寸必須符合真實比例：全長 5 公分、直徑約 1 公分；大理石燈柱直徑約 8 公分，所以小瓶長度約為燈柱寬度的六成；葉形托盤長約 12 公分，小瓶約為托盤長度的四成。小瓶是畫面主角，必須清楚：在 2:1 畫面中小瓶長度約佔畫面寬度的 12%–15%，在 1:1 畫面中約佔畫面寬度的 20%–25%"),
 "05": ([P+f"{k}-迷你淡香精0.8ml.png" for k in ("8am","3pm","5pm","midnight")], "把畫面中的小樣全部換成四支 SW19 迷你淡香精 0.8ml：8am、3pm、5pm、Midnight 各一支（圖 2–5），標籤必須是這四種，不可出現其他香味名稱"),
 "06": ([P+"8am-淡香精50ml.jpg"], None),
 "07": ([P+"3pm-淡香精50ml.jpg"], "不要出現手或任何人體。3pm 淡香精 50ml（圖 2）立在桌面上，保留圖 1 的暖杏色午後光線與植物投影"),
 "08": ([P+"5pm-淡香精50ml.jpg"], None),
 "09": ([P+"midnight-淡香精50ml.jpg"], "手上那瓶的標籤是舊版，請換成圖 2 現行 Midnight 淡香精 50ml 的瓶身與拱形標籤（JOURNEY TO THE MOMENTS… 弧形字、SW19 Midnight），手勢、鏡子與夜間暖光照舊"),
 "10": ([P+f"{k}-淡香精50ml.jpg" for k in ("8am","3pm","5pm","midnight")], "只保留四瓶 SW19 淡香精 50ml：8am、3pm、5pm、Midnight（圖 2–5），一字排開，其他瓶子全部移除；標籤必須是這四種"),
 "11": ([P+"8am-淡香精12ml-瓶身.jpg"], None),
 "12": ([P+"3pm-淡香精12ml-瓶身.jpg"], None),
 "13": ([P+"5pm-淡香精12ml-瓶身.jpg"], None),
 "14": ([P+"midnight-淡香精12ml-瓶身.jpg"], None),
 "15": ([P+f"{k}-淡香精12ml-瓶身.jpg" for k in ("8am","3pm","5pm","midnight")], "只保留四支 SW19 淡香精 12ml：8am、3pm、5pm、Midnight（圖 2–5），一字排開，其他瓶子全部移除；標籤必須是這四種"),
 "16": ([P+"seoul-6am-香精100ml.jpg", P+"seoul-midnight-香精100ml.jpg"], None),
 "18": ([P+"8am-空間噴霧50ml.jpg"], None),
 "19": ([P+"santal-dusk-擴香.jpg"], None),
 "17": ([P+"white-dawn-線香.jpg", P+"santal-dusk-線香.jpg", P+"lunar-rose-線香.jpg"], "移除擴香瓶與藤枝，改成 SW19 居家線香：三個細長線香盒（圖 2–4：淡藍 晨曦白露、深咖啡 暮色檀香、紫 月色玫瑰）平放在托盤或桌面，旁邊一個白色小線香座插著一支點燃的線香，細細一縷煙"),
 "20": ([P+"midday-garden-車香.png"], None),
 "21": ([P+"midnight-潔淨露275ml.jpg"], None),
 "22": ([P+"3pm-潤膚乳275ml.png"], None),
 "23": ([P+"5pm-隨身香氛護手禮盒-開盒.jpg", P+"5pm-隨身香氛護手禮盒-外盒.jpg"], "畫面中的產品改成 5pm 隨身香氛護手禮盒的實際內容：5pm 淡香精 12ml 一支＋白色管身粉字的 5pm 護手霜 10ml 一支（圖 2），旁邊放禮盒外盒（圖 3）；不要粉紅色護手霜管、不要鑰匙圈"),
 "24": ([P+"5pm-淡香精50ml.jpg"], "在護手霜與外盒旁加入一瓶 5pm 淡香精 50ml（圖 2），站在同一地面、同光向、有接觸陰影。尺寸必須符合真實比例：50ml 香水瓶高約 9 公分，約為畫面中護手霜管高度的六成，不可比護手霜高"),
}
LAYOUT = {
 "w": ("2:1（例如 2000×1000）", "產品集中在畫面右側（約 50%–92% 寬），左側 45% 寬是之後要疊字的區域，必須乾淨、平順、低細節，不可有產品、人臉或高對比雜物"),
 "s": ("1:1（例如 1000×1000）", "產品放在畫面下半部偏右，上方 35% 高是之後要疊字的區域，必須乾淨、平順、低細節，不可有產品、人臉或高對比雜物"),
}
# 疊字壓到產品、要把產品再往右（寬）或往下（方）推的底圖
TIGHT = {"04-w", "05-w", "10-w", "15-w", "16-w", "23-w", "02-s", "05-s", "10-s", "22-s"}
TIGHT_LAYOUT = {
 "w": "產品全部集中在畫面右側約 58%–95% 寬的範圍內，可以把產品縮小、排得更緊湊；左側 55% 寬是之後要疊字的區域，必須完全空白、平順、低細節，不可有任何產品、道具、人臉或高對比雜物",
 "s": "產品全部集中在畫面下方 50% 高、偏右的範圍內，可以把產品縮小；上方 50% 高是之後要疊字的區域，必須完全空白、平順、低細節，不可有任何產品、道具、人臉或高對比雜物",
}
# 沿用其他品項已定稿的版型（純色紙面俯拍＋香調素材）、不取官方情境照的品項：編號 → (版型來源編號, 配色與素材)
RESTYLE = {"04": ("03", "紙面改成深夜青藍色（帶一點墨綠的深藍，像午夜的天色），素材改成 Midnight 的香調：兩三片白蓮花花瓣與一小枝鈴蘭（白色小鈴鐺花串配綠葉），"
                  "保留一抹白色乳霜質地的抹痕；光線是柔和的頂光，讓透明玻璃瓶身的邊緣與高光清楚，瓶子在深色紙面上要清楚可辨")}
# 圖 1 只當調色參考、場景改由 AI 生成的品項：編號 → (調色描述, 新場景描述)
NEWSCENE = {"21": ("冷調的淺灰藍色、低飽和、柔和散射光、乾淨通透的畫面", "場景改成浴室：淺灰大理石或霧面磁磚牆、浴缸邊緣或洗手台檯面，旁邊一條摺好的白色毛巾，檯面上散著少許細緻泡沫，柔和的窗邊自然光；"
                  "Midnight 全身潔淨露 275ml（圖 2）立在檯面上，瓶身含壓頭高約 19 公分，與毛巾、水龍頭等物件的比例要合理；"
                  "標籤 Midnight、HAND & BODY WASH、SW19 FRAGRANCE 必須與圖 2 完全一致"),
            "22": ("溫暖的米白與奶油色、低飽和、柔和午後窗光、安靜細膩的畫面", "場景改成浴後的臥室梳妝台：淺色木質或米白石材檯面，背景是米白亞麻窗簾透進來的柔和午後光與淡淡窗影，"
                  "旁邊一件摺好的白色棉質浴袍或毛巾一角、一個小陶瓷碟，檯面上一抹乳液筆觸；不要出現人物或手。3pm 潤膚乳液 275ml（圖 2）立在檯面上，瓶身含壓頭高約 19 公分，與浴袍、陶瓷碟等物件的比例要合理；"
                  "標籤 3pm、HAND & BODY LOTION、SW19 FRAGRANCE 必須與圖 2 完全一致")}
def main():
    rows = load_rows()
    items = []
    for no, r in rows.items():
        src = DRIVE / r["pick"]
        ref = HERE / "參考" / f"{no}.jpg"
        if not ref.exists() and no not in RESTYLE:
            ref.parent.mkdir(parents=True, exist_ok=True)
            im = open_rgb(src)
            im.thumbnail((2400, 2400))
            im.save(ref, quality=92)
        refs, change = SPEC[no]
        for k, (ratio, layout) in LAYOUT.items():
            if f"{no}-{k}" in CROP:
                (HERE / "bg").mkdir(exist_ok=True)
                x, y, w, h = r[k]
                size = (2000, 1000) if k == "w" else (1000, 1000)
                open_rgb(src).crop((x, y, x + w, y + h)).resize(size, Image.LANCZOS).save(HERE / "bg" / f"{no}-{k}.png")
                continue
            if no in NEWSCENE:
                tone, scene = NEWSCENE[no]
                prompt = (f"圖 1 是 SW19 官方情境照，只用來參考調色與攝影質感：{tone}。"
                          f"產出一張比例 {ratio} 的無字商品情境照（品項：{r['name']}）。{scene}。"
                          f"{TIGHT_LAYOUT[k] if f'{no}-{k}' in TIGHT else layout}。"
                          "產品外觀（瓶型、壓頭、標籤文字與圖案、顏色、比例）必須與圖 2 官方產品照完全一致，不可改字、不可簡化。")
                items.append({"id": f"{no}-{k}", "ratio": ratio.split("（")[0], "prompt": prompt,
                              "refs": [str(ref.relative_to(ROOT)), *refs]})
                continue
            if no in RESTYLE:
                src_no, look = RESTYLE[no]
                prompt = (f"圖 1 是 SW19 另一款迷你淡香精的定稿商品情境照，請完全沿用圖 1 的構圖與排版：俯拍純色紙面、香調素材與針管小瓶集中在右側、小瓶斜放在最右邊當主角、"
                          f"小瓶在畫面中的大小與位置和圖 1 相同、左側留白給文字。產出一張比例 {ratio} 的無字商品情境照（品項：{r['name']}）。{look}。"
                          + (f"{TIGHT_LAYOUT[k]}；整組素材比圖 1 稍微縮小、往右收，最左邊的花瓣不可超過畫面寬度 58% 的位置。" if f"{no}-{k}" in TIGHT else "")
                          + "小瓶換成 Midnight 迷你淡香精 0.8ml（圖 2），全長 5 公分、直徑約 1 公分；素材大小要符合真實比例：白蓮花花瓣長約 6–7 公分（約小瓶長度的 1.3 倍），鈴蘭每朵小鈴鐺約 0.8 公分（小瓶長度約等於 6 朵鈴鐺）。"
                          "產品外觀（瓶型、黑色瓶蓋、橢圓標籤上的 SW19 Midnight 與 EAU DE PARFUM 0.8ML 0.02 FL.OZ 字樣）必須與圖 2 完全一致，不可改字、不可簡化。")
                items.append({"id": f"{no}-{k}", "ratio": ratio.split("（")[0], "prompt": prompt,
                              "refs": [f"樣張/情境BN-v2/bg/{src_no}-{k}.png", *refs]})
                continue
            prompt = (f"圖 1 是 SW19 官方情境照（品項：{r['name']}）。以圖 1 為基礎，產出一張比例 {ratio} 的無字商品情境照。"
                      f"保留圖 1 的場景、材質、光線方向、色調與攝影質感，像同一組棚拍延伸出來的畫面；需要時往外延伸背景，延伸處要與原圖無縫。"
                      f"{TIGHT_LAYOUT[k] if f'{no}-{k}' in TIGHT else layout}。"
                      + (f"{change}。" if change else "照片中原有的產品維持原樣，不可增減。")
                      + "產品外觀（瓶型、瓶蓋、標籤文字與圖案、顏色、比例）必須與附圖官方產品照完全一致，不可改字、不可簡化。")
            items.append({"id": f"{no}-{k}", "ratio": ratio.split("（")[0], "prompt": prompt,
                          "refs": [str(ref.relative_to(ROOT)), *refs]})
    spec = {"tail": "畫面不可出現任何後製文字、Logo、浮水印、邊框（產品本身原有的字樣除外）。人物若出現，臉不可落在疊字區。", "items": items}
    (ROOT / "樣張/情境BN-v2-bg.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(rows), "品項；Codex", len(items), "張；直接裁切", sorted(CROP))


if __name__ == "__main__":
    main()
