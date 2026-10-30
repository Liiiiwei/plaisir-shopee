# 用法：python3 樣張/generate_bg.py <v2|v3> [id...]；已存在的底圖會略過
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
version, *wanted = sys.argv[1:]
OUT = ROOT / "樣張" / version / "bg"
spec = json.loads((ROOT / "樣張" / f"{version}-bg.json").read_text(encoding="utf-8"))
items = [x for x in spec["items"] if not wanted or x["id"] in wanted]

def run(x):
    target = OUT / f"{x['id']}.png"
    if target.exists():
        return x["id"], "已存在"
    lines = [
        f"使用 imagegen skill 的內建 image_gen 工具，生成一張比例 {x['ratio']} 的素材底圖。",
        x["prompt"],
        spec["tail"] if "refs" not in x or "person" not in x else "畫面不可出現任何文字、Logo、浮水印（瓶身原有字樣除外）。",
    ]
    if x.get("person"):
        lines.append("人物只是占位，之後會換成真實照片。不可拍到臉，不可模仿任何真實名人。")
    lines.append(f"完成後把最終圖片複製到 {target}，不要改動其他檔案，並回報實際像素尺寸。")
    prompt = "\n".join(lines)
    (OUT.parent / "prompts" / f"{x['id']}.txt").write_text(prompt, encoding="utf-8")
    cmd = ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ROOT)]
    for r in x.get("refs", []):
        cmd += ["-i", str(ROOT / r)]
    cmd += ["-o", str(OUT.parent / "prompts" / f"{x['id']}.result.txt"), "-"]
    try:
        p = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=420)
    except subprocess.TimeoutExpired:
        return x["id"], "逾時"
    return x["id"], "完成" if target.exists() else f"失敗 exit={p.returncode}"

with ThreadPoolExecutor(4) as ex:
    for id_, msg in ex.map(run, items):
        print(id_, msg, flush=True)
