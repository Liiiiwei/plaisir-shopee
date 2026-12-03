# 用法：python3 樣張/listing_cut.py [產品名...]
# 蝦皮商品主圖用的去背：保留官方棚拍的原影，輸出到 樣張/商品主圖/cut/trim/<產品名>.png
#   ① Vision 原始遮罩 樣張/商品主圖/cut/raw/<產品名>.png（缺少才跑 cutout.swift）
#   ② 以遮罩外的底色擬合二次曲面，整張除以底色、乘上 PAPER，各張棚拍的灰底統一成純白
#   ③ 產品本體不透明；遮罩外與遮罩內貼地的中性暗部當影子，存成黑色＋透明度，疊在任何淺底上都等同 multiply
#   CLEAN 內的產品是彩色布景照，只留本體並校正白平衡，影子由版型另畫
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from common import HERE, ROOT

OUT = HERE / "商品主圖" / "cut"
SRC = ROOT / "品牌資料" / "官方產品照"
PAPER = np.array([255, 255, 255], dtype=np.float32) / 255
# 彩色布景：外盒正面取樣框（原照座標）、官方淺灰底單盒照（B-*-外盒-02）的盒面色相對底色的比例
CLEAN = {
    "5pm-護手霜50ml-外盒": ((380, 1300, 520, 1450), (0.962, 0.957, 0.974)),
    "midnight-護手霜50ml-外盒": ((430, 1300, 600, 1450), (0.936, 0.936, 0.949)),
}
# 會疊在其他產品上的正俯拍禮盒：本體直接取盒子矩形（原照座標），白色盒緣不會被當成影子而透出後方產品
RECTS = {"5pm-潔淨潤膚禮盒-開盒": (366, 338, 1634, 1666)}
# 從原照裁出單一產品：輸出名 → (來源產品名, 原照裁切框)；12ml 外盒照左半是外盒、右半是瓶身托盤
CROPS = {f"{k}-淡香精12ml-盒": (f"{k}-淡香精12ml-外盒", (0, 0, 960, 1999)) for k in ("3pm", "8am", "midnight", "5pm")}
STEMS = [*CROPS, *(f"{k}-淡香精12ml-瓶身" for k in ("3pm", "8am", "midnight", "5pm")),
         *CLEAN, "5pm-潔淨潤膚禮盒-外盒", "5pm-潔淨潤膚禮盒-開盒", "5pm-隨身香氛護手禮盒-外盒", "5pm-隨身香氛護手禮盒-開盒"]

def raw_masks(stems):
    stems = {CROPS[s][0] if s in CROPS else s for s in stems}
    todo = [s for s in stems if not (OUT / "raw" / f"{s}.png").exists()]
    if todo:
        (OUT / "raw").mkdir(parents=True, exist_ok=True)
        pairs = [str(p) for s in todo for p in (SRC / f"{s}.jpg", OUT / "raw" / f"{s}.png")]
        subprocess.run(["swift", str(HERE / "cutout.swift"), *pairs], check=True)

def fit_background(rgb, mask):
    """遮罩外擴 60px 以外的像素當底色，逐色版擬合二次曲面"""
    far = np.asarray(Image.fromarray(mask).resize((mask.shape[1] // 4, mask.shape[0] // 4)).filter(ImageFilter.MaxFilter(31)))
    ys, xs = np.nonzero(far < 16)
    h, w = mask.shape
    pick = np.random.default_rng(0).choice(len(ys), min(len(ys), 20000), replace=False)
    ys, xs = ys[pick] * 4, xs[pick] * 4
    def basis(x, y):
        x, y = x / w - .5, y / h - .5
        return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1)
    coef = np.linalg.lstsq(basis(xs.astype(np.float32), ys.astype(np.float32)), rgb[ys, xs], rcond=None)[0]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return basis(xx, yy) @ coef

def fill_holes(mask):
    """把被本體包住的區域（黑色內襯、瓶蓋）補回本體：從邊框倒灌底色，灌不到的就是洞"""
    m = Image.fromarray(np.pad(mask, 1).astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(m, (0, 0), 128)
    return (np.asarray(m)[1:-1, 1:-1] != 128)

def shadow_cut(stem):
    name, box = CROPS.get(stem, (stem, None))
    src, vision = Image.open(SRC / f"{name}.jpg").convert("RGB"), Image.open(OUT / "raw" / f"{name}.png").getchannel("A")
    if box:
        src, vision = src.crop(box), vision.crop(box)
    src, vision = np.asarray(src, dtype=np.float32) / 255, np.asarray(vision)
    lev = src / np.maximum(fit_background(src, vision), 1e-3)
    lum = lev @ np.array([.299, .587, .114], dtype=np.float32)
    neutral = (lev.max(-1) - lev.min(-1)) < .05
    if stem in RECTS:
        x0, y0, x1, y1 = RECTS[stem]
        core = np.zeros(vision.shape, bool)
        core[y0:y1, x0:x1] = True
    else:
        core = fill_holes((vision > 128) & ~(neutral & (lum < .985)))
    core_a = np.asarray(Image.fromarray(core.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1)), dtype=np.float32) / 255
    shade = np.clip((1 - lum - .012) / .988, 0, 1)
    shade[lum > 1] = 0
    a = core_a + (1 - core_a) * shade
    rgb = np.clip(lev * PAPER, 0, 1) * (core_a / np.maximum(a, 1e-3))[..., None]
    return rgba(rgb, a)

def box_sum(a, k):
    """方框總和（積分圖，邊界補零），a 為 H×W×C"""
    r = k // 2
    c = np.pad(a, ((r + 1, r), (r + 1, r), (0, 0))).cumsum(0).cumsum(1)
    return c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]


def box_mean(a, k):
    """方框平均（積分圖，邊界補零後以覆蓋面積校正），a 為 H×W×C"""
    area = box_sum(np.ones((a.shape[0], a.shape[1], 1), dtype=np.float32), k)
    return box_sum(a, k) / area

def local_bg(src, hole):
    """把產品（含外擴）挖掉，用附近的背景像素加權平均補出每個像素的背景色；半徑由小到大，附近沒背景才用大的"""
    h, w = hole.shape
    f = 4
    s = np.asarray(Image.fromarray((src * 255).astype(np.uint8)).resize((w // f, h // f), Image.BOX), dtype=np.float32) / 255
    ok = (~np.asarray(Image.fromarray(hole.astype(np.uint8) * 255).resize((w // f, h // f), Image.BOX)).astype(bool))[..., None].astype(np.float32)
    out, done = np.zeros_like(s), np.zeros(ok.shape, bool)
    for k in (9, 25, 61, 151):
        den = box_mean(ok, k)
        val = box_mean(s * ok, k) / np.maximum(den, 1e-6)
        use = (den > .12 * 1.0) & ~done
        out[np.broadcast_to(use, out.shape)] = val[np.broadcast_to(use, out.shape)]
        done |= use
    big = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(big, dtype=np.float32) / 255

def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)

def refine_alpha(src, vision):
    """Vision 遮罩邊緣是階梯狀；邊緣 ±10px 內改用「比附近背景亮多少」重算，黑色瓶蓋這類比背景暗的本體另外保留，
    並回傳背景色供扣掉邊緣混入的背景"""
    m = vision > 128
    hole = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(31))) > 128
    bg = local_bg(src, hole)
    outer = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(21))) > 128
    inner = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(21))) > 128
    band = outer & ~inner
    def soft(x):
        return np.asarray(Image.fromarray((x * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255

    s, b = soft(src), soft(bg)

    def sat(x):
        return x.max(-1) - x.min(-1)
    light = smooth(s.min(-1) - b.min(-1), .02, .07)
    gray = smooth(sat(b) - sat(s), .05, .10)
    lum = src @ np.array([.299, .587, .114], dtype=np.float32)
    dark = smooth(.28 - lum, 0, .08) * m
    a = np.where(band, np.maximum.reduce([light, gray, dark]), m.astype(np.float32))
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), dtype=np.float32) / 255
    a = smooth(a, .4, .6)
    img = Image.fromarray((a > .5).astype(np.uint8) * 255)
    keep = np.asarray(img.filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MaxFilter(9))) > 128
    return (a * keep).astype(np.float32), bg

def extend_inward(rgb, a):
    """邊緣半透明像素混著背景色（棕、粉細邊）；改用往內 6–12px 的本體色往外填，邊緣只剩本體色"""
    h, w = a.shape
    f = 2
    core = (np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))) > 250)
    small = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((w // f, h // f), Image.BOX), dtype=np.float32) / 255
    wt = np.asarray(Image.fromarray(core.astype(np.uint8) * 255).resize((w // f, h // f), Image.BOX), dtype=np.float32)[..., None] / 255
    out = np.zeros_like(small)
    done = np.zeros(wt.shape, bool)
    for k in (9, 21, 45):
        den = box_mean(wt, k)
        val = box_mean(small * wt, k) / np.maximum(den, 1e-6)
        use = (den > .1) & ~done
        out = np.where(use, val, out)
        done |= use
    big = np.asarray(Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), dtype=np.float32) / 255
    k = core[..., None]
    return np.where(k, rgb, big)

def clean_cut(stem):
    """彩色布景：邊緣重算並扣掉背景色；再拉掉低飽和區（白盒、管身）的布景反光偏紅紫；以盒面取樣對齊官方盒面色，
    低飽和區逐色版校正，印刷彩字只調亮度，不改色"""
    rgb = np.asarray(Image.open(SRC / f"{stem}.jpg").convert("RGB"), dtype=np.float32) / 255
    a, bg = refine_alpha(rgb, np.asarray(Image.open(OUT / "raw" / f"{stem}.png").getchannel("A")))
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.7)), dtype=np.float32) / 255
    rgb = extend_inward(rgb, a)
    cast = (rgb[..., 0] + rgb[..., 2]) / 2 - rgb[..., 1]
    rgb[..., 1] += np.clip((25 / 255 - cast) / (10 / 255), 0, 1) * np.clip(cast - 2.5 / 255, 0, None)
    (x0, y0, x1, y1), target = CLEAN[stem]
    face = np.median(rgb[y0:y1, x0:x1].reshape(-1, 3), axis=0)
    want = np.array(target, dtype=np.float32) * PAPER
    gray = (rgb.max(-1) - rgb.min(-1) < .12)[..., None] * np.clip((.12 - (rgb.max(-1) - rgb.min(-1))) / .06, 0, 1)[..., None]
    rgb = np.clip(rgb * (gray * want / face + (1 - gray) * want.mean() / face.mean()), 0, 1)
    return rgba(rgb, a)

def rgba(rgb, a):
    out = Image.fromarray((np.dstack([rgb, a]) * 255 + .5).astype(np.uint8), "RGBA")
    return out.crop(out.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox())

def paper_bg():
    """底圖：純白（蝦皮商品主圖底色）；版型 bg 填 paper"""
    (OUT.parent / "bg").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1000, 1000), (255, 255, 255)).save(OUT.parent / "bg" / "paper.png")

def main():
    stems = sys.argv[1:] or STEMS
    paper_bg()
    raw_masks(stems)
    (OUT / "trim").mkdir(parents=True, exist_ok=True)
    for s in stems:
        im = clean_cut(s) if s in CLEAN else shadow_cut(s)
        im.save(OUT / "trim" / f"{s}.png")
        print(s, im.size, flush=True)

if __name__ == "__main__":
    main()
