# 用法：.context/venv/bin/python 樣張/情境圖-水面/prep.py
# 使用者 2026-11-24 從風格探索三向選定 water（琥珀水面材質特寫）；同日縮小範圍：四香各一張 50ml，加 Midnight 潔淨露、3pm 潤膚乳各一張，只出寬圖 2:1
# 共同做法：淺而平靜的水面、水底平滑石面、產品立（小瓶平放）在水中扁平圓石上、只漂一件香調道具、陽光在水面折出光紋
# 各香換水色、石色、光線與漂浮道具；附圖 1 是選定的樣張（樣張/情境圖-風格探索/bg/water-*.png）
# 寫出 樣張/情境圖-水面-bg.json，交給 generate_bg.py 用 Codex 生成無字情境底圖
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "樣張"))
from measure import prompt_ratio  # noqa: E402

P = "品牌資料/官方產品照/"
SAMPLE = "樣張/情境圖-風格探索/bg/water-{k}.png"

SCENT = {
    "8am": dict(n="8am", cap="白色", ink="淡藍色", liquid="近乎無色",
                notes="香調是綠葉、純淨水、鈴蘭、雪花蓮、茉莉、雪松",
                water="清澈透明、帶一點極淡的冰藍色，像清晨的泉水",
                stone="白色", bed="淺灰白色",
                prop="一朵帶一小段綠莖、一片細長綠葉的白色雪花蓮", prop_size="雪花蓮小花",
                light="清晨低角度的冷白陽光從左後方斜射進來，光紋清亮細密",
                look="清晨的淡藍與白、低飽和、空氣感、乾淨通透"),
    "3pm": dict(n="3pm", cap="白色", ink="橘色", liquid="淡琥珀色",
                notes="香調是佛手柑、橘子、大黃、茉莉、梔子、雪松，故事是一杯紅茶上漂浮的檸檬",
                water="透明的淡琥珀色，像稀釋過的紅茶",
                stone="米白色", bed="米白色",
                prop="一片很薄的半透明檸檬圓片", prop_size="檸檬圓片",
                light="午後三點的直射陽光從左後上方照下來，光紋溫暖明亮",
                look="午後的淡琥珀與米白、明亮通透、溫暖但不偏黃"),
    "5pm": dict(n="5pm", cap="白色", ink="粉紅色", liquid="淡粉色",
                notes="香調是綠葉、小蒼蘭、玫瑰、木蘭花",
                water="透明、帶一點極淡的玫瑰粉色，像玫瑰花水",
                stone="淺粉米色", bed="淺粉米色",
                prop="兩片淡粉色玫瑰花瓣，彼此靠近", prop_size="玫瑰花瓣",
                light="傍晚五點低角度的夕陽從左側斜照，光紋帶一點粉橘、比較長",
                look="傍晚的柔粉與淡玫瑰色、低飽和、浪漫但克制"),
    "midnight": dict(n="Midnight", cap="黑色", ink="深灰色", liquid="近乎無色",
                     notes="香調是鈴蘭、白蓮花、白麝香、檀香、安息香，故事是夜深人靜、月光環繞溫布頓森林",
                     water="清澈但在夜色下呈深墨藍色、像夜裡的池水",
                     stone="深灰黑色", bed="深灰色",
                     prop="兩片白蓮花花瓣", prop_size="白蓮花花瓣",
                     light="冷藍的月光從右後上方照下來，水面只有稀疏、微弱的銀色光紋，產品輪廓被月光勾出清楚的亮邊；整體暗但產品清楚可辨",
                     look="深夜的墨藍與深青、低調暗部、只有月光當主光、神秘安靜"),
}

FORMAT = {
    "50": dict(name="淡香精 50ml", size_key="淡香精50ml", photo="{f}-淡香精50ml.jpg",
               look="方形厚底透明玻璃瓶、{cap}圓柱瓶蓋，瓶身正面貼著白色拱門形標籤，標籤上排成拱門形的弧形英文標語與中央的 SW19 {n} 字樣，字色是{ink}；瓶內液體是{liquid}",
               pose="香水瓶直立在水中一塊扁平的{stone}圓石上，瓶底剛好露出水面，水面在圓石周圍有一圈細微的漣漪",
               camera="相機以約 20 度俯角斜拍水面，85mm 鏡頭、淺景深，前景與遠處水面柔焦、瓶子清楚",
               fill="瓶高約佔畫面高度的 ", fills={"w": "45%–55%", "s": "35%–42%"}),
    "12": dict(name="淡香精 12ml", size_key="淡香精12ml", photo="{f}-淡香精12ml-瓶身.jpg",
               look="細長方柱透明玻璃瓶、黑色長方瓶蓋約佔全高四分之一，SW19 {n} 黑字直接印在玻璃上；瓶內液體是{liquid}",
               pose="香水瓶直立在水中一塊扁平的{stone}圓石上，瓶底剛好露出水面，水面在圓石周圍有一圈細微的漣漪",
               camera="相機以約 20 度俯角斜拍水面，85mm 鏡頭、淺景深，前景與遠處水面柔焦、瓶子清楚",
               fill="瓶高約佔畫面高度的 ", fills={"w": "50%–60%", "s": "40%–48%"}),
    "wash": dict(name="全身潔淨露 275ml", size_key="潔淨露275ml", photo="{f}-潔淨露275ml.jpg",
               look="方形扁瓶、半透明霧面玻璃質感、瓶內是極淡的黃綠色液體，白色壓頭；瓶身正面直接印深灰色字：上方 {n}、中間 HAND & BODY WASH、下方 SW19",
               pose="瓶子直立在水中一塊扁平的{stone}圓石上，瓶底剛好露出水面，水面在圓石周圍有一圈細微的漣漪",
               camera="相機以約 15 度俯角斜拍水面，85mm 鏡頭、淺景深，前景與遠處水面柔焦、瓶子清楚",
               fill="瓶高（含壓頭）約佔畫面高度的 ", fills={"w": "60%–70%"}),
    "lotion": dict(name="潤膚乳液 275ml", size_key="潤膚乳275ml", photo="{f}-潤膚乳275ml.png",
               look="方形扁瓶、不透明的霧面象牙白瓶身，白色壓頭；瓶身正面直接印深灰色字：上方 {n}、中間 HAND & BODY LOTION、下方 SW19 與小字 FRAGRANCE",
               pose="瓶子直立在水中一塊扁平的{stone}圓石上，瓶底剛好露出水面，水面在圓石周圍有一圈細微的漣漪",
               camera="相機以約 15 度俯角斜拍水面，85mm 鏡頭、淺景深，前景與遠處水面柔焦、瓶子清楚",
               fill="瓶高（含壓頭）約佔畫面高度的 ", fills={"w": "60%–70%"}),
    "08": dict(name="迷你淡香精 0.8ml", size_key="迷你淡香精0.8ml", photo="{f}-迷你淡香精0.8ml.png",
               look="細針管透明玻璃小瓶、黑色瓶蓋、瓶身橢圓白標上有 SW19 {n} 與 EAU DE PARFUM 0.8ML 0.02 FL.OZ 字樣",
               pose="小瓶斜斜平躺在一塊露出水面、表面乾燥的扁平{stone}圓石上，標籤朝上，圓石周圍水面有一圈細微的漣漪",
               camera="相機以約 60 度的高俯角拍攝，特寫鏡頭讓小瓶與標籤清楚，水底石面與光紋大面積入鏡",
               fill="小瓶長度約佔畫面寬度的 ", fills={"w": "13%–16%", "s": "22%–26%"}),
}

LAYOUT = {
    "w": ("2:1（例如 2000×1000）", "產品、圓石與道具集中在畫面右側（約 55%–92% 寬），左側 45% 寬是之後要疊字的區域：那裡只有非常平靜的水面，光紋很淡、很稀疏、略微柔焦，低細節、低對比，不可有產品、道具、石頭或強烈亮紋"),
    "s": ("1:1（例如 1000×1000）", "產品、圓石與道具放在畫面下半部偏右，上方 35% 高是之後要疊字的區域：那裡只有非常平靜、略微柔焦的水面或背景，光紋很淡、低細節、低對比，不可有產品、道具、石頭或強烈亮紋"),
}

JOBS = [("8am", "50"), ("3pm", "50"), ("5pm", "50"), ("midnight", "50"), ("midnight", "wash"), ("3pm", "lotion")]


def build_spec(jobs=JOBS):
    items = []
    for scent, fmt in jobs:
        s, f = SCENT[scent], FORMAT[fmt]
        product = f"SW19 {s['n']} {f['name']}"
        ratio_line = prompt_ratio(f["size_key"], s["prop_size"])
        k, (ratio, layout) = "w", LAYOUT["w"]
        prompt = (
            f"圖 1 是這個系列已選定的樣張（3pm 淡香精 50ml），沿用它的做法：淺而平靜的水面、看得到水底的平滑石面、產品放在水中一塊扁平圓石上、只有一件漂浮道具、陽光在水面折出波浪狀光紋落在水底。"
            f"水色、石色、光線、道具與產品都要依下面的描述換掉，不要照抄圖 1 的顏色與檸檬。圖 2 是產品外觀的依據。"
            f"產出一張比例 {ratio} 的無字商品情境照（品項：{product}，{s['notes']}）。"
            f"場景：材質特寫，畫面大部分是一片很淺、很平靜的水面，水是{s['water']}，水底是{s['bed']}的平滑石面。"
            f"{f['pose'].format(stone=s['stone'])}。產品旁邊的水面上漂著{s['prop']}，是唯一的道具。"
            f"{s['light']}。只有一個主光源，所有影子與反光方向一致。{f['camera']}。"
            f"比例：{ratio_line}，道具要依這個真實大小畫，不可放大。"
            f"產品：{product}（圖 2），{f['look'].format(cap=s['cap'], n=s['n'], ink=s['ink'], liquid=s['liquid'])}。產品是主角，{f['fill']}{f['fills'][k]}。"
            f"構圖：{layout}。"
            f"質感：真實攝影、像品牌官方形象照，{s['look']}，乾淨留白、高級克制；水面平靜，不要水花、氣泡或噴濺。"
            f"產品外觀（瓶型、瓶蓋顏色、標籤文字與圖案、字色、比例）必須與圖 2 官方產品照完全一致，標籤朝向鏡頭、清楚可讀，不可改字、不可簡化、不可多出其他瓶子。"
            "禁止：人物、手、臉；花瓣亂灑；暖黃室內燈的電商感；過度精修的塑膠感。"
        )
        items.append({"id": f"{scent}-{fmt}-{k}", "ratio": ratio.split("（")[0], "prompt": prompt,
                      "refs": [SAMPLE.format(k=k), P + f["photo"].format(f=scent)]})
    return {"tail": "畫面不可出現任何後製文字、Logo、浮水印、邊框（產品本身原有的字樣除外）。", "items": items}


def main():
    spec = build_spec()
    (ROOT / "樣張/情境圖-水面-bg.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Codex", len(spec["items"]), "張")


if __name__ == "__main__":
    main()
