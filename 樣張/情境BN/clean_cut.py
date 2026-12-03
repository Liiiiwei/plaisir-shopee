"""情境BN 去背補修：python3 樣張/情境BN/clean_cut.py <產品名...>
從 v2/cut/trim 讀去背成品，修掉官方照殘留的地面影，存到 情境BN/cut/trim/（build.py 會優先讀本版）
- 噴霧：瓶底下方的影子碎片，切掉瓶底以下
- 0.8ml 針管：瓶左側的影子，以瓶蓋左右範圍切掉
- 12ml 細瓶：瓶底左下的影子碎片，以瓶身中段的左右緣切掉
- 首爾香精：瓶蓋下方透明玻璃帶著官方照的白底，亮白低彩度像素改半透明
- 潔淨露、乳液：方瓶左下的灰色投影；瓶身框成矩形，矩形以上只留壓頭範圍內的像素"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "v2" / "cut" / "trim"
OUT = HERE / "cut" / "trim"


def base_rows(al, frac=0.5):
    """瓶底：由下往上第一列不透明寬度超過最寬處 frac 的位置"""
    widths = (al > 128).sum(1)
    full = widths.max()
    for y in range(len(widths) - 1, -1, -1):
        if widths[y] >= full * frac:
            return y
    return len(widths) - 1


def spray(a):
    a[base_rows(a[..., 3]) + 2:, :, 3] = 0
    return a


def vial(a):
    """0.8ml 針管：影子在瓶左側，以黑色瓶蓋的左右範圍為準，範圍外的都是影子"""
    lum = a[..., :3].astype(int).mean(2)
    xs = np.where((a[..., 3] > 200) & (lum < 60))[1]
    if len(xs) == 0:
        return a
    a[:, :max(0, int(xs.min()) - 2), 3] = 0
    a[:, int(xs.max()) + 3:, 3] = 0
    return a


def slim(a):
    """12ml 細長方瓶：瓶身直立等寬，取中段各列不透明範圍的中位數當左右緣，範圍外的都是影子"""
    h = a.shape[0]
    spans = [np.where(a[y, :, 3] > 128)[0] for y in range(h // 3, h * 2 // 3)]
    non_empty = [s for s in spans if len(s)]
    if not non_empty:
        return a
    left = int(np.median([s.min() for s in non_empty]))
    right = int(np.median([s.max() for s in non_empty]))
    a[:, :max(0, left - 1), 3] = 0
    a[:, right + 2:, 3] = 0
    return a


def glass(a):
    """首爾香精：透明玻璃處透出官方照的白底，放到情境背景上像白色色塊；亮白低彩度的像素降成半透明"""
    rgb = a[..., :3].astype(int)
    lum = rgb.mean(2)
    sat = rgb.max(2) - rgb.min(2)
    w = np.clip((lum - 190) / 40, 0, 1) * (sat < 24)
    a[..., 3] = (a[..., 3] * (1 - 0.6 * w)).astype(np.uint8)
    return a


def bottle(a):
    """瓶身是正面直立的方瓶：米色瓶身框成矩形，矩形以上只留亮白的壓頭"""
    rgb = a[..., :3].astype(int)
    lum = rgb.mean(2)
    solid = a[..., 3] > 128
    cream = solid & (lum > 200) & ((rgb[..., 0] - rgb[..., 2]) >= 14)
    rows, cols = cream.sum(1), cream.sum(0)
    if not rows.any() or not cols.any():
        return a
    ys = np.where(rows > rows.max() * 0.6)[0]
    xs = np.where(cols > cols.max() * 0.6)[0]
    if len(ys) == 0 or len(xs) == 0:
        return a
    top, bot, left, right = ys[0], ys[-1], xs[0], xs[-1]
    keep = np.zeros_like(solid)
    keep[top:bot + 1, left:right + 1] = True
    # 壓頭：逐列取亮白像素的左右範圍（壓頭左側的影子偏灰，不在範圍內），範圍內保留壓頭本身的陰影
    for y in range(top):
        xs = np.where(solid[y, left:right + 1] & (lum[y, left:right + 1] > 212))[0] + left  # 不超出瓶身寬，否則瓶肩會多一圈平台
        if len(xs) >= 6:
            lo = max(0, int(xs.min()) - 1)
            hi = int(xs.max()) + 2
            keep[y, lo:hi] = solid[y, lo:hi]
    m = Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    a[..., 3] = np.minimum(a[..., 3], np.asarray(m.filter(ImageFilter.GaussianBlur(0.8))))
    return a


def crop(im):
    bbox = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    return im.crop(bbox) if bbox else im


def main(names=None):
    names = list(sys.argv[1:] if names is None else names)
    if not names:
        raise SystemExit("用法：python3 樣張/情境BN/clean_cut.py <產品名...>")
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        a = np.asarray(Image.open(SRC / f"{name}.png").convert("RGBA")).copy()
        a = spray(a) if "噴霧" in name else vial(a) if "0.8ml" in name else slim(a) if "12ml" in name else glass(a) if "seoul" in name else bottle(a)
        im = crop(Image.fromarray(a))
        im = im.resize((round(im.width * 900 / im.height), 900), Image.LANCZOS)
        if name == "midnight-潤膚乳275ml":
            # 壓頭直管右側黏著一塊亮白背景，亮度和壓頭相同分不開，直接切到直管右緣；瓶肩左右的灰塊切到壓頭底座兩側
            b = np.asarray(im).copy()
            b[78:174, 247:, 3] = 0
            b[250:303, :117, 3] = 0
            b[250:303, 280:, 3] = 0
            im = Image.fromarray(b)
        im.save(OUT / f"{name}.png")
        print(OUT / f"{name}.png", im.size)


if __name__ == "__main__":
    main()
