# 用法：/tmp/shopee-scripts/vc/bin/python 樣張/compose.py [檔名關鍵字...]
# 三層合成：v2/bg 無字底圖 → v2/cut 官方照去背與投影 → HTML 疊官方 Logo 與文字 → 輸出 PNG
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "樣張" / "v2"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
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
PHOTO_WHITE = 229
# 擴香瓶底的地面長影（起淡 x、全濃 x、影子所在起始 y），避免壓到隔壁瓶
FLOOR_FADE = (520, 800, 1650)
# 情境俯拍：抹除左側 x 以內的物件（只留盒子）、影子濃度，讓兩張光感一致
SCENE_TWEAK = {"white-dawn-線香-情境": (930, 1.0), "white-dawn-擴香-情境1": (0, 0.6)}
# 盒子很薄，官方照幾乎沒影子；補一道同方向的影子，對齊擴香瓶的光線
BOX_CAST = dict(dx=-120, dy=90, strength=0.28)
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

def prepare_cuts():
    trim, shadow = V2 / "cut" / "trim", V2 / "cut" / "shadow"
    trim.mkdir(exist_ok=True); shadow.mkdir(exist_ok=True)
    for f in sorted((V2 / "cut").glob("*.png")):
        if (trim / f.name).exists():
            continue
        im = Image.open(f).convert("RGBA")
        if f.stem in BOTTLES:
            src = Image.open(ROOT / "品牌資料" / "官方產品照" / f"{f.stem}.jpg").convert("RGBA")
            src.putalpha(bottle_alpha(src.size, *BOTTLES[f.stem]))
            im = src
        if f.stem.startswith("seoul-") and "香精30ml" in f.stem:
            src = Image.open(ROOT / "品牌資料" / "官方產品照" / f"{f.stem}.jpg").convert("RGBA")
            body = Image.new("L", src.size, 0)
            ImageDraw.Draw(body).rounded_rectangle(SEOUL_BODY, radius=24, fill=255)
            src.putalpha(ImageChops.lighter(tighten(im.getchannel("A")), glass_alpha(src, body)))
            im = src
        elif "擴香" in f.stem:
            im = clean_diffuser(im)
        elif f.stem not in BOTTLES:
            a = tighten(im.getchannel("A"))
            im.putalpha(trim_burner(a) if "線香" in f.stem else a)
        im = im.crop(im.getchannel("A").getbbox())
        if im.height > 900:
            im = im.resize((round(im.width * 900 / im.height), 900), Image.LANCZOS)
        im.save(trim / f.name)
        extrude_shadow(im.getchannel("A")).save(shadow / f.name)

def prepare_mono():
    target = V2 / "bg" / "s04-mono.png"
    if target.exists() or not (V2 / "bg" / "s04.png").exists():
        return
    g = np.asarray(Image.open(V2 / "bg" / "s04.png").convert("L"), dtype=np.float32) / 255
    g = np.clip((g - 0.12) / 0.78, 0, 1)[..., None] ** 0.75
    ink, paper = np.array([0x4E, 0x4A, 0x49], np.float32), np.array([0xF4, 0xF3, 0xF1], np.float32)
    Image.fromarray((ink + (paper - ink) * g).astype(np.uint8)).save(target)

def mul_photo(stem, scene=False):
    """保留官方照原本的棚拍影子：底色拉成白、產品不動，之後用 multiply 疊上去"""
    src = Image.open(ROOT / "品牌資料" / "官方產品照" / f"{stem}.jpg").convert("RGBA")
    cut = Image.open(V2 / "cut" / ("scene" if scene else "") / f"{stem}.png").convert("RGBA")
    if "擴香" in stem and not scene:
        src_cut = src.copy(); src_cut.putalpha(cut.getchannel("A"))
        alpha = clean_diffuser(src_cut).getchannel("A")
    elif "線香" in stem and not scene:
        alpha = trim_burner(tighten(cut.getchannel("A")))
    else:
        alpha = tighten(cut.getchannel("A"))
    bbox = alpha.point(lambda v: 255 if v > 128 else 0).getbbox()
    rgb = np.asarray(src.convert("RGB"), dtype=np.float32)
    lifted = np.clip((rgb - 0) * 255 / PHOTO_WHITE, 0, 255)
    a = (np.asarray(alpha, dtype=np.float32) / 255)[..., None]
    out = lifted * (1 - a) + rgb * a
    if "擴香" in stem and not scene:
        ramp = np.clip((np.arange(out.shape[1]) - FLOOR_FADE[0]) / (FLOOR_FADE[1] - FLOOR_FADE[0]), 0, 1)[None, :, None]
        out[FLOOR_FADE[2]:] = 255 - (255 - out[FLOOR_FADE[2]:]) * ramp
    if stem in SCENE_TWEAK:
        erase_x, shadow_gain = SCENE_TWEAK[stem]
        rest = (1 - a) * (255 - out)
        out = 255 - (a * (255 - out) + rest * shadow_gain)
        if erase_x:
            out[:, :erase_x] = 255
            full = np.asarray(alpha, dtype=np.uint8).copy(); full[:, :erase_x] = 0
            bbox = Image.fromarray(full).point(lambda v: 255 if v > 128 else 0).getbbox()
            cast = Image.fromarray(np.roll(full, (BOX_CAST["dy"], BOX_CAST["dx"]), axis=(0, 1))).filter(ImageFilter.GaussianBlur(14))
            shade = np.asarray(cast, dtype=np.float32)[..., None] / 255 * (1 - np.asarray(Image.fromarray(full), dtype=np.float32)[..., None] / 255)
            out = out * (1 - shade * BOX_CAST["strength"])
    x0, y0, x1, y1 = bbox
    m = 170
    crop = (0, 0, src.width, src.height) if scene else (max(0, x0 - m * 2), max(0, y0 - m), min(src.width, x1 + m), min(src.height, y1 + m))
    Image.fromarray(out.astype(np.uint8)).crop(crop).save(V2 / "cut" / "mul" / f"{stem}.png")
    return bbox, crop

MUL = {}

def prepare_mul():
    for stem in ["white-dawn-擴香", "midday-garden-擴香", "santal-dusk-擴香", "white-dawn-線香", "santal-dusk-線香", "lunar-rose-線香"]:
        MUL[stem] = mul_photo(stem)
    for stem in ["white-dawn-擴香-情境1", "white-dawn-線香-情境"]:
        MUL[stem] = mul_photo(stem, scene=True)

def photo(p):
    (x0, y0, x1, y1), (cx0, cy0, cx1, cy1) = MUL[p["cut"]]
    s = p["h"] / (y1 - y0)
    left = p["cx"] - ((x0 + x1) / 2 - cx0) * s
    top = p["bottom"] - (y1 - cy0) * s
    return f'<img class="abs mul" style="left:{left:.1f}px;top:{top:.1f}px;width:{(cx1 - cx0) * s:.1f}px" src="cut/mul/{p["cut"]}.png">'

def product(p):
    if p["cut"] in MUL:
        return photo(p)
    t = V2 / "cut" / "trim" / f"{p['cut']}.png"
    w, h = Image.open(t).size
    H = p["h"]; s = H / h; W = w * s
    left = p["cx"] - W / 2; top = p["bottom"] - H
    op = p.get("shadow", 0.34)
    if p.get("contact"):
        cw = W * 1.16
        return (f'<div class="abs mul" style="left:{p["cx"] - cw / 2:.1f}px;top:{p["bottom"] - 26}px;width:{cw:.1f}px;height:52px;border-radius:50%;background:rgba(30,28,28,{p["contact"]});filter:blur(14px)"></div>'
                f'<img class="abs" style="left:{left:.1f}px;top:{top:.1f}px;height:{H}px" src="cut/trim/{p["cut"]}.png">')
    return (f'<img class="abs mul" style="left:{left - SHADOW_PAD * s:.1f}px;top:{top:.1f}px;width:{(w + SHADOW_PAD) * s:.1f}px;opacity:{op}" src="cut/shadow/{p["cut"]}.png">'
            f'<img class="abs" style="left:{left:.1f}px;top:{top:.1f}px;height:{H}px" src="cut/trim/{p["cut"]}.png">')

def logo(h, white=False):
    return f'<img class="logo" style="height:{h}px" src="../../品牌資料/logo/SW19-logo-{"白" if white else "黑"}.svg">'

def page(b, body, ink="#232221", sub="#3A3836", paper="#F2F1EE"):
    w, h = b["size"]
    bg = f"""<img class="bg" style="{b.get('bg_style','')}" src="bg/{b['bg']}.png">""" if b.get("bg") else ""
    return f"""<!doctype html><meta charset="utf-8"><base href="../"><style>
@font-face{{font-family:Noto;src:url(../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}}
@font-face{{font-family:Mont;src:url(../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{paper};color:{ink};font-family:Mont,Noto,sans-serif;font-weight:500;letter-spacing:.02em}}
.abs{{position:absolute}}.mul{{mix-blend-mode:multiply}}.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.logo{{display:block}}.arch{{position:absolute;border:2.5px solid currentColor;border-radius:9999px 9999px 0 0}}
.copy{{position:absolute;display:flex;flex-direction:column;align-items:flex-start}}
.sub{{color:{sub}}}.hr{{height:3px;background:currentColor;opacity:.35;width:100%}}
</style>{bg}{b.get('veil','')}{body}"""

def offers():
    # 0.8ml 圖與 NT$100 取自 Plaisir 官網；5ml 護手霜尚無可核實市價與照片。
    sample = ('<div style="position:relative;flex:0 0 70px;height:174px;overflow:hidden;border-radius:6px;background:#eee">'
              '<img alt="SW19 0.8ml 迷你淡香精官方商品照" style="position:absolute;width:300px;max-width:none;left:-120px;top:-68px" '
              'src="../../品牌資料/官方產品照/8am-迷你淡香精0.8ml.png"></div>')
    gifts = (f'<div style="display:flex;align-items:center;gap:24px;height:180px">{sample}<div>'
             '<div style="font-size:48px;line-height:1.2">下單即贈</div>'
             '<div style="font-size:56px;line-height:1.25;white-space:nowrap">迷你淡香精單入體驗 0.8ml</div>'
             '<div style="font-size:46px;line-height:1.2">市價 NT$100</div></div></div>'
             '<div style="font-size:60px;line-height:100px;white-space:nowrap">滿 NT$3,000 贈　護手霜 5ml</div>')
    coupons = ["滿 NT$2,000 領券再折 NT$200", "滿 NT$4,000 領券再折 NT$400"]
    return (gifts + '<div class="hr" style="margin:12px 0"></div>'
            + "".join(f'<div style="font-size:64px;line-height:88px;white-space:nowrap">{c}</div>' for c in coupons))


def promo_copy(top, left=90):
    return f"""<div class="copy" style="left:{left}px;top:{top}px;width:1160px">
<div style="font-size:68px;letter-spacing:.12em">雙11開館慶</div>
<div style="display:flex;align-items:baseline;margin-top:-10px"><span style="font-size:104px">全館</span><span style="font-size:220px;line-height:1.02;margin:0 18px;letter-spacing:0">88</span><span style="font-size:104px">折</span></div>
<div style="margin-top:14px;width:100%">{offers()}</div></div>"""

def promo_a(b):
    return page(b, f"""<div class="arch" style="left:1290px;top:44px;width:640px;height:912px"></div>
{''.join(product(p) for p in b['products'])}
<div class="abs" style="left:90px;top:50px">{logo(66)}</div>{promo_copy(136)}""")

def promo_b(b):
    return page(b, f"""{''.join(product(p) for p in b['products'])}
<div class="abs" style="left:90px;top:50px">{logo(66, True)}</div>{promo_copy(136)}""", ink="#FFFFFF", sub="#FFFFFF", paper="#4E4A49")

def promo_c(b):
    return page(b, f"""{''.join(product(p) for p in b['products'])}
<div class="abs" style="left:90px;top:50px">{logo(66)}</div>{promo_copy(136)}""", paper="#EFE8DF")

def hero(b):
    x, y, w, h = b.get("arch", (60, 40, 900, 920))
    lines = "".join(f'<div style="font-size:{b.get("list_size", 60)}px;line-height:1.42;white-space:nowrap">{t}</div>' for t in b.get("list", []))
    note = f'<div class="sub" style="font-size:56px;line-height:1.36;margin-top:22px">{b["note"]}</div>' if b.get("note") else ""
    en = f'<div class="sub" style="font-size:58px;letter-spacing:.05em;margin-top:6px">{b["en"]}</div>' if b.get("en") else ""
    return page(b, f"""{''.join(product(p) for p in b.get('products', []))}<div class="arch" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>
<div class="copy" style="left:{x + 140}px;top:{y + b.get('top', 200)}px;width:{w - 160}px">{logo(60)}
<div style="font-size:{b.get('title_size', 104)}px;margin-top:28px;line-height:1.2;white-space:nowrap">{b['title']}</div>{en}
<div style="margin-top:26px">{lines}</div>{note}</div>""")

def scent(b):
    c = b["colors"]
    return page(b, f"""{product(b['product'])}
<div class="copy" style="left:0;right:0;top:36px;align-items:center;text-align:center">
<div style="font-size:150px;line-height:1.05;letter-spacing:0">{b['title']}</div>
<div style="font-size:64px;margin-top:6px;white-space:nowrap">{b['line']}</div>
<div class="sub" style="font-size:60px;margin-top:2px">SW19 淡香精 50ml</div></div>""", ink=c[0], sub=c[1], paper=c[2])

def tile(b):
    return page(b, f"""<div class="arch" style="left:150px;top:36px;width:700px;height:660px"></div>{''.join(product(p) for p in b['products'])}
<div class="copy" style="left:70px;top:724px"><div style="font-size:100px;line-height:1.15;white-space:nowrap">{b['title']}</div><div class="sub" style="font-size:60px;letter-spacing:.03em;margin-top:2px;white-space:nowrap">{b['en']}</div></div>
<div class="abs" style="right:70px;top:750px;width:130px;height:130px;border:2.5px solid currentColor;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:Noto;font-size:72px;font-weight:300">→</div>""")

def person(b):
    return page(b, f"""<div class="copy" style="left:100px;top:{b.get('top', 230)}px;width:920px">{b['html']}</div>""")

VEIL_LEFT = '<div class="abs" style="inset:0;background:linear-gradient(90deg,rgba(244,243,241,.9) 0,rgba(244,243,241,.82) 36%,rgba(244,243,241,0) 56%)"></div>'
TILE_VEIL = '<div class="abs" style="inset:0;background:rgba(244,243,241,.68)"></div>'
P = lambda cut, h, cx, bottom, **kw: dict(cut=cut, h=h, cx=cx, bottom=bottom, **kw)
PROMO = "雙11開館-01-開館慶全館88折"
W2 = (2000, 1000)
S1 = (1000, 1000)
BANNERS = [
    dict(file=f"{PROMO}-A拱門光影", size=W2, bg="a01", tpl=promo_a, products=[P("midnight-淡香精50ml", 660, 1610, 890)]),
    dict(file=f"{PROMO}-B單色插畫", size=W2, bg="b01", tpl=promo_b, veil='<div class="abs" style="inset:0;background:linear-gradient(90deg,rgba(46,43,42,.72) 0,rgba(46,43,42,.6) 50%,rgba(46,43,42,0) 72%)"></div>', products=[P("midnight-淡香精50ml", 690, 1680, 930, contact=0.75)]),
    dict(file=f"{PROMO}-C暖米光影", size=W2, bg="c01", tpl=promo_c, products=[P("midnight-淡香精50ml", 680, 1610, 900)]),
    dict(file="雙11開館-00-首頁圖", size=W2, bg="h00", tpl=person, top=120, veil=VEIL_LEFT, html=f"""{logo(150)}
<div style="font-size:104px;margin-top:36px">官方旗艦館</div><div class="sub" style="font-size:58px;letter-spacing:.02em;margin-top:6px;white-space:nowrap">OFFICIAL FLAGSHIP STORE</div>
<div style="font-size:68px;margin-top:44px;white-space:nowrap">JEONGHAN for SW19</div><div class="sub" style="font-size:54px;margin-top:8px;white-space:nowrap">以時間書寫香氣 Scent of Time</div>"""),
    dict(file="雙11開館-02-淨漢拿商品圖", size=W2, bg="h02", tpl=person, top=320, veil=VEIL_LEFT, html="""<div style="font-size:84px;white-space:nowrap">JEONGHAN for SW19</div><div class="sub" style="font-size:66px;margin-top:22px;white-space:nowrap">Midnight 淡香精 50ml</div>"""),
    dict(file="雙11開館-03-首爾系列", size=W2, bg="s03", tpl=hero, top=180, title="首爾 SEOUL", title_size=88, list_size=54, list=["6am ／ Midnight", "香精 EXTRAIT DE PARFUM"], note="在靜謐與能量之間<br>描繪首爾的氣味", products=[P("seoul-6am-香精30ml", 620, 1240, 900), P("seoul-midnight-香精30ml", 620, 1690, 900)]),
    dict(file="雙11開館-04-品牌故事", size=W2, bg="s04-mono", tpl=hero, title="以時間書寫香氣", title_size=96, en="BRAND STORY", note="品牌名稱取自<br>倫敦溫布頓的郵遞區號", list=["Scent of Time"],
         veil='<div class="abs" style="inset:0;background:linear-gradient(90deg,#F2F1EE 0,#F2F1EE 48%,rgba(242,241,238,0) 68%)"></div>'),
    dict(file="雙11開館-05-線香全系列", size=W2, bg=None, tpl=hero, title="線香", en="INCENSE", list=["晨曦白露 White Dawn", "暮色檀香 Santal Dusk", "月色玫瑰 Lunar Rose"], products=[P("white-dawn-線香", 350, 1270, 370), P("santal-dusk-線香", 350, 1620, 640), P("lunar-rose-線香", 350, 1270, 930)]),
    dict(file="雙11開館-06-車香全系列", size=W2, bg="s06", tpl=hero, title="車香", en="CAR FRAGRANCE", list=["晨曦白露 White Dawn", "午後花園 Midday Garden", "檀香暮色 Santal Dusk"], products=[P("white-dawn-車香", 640, 1470, 840)]),
    dict(file="雙11開館-07-擴香全系列", size=W2, bg=None, tpl=hero, title="擴香", en="REED DIFFUSER", list=["晨曦白露 White Dawn", "午後花園 Midday Garden", "暮色檀香 Santal Dusk"], products=[P("white-dawn-擴香", 840, 1170, 930), P("midday-garden-擴香", 840, 1485, 930), P("santal-dusk-擴香", 840, 1800, 930)]),
    dict(file="雙11開館-08-香水全系列", size=W2, bg="s08", tpl=hero, arch=(60, 40, 780, 920), veil='<div class="abs" style="inset:0;background:rgba(244,243,241,.5)"></div>', title="淡香精", title_size=104, en="EAU DE PARFUM", list=["8am ／ 3pm", "5pm ／ Midnight"], products=[P("8am-淡香精50ml", 460, 1020, 790), P("3pm-淡香精50ml", 460, 1280, 790), P("5pm-淡香精50ml", 460, 1540, 790), P("midnight-淡香精50ml", 460, 1800, 790)]),
    dict(file="雙11開館-09-香味8am", size=S1, bg="p09", tpl=scent, title="8am", line="清晨的雪花蓮與沉香", colors=("#30505F", "#30505F", "#E2EDF2"), product=P("8am-淡香精50ml", 540, 500, 962, contact=0.3)),
    dict(file="雙11開館-10-香味3pm", size=S1, bg="p10", tpl=scent, title="3pm", line="午後陽光下的果香與青草", colors=("#9A4510", "#9A4510", "#FBF1E9"), product=P("3pm-淡香精50ml", 540, 500, 962, contact=0.3)),
    dict(file="雙11開館-11-香味5pm", size=S1, bg="p11", tpl=scent, title="5pm", line="黃昏微風中的玫瑰", colors=("#94425C", "#94425C", "#FDEEF3"), product=P("5pm-淡香精50ml", 540, 500, 962, contact=0.3)),
    dict(file="雙11開館-12-香味Midnight", size=S1, bg="p12-nomoon", tpl=scent, title="Midnight", line="月光下的靜謐森林", colors=("#FFFFFF", "#FFFFFF", "#4E4A49"), product=P("midnight-淡香精50ml", 540, 500, 962, contact=0.75)),
    dict(file="雙11開館-13-系列香水", size=S1, bg="c1a", veil=TILE_VEIL, tpl=tile, title="淡香精", en="EAU DE PARFUM", products=[P("midnight-淡香精50ml", 460, 500, 625, shadow=0.1)]),
    dict(file="雙11開館-14-系列護手霜", size=S1, bg="c1b", veil=TILE_VEIL, tpl=tile, title="護手霜", en="HAND CREAM", products=[P("midnight-護手霜", 470, 500, 625, shadow=0.1)]),
    dict(file="雙11開館-15-系列身體香氛", size=S1, bg="c1a", veil=TILE_VEIL, tpl=tile, title="身體香氛", en="BODY CARE", products=[P("midnight-髮香", 470, 500, 625, shadow=0.1)]),
    dict(file="雙11開館-16-系列空間香氛", size=S1, bg=None, tpl=tile, title="擴香‧線香", en="HOME FRAGRANCE", products=[P("white-dawn-擴香-情境1", 400, 375, 609), P("white-dawn-線香-情境", 420, 640, 610)]),
]

def render(b):
    html = V2 / "html" / f"{b['file']}.html"
    html.write_text(b["tpl"](b), encoding="utf-8")
    w, h = b["size"]
    out = V2 / f"{b['file']}.png"
    subprocess.run([CHROME, "--headless", f"--screenshot={out}", f"--window-size={w},{h}", "--force-device-scale-factor=1",
                    "--hide-scrollbars", "--virtual-time-budget=5000", f"file://{html}"], capture_output=True, timeout=120)
    return out

def main():
    (V2 / "html").mkdir(exist_ok=True)
    prepare_cuts(); prepare_mono(); prepare_mul()
    keys = sys.argv[1:]
    items = [b for b in BANNERS if (not keys or any(k in b["file"] for k in keys)) and (not b.get("bg") or (V2 / "bg" / f"{b['bg']}.png").exists())]
    with ThreadPoolExecutor(4) as ex:
        for out in ex.map(render, items):
            print(out.name, Image.open(out).size)

if __name__ == "__main__":
    main()
