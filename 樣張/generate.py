# 用法：python3 樣張/generate.py <版本資料夾> [--style-ref 檔案] [id...]
import json, sys
from pathlib import Path
from PIL import Image
from common import HERE, codex_image, run_all

args = sys.argv[1:]
out = HERE / args.pop(0)
style_ref = None
if "--style-ref" in args:
    i = args.index("--style-ref")
    style_ref = Path(args[i + 1]).resolve()
    del args[i:i + 2]
spec = json.loads((HERE / "banners.json").read_text(encoding="utf-8"))
items = [x for x in spec["items"] if not args or x["id"] in args]

def prompt_for(x, target):
    w, h = x["size"]
    lines = [
        f"使用 imagegen skill 的內建 image_gen 工具，生成一張完成度高的 SW19 蝦皮旗艦館素材樣張，比例 {w}:{h}。",
        f"風格：{spec['style']}",
        f"畫面：{x['scene']}",
        "產品：附圖是官方產品照，瓶型、瓶蓋顏色、標籤配色與比例必須照附圖，不可改色或改形。",
        "圖上只能出現以下文字，逐字照抄、不可增減任何字或符號：",
        *[f"- 「{t}」" for t in x["text"]],
    ]
    if x.get("person"):
        lines.append("人物：只是占位，之後會換成真實照片。不可拍到臉，不可模仿任何真實名人。")
    if style_ref:
        lines.append("整體色調、字體氣質與版面精緻度要與附圖中的既有樣張一致，但內容不同。")
    lines.append(f"完成後把最終圖片複製到 {target}，不要改動其他檔案，並回報實際像素尺寸。")
    return "\n".join(lines)

def run(x):
    final = out / f"{x['id']}.png"
    if final.exists():
        return x["id"], "已存在，略過"
    raw = out / "raw" / f"{x['id']}.png"
    raw.parent.mkdir(parents=True, exist_ok=True)
    prompt = prompt_for(x, raw)
    (out / "prompts").mkdir(exist_ok=True)
    (out / "prompts" / f"{x['id']}.txt").write_text(prompt, encoding="utf-8")
    refs = [HERE / "參考圖" / "代運營參考_質感.png", *[HERE / "參考圖" / r for r in x["refs"]]]
    if style_ref:
        refs.append(style_ref)
    res = codex_image(prompt, refs, out / "prompts" / f"{x['id']}.result.txt")
    if res is None:
        return x["id"], "逾時"
    code, log = res
    if code != 0 or not raw.exists():
        (out / "prompts" / f"{x['id']}.err.txt").write_text(log, encoding="utf-8")
        return x["id"], f"失敗 exit={code}"
    w, h = x["size"]
    with Image.open(raw) as im:
        rw, rh = im.size
        if abs(rw / rh - w / h) > 0.02:
            return x["id"], f"比例不符 {rw}x{rh}"
        im.resize((w, h), Image.LANCZOS).save(final)
    return x["id"], f"完成 原始 {rw}x{rh}"

for r in run_all(run, items):
    print(*(("錯誤", r) if isinstance(r, Exception) else r), flush=True)
