# 用法：python3 樣張/listing_cut.py [產品名...]
# 蝦皮商品主圖用的去背：保留官方棚拍的原影，輸出到 樣張/商品主圖/cut/trim/<產品名>.png
#   ① Vision 原始遮罩 樣張/商品主圖/cut/raw/<產品名>.png（缺少才跑 cutout.swift）
#   ② 以遮罩外的底色擬合二次曲面，整張除以底色、乘上 PAPER，各張棚拍的灰底統一成同一底色
#   ③ 產品本體不透明；遮罩外與遮罩內貼地的中性暗部當影子，存成黑色＋透明度，疊在任何淺底上都等同 multiply
#   CLEAN 內的產品是彩色布景照，只留本體並校正白平衡，影子由版型另畫
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from common import HERE, ROOT

OUT = HERE / "商品主圖" / "cut"
SRC = ROOT / "品牌資料" / "官方產品照"
PAPER = np.array([244, 244, 243], dtype=np.float32) / 255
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

def clean_cut(stem):
    """彩色布景：先拉掉低飽和區（白盒、管身）的布景反光偏紅紫；再以盒面取樣對齊官方盒面色，
    低飽和區逐色版校正，印刷彩字只調亮度，不改色"""
    im = Image.open(OUT / "raw" / f"{stem}.png").convert("RGBA")
    rgb = np.asarray(im.convert("RGB"), dtype=np.float32) / 255
    cast = (rgb[..., 0] + rgb[..., 2]) / 2 - rgb[..., 1]
    rgb[..., 1] += np.clip((25 / 255 - cast) / (10 / 255), 0, 1) * np.clip(cast - 2.5 / 255, 0, None)
    (x0, y0, x1, y1), target = CLEAN[stem]
    face = np.median(rgb[y0:y1, x0:x1].reshape(-1, 3), axis=0)
    want = np.array(target, dtype=np.float32) * PAPER
    gray = (rgb.max(-1) - rgb.min(-1) < .12)[..., None] * np.clip((.12 - (rgb.max(-1) - rgb.min(-1))) / .06, 0, 1)[..., None]
    rgb = np.clip(rgb * (gray * want / face + (1 - gray) * want.mean() / face.mean()), 0, 1)
    a = np.asarray(im.getchannel("A").filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(.8)), dtype=np.float32) / 255
    return rgba(rgb, a)

def rgba(rgb, a):
    out = Image.fromarray((np.dstack([rgb, a]) * 255 + .5).astype(np.uint8), "RGBA")
    return out.crop(out.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox())

def paper_bg():
    """底圖：上淺下深的淡灰，接近蝦皮棚拍主圖；版型 bg 填 paper"""
    t = np.linspace(0, 1, 1000, dtype=np.float32)[:, None, None]
    img = (np.array([248, 248, 247]) * (1 - t) + np.array([239, 239, 238]) * t) * np.ones((1, 1000, 1))
    (OUT.parent / "bg").mkdir(parents=True, exist_ok=True)
    Image.fromarray(img.astype(np.uint8)).save(OUT.parent / "bg" / "paper.png")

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
