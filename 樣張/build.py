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

def guide(x, b):
    """時刻選香：上方標題，產品自動等分排在檯面上，下方色帶放各款時刻與一句描述
    title、en、items: [{time, line, color, cut, use}]、shelf 產品底邊 y、product_h 產品高"""
    w, _ = b["size"]
    n = len(b["items"])
    margin, gap = 60, 40
    col = (w - 2 * margin - gap * (n - 1)) / n
    centers = [margin + col / 2 + i * (col + gap) for i in range(n)]
    extra = [placed(it, cx, b.get("shelf", 712), b.get("product_h", 400)) for it, cx in zip(b["items"], centers)]
    cols = "".join(f'<div style="width:{col:.0f}px;text-align:center"><div style="font-size:72px;line-height:1.1;letter-spacing:0;color:{it["color"]}">{it["time"]}</div>'
                   f'<div style="font-size:46px;line-height:1.36;margin-top:6px;text-wrap:balance;color:{it["color"]}">{it["line"]}</div></div>' for it in b["items"])
    return x.page(b, f"""<div class="copy" style="left:0;right:0;top:{b.get('top', 46)}px;align-items:center;text-align:center">
<div style="display:flex;align-items:center;gap:36px">{logo(76)}<div style="font-size:84px;letter-spacing:.08em">{b['title']}</div></div>
<div class="sub" style="font-size:46px;letter-spacing:.16em;margin-top:6px">{b['en']}</div></div>
<div class="abs" style="left:0;right:0;bottom:0;height:{b.get('band_h', 262)}px;background:rgba(251,248,243,.94);display:flex;gap:{gap}px;padding:22px {margin}px 0">{cols}</div>""", extra=extra)

def notes(x, b):
    """香調介紹：產品放左側（products），右側文字：title 香名、name 品名、story 一段描述、tiers: [[標籤, 香調]]、color 香名色"""
    rows = "".join(f'<div style="display:flex;align-items:baseline;padding:20px 0;border-top:2px solid rgba(47,42,38,.16)"><span class="sub" style="width:300px;flex:none;font-size:46px">{a}</span><span style="font-size:54px;white-space:nowrap">{t}</span></div>' for a, t in b["tiers"])
    return x.page(b, f"""<div class="copy" style="left:{b.get('left', 820)}px;top:{b.get('top', 70)}px;width:{b.get('width', 1080)}px">
<div style="display:flex;align-items:baseline;gap:32px"><span style="font-size:150px;line-height:1.04;letter-spacing:0;color:{b.get('color', x.ink)}">{b['title']}</span><span class="sub" style="font-size:50px;white-space:nowrap">{b['name']}</span></div>
<div style="font-size:48px;line-height:1.5;margin:22px 0 34px;text-wrap:balance">{b['story']}</div>
<div style="width:100%;border-bottom:2px solid rgba(47,42,38,.16)">{rows}</div></div>""")

def grid(x, b):
    """商品推薦格：左側標題，右側拱門卡片自動等分，每張卡片放一件產品、品名與價格
    title、en、note、items: [{cut, name, price, use, h}]；name 最多兩行，用 <br> 指定斷行；price 省略時顯示 cta（預設「查看商品 →」）"""
    w, h = b["size"]
    n = len(b["items"])
    x0, x1, gap, top = b.get("cards_left", 640), w - 60, 30, 70
    cw = (x1 - x0 - gap * (n - 1)) / n
    lefts = [x0 + i * (cw + gap) for i in range(n)]
    card_h = h - top - 60
    shelf = top + card_h * 0.6
    extra = [placed(it, l + cw / 2, shelf, b.get("product_h", 440)) for it, l in zip(b["items"], lefts)]
    cards = "".join(f'<div class="abs" style="left:{l:.0f}px;top:{top}px;width:{cw:.0f}px;height:{card_h}px;background:rgba(251,248,243,.94);border-radius:{cw / 2:.0f}px {cw / 2:.0f}px 18px 18px"></div>' for l in lefts)
    def price(it):
        if it.get("price"):
            return f'<div style="font-size:64px;letter-spacing:0;margin-top:10px;color:{x.accent}">{it["price"]}</div>'
        return f'<div class="sub" style="font-size:46px;margin-top:18px">{it.get("cta", "查看商品 →")}</div>'
    texts = "".join(f'<div class="abs" style="left:{l:.0f}px;top:{shelf + 20:.0f}px;width:{cw:.0f}px;text-align:center"><div style="height:125px;display:flex;align-items:flex-end;justify-content:center;font-size:48px;line-height:1.3">{it["name"]}</div>{price(it)}</div>' for it, l in zip(b["items"], lefts))
    note = f'<div class="sub" style="font-size:46px;line-height:1.5;margin-top:30px">{b["note"]}</div>' if b.get("note") else ""
    return x.page(b, f"""<div class="copy" style="left:90px;top:{b.get('top', 250)}px;width:{x0 - 140}px">{logo(80)}
<div style="font-size:104px;line-height:1.2;margin-top:30px;white-space:nowrap">{b['title']}</div>
<div class="sub" style="font-size:46px;letter-spacing:.12em;margin-top:8px">{b['en']}</div>{note}</div>{texts}""", under=cards, extra=extra)

def feature(x, b):
    """主打單品：產品放右側（products），左側 tag 標籤、title（價格 price 接在右邊）、en、points: [[項目, 說明]]（兩行一組）"""
    pts = "".join(f'<div style="padding:14px 0 16px;border-top:2px solid rgba(47,42,38,.16)"><div style="font-size:52px;line-height:1.3;white-space:nowrap">{a}</div><div class="sub" style="font-size:46px;line-height:1.3;white-space:nowrap">{t}</div></div>' for a, t in b["points"])
    price = f'<span style="font-size:72px;letter-spacing:0;color:{x.accent}">{b["price"]}</span>' if b.get("price") else ""
    return x.page(b, f"""<div class="copy" style="left:110px;top:{b.get('top', 64)}px;width:{b.get('width', 1000)}px">
<span class="pill">{b['tag']}</span>
<div style="display:flex;align-items:baseline;gap:44px;margin-top:20px"><span style="font-size:112px;line-height:1.16;white-space:nowrap">{b['title']}</span>{price}</div>
<div class="sub" style="font-size:48px;letter-spacing:.1em;margin:4px 0 24px">{b['en']}</div>
<div style="width:100%;border-bottom:2px solid rgba(47,42,38,.16)">{pts}</div></div>""")

TEMPLATES = dict(promo=promo, home=home, lead=lead, series=series, scent=scent, tile=tile, guide=guide, notes=notes, grid=grid, feature=feature)

def html_of(x, b):
    doc = b["tpl"](x, b)
    small = [int(v) for v in re.findall(r"font-size:(\d+)px", doc) if int(v) < MIN_FONT]
    if small:
        raise ValueError(f"{b['file']} 字級低於 {MIN_FONT}px：{small}")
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
