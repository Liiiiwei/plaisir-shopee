# 用法：.context/venv/bin/python 樣張/情境BN-v2/paste_back.py 14-w 0.22,0.30,0.98,0.70
# AI 延伸背景時會重畫產品、把小字畫成亂碼；這支把官方原照（參考/NN.jpg）指定區域對齊後貼回底圖，標籤恢復原拍
# 區域為原照比例座標 x0,y0,x1,y1；以多尺度相關係數找位置，貼回時羽化邊緣並對齊色調
# 第 3 個參數可指定來源圖（預設 參考/NN.jpg），例：paste_back.py 04-w 0,0,1,1 樣張/情境BN-v2/bg/04-s.png
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent

def gray(im, k):
    g = im.convert("L").resize((max(1, im.width // k), max(1, im.height // k)), Image.LANCZOS)
    a = np.asarray(g, np.float32)
    return a - a.mean()

def ncc(target, tpl):
    """FFT 相關係數；回傳最大值與左上角座標"""
    th, tw = tpl.shape
    H, W = target.shape
    if th > H or tw > W:
        return -1, (0, 0)
    t = (tpl - tpl.mean()) / (tpl.std() + 1e-6)
    F = np.fft.rfft2(target, s=(H + th, W + tw))
    G = np.fft.rfft2(t[::-1, ::-1], s=(H + th, W + tw))
    corr = np.fft.irfft2(F * G, s=(H + th, W + tw))[th - 1:H, tw - 1:W]
    # 局部標準差正規化
    c = np.cumsum(np.cumsum(np.pad(target, ((1, 0), (1, 0))), 0), 1)
    c2 = np.cumsum(np.cumsum(np.pad(target ** 2, ((1, 0), (1, 0))), 0), 1)
    box = lambda C: C[th:, tw:] - C[:-th, tw:] - C[th:, :-tw] + C[:-th, :-tw]
    n = th * tw
    sd = np.sqrt(np.maximum(box(c2) / n - (box(c) / n) ** 2, 1e-6))
    r = corr / (n * sd)
    y, x = np.unravel_index(np.argmax(r), r.shape)
    return float(r[y, x]), (int(x), int(y))

def main():
    bid, box = sys.argv[1], [float(v) for v in sys.argv[2].split(",")]
    no = bid.split("-")[0]
    bgp = HERE / "bg" / f"{bid}.png"
    bg = Image.open(bgp).convert("RGB")
    ref = Image.open(sys.argv[3] if len(sys.argv) > 3 else HERE / "參考" / f"{no}.jpg").convert("RGB")
    rw, rh = ref.size
    crop = ref.crop((int(box[0] * rw), int(box[1] * rh), int(box[2] * rw), int(box[3] * rh)))
    k = 4
    T = gray(bg, k)
    best = (-1, None, None)
    for s in np.linspace(0.3, 1.6, 66):  # 原照放到底圖的倍率
        w, h = int(crop.width * s), int(crop.height * s)
        if w // k < 8 or w > bg.width or h > bg.height:
            continue
        score, (x, y) = ncc(T, gray(crop.resize((w, h), Image.LANCZOS), k))
        if score > best[0]:
            best = (score, s, (x * k, y * k))
    score, s, (x, y) = best
    # 細調：原尺寸附近小範圍
    k2 = 2
    T2 = gray(bg, k2)
    for s2 in np.linspace(s * 0.97, s * 1.03, 13):
        w, h = int(crop.width * s2), int(crop.height * s2)
        if w > bg.width or h > bg.height:
            continue
        sc, (x2, y2) = ncc(T2, gray(crop.resize((w, h), Image.LANCZOS), k2))
        if sc > score:
            score, s, (x, y) = sc, s2, (x2 * k2, y2 * k2)
    w, h = int(crop.width * s), int(crop.height * s)
    patch = crop.resize((w, h), Image.LANCZOS)
    # 色調對齊：貼回區與底圖同位置的平均、標準差
    under = np.asarray(bg.crop((x, y, x + w, y + h)), np.float32)
    p = np.asarray(patch, np.float32)
    p = (p - p.mean((0, 1))) / (p.std((0, 1)) + 1e-6) * under.std((0, 1)) + under.mean((0, 1))
    patch = Image.fromarray(np.clip(p, 0, 255).astype(np.uint8))
    feather = max(8, min(w, h) // 10)
    mask = Image.new("L", (w, h), 0)
    mask.paste(255, (feather, feather, w - feather, h - feather))
    mask = mask.filter(ImageFilter.GaussianBlur(feather / 2))
    bg.paste(patch, (x, y), mask)
    bg.save(bgp)
    print(f"{bid} 相關 {score:.3f} 倍率 {s:.3f} 位置 {x},{y} 尺寸 {w}x{h}")

if __name__ == "__main__":
    main()
