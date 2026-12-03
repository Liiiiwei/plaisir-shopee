"""把成品 PNG 轉成上架用 JPG，輸出到 <版本>/上架/。

用法：python3 樣張/export.py <版本資料夾> [--max-kb 2048] [檔名關鍵字...]
從高畫質往下找第一個不超過上限的品質；上限預設 2048 KB，對應蝦皮賣場裝潢圖片大小限制。
"""
import io
import sys
from PIL import Image
from common import HERE


def to_rgb(im):
    """轉成 RGB；含透明通道的圖先疊在純白底上，避免透明區變黑"""
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return im.convert("RGB")


def encode(im, q):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True, progressive=True, subsampling=0 if q >= 90 else 2)
    return buf.getvalue()


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        raise SystemExit("用法：python3 樣張/export.py <版本資料夾> [--max-kb 2048] [檔名關鍵字...]")
    src = HERE / args.pop(0)
    max_kb = 2048
    if "--max-kb" in args:
        i = args.index("--max-kb")
        if i + 1 >= len(args):
            raise SystemExit("--max-kb 缺少數值")
        try:
            max_kb = int(args[i + 1])
        except ValueError as e:
            raise SystemExit(f"--max-kb 必須是正整數：{args[i + 1]}") from e
        if max_kb <= 0:
            raise SystemExit(f"--max-kb 必須大於 0：{max_kb}")
        del args[i:i + 2]
    if not src.is_dir():
        raise SystemExit(f"找不到版本資料夾：{src}")
    out = src / "上架"
    out.mkdir(exist_ok=True)

    failed = 0
    for f in sorted(src.glob("*.png")):
        if args and not any(k in f.stem for k in args):
            continue
        with Image.open(f) as im:
            rgb = to_rgb(im)
        for q in range(95, 59, -5):
            data = encode(rgb, q)
            if len(data) <= max_kb * 1024:
                break
        else:
            failed += 1
            print(f"{f.stem}：品質降到 60 仍超過 {max_kb} KB，未輸出", flush=True)
            continue
        (out / f"{f.stem}.jpg").write_bytes(data)
        print(f"{f.stem}.jpg  品質 {q}  {len(data) / 1024:.0f} KB（原 PNG {f.stat().st_size / 1024:.0f} KB）", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
