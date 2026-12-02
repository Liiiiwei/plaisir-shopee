"""將底圖中的產品區域原地縮小並補平背景。

用法：.context/venv/bin/python 樣張/情境BN-v2/shrink_obj.py 04-w 1240,400,1335,598 fill 0.72 [rect-bottom]
第 5 個參數 rect-bottom：淺色平滑背景用，整塊區域（含背景）縮小後以羽化矩形貼回、底邊對齊，產品仍站在原地面
第 5 個參數 rect：紋理背景上平躺的物件用，整塊區域縮小後以四邊羽化矩形置中貼回（搭配 px,py 取同紋理乾淨塊先蓋底）
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent


def _ring_pixels(arr, ml, mt, mr, mb):
    parts = []
    if mt > 0:
        parts.append(arr[:mt].reshape(-1, 3))
    if mb > 0:
        parts.append(arr[-mb:].reshape(-1, 3))
    if ml > 0:
        parts.append(arr[:, :ml].reshape(-1, 3))
    if mr > 0:
        parts.append(arr[:, -mr:].reshape(-1, 3))
    return np.concatenate(parts) if parts else arr.reshape(-1, 3)


def apply_patch(im, x0, y0, x1, y1, px, py, m=10):
    """乾淨塊外擴（夾限在圖內）並羽化貼上，把平均色對齊原區域外框"""
    rw, rh = x1 - x0, y1 - y0
    ml = max(0, min(m, px, x0))
    mt = max(0, min(m, py, y0))
    mr = max(0, min(m, im.width - (px + rw), im.width - x1))
    mb = max(0, min(m, im.height - (py + rh), im.height - y1))
    src = np.asarray(im.crop((px - ml, py - mt, px + rw + mr, py + rh + mb)), np.float32)
    dst = np.asarray(im.crop((x0 - ml, y0 - mt, x1 + mr, y1 + mb)), np.float32)
    src = src - _ring_pixels(src, ml, mt, mr, mb).mean(0) + _ring_pixels(dst, ml, mt, mr, mb).mean(0)
    pm = Image.new("L", (rw + ml + mr, rh + mt + mb), 0)
    pm.paste(255, (ml, mt, ml + rw, mt + rh))
    blur = max(ml, mt, mr, mb) / 2
    if blur > 0:
        pm = pm.filter(ImageFilter.GaussianBlur(blur))
    im.paste(Image.fromarray(np.clip(src, 0, 255).astype(np.uint8)), (x0 - ml, y0 - mt), pm)


def shrink_image(im, box, patch, k, mode=""):
    x0, y0, x1, y1 = box
    im = im.copy()
    obj = im.crop((x0, y0, x1, y1))
    L = np.asarray(obj.convert("L"), np.float32)
    base = np.median(L)
    alpha = Image.fromarray((np.clip((L - base - 4) / 20, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    if patch == "fill":
        a = np.asarray(obj, np.float32)
        ring = np.concatenate([a[:3].reshape(-1, 3), a[-3:].reshape(-1, 3), a[:, :3].reshape(-1, 3), a[:, -3:].reshape(-1, 3)])
        # 由四邊外框（各取 3px 中位數）依距離加權內插，保留背景的明暗漸層；再加上和外框紋理同量的雜訊
        hh, ww = a.shape[:2]
        top, bot = np.median(a[:3], 0), np.median(a[-3:], 0)
        lef, rig = np.median(a[:, :3], 1), np.median(a[:, -3:], 1)
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        wt, wb, wl, wr = [1 / (d + 1) ** 2 for d in (yy, hh - 1 - yy, xx, ww - 1 - xx)]
        fillv = (wt[..., None] * top[None] + wb[..., None] * bot[None] + wl[..., None] * lef[:, None] + wr[..., None] * rig[:, None]) / (wt + wb + wl + wr)[..., None]
        sigma = 1.2 if mode == "rect-bottom" else min(float(ring.std(0).mean()), 6.0)  # 淺色平滑背景只留極細顆粒，其餘跟外框紋理一致
        noise = np.random.default_rng(0).normal(0, sigma, a.shape)
        im.paste(Image.fromarray(np.clip(fillv + noise, 0, 255).astype(np.uint8)), (x0, y0))
    else:
        px, py = map(int, patch.split(","))
        apply_patch(im, x0, y0, x1, y1, px, py)
    w, h = int((x1 - x0) * k), int((y1 - y0) * k)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    if mode == "rect":
        f = max(3, min(w, h) // 6)
        rect = Image.new("L", (w, h), 0)
        rect.paste(255, (f, f, w - f, h - f))
        im.paste(obj.resize((w, h), Image.LANCZOS), (cx - w // 2, cy - h // 2), rect.filter(ImageFilter.GaussianBlur(f / 2)))
    elif mode == "rect-bottom":
        f = max(4, min(w, h) // 12)
        rect = Image.new("L", (w, h), 0)
        rect.paste(255, (f, f, w - f, h))
        alpha = rect.filter(ImageFilter.GaussianBlur(f / 2))
        alpha.paste(255, (f, h - f, w - f, h))  # 底邊不羽化，接地陰影維持
        im.paste(obj.resize((w, h), Image.LANCZOS), (cx - w // 2, y1 - h), alpha)
    else:
        im.paste(obj.resize((w, h), Image.LANCZOS), (cx - w // 2, cy - h // 2), alpha.resize((w, h), Image.LANCZOS))
    return im, (w, h, cx, cy)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 4:
        raise SystemExit("用法：shrink_obj.py <底圖id> x0,y0,x1,y1 <fill|px,py> <倍率> [rect|rect-bottom]")
    bid = args[0]
    box = tuple(map(int, args[1].split(",")))
    patch = args[2]
    k = float(args[3])
    mode = args[4] if len(args) > 4 else ""
    p = HERE / "bg" / f"{bid}.png"
    im = Image.open(p).convert("RGB")
    out, (w, h, cx, cy) = shrink_image(im, box, patch, k, mode)
    out.save(p)
    x0, y0, x1, y1 = box
    print(f"{bid} 區域 {x1 - x0}x{y1 - y0} 縮為 {w}x{h}，中心 {cx},{cy}")


if __name__ == "__main__":
    main()
