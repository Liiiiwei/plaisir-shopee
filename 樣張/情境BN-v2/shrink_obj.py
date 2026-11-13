# 用法：.context/venv/bin/python 樣張/情境BN-v2/shrink_obj.py 04-w 1240,400,1335,598 fill 0.72 [rect-bottom]
# 第 5 個參數 rect-bottom：淺色平滑背景用，整塊區域（含背景）縮小後以羽化矩形貼回、底邊對齊，產品仍站在原地面
# 第 5 個參數 rect：紋理背景上平躺的物件用，整塊區域縮小後以四邊羽化矩形置中貼回（搭配 px,py 取同紋理乾淨塊先蓋底）
# AI 合成的產品比例偏大時，在深色素面背景上把物件原地縮小：
# 區域 x0,y0,x1,y1 內比背景亮的像素當作物件（深色背景上的透明瓶，玻璃透出的仍是背景），
# 先蓋掉原區域（給 px,py＝同尺寸乾淨背景塊的左上角；給 fill＝用區域外框像素的中位色加細微雜訊鋪平），再把縮小後的物件以中心對齊貼回
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
HERE = Path(__file__).resolve().parent

bid = sys.argv[1]
x0, y0, x1, y1 = map(int, sys.argv[2].split(","))
patch = sys.argv[3]
k = float(sys.argv[4])
mode = sys.argv[5] if len(sys.argv) > 5 else ""
p = HERE / "bg" / f"{bid}.png"
im = Image.open(p).convert("RGB")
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
    sigma = 1.2 if len(sys.argv) > 5 and sys.argv[5] == "rect-bottom" else min(float(ring.std(0).mean()), 6.0)  # 淺色平滑背景只留極細顆粒，其餘跟外框紋理一致
    noise = np.random.default_rng(0).normal(0, sigma, a.shape)
    im.paste(Image.fromarray(np.clip(fillv + noise, 0, 255).astype(np.uint8)), (x0, y0))
else:
    px, py = map(int, patch.split(","))
    # 乾淨塊外擴 m 像素、四邊羽化貼上，並把平均色對齊到原區域外框，避免出現矩形接縫
    m = 10
    src = np.asarray(im.crop((px - m, py - m, px + x1 - x0 + m, py + y1 - y0 + m)), np.float32)
    dst = np.asarray(im.crop((x0 - m, y0 - m, x1 + m, y1 + m)), np.float32)
    edge = lambda a: np.concatenate([a[:m].reshape(-1, 3), a[-m:].reshape(-1, 3), a[:, :m].reshape(-1, 3), a[:, -m:].reshape(-1, 3)])
    src = src - edge(src).mean(0) + edge(dst).mean(0)
    pm = Image.new("L", (x1 - x0 + 2 * m, y1 - y0 + 2 * m), 0)
    pm.paste(255, (m, m, x1 - x0 + m, y1 - y0 + m))
    im.paste(Image.fromarray(np.clip(src, 0, 255).astype(np.uint8)), (x0 - m, y0 - m), pm.filter(ImageFilter.GaussianBlur(m / 2)))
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
im.save(p)
print(f"{bid} 區域 {x1 - x0}x{y1 - y0} 縮為 {w}x{h}，中心 {cx},{cy}")
