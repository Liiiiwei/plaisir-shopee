"""把官方原照（參考/NN.jpg）指定區域對齊後貼回底圖，標籤恢復原拍。

用法：.context/venv/bin/python 樣張/情境BN-v2/paste_back.py 14-w 0.22,0.30,0.98,0.70 [來源圖]
區域為原照比例座標 x0,y0,x1,y1；以多尺度相關係數找位置，貼回時羽化邊緣並對齊色調。
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent


def gray(im, k):
    g = im.convert("L").resize((max(1, im.width // k), max(1, im.height // k)), Image.LANCZOS)
    a = np.asarray(g, np.float32)
    return a - a.mean()


def gray_size(im_gray, tw, th):
    g = im_gray.resize((max(1, tw), max(1, th)), Image.LANCZOS)
    a = np.asarray(g, np.float32)
    return a - a.mean()


def _box_sum(integral, th, tw):
    return integral[th:, tw:] - integral[:-th, tw:] - integral[th:, :-tw] + integral[:-th, :-tw]


class NCCMatcher:
    """預先計算 target 的積分圖與 FFT，多尺度搜尋時不重複計算"""

    def __init__(self, target, fft_shape=None):
        self.target = target
        self.H, self.W = target.shape
        self.c = np.cumsum(np.cumsum(np.pad(target, ((1, 0), (1, 0))), 0), 1)
        self.c2 = np.cumsum(np.cumsum(np.pad(target ** 2, ((1, 0), (1, 0))), 0), 1)
        self.fft_shape = fft_shape
        self.F = np.fft.rfft2(target, s=fft_shape) if fft_shape is not None else None

    def match(self, tpl):
        th, tw = tpl.shape
        if th > self.H or tw > self.W:
            return -1.0, (0, 0)
        t = (tpl - tpl.mean()) / (tpl.std() + 1e-6)
        if self.fft_shape is not None and self.H + th <= self.fft_shape[0] and self.W + tw <= self.fft_shape[1]:
            shape, F = self.fft_shape, self.F
        else:
            shape = (self.H + th, self.W + tw)
            F = np.fft.rfft2(self.target, s=shape)
        G = np.fft.rfft2(t[::-1, ::-1], s=shape)
        corr = np.fft.irfft2(F * G, s=shape)[th - 1:self.H, tw - 1:self.W]
        n = th * tw
        sd = np.sqrt(np.maximum(_box_sum(self.c2, th, tw) / n - (_box_sum(self.c, th, tw) / n) ** 2, 1e-6))
        r = corr / (n * sd)
        y, x = np.unravel_index(np.argmax(r), r.shape)
        return float(r[y, x]), (int(x), int(y))


def ncc(target, tpl):
    """FFT 相關係數；回傳最大值與左上角座標"""
    return NCCMatcher(target).match(tpl)


def _fft_pow2(n):
    return 1 << (n - 1).bit_length()


def clamp_box(x, y, w, h, bw, bh):
    """將貼回位置夾限在底圖範圍內，避免 crop 超界補出黑邊拉偏色調"""
    w = min(w, bw)
    h = min(h, bh)
    x = max(0, min(int(x), bw - w))
    y = max(0, min(int(y), bh - h))
    return x, y, w, h


def paste_region(bg, ref, box):
    rw, rh = ref.size
    crop = ref.crop((int(box[0] * rw), int(box[1] * rh), int(box[2] * rw), int(box[3] * rh)))
    crop_gray = crop.convert("L")

    k = 4
    T = gray(bg, k)
    matcher = NCCMatcher(T, fft_shape=(_fft_pow2(T.shape[0] * 2), _fft_pow2(T.shape[1] * 2)))
    best = (-1.0, None, None)
    for s in np.linspace(0.3, 1.6, 66):  # 原照放到底圖的倍率
        w, h = int(crop.width * s), int(crop.height * s)
        if w // k < 8 or h // k < 1 or w > bg.width or h > bg.height:
            continue
        score, (x, y) = matcher.match(gray_size(crop_gray, w // k, h // k))
        if score > best[0]:
            best = (score, s, (x * k, y * k))
    if best[1] is None:
        raise ValueError("找不到符合底圖尺寸的縮放倍率")
    score, s, (x, y) = best

    # 細調：原尺寸附近小範圍
    k2 = 2
    T2 = gray(bg, k2)
    matcher2 = NCCMatcher(T2, fft_shape=(_fft_pow2(T2.shape[0] * 2), _fft_pow2(T2.shape[1] * 2)))
    for s2 in np.linspace(s * 0.97, s * 1.03, 13):
        w, h = int(crop.width * s2), int(crop.height * s2)
        if w // k2 < 1 or h // k2 < 1 or w > bg.width or h > bg.height:
            continue
        sc, (x2, y2) = matcher2.match(gray_size(crop_gray, w // k2, h // k2))
        if sc > score:
            score, s, (x, y) = sc, s2, (x2 * k2, y2 * k2)

    w, h = int(crop.width * s), int(crop.height * s)
    x, y, w, h = clamp_box(x, y, w, h, bg.width, bg.height)
    patch = crop.resize((w, h), Image.LANCZOS)
    # 色調對齊：貼回區與底圖同位置的平均、標準差
    under = np.asarray(bg.crop((x, y, x + w, y + h)), np.float32)
    p = np.asarray(patch, np.float32)
    p = (p - p.mean((0, 1))) / (p.std((0, 1)) + 1e-6) * under.std((0, 1)) + under.mean((0, 1))
    patch = Image.fromarray(np.clip(p, 0, 255).astype(np.uint8))
    feather = max(8, min(w, h) // 10)
    mask = Image.new("L", (w, h), 0)
    mask.paste(255, (feather, feather, max(feather + 1, w - feather), max(feather + 1, h - feather)))
    mask = mask.filter(ImageFilter.GaussianBlur(feather / 2))
    out = bg.copy()
    out.paste(patch, (x, y), mask)
    return out, (score, s, x, y, w, h)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2:
        raise SystemExit("用法：paste_back.py <底圖id> x0,y0,x1,y1 [來源圖]")
    bid, box = args[0], [float(v) for v in args[1].split(",")]
    no = bid.split("-")[0]
    bgp = HERE / "bg" / f"{bid}.png"
    bg = Image.open(bgp).convert("RGB")
    ref = Image.open(args[2] if len(args) > 2 else HERE / "參考" / f"{no}.jpg").convert("RGB")
    try:
        out, (score, s, x, y, w, h) = paste_region(bg, ref, box)
    except ValueError as e:
        raise SystemExit(f"{bid}：{e}") from e
    out.save(bgp)
    print(f"{bid} 相關 {score:.3f} 倍率 {s:.3f} 位置 {x},{y} 尺寸 {w}x{h}")


if __name__ == "__main__":
    main()
