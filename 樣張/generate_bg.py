"""用 Codex CLI 生成無字底圖。

用法：python3 樣張/generate_bg.py <版本> [id...]；已存在的底圖會略過
底圖規格在 樣張/<版本>-bg.json；人物占位加 "person": true，手持商品再加 "holds_product": true
"""
import json
import sys

from common import ROOT, codex_image, run_all


def run_item(out_dir, spec, x):
    target = out_dir / f"{x['id']}.png"
    if target.exists():
        return x["id"], "已存在", True
    refs = [ROOT / r for r in x.get("refs", [])]
    missing = [str(r) for r in refs if not r.exists()]
    if missing:
        return x["id"], f"缺少參考圖：{', '.join(missing)}", False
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
    prompts_dir = out_dir.parent / "prompts"
    (prompts_dir / f"{x['id']}.txt").write_text(prompt, encoding="utf-8")
    res = codex_image(prompt, refs, prompts_dir / f"{x['id']}.result.txt")
    if res is None:
        return x["id"], "逾時", False
    if not target.exists():
        (prompts_dir / f"{x['id']}.err.txt").write_text(res[1], encoding="utf-8")
        return x["id"], f"失敗 exit={res[0]}", False
    return x["id"], "完成", True


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        raise SystemExit("用法：python3 樣張/generate_bg.py <版本> [id...]")
    version, *wanted = args
    spec_path = ROOT / "樣張" / f"{version}-bg.json"
    if not spec_path.exists():
        raise SystemExit(f"找不到底圖規格檔：{spec_path}")
    out_dir = ROOT / "樣張" / version / "bg"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    items = [x for x in spec["items"] if not wanted or x["id"] in wanted]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir.parent / "prompts").mkdir(exist_ok=True)

    failed = 0
    for r in run_all(lambda x: run_item(out_dir, spec, x), items):
        if isinstance(r, Exception):
            failed += 1
            print("錯誤", r, flush=True)
        else:
            item_id, status, ok = r
            if not ok:
                failed += 1
            print(item_id, status, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
