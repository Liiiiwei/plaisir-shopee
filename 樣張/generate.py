# 用法：python3 樣張/generate.py <版本資料夾> [--style-ref 檔案] [id...]
import json, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "樣張"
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
    cmd = ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ROOT)]
    refs = [HERE / "參考圖" / "代運營參考_質感.png", *[HERE / "參考圖" / r for r in x["refs"]]]
    if style_ref:
        refs.append(style_ref)
    for r in refs:
        cmd += ["-i", str(r)]
    cmd += ["-o", str(out / "prompts" / f"{x['id']}.result.txt"), "-"]
    try:
        p = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=420)
    except subprocess.TimeoutExpired:
        return x["id"], "逾時"
    if p.returncode != 0 or not raw.exists():
        (out / "prompts" / f"{x['id']}.err.txt").write_text(p.stdout[-3000:] + p.stderr[-3000:], encoding="utf-8")
        return x["id"], f"失敗 exit={p.returncode}"
    info = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(raw)], capture_output=True, text=True).stdout
    rw = int(info.split("pixelWidth:")[1].split()[0]); rh = int(info.split("pixelHeight:")[1].split()[0])
    w, h = x["size"]
    if abs(rw / rh - w / h) > 0.02:
        return x["id"], f"比例不符 {rw}x{rh}"
    shutil.copy(raw, final)
    subprocess.run(["sips", "-z", str(h), str(w), str(final)], capture_output=True)
    return x["id"], f"完成 原始 {rw}x{rh}"

with ThreadPoolExecutor(4) as ex:
    for id_, msg in ex.map(run, items):
        print(id_, msg, flush=True)
