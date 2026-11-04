# 用法：python3 樣張/compose.py [檔名關鍵字...]
# 三層合成：v2/bg 無字底圖 → v2/cut 官方照去背與投影 → HTML 疊官方 Logo 與文字 → 輸出 PNG
import sys
import numpy as np
from PIL import Image
from common import ROOT, run_all, screenshot
from cutout import BOTTLES, SHADOW_PAD, prepare_cuts

V2 = ROOT / "樣張" / "v2"

def prepare_mono():
    target = V2 / "bg" / "s04-mono.png"
    if target.exists() or not (V2 / "bg" / "s04.png").exists():
        return
    g = np.asarray(Image.open(V2 / "bg" / "s04.png").convert("L"), dtype=np.float32) / 255
    g = np.clip((g - 0.12) / 0.78, 0, 1)[..., None] ** 0.75
    ink, paper = np.array([0x4E, 0x4A, 0x49], np.float32), np.array([0xF4, 0xF3, 0xF1], np.float32)
    Image.fromarray((ink + (paper - ink) * g).astype(np.uint8)).save(target)

_sizes = {}
def cut_size(path):
    """同一張去背圖會在多張橫幅重複出現，尺寸只讀一次"""
    if path not in _sizes:
        with Image.open(path) as im:
            _sizes[path] = im.size
    return _sizes[path]

def product(p):
    w, h = cut_size(V2 / "cut" / "trim" / f"{p['cut']}.png")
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

def page(b, body, ink="#2B2A29", sub="#6E6B69", paper="#F4F3F1"):
    w, h = b["size"]
    return f"""<!doctype html><meta charset="utf-8"><base href="../"><style>
@font-face{{font-family:Noto;src:url(../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}}
@font-face{{font-family:Mont;src:url(../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{paper};color:{ink};font-family:Mont,Noto,sans-serif;font-weight:500;letter-spacing:.03em}}
.abs{{position:absolute}}.mul{{mix-blend-mode:multiply}}.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.logo{{display:block}}.arch{{position:absolute;border:2px solid currentColor;border-radius:9999px 9999px 0 0}}
.copy{{position:absolute;display:flex;flex-direction:column;align-items:flex-start}}
.sub{{color:{sub}}}.hr{{height:2px;background:currentColor;opacity:.3;width:100%}}
</style><img class="bg" style="{b.get('bg_style','')}" src="bg/{b['bg']}.png">{b.get('veil','')}{body}"""

def offers(size, gap, labelw):
    rows = [("下單即贈", "迷你淡香精單入體驗 0.8ml"), ("滿 NT$3,000 贈", "護手霜 5ml")]
    coupons = ["滿 NT$2,000 領券再折 NT$200", "滿 NT$4,000 領券再折 NT$400"]
    html = "".join(f'<div style="display:flex;font-size:{size}px;line-height:{gap}px"><span class="sub" style="width:{labelw}px;flex:none;font-weight:400;white-space:nowrap">{a}</span><span style="white-space:nowrap">{b}</span></div>' for a, b in rows)
    return html, "".join(f'<div style="font-size:{size}px;line-height:{gap}px">{c}</div>' for c in coupons)

def promo_a(b):
    gifts, coupons = offers(42, 64, 330)
    return page(b, f"""<div class="arch" style="left:60px;top:44px;width:1000px;height:912px"></div>
{''.join(product(p) for p in b['products'])}
<div class="abs" style="right:80px;top:64px">{logo(46)}</div>
<div class="copy" style="left:165px;top:244px;width:880px">
<div style="font-size:52px;letter-spacing:.16em">雙11開館慶</div>
<div style="display:flex;align-items:baseline;margin-top:-6px"><span style="font-size:76px">全館</span><span style="font-size:226px;font-weight:500;line-height:1.08;margin:0 14px;letter-spacing:0">88</span><span style="font-size:76px">折</span></div>
<div style="margin-top:6px;width:100%">{gifts}</div><div class="hr" style="margin:14px 0"></div><div>{coupons}</div></div>""")

def promo_b(b):
    gifts, coupons = offers(42, 64, 330)
    return page(b, f"""{''.join(product(p) for p in b['products'])}
<div class="abs" style="right:80px;top:64px">{logo(46, True)}</div>
<div class="copy" style="left:110px;top:92px;width:860px">
<div style="font-size:52px;letter-spacing:.16em">雙11開館慶</div>
<div style="display:flex;align-items:baseline"><span style="font-size:80px">全館</span><span style="font-size:250px;line-height:1.08;margin:0 14px;letter-spacing:0">88</span><span style="font-size:80px">折</span></div>
<div style="margin-top:20px;width:100%">{gifts}</div><div class="hr" style="margin:14px 0"></div><div>{coupons}</div></div>""", ink="#FFFFFF", sub="#D5D1CF", paper="#4E4A49")

def promo_c(b):
    gifts, coupons = offers(42, 64, 330)
    return page(b, f"""{''.join(product(p) for p in b['products'])}
<div class="copy" style="left:110px;top:84px;width:900px">{logo(46)}
<div style="font-size:52px;letter-spacing:.16em;margin-top:40px">雙11開館慶</div>
<div style="display:flex;align-items:baseline"><span style="font-size:76px">全館</span><span style="font-size:226px;line-height:1.08;margin:0 14px;letter-spacing:0">88</span><span style="font-size:76px">折</span></div>
<div style="margin-top:8px;width:100%">{gifts}</div><div class="hr" style="margin:14px 0"></div><div>{coupons}</div></div>""", paper="#EFE8DF")

def hero(b):
    x, y, w, h = b.get("arch", (90, 60, 680, 880))
    lines = "".join(f'<div style="font-size:{b.get("list_size", 42)}px;line-height:1.55">{t}</div>' for t in b.get("list", []))
    note = f'<div class="sub" style="font-size:40px;line-height:1.5;margin-top:26px;font-weight:400">{b["note"]}</div>' if b.get("note") else ""
    en = f'<div class="sub" style="font-size:36px;letter-spacing:.14em;margin-top:12px">{b["en"]}</div>' if b.get("en") else ""
    return page(b, f"""{''.join(product(p) for p in b.get('products', []))}<div class="arch" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>
<div class="copy" style="left:{x + 90}px;top:{y + b.get('top', 190)}px;width:{w - 130}px">{logo(44)}
<div style="font-size:{b.get('title_size', 80)}px;margin-top:40px;line-height:1.2">{b['title']}</div>{en}
<div style="margin-top:34px">{lines}</div>{note}</div>""")

def scent(b):
    c = b["colors"]
    return page(b, f"""{product(b['product'])}
<div class="copy" style="left:0;right:0;top:60px;align-items:center;text-align:center">
<div style="font-size:112px;line-height:1.1;letter-spacing:0">{b['title']}</div>
<div style="font-size:46px;margin-top:10px">{b['line']}</div>
<div class="sub" style="font-size:32px;margin-top:8px">SW19 淡香精 50ml</div></div>""", ink=c[0], sub=c[1], paper=c[2])

def tile(b):
    return page(b, f"""<div class="arch" style="left:210px;top:56px;width:580px;height:690px"></div>{''.join(product(p) for p in b['products'])}
<div class="copy" style="left:80px;top:790px"><div style="font-size:64px;line-height:1.15">{b['title']}</div><div class="sub" style="font-size:32px;letter-spacing:.14em;margin-top:8px">{b['en']}</div></div>
<div class="abs" style="right:80px;top:806px;width:100px;height:100px;border:2px solid currentColor;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:Noto;font-size:54px;font-weight:300">→</div>""")

def person(b):
    return page(b, f"""<div class="copy" style="left:110px;top:{b.get('top', 230)}px;width:900px">{b['html']}</div>""", sub="#55524F")

P = lambda cut, h, cx, bottom, **kw: dict(cut=cut, h=h, cx=cx, bottom=bottom, **kw)
PROMO_ITEMS = [P("midnight-淡香精50ml", 720, 1540, 900)]
PROMO = "雙11開館-01-開館慶全館88折"
W2 = (2000, 1000)
S1 = (1000, 1000)
TILE_VEIL = '<div class="abs" style="inset:0;background:rgba(244,243,241,.68)"></div>'
BANNERS = [
    dict(file=f"{PROMO}-A拱門光影", size=W2, bg="a01", tpl=promo_a, products=PROMO_ITEMS),
    dict(file=f"{PROMO}-B單色插畫", size=W2, bg="b01", tpl=promo_b, products=[P("midnight-淡香精50ml", 690, 1700, 930, contact=0.75)]),
    dict(file=f"{PROMO}-C暖米光影", size=W2, bg="c01", tpl=promo_c, products=PROMO_ITEMS),
    dict(file="雙11開館-00-首頁圖", size=W2, bg="h00", tpl=person, top=210, veil='<div class="abs" style="inset:0;background:linear-gradient(90deg,rgba(244,243,241,.82) 0,rgba(244,243,241,.7) 34%,rgba(244,243,241,0) 56%)"></div>', html=f"""{logo(120)}
<div style="font-size:72px;margin-top:44px">官方旗艦館</div><div class="sub" style="font-size:36px;letter-spacing:.14em;margin-top:10px">OFFICIAL FLAGSHIP STORE</div>
<div style="font-size:46px;margin-top:56px">JEONGHAN for SW19</div><div class="sub" style="font-size:40px;margin-top:10px;font-weight:400">以時間書寫香氣 Scent of Time</div>"""),
    dict(file="雙11開館-02-淨漢拿商品圖", size=W2, bg="h02", tpl=person, top=340, html="""<div style="font-size:74px;white-space:nowrap">JEONGHAN for SW19</div><div class="sub" style="font-size:48px;margin-top:22px;font-weight:400">Midnight 淡香精 50ml</div>"""),
    dict(file="雙11開館-03-首爾系列", size=W2, bg="s03", tpl=hero, title="首爾系列 SEOUL", title_size=70, list_size=38, list=["6am ／ Midnight", "香精 EXTRAIT DE PARFUM"], note="在靜謐與能量之間，<br>描繪首爾的氣味", products=[P("seoul-6am-香精30ml", 620, 1190, 900), P("seoul-midnight-香精30ml", 620, 1640, 900)]),
    dict(file="雙11開館-04-品牌故事", size=W2, bg="s04-mono", tpl=hero, title="以時間書寫香氣", title_size=72, en="BRAND STORY", note="品牌名稱取自倫敦溫布頓的<br>郵遞區號", list=["Scent of Time"],
         veil='<div class="abs" style="inset:0;background:linear-gradient(90deg,#F4F3F1 0,#F4F3F1 38%,rgba(244,243,241,0) 62%)"></div>'),
    dict(file="雙11開館-05-線香全系列", size=W2, bg="s05", tpl=hero, title="線香全系列", en="INCENSE", list=["晨曦白露 White Dawn", "暮色檀香 Santal Dusk", "月色玫瑰 Lunar Rose"], products=[P("white-dawn-線香", 330, 1130, 470), P("santal-dusk-線香", 330, 1560, 640), P("lunar-rose-線香", 330, 1130, 860)]),
    dict(file="雙11開館-06-車香全系列", size=W2, bg="s06", tpl=hero, title="車香全系列", en="CAR FRAGRANCE", list=["晨曦白露 White Dawn", "午後花園 Midday Garden", "檀香暮色 Santal Dusk"], products=[P("white-dawn-車香", 640, 1370, 840)]),
    dict(file="雙11開館-07-擴香全系列", size=W2, bg="s07", tpl=hero, title="擴香全系列", en="REED DIFFUSER", list=["晨曦白露 White Dawn", "午後花園 Midday Garden", "暮色檀香 Santal Dusk"], products=[P("white-dawn-擴香", 800, 1090, 920), P("midday-garden-擴香", 800, 1390, 920), P("santal-dusk-擴香", 800, 1690, 920)]),
    dict(file="雙11開館-08-香水全系列", size=W2, bg="s08", tpl=hero, veil='<div class="abs" style="inset:0;background:rgba(244,243,241,.38)"></div>', title="香水全系列", en="EAU DE PARFUM", list=["8am ／ 3pm ／ 5pm", "Midnight"], products=[P("8am-淡香精50ml", 480, 970, 810), P("3pm-淡香精50ml", 480, 1250, 810), P("5pm-淡香精50ml", 480, 1530, 810), P("midnight-淡香精50ml", 480, 1810, 810)]),
    dict(file="雙11開館-09-香味8am", size=S1, bg="p09", tpl=scent, title="8am", line="清晨的雪花蓮與沉香", colors=("#5F8499", "#5F8499", "#E2EDF2"), product=P("8am-淡香精50ml", 560, 500, 950, contact=0.3)),
    dict(file="雙11開館-10-香味3pm", size=S1, bg="p10", tpl=scent, title="3pm", line="午後陽光下的果香與青草", colors=("#B8551C", "#B8551C", "#FBF1E9"), product=P("3pm-淡香精50ml", 560, 500, 950, contact=0.3)),
    dict(file="雙11開館-11-香味5pm", size=S1, bg="p11", tpl=scent, title="5pm", line="黃昏微風中的玫瑰", colors=("#B4607A", "#B4607A", "#FDEEF3"), product=P("5pm-淡香精50ml", 560, 500, 950, contact=0.3)),
    dict(file="雙11開館-12-香味Midnight", size=S1, bg="p12-nomoon", tpl=scent, title="Midnight", line="月光下的靜謐森林", colors=("#FFFFFF", "#E4E1DF", "#4E4A49"), product=P("midnight-淡香精50ml", 560, 500, 950, contact=0.75)),
    dict(file="雙11開館-13-系列香水", size=S1, bg="c1a", veil=TILE_VEIL, tpl=tile, title="香水系列", en="EAU DE PARFUM", products=[P("midnight-淡香精50ml", 500, 500, 700, shadow=.1)]),
    dict(file="雙11開館-14-系列護手霜", size=S1, bg="c1b", veil=TILE_VEIL, tpl=tile, title="護手霜", en="HAND CREAM", products=[P("midnight-護手霜", 520, 500, 710, shadow=.1)]),
    dict(file="雙11開館-15-系列身體香氛", size=S1, bg="c1a", veil=TILE_VEIL, tpl=tile, title="身體香氛", en="BODY CARE", products=[P("midnight-髮香", 520, 500, 710, shadow=.1)]),
    dict(file="雙11開館-16-系列空間香氛", size=S1, bg="c1b", veil=TILE_VEIL, tpl=tile, title="擴香‧線香", en="HOME FRAGRANCE", products=[P("white-dawn-擴香", 480, 360, 716, shadow=.1), P("white-dawn-線香", 180, 618, 700, shadow=.1)]),
]

def render(b):
    html = V2 / "html" / f"{b['file']}.html"
    html.write_text(b["tpl"](b), encoding="utf-8")
    return screenshot(html, V2 / f"{b['file']}.png", b["size"])

def main():
    (V2 / "html").mkdir(exist_ok=True)
    prepare_cuts(); prepare_mono()
    keys = sys.argv[1:]
    items = [b for b in BANNERS if (not keys or any(k in b["file"] for k in keys)) and (V2 / "bg" / f"{b['bg']}.png").exists()]
    failed = 0
    for out in run_all(render, items):
        failed += isinstance(out, Exception)
        print(out if isinstance(out, Exception) else f"{out.name} {Image.open(out).size}", flush=True)
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
