"""早期整張含文字直接生圖腳本（僅供參考）。

用法：python3 樣張/generate.py <版本資料夾> [--style-ref 檔案] [id...]
"""
import json
from pathlib import Path
import sys

from PIL import Image
from common import HERE, codex_image, run_all


def prompt_for(spec, x, target, style_ref=None):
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


def run_item(out, spec, x, style_ref=None):
    final = out / f"{x['id']}.png"
    if final.exists():
        return x["id"], "已存在，略過", True
    refs = [HERE / "參考圖" / "代運營參考_質感.png", *[HERE / "參考圖" / r for r in x["refs"]]]
    if style_ref:
        refs.append(style_ref)
    missing = [str(r) for r in refs if not r.exists()]
    if missing:
        return x["id"], f"缺少參考圖：{', '.join(missing)}", False
    raw = out / "raw" / f"{x['id']}.png"
    raw.parent.mkdir(parents=True, exist_ok=True)
    prompt = prompt_for(spec, x, raw, style_ref)
    (out / "prompts").mkdir(exist_ok=True)
    (out / "prompts" / f"{x['id']}.txt").write_text(prompt, encoding="utf-8")
    res = codex_image(prompt, refs, out / "prompts" / f"{x['id']}.result.txt")
    if res is None:
        return x["id"], "逾時", False
    code, log = res
    if code != 0 or not raw.exists():
        (out / "prompts" / f"{x['id']}.err.txt").write_text(log, encoding="utf-8")
        return x["id"], f"失敗 exit={code}", False
    w, h = x["size"]
    with Image.open(raw) as im:
        rw, rh = im.size
        if abs(rw / rh - w / h) > 0.02:
            return x["id"], f"比例不符 {rw}x{rh}", False
        im.resize((w, h), Image.LANCZOS).save(final)
    return x["id"], f"完成 原始 {rw}x{rh}", True


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        raise SystemExit("用法：python3 樣張/generate.py <版本資料夾> [--style-ref 檔案] [id...]")
    out = HERE / args.pop(0)
    style_ref = None
    if "--style-ref" in args:
        i = args.index("--style-ref")
        if i + 1 >= len(args):
            raise SystemExit("--style-ref 缺少檔案路徑")
        style_ref = Path(args[i + 1]).resolve()
        if not style_ref.exists():
            raise SystemExit(f"找不到 --style-ref 檔案：{style_ref}")
        del args[i:i + 2]
    spec = json.loads((HERE / "banners.json").read_text(encoding="utf-8"))
    items = [x for x in spec["items"] if not args or x["id"] in args]

    failed = 0
    for r in run_all(lambda x: run_item(out, spec, x, style_ref), items):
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
