# 用法：python3 樣張/export.py <版本資料夾> [--max-kb 2048] [檔名關鍵字...]
# 把成品 PNG 轉成上架用 JPG，輸出到 <版本>/上架/；從高畫質往下找第一個不超過上限的品質
# 上限預設 2048 KB，對應蝦皮賣場裝潢圖片大小限制，平台規則若改了就用 --max-kb 調整
import io, sys
from PIL import Image
from common import HERE

args = sys.argv[1:]
src = HERE / args.pop(0)
max_kb = 2048
if "--max-kb" in args:
    i = args.index("--max-kb")
    max_kb = int(args[i + 1])
    del args[i:i + 2]
out = src / "上架"
out.mkdir(exist_ok=True)

def encode(im, q):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True, progressive=True, subsampling=0 if q >= 90 else 2)
    return buf.getvalue()

failed = 0
for f in sorted(src.glob("*.png")):
    if args and not any(k in f.stem for k in args):
        continue
    with Image.open(f) as im:
        rgb = im.convert("RGB")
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
sys.exit(1 if failed else 0)
