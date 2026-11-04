# 用法：python3 樣張/build.py <版本> [檔名關鍵字...]
# 四層合成：情境底圖 → 柔和投影 → 官方照去背（玻璃以 multiply 透出場景）→ HTML 疊官方 Logo 與文字
# 每一版的內容都在 樣張/<版本>-layout.json：主題色、投影預設、每張圖的版型、文字、產品擺位
# 開新版：cp 樣張/v3-layout.json 樣張/v4-layout.json，改內容後執行 python3 樣張/build.py v4
# 版型（tpl）寫在本檔下方；要新版型就加一個函式並登記到 TEMPLATES
import json, os, re, sys
from PIL import Image
from common import HERE, run_all, screenshot
from cutout import BOTTLES, V2, V3, cut_size, prepare_cuts

# 手機約以 0.195 倍顯示，低於此字級就讀不清楚
MIN_FONT = 46

def load(version):
    path = HERE / f"{version}-layout.json"
    if not path.exists():
        raise SystemExit(f"找不到 {path.name}：先從上一版複製一份，例如 cp 樣張/v3-layout.json 樣張/{version}-layout.json")
    spec = json.loads(path.read_text(encoding="utf-8"))
    presets = spec.get("presets", {})
    for b in spec["banners"]:
        b["tpl"] = TEMPLATES[b["tpl"]]
        b["products"] = [expand(p, presets) for p in b.get("products", [])]
        b["items"] = [expand(i, presets) for i in b.get("items", [])]
    return spec

def expand(p, presets):
    """產品的 use 依序套用投影預設，同名欄位以後面的為準，產品自己寫的欄位最優先"""
    out = {}
    for name in p.get("use", []):
        out.update(presets[name])
    out.update({k: v for k, v in p.items() if k != "use"})
    return out

class Builder:
    def __init__(self, version, spec):
        self.dir = HERE / version
        self.spec = spec
        t = spec["theme"]
        self.ink, self.sub, self.paper, self.accent = t["ink"], t["sub"], t["paper"], t["accent"]
        # 小字與標籤用的深一階副字色；min_font 是這份設定檔允許的最小字級
        self.sub_strong = t.get("sub_strong", "#4A413A")
        self.min_font = t.get("min_font", MIN_FONT)

    def rel(self, path):
        return os.path.relpath(path, self.dir).replace(os.sep, "/")

    def trim(self, cut):
        """去背圖依序找本版、v3、v2 的 cut/trim"""
        for d in (self.dir, V3, V2):
            f = d / "cut" / "trim" / f"{cut}.png"
            if f.exists():
                return f
        raise FileNotFoundError(f"找不到去背圖 {cut}.png，先執行 python3 樣張/cutout.py {cut}")

    def product(self, p):
        file = self.trim(p["cut"])
        w, h = cut_size(file)
        H = p["h"]; W = w * H / h
        left, top = p["cx"] - W / 2, p["bottom"] - H
        box = f"left:{left:.1f}px;top:{top:.1f}px;height:{H}px"
        src = self.rel(file)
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
            glass, solid = (self.rel(V3 / "cut" / d / f"{p['cut']}.png") for d in ("glass", "solid"))
            return out + (f'<img class="abs mul" style="{box}" src="{glass}">'
                          f'<img class="abs" style="{box};{grade}" src="{solid}">')
        return out + f'<img class="abs" style="{box};{grade}" src="{src}">'

    def page(self, b, body, ink=None, sub=None, under="", extra=()):
        """疊放順序：底圖 → veil → under（卡片等底層）→ 產品 → body（文字）；extra 是版型自動擺位的產品"""
        w, h = b["size"]
        ink, sub, accent = ink or self.ink, sub or self.sub, self.accent
        products = "".join(self.product(p) for p in [*b.get("products", []), *extra])
        return f"""<!doctype html><meta charset="utf-8"><base href="../"><style>
@font-face{{font-family:Noto;src:url(../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}}
@font-face{{font-family:Mont;src:url(../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{self.paper};color:{ink};font-family:Mont,Noto,sans-serif;font-weight:500;letter-spacing:.02em}}
.abs{{position:absolute}}.mul{{mix-blend-mode:multiply}}.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.copy{{position:absolute;display:flex;flex-direction:column;align-items:flex-start}}.sub{{color:{sub}}}
.card{{background:rgba(255,252,247,.86);border-radius:14px;padding:24px 28px 26px;display:flex;flex-direction:column;align-items:flex-start;gap:14px}}
.pill{{background:{accent};color:#fff;border-radius:9999px;padding:6px 24px 8px;font-size:48px;line-height:1.3;white-space:nowrap}}
.ticket{{flex:1;background:radial-gradient(circle 16px at 0 50%,transparent 15px,#F9F3EA 16px) left/51% 100% no-repeat,radial-gradient(circle 16px at 100% 50%,transparent 15px,#F9F3EA 16px) right/51% 100% no-repeat;padding:18px 0 22px;text-align:center;line-height:1.26;filter:drop-shadow(0 1px 2px rgba(80,60,40,.14))}}
</style><img class="bg" style="{b.get('bg_style','')}" src="{b.get('bgdir','bg')}/{b['bg']}.png">{b.get('veil','')}{under}{products}{body}"""

def logo(h, white=False):
    return f'<img style="display:block;height:{h}px" src="../../品牌資料/logo/SW19-logo-{"白" if white else "黑"}.svg">'

def promo(x, b):
    """促銷主視覺：event 活動名、discount 折數、gifts 贈品卡 [{label, text, flex}]、coupons 券 [[門檻, 折抵]]"""
    a = x.accent
    tickets = "".join(f'<div class="ticket"><div class="sub" style="font-size:50px">滿 NT${m}</div><div style="font-size:60px;white-space:nowrap">領券再折 NT${c}</div></div>' for m, c in b["coupons"])
    cards = "\n".join(f'<div class="card" style="flex:{g["flex"]}"><span class="pill">{g["label"]}</span><span style="font-size:54px;line-height:1.3;white-space:nowrap">{g["text"]}</span></div>' for g in b["gifts"])
    return x.page(b, f"""<div class="copy" style="left:770px;top:48px;width:1190px;align-items:center;text-align:center">
<div style="display:flex;align-items:center;gap:44px">{logo(92)}<div style="font-size:84px;letter-spacing:.08em">{b['event']}</div></div>
<div style="position:relative;width:100%;height:290px;margin-top:12px;display:flex;align-items:center;justify-content:center">
<div class="abs" style="left:0;right:0;top:10px;bottom:10px;background:linear-gradient(90deg,rgba(110,90,73,0) 0,{a} 12%,{a} 88%,rgba(110,90,73,0) 100%)"></div>
<div style="position:relative;display:flex;align-items:center;color:#fff"><span style="font-size:116px">全館</span><span style="font-size:300px;line-height:1;margin:-26px 26px 0;letter-spacing:0">{b['discount']}</span><span style="font-size:116px">折</span></div></div>
<div style="display:flex;gap:20px;width:100%;margin-top:16px;text-align:left">
{cards}</div>
<div style="display:flex;gap:20px;width:100%;margin-top:20px">{tickets}</div></div>""")

def home(x, b):
    """首頁圖：Logo、title、en、line、note"""
    return x.page(b, f"""<div class="copy" style="left:110px;top:{b.get('top', 172)}px;width:960px">{logo(160)}
<div style="font-size:100px;margin-top:40px;line-height:1.2">{b['title']}</div><div class="sub" style="font-size:48px;letter-spacing:.09em;margin-top:8px">{b['en']}</div>
<div style="font-size:66px;margin-top:52px">{b['line']}</div><div class="sub" style="font-size:52px;margin-top:10px;white-space:nowrap">{b['note']}</div></div>""")

def lead(x, b):
    """大標商品圖：title（可用 <br> 換行）、line"""
    return x.page(b, f"""<div class="copy" style="left:110px;top:{b.get('top', 250)}px;width:900px">
<div style="font-size:124px;line-height:1.14">{b['title']}</div><div style="font-size:64px;margin-top:40px;white-space:nowrap;color:#3C3B3A">{b['line']}</div></div>""")

def series(x, b):
    """系列介紹：左側拱門內放 Logo、title、en、list、note"""
    size = b.get("list_size", 54)
    lines = "".join(f'<div style="font-size:{size}px;line-height:1.5;white-space:nowrap">{t}</div>' for t in b.get("list", []))
    note = f'<div class="sub" style="font-size:50px;line-height:1.42;margin-top:22px;white-space:nowrap">{b["note"]}</div>' if b.get("note") else ""
    return x.page(b, f"""<div class="abs" style="left:48px;top:40px;width:796px;height:960px;background:rgba(251,248,243,.96);border-radius:9999px 9999px 0 0"></div>
<div class="copy" style="left:122px;top:{b.get('top', 270)}px;width:700px">{logo(80)}
<div style="font-size:{b.get('title_size', 112)}px;margin-top:30px;line-height:1.2;white-space:nowrap">{b['title']}</div>
<div class="sub" style="font-size:48px;letter-spacing:.1em;margin-top:8px">{b['en']}</div>
<div style="margin-top:28px">{lines}</div>{note}</div>""")

def scent(x, b):
    """單香方圖：title、line、sub，colors＝[字色, 副字色]"""
    c = b["colors"]
    return x.page(b, f"""<div class="copy" style="left:0;right:0;top:34px;align-items:center;text-align:center">
<div style="font-size:150px;line-height:1.04;letter-spacing:0">{b['title']}</div>
<div style="font-size:62px;margin-top:8px;white-space:nowrap">{b['line']}</div>
<div class="sub" style="font-size:50px;margin-top:6px">{b['sub']}</div></div>""", ink=c[0], sub=c[1])

def tile(x, b):
    """分類入口方圖：底部色帶放 title、en 與箭頭"""
    return x.page(b, f"""<div class="abs" style="left:0;right:0;bottom:0;height:232px;background:#4A4038;color:#FBF8F3;display:flex;align-items:center;justify-content:space-between;padding:0 56px">
<div><div style="font-size:88px;line-height:1.12">{b['title']}</div><div style="font-size:48px;letter-spacing:.05em;margin-top:6px;color:#E3DACE;white-space:nowrap">{b['en']}</div></div>
<div style="font-family:Noto;font-size:96px;font-weight:300">→</div></div>""")

SHADOW_KEYS = ("contact", "cast", "wall", "grade")

def placed(item, cx, bottom, h):
    """把 items 裡的產品轉成擺好位置的產品；h 可在 item 裡覆寫"""
    return dict(cut=item["cut"], h=item.get("h", h), cx=cx, bottom=item.get("bottom", bottom), **{k: item[k] for k in SHADOW_KEYS if k in item})

from urllib.parse import quote

LINE = "border-top:3px solid rgba(47,42,38,.22)"
# 霧金漸層：只用在細線、框、色條這類裝飾，不放在文字底下，免得犧牲對比
FOIL = "linear-gradient(100deg,#8C6B3F 0%,#C8A66B 30%,#E9D6A6 48%,#B08A55 66%,#7E5F37 100%)"
# 紙纖維雜訊：SVG 程序產生，當材質圖還沒生成時的替代
NOISE = "data:image/svg+xml," + quote("<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'>"
    "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85 .6' numOctaves='3' stitchTiles='stitch'/>"
    "<feColorMatrix values='0 0 0 0 .42 0 0 0 0 .34 0 0 0 0 .26 0 0 0 .6 -.12'/></filter>"
    "<rect width='100%' height='100%' filter='url(#n)'/></svg>")
MATERIALS = ("none", "paper", "frosted", "plaster", "stone")

def tint(color, alpha):
    """#RRGGBB 轉成帶透明度的 rgba"""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alpha})"

def texture(x, name):
    """材質圖：優先用 Codex 生成的 樣張/材質/bg/<name>.png（python3 樣張/generate_bg.py 材質），其次用從底圖裁的 樣張/材質/crop/<name>.jpg"""
    for f in (HERE / "材質" / "bg" / f"{name}.png", HERE / "材質" / "crop" / f"{name}.jpg"):
        if f.exists():
            return x.rel(f)
    return None

def grain(opacity=.5):
    return f'<div class="abs" style="inset:0;border-radius:inherit;background:url(&quot;{NOISE}&quot;);opacity:{opacity};mix-blend-mode:multiply"></div>'

def surface(x, kind, radius=28):
    """面板材質，回傳 (style, 疊在內容下的紋理層)。內容要包在 position:relative 裡才會在紋理上面
    paper 紙卡浮起｜frosted 霧面玻璃｜plaster 石膏內凹｜stone 淺洞石｜none 半透明淺色"""
    lift = "0 22px 44px -18px rgba(70,48,28,.34),0 2px 6px rgba(70,48,28,.08)"
    base = f"border-radius:{radius}px;overflow:hidden"
    if kind == "paper":
        tex = texture(x, "paper")
        bg = f"background:linear-gradient(rgba(252,248,241,.55),rgba(252,248,241,.55)),url({tex}) center/cover" if tex else "background:#FBF7F0"
        return f"{base};{bg};box-shadow:{lift},inset 0 0 0 2px rgba(255,255,255,.65)", "" if tex else grain(.55)
    if kind == "frosted":
        return (f"{base};background:rgba(253,249,243,.68);backdrop-filter:blur(26px) saturate(1.15);"
                f"box-shadow:{lift},inset 0 2px 0 rgba(255,255,255,.95),inset 0 0 0 2px rgba(255,255,255,.5)"), grain(.25)
    if kind == "plaster":
        tex = texture(x, "plaster")
        bg = f"background:linear-gradient(rgba(250,246,239,.5),rgba(250,246,239,.5)),url({tex}) center/cover" if tex else "background:#F7F2EA"
        return f"{base};{bg};box-shadow:inset 0 6px 14px rgba(90,66,42,.16),inset 0 -3px 0 rgba(255,255,255,.85),0 1px 0 rgba(255,255,255,.7)", grain(.35)
    if kind == "stone":
        tex = texture(x, "travertine")
        bg = f"background:linear-gradient(rgba(250,245,236,.78),rgba(250,245,236,.78)),url({tex}) center/cover" if tex else "background:#F4ECE0"
        return f"{base};{bg};box-shadow:{lift}", grain(.3)
    if kind != "none":
        raise ValueError(f"不認得的材質 {kind}，可用：{'、'.join(MATERIALS)}")
    return f"{base};background:rgba(251,248,243,.94)", ""

def rule(foil, width=3):
    """分隔線：foil 為霧金漸層，否則是淡色細線"""
    return f"border-top:{width}px solid;border-image:{FOIL} 1" if foil else f"border-top:{width}px solid rgba(47,42,38,.22)"

# 文字樣式
#   版面類：plain 純字｜block 色塊白字｜stone 洞石紋色塊白字｜marker 螢光筆底線｜bar 左側色條｜arch 拱門框｜ribbon 斜角色帶
#   材質字：foil 霧金箔字｜foilblock 霧金色塊深字｜stonefill 洞石紋字｜satin 絲光漸層字｜letterpress 壓印字｜papercut 剪紙色塊
#   foil 對比約 3～4，只用在 100px 以上的大標；letterpress、papercut 用到文字陰影，品牌指南原本不用陰影，使用前先確認
STYLES = ("plain", "block", "stone", "marker", "bar", "arch", "ribbon", "foil", "foilblock", "stonefill", "satin", "letterpress", "papercut")
# 文字用的霧金比裝飾線深一階，大標在淺底上才讀得到
FOIL_TEXT = "linear-gradient(170deg,#5E4322 0%,#8E6B3A 30%,#C9A76C 46%,#7E5D31 60%,#4E3719 100%)"
FOIL_LIGHT = "linear-gradient(120deg,#B8925A 0%,#DCC08A 32%,#F1E2BC 50%,#CDAE74 70%,#A98450 100%)"

def shade(color, k):
    """把 #RRGGBB 調亮（k>0）或調暗（k<0）"""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    f = (lambda v: v + (255 - v) * k) if k > 0 else (lambda v: v * (1 + k))
    return "#" + "".join(f"{round(f(v)):02X}" for v in (r, g, b))

def styled(text, style, color, size, weight=700, ink=None, x=None):
    base = f"display:inline-block;font-size:{size}px;font-weight:{weight};line-height:1.12;white-space:nowrap"
    if style == "block":
        return f'<span style="{base};background:{color};color:#fff;padding:.02em .32em .1em;border-radius:14px">{text}</span>'
    if style == "stone":
        tex = texture(x, "travertine") if x else None
        img = f"url({tex}) center/520px" if tex else f'url(&quot;{NOISE}&quot;)'
        return f'<span style="{base};background:{img},{color};background-blend-mode:multiply;color:#fff;padding:.02em .32em .1em;border-radius:14px;box-shadow:inset 0 2px 0 rgba(255,255,255,.22),inset 0 -3px 0 rgba(0,0,0,.18)">{text}</span>'
    if style == "marker":
        band = tint(color, .3)
        return f'<span style="{base};color:{ink or color};background:linear-gradient(transparent 58%,{band} 58%,{band} 94%,transparent 94%);padding:0 .1em">{text}</span>'
    if style == "bar":
        return f'<span style="{base};color:{ink or color};border-left:.13em solid {color};padding-left:.3em">{text}</span>'
    if style == "arch":
        return f'<span style="{base};color:{ink or color};border:6px solid {color};border-bottom:0;border-radius:999px 999px 0 0;padding:.42em .55em .06em">{text}</span>'
    if style == "ribbon":
        return f'<span style="{base};background:{color};color:#fff;padding:.04em 1em .1em .4em;clip-path:polygon(0 0,100% 0,calc(100% - .5em) 50%,100% 100%,0 100%)">{text}</span>'
    clip = "-webkit-background-clip:text;background-clip:text;color:transparent"
    def layer(name, size="240px"):
        tex = texture(x, name) if x else None
        return f"url({tex}) center/{'cover' if tex else size}" if tex else f'url(&quot;{NOISE}&quot;) 0 0/{size}'
    if style == "foil":
        return f'<span style="{base};background:{layer("foil")},{FOIL_TEXT};background-blend-mode:multiply;{clip};padding:0 .04em">{text}</span>'
    if style == "foilblock":
        return f'<span style="{base};background:{layer("foil")},{FOIL_LIGHT};background-blend-mode:multiply;color:#2A1F14;padding:.02em .32em .1em;border-radius:14px;box-shadow:inset 0 2px 0 rgba(255,255,255,.55),inset 0 -3px 0 rgba(90,60,20,.25)">{text}</span>'
    if style == "stonefill":
        tex = texture(x, "travertine") if x else None
        img = f"url({tex}) center/360px" if tex else f'url(&quot;{NOISE}&quot;)'
        return f'<span style="{base};background:{img},{shade(color, -.25)};background-blend-mode:multiply;{clip}">{text}</span>'
    if style == "satin":
        return f'<span style="{base};background:linear-gradient(175deg,{shade(color, -.3)} 0%,{color} 38%,{shade(color, .35)} 52%,{color} 64%,{shade(color, -.35)} 100%);{clip}">{text}</span>'
    if style == "letterpress":
        return f'<span style="{base};color:{ink or color};text-shadow:0 3px 0 rgba(255,255,255,.75),0 -2px 1px rgba(40,25,10,.28)">{text}</span>'
    if style == "papercut":
        return f'<span style="{base};background:{layer("paper")},{color};background-blend-mode:multiply;color:#fff;padding:.04em .34em .12em;border-radius:6px;transform:rotate(-1.5deg);box-shadow:0 14px 22px -10px rgba(50,30,15,.5),inset 0 2px 0 rgba(255,255,255,.25)">{text}</span>'
    if style != "plain":
        raise ValueError(f"不認得的文字樣式 {style}，可用：{'、'.join(STYLES)}")
    return f'<span style="{base};color:{ink or color}">{text}</span>'

def outline_style(color="#B08A55", width=4):
    """霧金空心字（只當裝飾底紋，不要用在需要閱讀的文字）"""
    return f"color:transparent;-webkit-text-stroke:{width}px {color}"

def kicker(text, color, size=56, center=True, foil=False):
    """兩側（或左側）引線的小標"""
    line = FOIL if foil else color
    r = f'<span style="width:96px;height:4px;background:{line};flex:none"></span>'
    return (f'<div style="display:flex;align-items:center;gap:24px;font-size:{size}px;font-weight:600;letter-spacing:.14em;color:{color}">'
            f'{r}{text}{r if center else ""}</div>')

def badge(text, color, d, left, top, size=56, foil=False):
    """圓形標籤，略微傾斜；foil 加霧金外圈"""
    ring = f";box-shadow:0 0 0 7px #F6EEE2,0 0 0 13px #B8935A,0 10px 22px -8px rgba(60,40,20,.4)" if foil else ""
    return (f'<div class="abs" style="left:{left:.0f}px;top:{top:.0f}px;width:{d}px;height:{d}px;border-radius:50%;background:{color};color:#fff;'
            f'display:flex;align-items:center;justify-content:center;text-align:center;font-size:{size}px;font-weight:700;line-height:1.1;transform:rotate(-10deg){ring}">{text}</div>')

def panel(x, b, style, inner, radius=28):
    """套用材質的面板：style 是定位與內距，inner 是內容"""
    css, layer = surface(x, b.get("material", "none"), radius)
    return f'<div class="abs" style="{style};{css}">{layer}<div style="position:relative">{inner}</div></div>'

def guide(x, b):
    """時刻選香：上方標題，產品自動等分排在檯面上，下方色帶放各款時刻與一句描述
    title、en、items: [{time, line, color, cut, use}]、shelf 產品底邊 y、product_h 產品高、band_h 色帶高
    樣式：title_style、time_style（見 STYLES）、en_style（plain／kicker）、material（色帶材質）、foil（霧金線）
    line 一欄最多約 7 個中文字，超過就用 <br> 自己斷行"""
    w, _ = b["size"]
    n = len(b["items"])
    margin, gap = 50, 30
    col = (w - 2 * margin - gap * (n - 1)) / n
    centers = [margin + col / 2 + i * (col + gap) for i in range(n)]
    extra = [placed(it, cx, b.get("shelf", 650), b.get("product_h", 340)) for it, cx in zip(b["items"], centers)]
    ts, foil = b.get("time_style", "plain"), b.get("foil")
    cols = "".join(f'<div style="width:{col:.0f}px;text-align:center;color:{it["color"]};border-top:12px solid {it["color"]};padding-top:20px">{styled(it["time"], ts, it["color"], 92, x=x)}'
                   f'<div style="font-size:60px;font-weight:600;line-height:1.25;margin-top:12px;white-space:nowrap">{it["line"]}</div></div>' for it in b["items"])
    en = kicker(b["en"], x.sub_strong, foil=foil) if b.get("en_style") == "kicker" else f'<div style="font-size:56px;font-weight:600;letter-spacing:.14em;color:{x.sub_strong}">{b["en"]}</div>'
    band_h = b.get("band_h", 350)
    band = panel(x, b, f"left:0;right:0;bottom:0;height:{band_h}px", f'<div style="display:flex;gap:{gap}px;padding:0 {margin}px">{cols}</div>', 0)
    top_rule = f'<div class="abs" style="left:0;right:0;bottom:{band_h}px;height:8px;background:{FOIL}"></div>' if foil else ""
    return x.page(b, f"""<div class="copy" style="left:0;right:0;top:{b.get('top', 36)}px;align-items:center;text-align:center">
<div style="display:flex;align-items:center;gap:40px">{logo(88)}{styled(b['title'], b.get('title_style', 'plain'), x.accent, 104, ink=x.ink, x=x)}</div>
<div style="margin-top:12px">{en}</div></div>
{band}{top_rule}""", extra=extra)

def notes(x, b):
    """香調介紹：產品放左側（products），右側面板放 title 香名、name 品名、story 描述、tiers: [[標籤, 香調]]、color 香名色
    樣式：title_style、label_style（plain／block）、watermark（面板右下角淡色大字；watermark_style: outline 改成牆上的霧金空心字，位置 wm_left、wm_top、wm_size）、material（面板材質）、foil（霧金分隔線）"""
    c, foil = b.get("color", x.ink), b.get("foil")
    lab = b.get("label_style", "plain")
    def label(a):
        if lab == "block":
            return f'<span style="width:190px;flex:none"><span style="display:inline-block;font-size:56px;font-weight:700;color:#fff;background:{c};border-radius:999px;padding:2px 26px 6px">{a}</span></span>'
        return f'<span style="width:170px;flex:none;font-size:58px;font-weight:700;color:{x.sub_strong}">{a}</span>'
    rows = "".join(f'<div style="display:flex;align-items:center;padding:16px 0;{rule(foil)}">{label(a)}<span style="font-size:66px;font-weight:600;white-space:nowrap">{t}</span></div>' for a, t in b["tiers"])
    hollow = b.get("watermark_style") == "outline"
    wm = f'<div class="abs" style="right:-30px;bottom:-90px;font-size:400px;font-weight:700;line-height:1;letter-spacing:-.02em;white-space:nowrap;color:{tint(c, .09)}">{b["watermark"]}</div>' if b.get("watermark") and not hollow else ""
    wall = f'<div class="abs" style="left:{b.get("wm_left", 30)}px;top:{b.get("wm_top", -20)}px;font-size:{b.get("wm_size", 300)}px;font-weight:700;line-height:1;letter-spacing:-.02em;white-space:nowrap;{outline_style()};opacity:.75">{b["watermark"]}</div>' if b.get("watermark") and hollow else ""
    inner = f"""{wm}<div style="position:relative">
<div style="display:flex;align-items:center;gap:36px">{styled(b['title'], b.get('title_style', 'plain'), c, 160, x=x)}<span style="font-size:58px;font-weight:600;white-space:nowrap;color:{x.sub_strong}">{b['name']}</span></div>
<div style="font-size:60px;font-weight:500;line-height:1.4;margin:24px 0 28px">{b['story']}</div>
<div>{rows}<div style="{rule(foil)}"></div></div></div>"""
    return x.page(b, panel(x, b, f"left:{b.get('left', 780)}px;top:{b.get('top', 56)}px;width:{b.get('width', 1160)}px;padding:40px 52px 44px", inner), under=wall)

def grid(x, b):
    """商品推薦格：左側標題，右側拱門卡片自動等分，每張卡片放一件產品、品名與價格
    title、en、note、items: [{cut, name, price, cta, badge, use, h}]；name 最多兩行，用 <br> 指定斷行；price 省略時顯示 cta（預設「查看商品 →」）
    樣式：title_style、price_style、material（卡片材質，建議 plaster）、foil（圓標霧金外圈）；item 的 badge 是卡片右上的圓標"""
    w, h = b["size"]
    n = len(b["items"])
    x0, x1, gap, top = b.get("cards_left", 620), w - 40, 26, 60
    cw = (x1 - x0 - gap * (n - 1)) / n
    lefts = [x0 + i * (cw + gap) for i in range(n)]
    card_h = h - top - 50
    shelf = top + card_h - 300
    extra = [placed(it, l + cw / 2, shelf, b.get("product_h", 380)) for it, l in zip(b["items"], lefts)]
    css, layer = surface(x, b.get("material", "none"), 20)
    cards = "".join(f'<div class="abs" style="left:{l:.0f}px;top:{top}px;width:{cw:.0f}px;height:{card_h}px;{css};border-radius:{cw / 2:.0f}px {cw / 2:.0f}px 20px 20px">{layer}</div>' for l in lefts)
    ps = b.get("price_style", "plain")
    def price(it):
        if it.get("price"):
            return f'<div style="margin-top:10px">{styled(it["price"], ps, x.accent, 72 if ps in ("block", "stone") else 80, x=x)}</div>'
        return f'<div style="font-size:60px;font-weight:600;line-height:1.1;margin-top:20px;color:{x.sub_strong}">{it.get("cta", "查看商品 →")}</div>'
    texts = "".join(f'<div class="abs" style="left:{l:.0f}px;top:{shelf + 22:.0f}px;width:{cw:.0f}px;text-align:center"><div style="height:150px;display:flex;align-items:flex-end;justify-content:center;font-size:60px;font-weight:600;line-height:1.25">{it["name"]}</div>{price(it)}</div>' for it, l in zip(b["items"], lefts))
    badges = "".join(badge(it["badge"], x.accent, 170, l + cw - 150, top + 10, 56, foil=b.get("foil")) for it, l in zip(b["items"], lefts) if it.get("badge"))
    note = f'<div style="font-size:60px;font-weight:600;line-height:1.4;margin-top:30px;color:{x.sub_strong}">{b["note"]}</div>' if b.get("note") else ""
    return x.page(b, f"""<div class="copy" style="left:90px;top:{b.get('top', 250)}px;width:{x0 - 130}px">{logo(96)}
<div style="margin-top:34px">{styled(b['title'], b.get('title_style', 'plain'), x.accent, 112, ink=x.ink, x=x)}</div>
<div style="font-size:56px;font-weight:600;letter-spacing:.12em;margin-top:14px;color:{x.sub_strong}">{b['en']}</div>{note}</div>{texts}{badges}""", under=cards, extra=extra)

def feature(x, b):
    """主打單品：產品放右側（products），左側 tag 標籤、title（價格 price 接在右邊）、en、points: [[項目, 說明]]（兩行一組）
    樣式：tag_style、title_style、price_style、numbered（賣點加 01 02 03）、material（文字面板材質）、foil（霧金分隔線）
    沒有 material 時文字直接壓在照片上，要用 veil 加一層左深右淡的漸層，手機上才看得清楚"""
    a, foil = x.accent, b.get("foil")
    def point(i, name, desc):
        num = f'<span style="flex:none;width:118px;font-size:64px;font-weight:700;letter-spacing:0;color:{a}">{i:02d}</span>' if b.get("numbered") else ""
        return (f'<div style="display:flex;align-items:baseline;padding:12px 0 14px;{rule(foil)}">{num}<div><div style="font-size:64px;font-weight:600;line-height:1.25;white-space:nowrap">{name}</div>'
                f'<div style="font-size:58px;font-weight:500;line-height:1.25;white-space:nowrap;color:{x.sub_strong}">{desc}</div></div></div>')
    pts = "".join(point(i, n, d) for i, (n, d) in enumerate(b["points"], 1))
    price = styled(b["price"], b.get("price_style", "plain"), a, 88, x=x) if b.get("price") else ""
    tag = styled(b["tag"], b.get("tag_style", "block"), a, 56, 600, x=x)
    inner = f"""{tag}
<div style="display:flex;align-items:center;gap:44px;margin-top:18px">{styled(b['title'], b.get('title_style', 'plain'), a, 128, ink=x.ink, x=x)}{price}</div>
<div style="font-size:56px;font-weight:600;letter-spacing:.1em;margin:8px 0 18px;color:{x.sub_strong}">{b['en']}</div>
<div>{pts}<div style="{rule(foil)}"></div></div>"""
    if b.get("material"):
        return x.page(b, panel(x, b, f"left:{b.get('left', 64)}px;top:{b.get('top', 28)}px;width:{b.get('width', 1160)}px;padding:30px 50px 26px", inner))
    return x.page(b, f'<div class="copy" style="left:110px;top:{b.get("top", 46)}px;width:{b.get("width", 1060)}px">{inner}</div>')

TEMPLATES = dict(promo=promo, home=home, lead=lead, series=series, scent=scent, tile=tile, guide=guide, notes=notes, grid=grid, feature=feature)

def html_of(x, b):
    doc = b["tpl"](x, b)
    # 只檢查實際內容；<style> 裡的預設字級若被用到，會在內容裡另外寫 font-size 覆寫
    small = [int(v) for v in re.findall(r"font-size:(\d+)px", doc.split("</style>", 1)[-1]) if int(v) < x.min_font]
    if small:
        raise ValueError(f"{b['file']} 字級低於 {x.min_font}px：{small}")
    return doc

def overview(x, version):
    """總覽頁：寬圖佔兩格、方圖佔一格"""
    title = f"{x.spec['title']} {version.upper()} 總覽"
    figs = "".join(f'<figure class="{"w" if b["size"][0] > b["size"][1] else "s"}"><img src="{b["file"]}.png" loading="lazy"><figcaption>{b["file"]}</figcaption></figure>' for b in x.spec["banners"])
    return f"""<!doctype html><meta charset="utf-8"><title>{title}</title><style>
body{{margin:0;padding:32px;background:#F4F3F1;color:#2B2A29;font-family:-apple-system,"PingFang TC",sans-serif}}
h1{{font-size:22px;font-weight:500;margin:0 0 24px}}.g{{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}}
figure{{margin:0}}.w{{grid-column:span 2}}img{{width:100%;display:block}}figcaption{{font-size:13px;color:#6E6B69;margin-top:8px}}
@media(max-width:700px){{body{{padding:16px}}.g{{grid-template-columns:repeat(2,1fr);gap:12px}}}}
</style><h1>{title}</h1><div class="g">{figs}</div>"""

def main():
    if len(sys.argv) < 2:
        raise SystemExit("用法：python3 樣張/build.py <版本> [檔名關鍵字...]")
    version, *keys = sys.argv[1:]
    spec = load(version)
    x = Builder(version, spec)
    (x.dir / "html").mkdir(parents=True, exist_ok=True)
    prepare_cuts()
    items = [b for b in spec["banners"] if not keys or any(k in b["file"] for k in keys)]

    def render(b):
        html = x.dir / "html" / f"{b['file']}.html"
        html.write_text(html_of(x, b), encoding="utf-8")
        return screenshot(html, x.dir / f"{b['file']}.png", b["size"])

    failed = 0
    for out in run_all(render, items):
        failed += isinstance(out, Exception)
        print(out if isinstance(out, Exception) else f"{out.name} {Image.open(out).size}", flush=True)
    (x.dir / "總覽.html").write_text(overview(x, version), encoding="utf-8")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
