# 用法：python3 樣張/generate_bg.py <v2|v3> [id...]；已存在的底圖會略過
# 底圖規格在 樣張/<版本>-bg.json；人物占位加 "person": true，手持商品再加 "holds_product": true
import json, sys
from common import ROOT, codex_image, run_all

version, *wanted = sys.argv[1:]
OUT = ROOT / "樣張" / version / "bg"
spec = json.loads((ROOT / "樣張" / f"{version}-bg.json").read_text(encoding="utf-8"))
items = [x for x in spec["items"] if not wanted or x["id"] in wanted]
OUT.mkdir(parents=True, exist_ok=True)
(OUT.parent / "prompts").mkdir(exist_ok=True)

def run(x):
    target = OUT / f"{x['id']}.png"
    if target.exists():
        return x["id"], "已存在"
    lines = [
        f"使用 imagegen skill 的內建 image_gen 工具，生成一張比例 {x['ratio']} 的素材底圖。",
        x["prompt"],
        # 手持商品的底圖（holds_product）要拍到瓶子，不能用「不可出現商品」的共用尾段
        "畫面不可出現任何文字、Logo、浮水印（瓶身原有字樣除外）。" if x.get("holds_product") else spec["tail"],
    ]
    if x.get("person"):
        lines.append("人物只是占位，之後會換成真實照片。不可拍到臉，不可模仿任何真實名人。")
    lines.append(f"完成後把最終圖片複製到 {target}，不要改動其他檔案，並回報實際像素尺寸。")
    prompt = "\n".join(lines)
    (OUT.parent / "prompts" / f"{x['id']}.txt").write_text(prompt, encoding="utf-8")
    res = codex_image(prompt, [ROOT / r for r in x.get("refs", [])], OUT.parent / "prompts" / f"{x['id']}.result.txt")
    if res is None:
        return x["id"], "逾時"
    if not target.exists():
        (OUT.parent / "prompts" / f"{x['id']}.err.txt").write_text(res[1], encoding="utf-8")
        return x["id"], f"失敗 exit={res[0]}"
    return x["id"], "完成"

for r in run_all(run, items):
    print(*(("錯誤", r) if isinstance(r, Exception) else r), flush=True)
