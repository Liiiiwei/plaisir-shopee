# 用法：python3 樣張/cutout.py [--force] [產品名...]
# 去背兩段：① 原始遮罩 v2/cut/<產品>.png：macOS 用 Vision（cutout.swift），其他系統用 BiRefNet
#           ② 依產品修正 → v2/cut/trim/（去背成品，高 900）與 v2/cut/shadow/（硬影）
#           ③ 情境版用的衍生檔 → v3/cut/glass、solid（50ml 瓶玻璃與瓶身分層）、v3/cut/trim/擴香.png
#             v3 之後的每一版都共用 v2/cut 與 v3/cut，不必每版重做
# 產品名＝來源照檔名（不含副檔名）：先找 品牌資料/官方產品照/<名>.jpg 或 .png，再找 樣張/參考圖/<名>.png
# 新產品：把來源照放進上述資料夾後執行 python3 樣張/cutout.py <名>
# 只在輸入內容變了才重做（比對 v2/cut/inputs.json 記下的雜湊，不看檔案時間，剛 clone 也判斷得準）；
# 改了本檔的座標或參數，加 --force 重做第②③段（原始遮罩只跟來源照有關，不會重跑）
# 指定遮罩引擎：環境變數 CUTOUT_BACKEND=vision 或 birefnet
# BiRefNet 不會把瓶影、桌面影當成主體，透明玻璃也較完整，適合沒有實測座標的新產品；
#   CPU 每張約 25 秒、需約 8 GB 記憶體；需 pip install onnxruntime，模型（約 970 MB）放在 .context/models/birefnet.onnx 或以 BIREFNET_MODEL 指定：
#   https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-epoch_244.onnx
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from common import HERE, ROOT

V2, V3 = HERE / "v2", HERE / "v3"
CUT = V2 / "cut"
TRIM_H = 900


class Ledger:
    """記錄每個產物當時輸入檔的內容雜湊，內容沒變就不重做。記錄檔進版控"""
    path = CUT / "inputs.json"

    def __init__(self, cache=False):
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.dirty = False
        self._cache = {} if cache else None

    @staticmethod
    def fingerprint(inputs):
        return "+".join(hashlib.sha1(Path(f).read_bytes()).hexdigest()[:16] for f in inputs)

    def file_hash(self, path):
        p = Path(path)
        if self._cache is not None:
            key = p.resolve()
            if key not in self._cache:
                self._cache[key] = hashlib.sha1(p.read_bytes()).hexdigest()
            return self._cache[key]
        return hashlib.sha1(p.read_bytes()).hexdigest()

    def invalidate(self, *paths):
        if self._cache is None:
            return
        for path in paths:
            self._cache.pop(Path(path).resolve(), None)

    def _fingerprint(self, inputs):
        if self._cache is None:
            return self.fingerprint(inputs)
        return "+".join(self.file_hash(f)[:16] for f in inputs)

    def fresh(self, key, targets, inputs):
        if not all(Path(t).exists() for t in targets):
            return False
        fp = self._fingerprint(inputs)
        if key not in self.data:  # 記錄檔出現前就有的產物：直接登記為最新
            self.data[key] = fp
            self.dirty = True
        return self.data[key] == fp

    def record(self, key, inputs):
        fp = self._fingerprint(inputs)
        if self.data.get(key) != fp:
            self.data[key] = fp
            self.dirty = True

    def save(self, force=False):
        if not force and not self.dirty and self.path.exists():
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(dict(sorted(self.data.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.dirty = False

def source_of(stem):
    for p in (ROOT / "品牌資料" / "官方產品照" / f"{stem}.jpg", ROOT / "品牌資料" / "官方產品照" / f"{stem}.png", HERE / "參考圖" / f"{stem}.png"):
        if p.exists():
            return p
    raise FileNotFoundError(f"找不到 {stem} 的來源照（品牌資料/官方產品照/{stem}.jpg 或 樣張/參考圖/{stem}.png）")

SHADOW_PAD = 420

# 官方照實測座標（body 左上右下、cap 左上右下）；Vision 會把瓶影當主體，50ml 瓶改用幾何遮罩
BOTTLES = {
    "8am-淡香精50ml": ((686, 664, 1386, 1571), (834, 251, 1222, 680)),
    "3pm-淡香精50ml": ((692, 660, 1368, 1560), (838, 267, 1216, 680)),
    "5pm-淡香精50ml": ((674, 686, 1359, 1596), (832, 278, 1214, 700)),
    "midnight-淡香精50ml": ((692, 666, 1375, 1571), (847, 252, 1222, 680)),
}
CAP_ARC = 22
DIFFUSER_NECK_Y = 1172
# 線香座：Vision 會連座下的影子一起切，用底座輪廓裁掉
BURNER = dict(cx=1145, cy=1390, rx=125, ry=72, side=32, box=(990, 1350, 1290, 1520))

# 首爾系列玻璃底部透光，Vision 會切掉瓶底，瓶身補幾何遮罩
SEOUL_BODY = (770, 952, 1246, 1623)

def bottle_alpha(size, body, cap):
    scale = 4
    m = Image.new("L", (size[0] * scale, size[1] * scale), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([v * scale for v in body], radius=26 * scale, fill=255)
    x0, y0, x1, y1 = (v * scale for v in cap)
    arc = CAP_ARC * scale
    d.rectangle([x0, y0 + arc, x1, y1], fill=255)
    d.ellipse([x0, y0, x1, y0 + arc * 2], fill=255)
    return m.resize(size, Image.LANCZOS)

def tighten(alpha):
    """Vision 邊緣帶淺底色，內縮一圈去白邊"""
    return alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))

def trim_burner(alpha):
    b = BURNER
    hull = Image.new("L", alpha.size, 0)
    d = ImageDraw.Draw(hull)
    for dy in range(0, b["side"] + 1, 2):
        cy = b["cy"] + dy
        d.ellipse([b["cx"] - b["rx"], cy - b["ry"], b["cx"] + b["rx"], cy + b["ry"]], fill=255)
    clipped = ImageChops.darker(alpha, hull)
    alpha.paste(clipped.crop(b["box"]), b["box"][:2])
    return alpha

def clean_diffuser(im):
    """蘆葦桿是暖色、底是中性灰，依冷暖差挖掉桿間底色；瓶身邊緣內縮並補銳利度"""
    rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    alpha = np.asarray(im.getchannel("A").filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32)
    reeds = np.asarray(im.getchannel("A"), dtype=np.float32) * np.clip((rgb[..., 0] - rgb[..., 2] - 12) / 16, 0, 1)
    reeds = np.asarray(Image.fromarray(reeds.astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32)
    top = DIFFUSER_NECK_Y
    alpha[:top] = reeds[:top]
    im = im.filter(ImageFilter.UnsharpMask(radius=3, percent=70, threshold=2))
    im.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return im

def glass_alpha(src, body):
    """透明玻璃區依與底色的差距給透明度，讓背景透得過去"""
    rgb = np.asarray(src.convert("RGB"), dtype=np.float32)
    paper = np.median(rgb[:60, :60].reshape(-1, 3), axis=0)
    dist = np.abs(rgb - paper).max(axis=2)
    a = np.clip(dist / 16, 0.5, 1) * 255
    return ImageChops.darker(Image.fromarray(a.astype(np.uint8)), body)

def extrude_shadow(alpha):
    """沿光線方向（往左下）拉長輪廓，越遠越淡，平拍俯視的硬影"""
    a = np.asarray(alpha, dtype=np.float32) / 255
    h, w = a.shape
    out = np.zeros((h + SHADOW_PAD, w + SHADOW_PAD), dtype=np.float32)
    length = int(h * 0.34)
    for i in range(0, length, 3):
        t = i / length
        dx, dy = int(SHADOW_PAD - i * 0.78), int(i * 0.62)
        if dx < 0 or dy + h > out.shape[0]:
            break
        region = out[dy:dy + h, dx:dx + w]
        np.maximum(region, a * (1 - t) ** 1.4, out=region)
    img = Image.fromarray((out * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))
    black = Image.new("RGBA", img.size, (30, 28, 28, 0))
    black.putalpha(img)
    return black

BIREFNET = Path(os.environ.get("BIREFNET_MODEL", ROOT / ".context" / "models" / "birefnet.onnx"))

def backend():
    choice = os.environ.get("CUTOUT_BACKEND")
    if choice:
        return choice
    return "vision" if platform.system() == "Darwin" and shutil.which("swift") else "birefnet"

def birefnet_mask(src, dst):
    """BiRefNet 1024×1024 推論，輸出與 Vision 相同格式：原照 RGB＋遮罩 alpha"""
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.enable_cpu_mem_arena = False  # 峰值記憶體約 9 GB → 7.8 GB，結果相同
    sess = ort.InferenceSession(str(BIREFNET), opts, providers=["CPUExecutionProvider"])
    img = Image.open(src).convert("RGB")
    x = np.asarray(img.resize((1024, 1024), Image.LANCZOS), dtype=np.float32) / 255
    x = ((x - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)).transpose(2, 0, 1)[None].astype(np.float32)
    y = 1 / (1 + np.exp(-sess.run(None, {sess.get_inputs()[0].name: x})[0][0, 0]))
    y = (y - y.min()) / max(y.max() - y.min(), 1e-6)
    out = img.convert("RGBA")
    out.putalpha(Image.fromarray((y * 255).astype(np.uint8)).resize(img.size, Image.LANCZOS))
    out.save(dst)

def needs_raw(stem):
    """50ml 瓶整個改用幾何遮罩，不需要 Vision 結果"""
    return stem not in BOTTLES

def make_raw(stems, led):
    """缺少或過期的原始遮罩交給 Vision；內容相同的來源照只算一次（三款擴香官方照是同一張）"""
    todo = [s for s in stems if needs_raw(s) and not led.fresh(f"raw:{s}", [CUT / f"{s}.png"], [source_of(s)])]
    if not todo:
        return
    groups = {}
    for s in todo:
        groups.setdefault(led.file_hash(source_of(s)), []).append(s)
    engine = backend()
    print(f"原始遮罩（{engine}）：" + "、".join(todo), flush=True)
    tmps = {g[0]: CUT / f".tmp-{g[0]}.png" for g in groups.values()}
    for tmp in tmps.values():
        tmp.unlink(missing_ok=True)
    succeeded = set()
    if engine == "vision":
        pairs = [str(a) for g in groups.values() for a in (source_of(g[0]), tmps[g[0]])]
        failed = subprocess.run(["swift", str(HERE / "cutout.swift"), *pairs]).returncode != 0
        for g in groups.values():
            if tmps[g[0]].exists():
                succeeded.add(g[0])
    elif engine == "birefnet":
        if not BIREFNET.exists():
            raise SystemExit(f"以下產品需要原始遮罩：{'、'.join(todo)}\n找不到 BiRefNet 模型 {BIREFNET}，下載網址見 cutout.py 開頭；macOS 可改用 Vision")
        failed = False
        for g in groups.values():
            # 每張開獨立程序跑，模型推論完就釋放記憶體
            tmp = tmps[g[0]]
            p = subprocess.run([sys.executable, __file__, "--birefnet-one", str(source_of(g[0])), str(tmp)])
            if p.returncode == 0 and tmp.exists():
                succeeded.add(g[0])
            else:
                tmp.unlink(missing_ok=True)
                failed = True
    else:
        raise SystemExit(f"不認得的 CUTOUT_BACKEND：{engine}（可用 vision、birefnet）")
    for g in groups.values():
        lead = g[0]
        tmp = tmps[lead]
        if lead in succeeded and tmp.exists():
            dst = CUT / f"{lead}.png"
            os.replace(tmp, dst)
            led.invalidate(dst)
            for s in g[1:]:
                sibling = CUT / f"{s}.png"
                shutil.copy(dst, sibling)
                led.invalidate(sibling)
            for s in g:
                led.record(f"raw:{s}", [source_of(s)])
        else:
            tmp.unlink(missing_ok=True)
            failed = True
    if failed:
        raise SystemExit("原始遮罩有失敗項目，見上方訊息")

def refine(stem):
    """依產品類型修正原始遮罩，輸出 trim 與 shadow"""
    src = source_of(stem)
    if stem in BOTTLES:
        im = Image.open(src).convert("RGBA")
        im.putalpha(bottle_alpha(im.size, *BOTTLES[stem]))
    else:
        im = Image.open(CUT / f"{stem}.png").convert("RGBA")
        if stem.startswith("seoul-") and "香精30ml" in stem:
            photo = Image.open(src).convert("RGBA")
            body = Image.new("L", photo.size, 0)
            ImageDraw.Draw(body).rounded_rectangle(SEOUL_BODY, radius=24, fill=255)
            photo.putalpha(ImageChops.lighter(tighten(im.getchannel("A")), glass_alpha(photo, body)))
            im = photo
        elif "擴香" in stem:
            im = clean_diffuser(im)
        else:
            a = tighten(im.getchannel("A"))
            im.putalpha(trim_burner(a) if "線香" in stem else a)
    im = im.crop(im.getchannel("A").getbbox())
    if im.height > TRIM_H:
        im = im.resize((round(im.width * TRIM_H / im.height), TRIM_H), Image.LANCZOS)
    im.save(CUT / "trim" / f"{stem}.png")
    extrude_shadow(im.getchannel("A")).save(CUT / "shadow" / f"{stem}.png")

# 瓶身標籤在去背圖（高 900）的實測範圍：左、上、右、下
LABELS = {
    "8am-淡香精50ml": (53, 330, 406, 832),
    "3pm-淡香精50ml": (59, 330, 413, 832),
    "5pm-淡香精50ml": (56, 330, 413, 832),
    "midnight-淡香精50ml": (52, 330, 412, 830),
}
def split_bottle(src, stem, out_cut_dir):
    """將單一 50ml 瓶去背圖拆成 glass（multiply 玻璃）與 solid（不透明瓶蓋與標籤）"""
    body, cap = BOTTLES[stem]
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    cap_bottom = round((cap[3] - cap[1]) / (body[3] - cap[1]) * h)
    left, top, right, bottom = LABELS[stem]
    s = 4
    mask = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(mask)
    d.rectangle([0, 0, w * s, cap_bottom * s], fill=255)
    d.ellipse([left * s, top * s, right * s, (top + right - left) * s], fill=255)
    d.rounded_rectangle([left * s, (top + (right - left) // 2) * s, right * s, bottom * s], radius=18 * s, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    rgba = np.asarray(im, dtype=np.float32)
    paper = 236.0
    glass = rgba.copy()
    glass[..., :3] = np.clip(rgba[..., :3] / paper * 255, 0, 255)
    for sub in ("glass", "solid"):
        (out_cut_dir / sub).mkdir(parents=True, exist_ok=True)
    Image.fromarray(glass.astype(np.uint8)).save(out_cut_dir / "glass" / f"{stem}.png")
    solid = im.copy()
    solid.putalpha(Image.fromarray(np.minimum(np.asarray(im.getchannel("A")), np.asarray(mask))))
    solid.save(out_cut_dir / "solid" / f"{stem}.png")


def split_bottles(led, force=False, stems=None):
    """玻璃除以官方照底色後以 multiply 疊上場景，瓶蓋與標籤維持不透明"""
    targets = [s for s in BOTTLES if stems is None or s in stems]
    if not targets:
        return
    for stem in targets:
        src = V2 / "cut" / "trim" / f"{stem}.png"
        if not force and led.fresh(f"glass:{stem}", [V3 / "cut" / sub / f"{stem}.png" for sub in ("glass", "solid")], [src]):
            continue
        split_bottle(src, stem, V3 / "cut")
        led.record(f"glass:{stem}", [src])


def compose_diffuser(body_raw, old_trim, target):
    """V2 擴香瓶身帶官方照的硬影與頸部缺口：改用高解析瓶身，瓶蓋以上換成原圖的蘆葦桿"""
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = Image.open(body_raw).convert("RGBA")
    raw = raw.crop(raw.getchannel("A").getbbox())
    px = np.asarray(raw, dtype=np.float32)
    center = px[:, raw.width // 2 - 40:raw.width // 2 + 40]
    warm = (center[..., 0] - center[..., 2]).mean(axis=1) > 10
    rim = int(np.argmax(warm & (center[..., 3].mean(axis=1) > 200)))
    body = raw.crop((0, rim, raw.width, raw.height))
    body = body.resize((540, round(body.height * 540 / body.width)), Image.LANCZOS)
    old = Image.open(old_trim).convert("RGBA")
    widths = (np.asarray(old.getchannel("A")) > 128).sum(axis=1)
    old_rim = int(np.argmax(widths > 70))
    reeds = old.crop((0, 0, old.width, old_rim + 3))
    scale = 540 / old.width
    reeds = reeds.resize((540, round(reeds.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGBA", (540, reeds.height + body.height - 8), (0, 0, 0, 0))
    canvas.alpha_composite(reeds, (0, 0))
    canvas.alpha_composite(body, (0, reeds.height - 8))
    canvas.save(target)


def build_diffuser(led, force=False):
    target = V3 / "cut" / "trim" / "擴香.png"
    sources = (V3 / "cut" / "diffuser" / "body-raw.png", V2 / "cut" / "trim" / "white-dawn-擴香.png")
    if not force and led.fresh("diffuser", [target], sources):
        return
    compose_diffuser(sources[0], sources[1], target)
    led.record("diffuser", sources)


_sizes = {}
def cut_size(path):
    """同一張去背圖會在多張橫幅重複出現，尺寸只讀一次"""
    if path not in _sizes:
        with Image.open(path) as im:
            _sizes[path] = im.size
    return _sizes[path]


def all_stems():
    """已有原始遮罩或去背成品的產品，加上 50ml 瓶"""
    return sorted({f.stem for f in CUT.glob("*.png")} | {f.stem for f in (CUT / "trim").glob("*.png")} | set(BOTTLES))


def prepare_cuts(stems=None, force=False):
    full = stems is None
    if full:
        raw_stems = all_stems()
        want_diffuser = True
        bottle_stems = None
    else:
        req = list(dict.fromkeys(stems))
        if not req:
            return []
        want_diffuser = "擴香" in req or "white-dawn-擴香" in req
        raw_stems = [s for s in req if s != "擴香"]
        if want_diffuser and "white-dawn-擴香" not in raw_stems:
            raw_stems.append("white-dawn-擴香")
        bottle_stems = [s for s in raw_stems if s in BOTTLES]
    (CUT / "trim").mkdir(parents=True, exist_ok=True)
    (CUT / "shadow").mkdir(exist_ok=True)
    led = Ledger(cache=True)
    done = []
    try:
        make_raw(raw_stems, led)
        for s in raw_stems:
            inputs = [source_of(s)] + ([CUT / f"{s}.png"] if needs_raw(s) else [])
            if force or not led.fresh(f"cut:{s}", [CUT / d / f"{s}.png" for d in ("trim", "shadow")], inputs):
                refine(s)
                led.invalidate(CUT / "trim" / f"{s}.png", CUT / "shadow" / f"{s}.png")
                led.record(f"cut:{s}", inputs)
                done.append(s)
        if bottle_stems is None or bottle_stems:
            split_bottles(led, force, bottle_stems)
        if want_diffuser:
            build_diffuser(led, force)
    finally:
        led.save()
    return done

if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--birefnet-one"]:
        birefnet_mask(*args[1:3])
        sys.exit(0)
    force = "--force" in args
    stems = [a for a in args if a != "--force"]
    done = prepare_cuts(stems or None, force)
    print("已更新：" + "、".join(done) if done else "全部是最新的")
