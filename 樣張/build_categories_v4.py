"""V4 分類改版：python3 樣張/build_categories_v4.py [C01 ... B02]。

原 V4 與已通過定稿保留；本批 PNG、上架 JPG、總覽與縮圖預覽獨立輸出。
"""
import html
import json
import re
import sys

from PIL import Image
from common import ROOT, run_all, screenshot
from compose_v4 import product, series

V4 = ROOT / "樣張" / "v4"
OUT = V4 / "分類改版-20261109"
SPEC = OUT / "layout.json"
JPG_DIR = "新增系列、縮圖"


def photo(item):
    src = html.escape(item["scene"], quote=True)
    w, h, left, top = item.get("frame", [1000, 1000, 0, 0])
    return (f'<img class="abs" alt="{html.escape(item["title"])}產品情境" '
            f'style="width:{w}px;height:{h}px;left:{left}px;top:{top}px" src="{src}">')


def page(item):
    w, h = item["size"]
    if item["kind"] == "banner":
        b = dict(item, bg="", products=[], list=item["scents"], note=item["capacity"])
        # 共用既有 V4 拱門文字版型；把底圖換成這批三款產品的完整情境。
        doc = series(b)
        doc = re.sub(r'<img class="bg"[^>]*>', photo(item), doc, count=1)
        return doc.replace('<base href="../">', '<base href="../../">')

    products = "".join(product(p) for p in item.get("products", []))
    return f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>{html.escape(item['title'])}</title><base href="../../"><style>
@font-face{{font-family:Noto;src:url(../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}}
@font-face{{font-family:Mont;src:url(../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:#F3EDE4;font-family:Mont,Noto,sans-serif;font-weight:500}}
.abs{{position:absolute}}.mul{{mix-blend-mode:multiply}}
.photo{{position:absolute;left:0;top:0;width:1000px;height:768px;overflow:hidden}}
.band{{position:absolute;left:0;top:768px;width:1000px;height:232px;background:#4A4038;color:#FBF8F3;display:flex;align-items:center;justify-content:space-between;padding:0 56px}}
.cn{{font-size:88px;line-height:1.12;white-space:nowrap}}.en{{font-size:46px;line-height:1.2;letter-spacing:.03em;margin-top:8px;color:#E3DACE;white-space:nowrap}}
</style></head><body><div class="photo">{photo(item)}{products}</div>
<div class="band"><div><div class="cn">{html.escape(item['title'])}</div><div class="en">{html.escape(item['en'])}</div></div><div style="font-family:Noto;font-size:96px;font-weight:300">→</div></div>
</body></html>'''


def write_previews(items):
    figures = "".join(
        f'<figure class="{"wide" if x["kind"] == "banner" else "square"}">'
        f'<a href="{x["file"]}.png"><img src="{x["file"]}.png" alt="{x["title"]}"></a>'
        f'<figcaption>{x["id"]} · {x["title"]} · {x["size"][0]} × {x["size"][1]} '
        f'<a href="{JPG_DIR}/{x["file"]}.jpg">JPG</a></figcaption></figure>' for x in items)
    gallery = f'''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>V4 分類改版總覽</title><style>
*{{box-sizing:border-box}}body{{margin:0;padding:32px;background:#F4F3F1;color:#2F2A26;font-family:-apple-system,"PingFang TC",sans-serif}}
h1{{font-size:26px;margin:0 0 8px;font-weight:500}}p{{font-size:16px;color:#6B6158;margin:0 0 24px}}a{{color:inherit}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px}}figure{{margin:0}}img{{width:100%;display:block}}figcaption{{font-size:15px;line-height:1.5;margin-top:8px}}.wide{{grid-column:span 3}}
@media(max-width:700px){{body{{padding:16px}}.grid{{grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}.wide{{grid-column:span 2}}}}
</style><h1>SW19｜V4 分類改版</h1><p>2026.11.09 · 11 張分類方圖＋2 張系列橫幅 · <a href="縮圖預覽.html">查看列表縮圖</a> · 待確認稿</p><div class="grid">{figures}</div></html>'''
    (OUT / "總覽.html").write_text(gallery)
    rows = "".join(
        f'<div class="row"><img src="{x["file"]}.png" alt="{x["title"]}"><span>{x["title"]}<small>{x["en"]}</small></span><b>›</b></div>'
        for x in items if x["kind"] == "category")
    (OUT / "縮圖預覽.html").write_text(f'''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>分類縮圖預覽</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#F2F2F2;color:#2F2A26;font-family:-apple-system,"PingFang TC",sans-serif}}
header{{padding:26px 28px;background:white;font-size:24px}}.row{{display:flex;align-items:center;gap:22px;padding:18px 28px;background:#fff;margin-top:10px;height:124px}}img{{width:88px;height:88px;object-fit:cover}}span{{font-size:24px;font-weight:500}}small{{display:block;font-size:14px;color:#6B6158;margin-top:6px}}b{{margin-left:auto;color:#888;font-size:30px;font-weight:400}}
</style><header>SW19｜分類縮圖風格預覽</header>{rows}</html>''')


def render_item(item):
    doc = page(item)
    path = OUT / "html" / f'{item["file"]}.html'
    path.write_text(doc, encoding="utf-8")
    png = screenshot(path, OUT / f'{item["file"]}.png', item["size"])
    with Image.open(png) as im:
        if list(im.size) != item["size"]:
            raise ValueError(f"尺寸錯誤：{png}")
        jpg = OUT / JPG_DIR / f'{item["file"]}.jpg'
        im.convert("RGB").save(jpg, quality=95, optimize=True, subsampling=0)
    if jpg.stat().st_size > 2_000_000:
        raise ValueError(f"JPG 超過 2 MB：{jpg}")
    return item["id"], png.name, item["size"]


def main():
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    keys = sys.argv[1:]
    unknown = set(keys) - {x["id"] for x in spec["items"]}
    if unknown:
        raise SystemExit(f"未知編號：{', '.join(sorted(unknown))}")
    for name in ("html", JPG_DIR):
        (OUT / name).mkdir(exist_ok=True)
    items = [item for item in spec["items"] if not keys or item["id"] in keys]
    failed = 0
    for res in run_all(render_item, items):
        if isinstance(res, Exception):
            failed += 1
            print("錯誤", res, flush=True)
        else:
            print(*res, flush=True)
    write_previews(spec["items"])
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
