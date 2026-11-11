# 用法：python3 樣張/compose_v4.py [檔名關鍵字...]
# 以 V3 為底製作 V4。一般素材分層合成；05、06 用包含產品的新場景統一透視，HTML 另疊 Logo 與文字。
import re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from cutout import BOTTLES
from common import screenshot

ROOT = Path(__file__).resolve().parent.parent
V2, V4 = ROOT / "樣張" / "v2", ROOT / "樣張" / "v4"
INK, SUB, PAPER = "#2F2A26", "#6B6158", "#F3EDE4"
BROWN = "#6E5A49"
# 手機約以 0.195 倍顯示，低於此字級就讀不清楚
MIN_FONT = 46
# 瓶身標籤在去背圖（高 900）的實測範圍：左、上、右、下
LABELS = {
    "8am-淡香精50ml": (53, 330, 406, 832),
    "3pm-淡香精50ml": (59, 330, 413, 832),
    "5pm-淡香精50ml": (56, 330, 413, 832),
    "midnight-淡香精50ml": (52, 330, 412, 830),
}

def prepare_room_sprays():
    """沿用官網照片與 Vision 遮罩，裁掉瓶底殘影並內縮白邊。"""
    for scent in ("8am", "3pm", "midnight"):
        stem = f"{scent}-空間噴霧50ml"
        src = ROOT / "品牌資料" / "官方產品照" / f"{stem}.jpg"
        raw = V4 / "cut" / "raw" / f"{stem}.png"
        if not raw.exists():
            raw.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["swift", str(ROOT / "樣張" / "cutout.swift"), str(src), str(raw)], check=True)
        im = Image.open(src).convert("RGBA")
        alpha = Image.open(raw).convert("RGBA").getchannel("A")
        alpha = alpha.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(.7))
        # 三款同構圖的 1999px 官網照，瓶底約 y=1620；8am 遮罩誤收下方陰影。
        ImageDraw.Draw(alpha).rectangle((0, round(im.height * .812), im.width, im.height), fill=0)
        im.putalpha(alpha)
        im = im.crop(alpha.getbbox())
        im.thumbnail((1000, 1400), Image.Resampling.LANCZOS)
        target = V4 / "cut" / "trim" / f"{stem}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        im.save(target)

def split_bottles():
    """玻璃除以官方照底色後以 multiply 疊上場景，瓶蓋與標籤維持不透明"""
    for sub in ("glass", "solid"):
        (V4 / "cut" / sub).mkdir(parents=True, exist_ok=True)
    for stem, (body, cap) in BOTTLES.items():
        im = Image.open(V2 / "cut" / "trim" / f"{stem}.png").convert("RGBA")
        w, h = im.size
        cap_bottom = round((cap[3] - cap[1]) / (body[3] - cap[1]) * h)
        l, t, r, b = LABELS[stem]
        s = 4
        mask = Image.new("L", (w * s, h * s), 0)
        d = ImageDraw.Draw(mask)
        d.rectangle([0, 0, w * s, cap_bottom * s], fill=255)
        d.ellipse([l * s, t * s, r * s, (t + r - l) * s], fill=255)
        d.rounded_rectangle([l * s, (t + (r - l) // 2) * s, r * s, b * s], radius=18 * s, fill=255)
        mask = mask.resize((w, h), Image.LANCZOS)
        rgba = np.asarray(im, dtype=np.float32)
        paper = 236.0
        glass = rgba.copy()
        glass[..., :3] = np.clip(rgba[..., :3] / paper * 255, 0, 255)
        Image.fromarray(glass.astype(np.uint8)).save(V4 / "cut" / "glass" / f"{stem}.png")
        solid = im.copy()
        solid.putalpha(Image.fromarray(np.minimum(np.asarray(im.getchannel("A")), np.asarray(mask))))
        solid.save(V4 / "cut" / "solid" / f"{stem}.png")

def build_diffuser():
    """V2 擴香瓶身帶官方照的硬影與頸部缺口：改用高解析瓶身，瓶蓋以上換成原圖的蘆葦桿"""
    target = V4 / "cut" / "trim" / "擴香.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = Image.open(V4 / "cut" / "diffuser" / "body-raw.png").convert("RGBA")
    raw = raw.crop(raw.getchannel("A").getbbox())
    px = np.asarray(raw, dtype=np.float32)
    center = px[:, raw.width // 2 - 40:raw.width // 2 + 40]
    warm = (center[..., 0] - center[..., 2]).mean(axis=1) > 10
    rim = int(np.argmax(warm & (center[..., 3].mean(axis=1) > 200)))
    body = raw.crop((0, rim, raw.width, raw.height))
    body = body.resize((540, round(body.height * 540 / body.width)), Image.LANCZOS)
    old = Image.open(V2 / "cut" / "trim" / "white-dawn-擴香.png").convert("RGBA")
    widths = (np.asarray(old.getchannel("A")) > 128).sum(axis=1)
    old_rim = int(np.argmax(widths > 70))
    reeds = old.crop((0, 0, old.width, old_rim + 3))
    scale = 540 / old.width
    reeds = reeds.resize((540, round(reeds.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGBA", (540, reeds.height + body.height - 8), (0, 0, 0, 0))
    canvas.alpha_composite(reeds, (0, 0))
    canvas.alpha_composite(body, (0, reeds.height - 8))
    canvas.save(target)

def product(p):
    local = V4 / "cut" / "trim" / f"{p['cut']}.png"
    file = local if local.exists() else V2 / "cut" / "trim" / f"{p['cut']}.png"
    w, h = Image.open(file).size
    H = p["h"]; W = w * H / h
    left, top = p["cx"] - W / 2, p["bottom"] - H
    box = f"left:{left:.1f}px;top:{top:.1f}px;height:{H}px"
    src = f"cut/trim/{p['cut']}.png" if local.exists() else f"../v2/cut/trim/{p['cut']}.png"
    out = ""
    if p.get("wall"):
        dx, dy, blur, op = p["wall"]
        out += f'<img class="abs mul" style="{box};transform:translate({dx}px,{dy}px);filter:brightness(0) blur({blur}px);opacity:{op}" src="{src}">'
    if p.get("cast"):
        skew, squash, blur, op = p["cast"]
        out += f'<img class="abs mul" style="{box};transform-origin:50% 100%;transform:skewX({skew}deg) scaleY({squash});filter:brightness(0) blur({blur}px);opacity:{op}" src="{src}">'
    if p.get("contact"):
        cw = W * 1.02
        out += f'<div class="abs mul" style="left:{p["cx"] - cw / 2:.1f}px;top:{p["bottom"] - 9}px;width:{cw:.1f}px;height:18px;border-radius:50%;background:rgba(58,44,32,{p["contact"]});filter:blur(7px)"></div>'
    grade = f'filter:{p["grade"]}' if p.get("grade") else ""
    if p["cut"] in BOTTLES:
        return out + (f'<img class="abs mul" style="{box}" src="cut/glass/{p["cut"]}.png">'
                      f'<img class="abs" style="{box};{grade}" src="cut/solid/{p["cut"]}.png">')
    return out + f'<img class="abs" style="{box};{grade}" src="{src}">'

def logo(h, white=False):
    return f'<img style="display:block;height:{h}px" src="../../品牌資料/logo/SW19-logo-{"白" if white else "黑"}.svg">'

def page(b, body, ink=INK, sub=SUB):
    w, h = b["size"]
    products = "".join(product(p) for p in b.get("products", []))
    return f"""<!doctype html><meta charset="utf-8"><base href="../"><style>
@font-face{{font-family:Noto;src:url(../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}}
@font-face{{font-family:Mont;src:url(../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{PAPER};color:{ink};font-family:Mont,Noto,sans-serif;font-weight:500;letter-spacing:.02em}}
.abs{{position:absolute}}.mul{{mix-blend-mode:multiply}}.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.copy{{position:absolute;display:flex;flex-direction:column;align-items:flex-start}}.sub{{color:{sub}}}
.card{{background:rgba(255,252,247,.86);border-radius:14px;padding:24px 28px 26px;display:flex;flex-direction:column;align-items:flex-start;gap:14px}}
.pill{{background:{BROWN};color:#fff;border-radius:9999px;padding:6px 24px 8px;font-size:48px;line-height:1.3;white-space:nowrap}}
.ticket{{flex:1;background:radial-gradient(circle 16px at 0 50%,transparent 15px,#F9F3EA 16px) left/51% 100% no-repeat,radial-gradient(circle 16px at 100% 50%,transparent 15px,#F9F3EA 16px) right/51% 100% no-repeat;padding:18px 0 22px;text-align:center;line-height:1.26;filter:drop-shadow(0 1px 2px rgba(80,60,40,.14))}}
</style><img class="bg" style="{b.get('bg_style','')}" src="{b.get('bgdir','bg')}/{b['bg']}.png">{b.get('veil','')}{products}{body}"""

def promo(b):
    # 贈品：官方 0.8ml 照片與 NT$100；護手霜使用者指定 10ml 照片示意、10ml 文案及 NT$250。
    sample = ('<div style="position:relative;flex:0 0 70px;height:174px;overflow:hidden">'
              '<img alt="SW19 0.8ml 迷你淡香精去背圖" style="position:absolute;height:178px;max-width:none;left:-6px;top:-2px" '
              'src="cut/gifts/8am-迷你淡香精0.8ml-去背.png"></div>')
    cream = ('<div style="position:relative;flex:0 0 70px;height:174px;overflow:hidden">'
             '<img alt="SW19 Midnight 護手霜 10ml 去背圖（贈品示意）" style="position:absolute;height:214px;max-width:none;left:-50px;top:-17px" '
             'src="cut/gifts/midnight-護手霜10ml-去背.png"></div>')
    tickets = "".join(f'<div class="ticket"><div class="sub" style="font-size:50px">滿 NT${a}</div><div style="font-size:60px;white-space:nowrap">領券再折 NT${c}</div></div>' for a, c in (("2,000", "200"), ("4,000", "400")))
    return page(b, f"""<div class="copy" style="left:770px;top:48px;width:1190px;align-items:center;text-align:center">
<div style="display:flex;align-items:center;gap:44px">{logo(92)}<div style="font-size:84px;letter-spacing:.08em">雙11開館慶</div></div>
<div style="position:relative;width:100%;height:250px;margin-top:12px;display:flex;align-items:center;justify-content:center">
<div class="abs" style="left:0;right:0;top:10px;bottom:10px;background:linear-gradient(90deg,rgba(110,90,73,0) 0,{BROWN} 12%,{BROWN} 88%,rgba(110,90,73,0) 100%)"></div>
<div style="position:relative;display:flex;align-items:center;color:#fff"><span style="font-size:116px">全館</span><span style="font-size:270px;line-height:1;margin:-20px 26px 0;letter-spacing:0">88</span><span style="font-size:116px">折</span></div></div>
<div style="display:flex;gap:20px;width:100%;margin-top:16px;text-align:left">
<div class="card" style="width:710px;flex:none;min-width:0"><span class="pill">滿 NT$499 贈</span>
<div style="display:flex;align-items:center;gap:20px">{sample}<div>
<div style="font-size:54px;line-height:1.3;white-space:nowrap">迷你淡香精單入體驗</div>
<div style="font-size:46px;line-height:1.3;white-space:nowrap">0.8ml｜市價 NT$100</div></div></div></div>
<div class="card" style="flex:1;min-width:0"><span class="pill">滿 NT$3,000 贈</span>
<div style="display:flex;align-items:center;gap:20px">{cream}<div>
<div style="font-size:54px;line-height:1.3;white-space:nowrap">護手霜 10ml</div>
<div style="font-size:46px;line-height:1.3;white-space:nowrap">市價 NT$250</div></div></div></div></div>
<div style="display:flex;gap:20px;width:100%;margin-top:20px">{tickets}</div></div>""")

def home(b):
    return page(b, f"""<div class="copy" style="left:110px;top:{b.get('top', 172)}px;width:960px">{logo(160)}
<div style="font-size:100px;margin-top:40px;line-height:1.2">官方旗艦館</div><div class="sub" style="font-size:48px;letter-spacing:.09em;margin-top:8px">OFFICIAL FLAGSHIP STORE</div>
<div style="font-size:66px;margin-top:52px">JEONGHAN for SW19</div><div class="sub" style="font-size:52px;margin-top:10px;white-space:nowrap">以時間書寫香氣 Scent of Time</div></div>""")

def lead(b):
    return page(b, f"""<div class="copy" style="left:110px;top:{b.get('top', 250)}px;width:900px">
<div style="font-size:124px;line-height:1.14">JEONGHAN<br>for SW19</div><div style="font-size:64px;margin-top:40px;white-space:nowrap;color:#3C3B3A">Midnight 淡香精 50ml</div></div>""")

def series(b):
    panel_width = b.get("copy_panel_width", 830)
    rows = []
    for text in b.get("list", []):
        pair = re.match(r"([\u4e00-\u9fff]+)\s+(.+)", text)
        if pair:
            cn, en = pair.groups()
            rows.append(f'<div class="series-row" style="margin-bottom:12px"><div style="font-size:60px;line-height:1.15">{cn}</div><div class="sub" style="font-size:46px;line-height:1.15;margin-top:4px">{en}</div></div>')
        else:
            rows.append(f'<div class="series-row" style="font-size:58px;line-height:1.4;margin-bottom:14px;white-space:nowrap">{text}</div>')
    note = f'<div class="sub" style="font-size:50px;line-height:1.45;margin-top:24px">{b["note"]}</div>' if b.get("note") else ""
    return page(b, f"""<div class="abs" style="left:48px;top:40px;width:{panel_width}px;height:960px;background:rgba(251,248,243,.97);border-radius:9999px 9999px 0 0"></div>
<div class="copy" style="left:96px;top:170px;width:{panel_width - 96}px;align-items:center;text-align:center">{logo(76)}
<div style="font-size:112px;margin-top:24px;line-height:1.2;white-space:nowrap">{b['title']}</div>
<div class="sub" style="font-size:54px;letter-spacing:.05em;margin-top:8px;line-height:1.15;white-space:nowrap">{b['en']}</div>
<div style="width:92px;height:2px;background:{BROWN};opacity:.45;margin:22px 0"></div>
<div style="width:100%">{''.join(rows)}</div>{note}</div>""")

def gift(b):
    """禮盒與石檯採一致的俯拍視角，另疊精確文字與 Logo。"""
    return series(b)

def story(b):
    return page(dict(b, bg_style="display:none"), f"""
<div class="abs" style="left:1050px;top:80px;width:880px;height:840px;border-radius:440px 440px 20px 20px;overflow:hidden;background:#D8D6CF">
<img alt="溫布頓公園品牌意象" style="width:100%;height:100%;object-fit:cover;object-position:68% center;filter:contrast(1.16)" src="../v2/bg/s04-mono.png"></div>
<div class="copy" style="left:70px;top:100px;width:880px;align-items:center;text-align:center">{logo(90)}
<div class="sub" style="font-size:48px;line-height:1.3;letter-spacing:.08em;margin-top:18px">BRAND STORY</div>
<div style="font-size:104px;line-height:1.22;margin-top:28px">以時間<br>書寫香氣</div>
<div style="font-size:60px;line-height:1.2;margin-top:22px">Scent of Time</div>
<div style="width:92px;height:2px;background:{BROWN};opacity:.45;margin:24px 0"></div>
<div class="sub" style="font-size:52px;line-height:1.5">品牌名稱取自<br>倫敦溫布頓的郵遞區號</div></div>""")


def scent(b):
    c = b["colors"]
    return page(b, f"""<div class="copy" style="left:0;right:0;top:34px;align-items:center;text-align:center">
<div style="font-size:150px;line-height:1.04;letter-spacing:0">{b['title']}</div>
<div style="font-size:62px;margin-top:8px;white-space:nowrap">{b['line']}</div>
<div class="sub" style="font-size:50px;margin-top:6px">SW19 淡香精 50ml</div></div>""", ink=c[0], sub=c[1])

def tile(b):
    return page(b, f"""<div class="abs" style="left:0;right:0;bottom:0;height:232px;background:#4A4038;color:#FBF8F3;display:flex;align-items:center;justify-content:space-between;padding:0 56px">
<div><div style="font-size:88px;line-height:1.12">{b['title']}</div><div style="font-size:48px;letter-spacing:.05em;margin-top:6px;color:#E3DACE;white-space:nowrap">{b['en']}</div></div>
<div style="font-family:Noto;font-size:96px;font-weight:300">→</div></div>""")

P = lambda cut, h, cx, bottom, **kw: dict(cut=cut, h=h, cx=cx, bottom=bottom, **kw)
# 投影方向跟著各場景的窗光：BEHIND 落在物件後方，FRONT 落向鏡頭
def on_table(cast):
    return dict(contact=.42, cast=cast, grade="sepia(.07)")
BEHIND_R, BEHIND_L, FRONT_L = on_table((-72, .1, 26, .2)), on_table((72, .1, 26, .2)), on_table((-70, -.12, 26, .18))
V2BG = "../v2/bg"
GROUND = dict(contact=.42, cast=(-70, -.1, 22, .2))
INCENSE_SHADOW = (-10, 12, 7, .3)
CERAMIC = dict(grade="sepia(.16) brightness(.94)")
W2, S1 = (2000, 1000), (1000, 1000)
SCENT3 = ["晨曦白露 White Dawn", "午後花園 Midday Garden", "暮色檀香 Santal Dusk"]
BANNERS = [
    dict(file="雙11開館-00-首頁圖-A人物情境", size=W2, bg="h00a", tpl=home, products=[P("midnight-淡香精50ml", 360, 1256, 832, **BEHIND_R)]),
    dict(file="雙11開館-00-首頁圖-B窗邊靜物", size=W2, bg="h00b", tpl=home, products=[P("midnight-淡香精50ml", 640, 1590, 758, **BEHIND_R)]),
    dict(file="雙11開館-01-開館慶全館88折", size=W2, bg="h01", tpl=promo, products=[P("midnight-淡香精50ml", 640, 300, 734, **BEHIND_R), P("midnight-護手霜", 320, 600, 744, **BEHIND_R)]),
    dict(file="雙11開館-02-淨漢拿商品圖", size=W2, bg="h02", bgdir=V2BG, tpl=lead),
    dict(file="雙11開館-03-首爾系列", size=W2, bg="s03", bgdir=V2BG, tpl=series, veil='<div class="abs" style="inset:0;background:rgba(244,243,241,.5)"></div>', title="首爾", en="SEOUL", top=240, list_size=50, list=["6am ／ Midnight", "香精 EXTRAIT DE PARFUM"], note="在靜謐與能量之間，<br>描繪首爾的氣味",
         products=[P("seoul-6am-香精30ml", 720, 1130, 880, wall=(-30, 26, 16, .24)), P("seoul-midnight-香精30ml", 720, 1630, 880, wall=(-30, 26, 16, .24))]),
    dict(file="雙11開館-04-品牌故事", size=W2, bg="s04-mono", bgdir=V2BG, tpl=story, title="以時間書寫香氣", title_size=96, en="BRAND STORY", list=["Scent of Time"], note="品牌名稱取自倫敦溫布頓的<br>郵遞區號", top=276),
    dict(file="雙11開館-05-線香全系列", size=W2, bg="s05-balanced-scene", tpl=series, title_size=112, en_size=58, list_size=60, title="線香", en="INCENSE", list=["晨曦白露 White Dawn", "暮色檀香 Santal Dusk", "月色玫瑰 Lunar Rose"],
         products=[]),
    dict(file="雙11開館-06-車香全系列", size=W2, bg="s06-oblique-scene", tpl=series, title_size=112, en_size=58, list_size=60, panel_width=860, title="車香", en="CAR FRAGRANCE", list=["晨曦白露 White Dawn", "午後花園 Midday Garden", "檀香暮色 Santal Dusk"],
         products=[]),
    dict(file="雙11開館-07-擴香全系列", size=W2, bg="s07", tpl=series, title_size=112, en_size=58, list_size=60, panel_width=860, title="擴香", en="REED DIFFUSER", list=SCENT3,
         products=[P("擴香", 780, 1080, 846, **{**BEHIND_L, **CERAMIC}), P("擴香", 780, 1350, 846, **{**BEHIND_L, **CERAMIC}), P("擴香", 780, 1620, 846, **{**BEHIND_L, **CERAMIC})]),
    dict(file="雙11開館-08-香水全系列", size=W2, bg="s08", tpl=series, title_size=112, en_size=58, list_size=60, title="淡香精", en="EAU DE PARFUM", top=300, list=["8am ／ 3pm", "5pm ／ Midnight"],
         products=[P("8am-淡香精50ml", 500, 1005, 800, **FRONT_L), P("3pm-淡香精50ml", 500, 1277, 800, **FRONT_L), P("5pm-淡香精50ml", 500, 1549, 800, **FRONT_L), P("midnight-淡香精50ml", 500, 1821, 800, **FRONT_L)]),
    dict(file="雙11開館-09-香味8am", size=S1, bg="p09", bgdir=V2BG, tpl=scent, title="8am", line="清晨的雪花蓮與沉香", colors=("#4C7186", "#4C7186"), products=[P("8am-淡香精50ml", 560, 500, 942, **GROUND)]),
    dict(file="雙11開館-10-香味3pm", size=S1, bg="p10", bgdir=V2BG, tpl=scent, title="3pm", line="午後陽光下的果香與青草", colors=("#B8551C", "#B8551C"), products=[P("3pm-淡香精50ml", 560, 500, 942, **GROUND)]),
    dict(file="雙11開館-11-香味5pm", size=S1, bg="p11", bgdir=V2BG, tpl=scent, title="5pm", line="黃昏微風中的玫瑰", colors=("#A84F6B", "#A84F6B"), products=[P("5pm-淡香精50ml", 560, 500, 942, **GROUND)]),
    dict(file="雙11開館-12-香味Midnight", size=S1, bg="p12-nomoon", bgdir=V2BG, tpl=scent, title="Midnight", line="月光下的靜謐森林", colors=("#FFFFFF", "#ECE9E7"), products=[P("midnight-淡香精50ml", 560, 500, 942, contact=.7, cast=(-70, -.1, 22, .3))]),
    dict(file="雙11開館-13-系列香水", size=S1, bg="t13", tpl=tile, title="淡香精", en="EAU DE PARFUM", products=[P("midnight-淡香精50ml", 590, 500, 716, **FRONT_L)]),
    dict(file="雙11開館-14-系列護手霜", size=S1, bg="t14", tpl=tile, title="護手霜", en="HAND CREAM", products=[P("midnight-護手霜", 560, 500, 712, **FRONT_L)]),
    dict(file="雙11開館-15-系列身體香氛", size=S1, bg="t15", tpl=tile, title="身體香氛", en="BODY CARE", products=[P("midnight-髮香", 560, 480, 642, **FRONT_L)]),
    dict(file="雙11開館-16-系列空間香氛", size=S1, bg="t16", tpl=tile, title="擴香‧線香", en="HOME FRAGRANCE", products=[P("擴香", 670, 270, 726, **{**FRONT_L, **CERAMIC}), P("white-dawn-線香", 290, 680, 744, wall=INCENSE_SHADOW)]),
    dict(file="雙11開館-17-空間噴霧全系列", size=W2, bg="s08", tpl=series,
         panel_width=796, title="空間噴霧", en="ROOM & BED SPRAY",
         list=["8am", "3pm", "Midnight"], note="空間・枕香噴霧 50ml",
         products=[P(f"{scent}-空間噴霧50ml", 570, cx, 810,
                     contact=.32, cast=(-60, -.08, 16, .14))
                   for scent, cx in (("8am", 1065), ("3pm", 1425), ("midnight", 1785))]),
    dict(file="雙11開館-18-禮盒系列", size=W2, bg="s18-gift-scene-perspective-v2", tpl=gift, copy_panel_width=720,
         title="禮盒系列", en="GIFT SET", list=["5pm"],
         note="淡香精 50ml<br>護手霜 50ml", products=[]),
]

def render(b):
    html = V4 / "html" / f"{b['file']}.html"
    doc = b["tpl"](b)
    small = [int(x) for x in re.findall(r"font-size:(\d+)px", doc) if int(x) < MIN_FONT]
    if small:
        raise ValueError(f"{b['file']} 字級低於 {MIN_FONT}px：{small}")
    html.write_text(doc, encoding="utf-8")
    out = V4 / f"{b['file']}.png"
    return screenshot(html, out, b["size"])

def main():
    (V4 / "html").mkdir(parents=True, exist_ok=True)
    keys = sys.argv[1:]
    items = [b for b in BANNERS if not keys or any(k in b["file"] for k in keys)]
    cuts = {p["cut"] for b in items for p in b.get("products", [])}
    if cuts & BOTTLES.keys():
        split_bottles()
    if "擴香" in cuts:
        build_diffuser()
    if any("空間噴霧" in cut for cut in cuts):
        prepare_room_sprays()
    with ThreadPoolExecutor(4) as ex:
        for out in ex.map(render, items):
            print(out.name, Image.open(out).size)

if __name__ == "__main__":
    main()
