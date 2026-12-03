# 用法：
#   .context/venv/bin/python 樣張/measure.py <圖檔> <主體> x0,y0,x1,y1 <參照> x0,y0,x1,y1 [<參照> x0,y0,x1,y1 …]
#   例：measure.py 上架/SW19_情境BN_14_….jpg 淡香精12ml 812,301,815,566 手錶錶殼 640,410,742,412
# 主體、參照是 品牌資料/產品尺寸.json 裡的產品或道具名稱；座標是沿長邊量的兩個端點（斜放的瓶子照樣點頭尾），
# 算出像素比值和尺寸表的實際比值比對，並把量測線畫在 .context/measure/ 底下的圖上，供目視確認端點點對了
import json
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "品牌資料/產品尺寸.json"
TOL = 0.15  # 單一數值的容許誤差；尺寸表寫成範圍的，範圍本身就是容許值


def load():
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    return {**t["產品"], **t["道具"]}


def span(v):
    return (v, v) if isinstance(v, (int, float)) else tuple(v)


def expected(sizes, a, b):
    """a 長度 ÷ b 長度的合理範圍"""
    (a0, a1), (b0, b1) = span(sizes[a]["長"]), span(sizes[b]["長"])
    lo, hi = a0 / b1, a1 / b0
    if a0 == a1 and b0 == b1:
        lo, hi = lo * (1 - TOL), hi * (1 + TOL)
    return lo, hi


def fmt_len(v):
    lo, hi = span(v)
    return f"{lo:g}" if lo == hi else f"{lo:g}–{hi:g}"


def products_in(names):
    """依檔名找出畫面裡該有的產品（比對尺寸表的「名稱含」）"""
    t = json.loads(TABLE.read_text(encoding="utf-8"))["產品"]
    return [k for k, v in t.items() if any(s in n for s in v["名稱含"] for n in names)]


def brief(names):
    """讀回指令用的尺寸基準：畫面裡的產品＋可當尺的道具"""
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    hit = {k for k, v in t["產品"].items() if any(s in n for s in v["名稱含"] for n in names)}
    lines = [f"{k}：{v['量哪裡']} {fmt_len(v['長'])} 公分（{v['可信度']}）" for k, v in t["產品"].items() if k in hit]
    lines += [f"{k}：{v['量哪裡']} {fmt_len(v['長'])} 公分" for k, v in t["道具"].items() if v["可當尺"]]
    return lines


def prompt_ratio(product, prop):
    """寫進生成指令的比例句，例：「小瓶長度約為手錶錶殼的 1.4–1.7 倍」"""
    s = load()
    lo, hi = span(s[product]["長"])[0] / span(s[prop]["長"])[1], span(s[product]["長"])[1] / span(s[prop]["長"])[0]
    r = f"{lo:.1f}" if abs(hi - lo) < 0.05 else f"{lo:.1f}–{hi:.1f}"
    return f"{product}（{s[product]['量哪裡']} {fmt_len(s[product]['長'])} 公分）的長度約為{prop}（{fmt_len(s[prop]['長'])} 公分）的 {r} 倍"


def main(img, pairs):
    sizes = load()
    for name, _ in pairs:
        if name not in sizes:
            sys.exit(f"尺寸表沒有「{name}」，可用：{'、'.join(sizes)}")
    im = Image.open(img).convert("RGB")
    W, H = im.size
    segs = []
    for name, pts in pairs:
        x0, y0, x1, y1 = map(float, pts.split(","))
        segs.append((name, (x0, y0, x1, y1), math.hypot(x1 - x0, y1 - y0)))
    (sub, _, L), refs = segs[0], segs[1:]
    kind = "w" if W >= 1.5 * H else "s"
    fails = 0
    print(f"{Path(img).name}（{W}×{H}）")
    print(f"  {sub}：{L:.0f}px，佔畫面寬 {L / W:.1%}", end="")
    need = sizes[sub].get("最小佔寬", {}).get(kind)
    if need:
        ok = L / W >= need
        fails += not ok
        print(f"（至少 {need:.0%}：{'合格' if ok else '太小'}）", end="")
    print()
    for name, _, seg_len in refs:
        lo, hi = expected(sizes, sub, name)
        r = L / seg_len
        verdict = "合格" if lo <= r <= hi else ("偏大" if r > hi else "偏小")
        if not sizes[name].get("可當尺", True):
            verdict += "（此物件大小不固定，僅供參考）"
        elif not verdict.startswith("合格"):
            fails += 1
        print(f"  ÷ {name} {seg_len:.0f}px = {r:.2f}，應在 {lo:.2f}–{hi:.2f}：{verdict}")
    out = ROOT / ".context/measure" / f"{Path(img).stem}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    d = ImageDraw.Draw(im)
    for i, (_, (x0, y0, x1, y1), _) in enumerate(segs):
        c = (255, 40, 40) if i == 0 else (40, 200, 255)
        d.line((x0, y0, x1, y1), fill=c, width=max(2, W // 500))
        for x, y in ((x0, y0), (x1, y1)):
            d.ellipse((x - 5, y - 5, x + 5, y + 5), outline=c, width=2)
    im.save(out, quality=90)
    print(f"  量測線：{out}")
    return 1 if fails else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or len(a) % 2 == 0:
        sys.exit("用法：measure.py <圖檔> <主體> x0,y0,x1,y1 [<參照> x0,y0,x1,y1 …]")
    sys.exit(main(a[0], list(zip(a[1::2], a[2::2], strict=True))))
