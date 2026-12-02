# 用法：python3 樣張/build.py <版本> [檔名關鍵字...]
# 四層合成：情境底圖 → 柔和投影 → 官方照去背（玻璃以 multiply 透出場景）→ HTML 疊官方 Logo 與文字
# 每一版的內容都在 樣張/<版本>-layout.json：主題色、投影預設、每張圖的版型、文字、產品擺位
# 開新版：cp 樣張/v3-layout.json 樣張/v4-layout.json，改內容後執行 python3 樣張/build.py v4
# 版型（tpl）寫在本檔下方；要新版型就加一個函式並登記到 TEMPLATES
import json
import os
import re
import sys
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

    def layer(self, kind, cut):
        """50ml 瓶分層（glass／solid）依序找本版、v3 的 cut/<kind>"""
        for d in (self.dir, V3):
            f = d / "cut" / kind / f"{cut}.png"
            if f.exists():
                return f
        raise FileNotFoundError(f"找不到分層去背圖 {kind}/{cut}.png，先執行 python3 樣張/cutout.py {cut}")

    def product(self, p):
        file = self.trim(p["cut"])
        w, h = cut_size(file)
        H = p["h"]
        W = w * H / h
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
            glass = self.rel(self.layer("glass", p["cut"]))
            solid = self.rel(self.layer("solid", p["cut"]))
            return out + (f'<img class="abs mul" style="{box}" src="{glass}">'
                          f'<img class="abs" style="{box};{grade}" src="{solid}">')
        return out + f'<img class="abs" style="{box};{grade}" src="{src}">'

    def page(self, b, body, ink=None, sub=None):
        w, h = b["size"]
        ink, sub, accent = ink or self.ink, sub or self.sub, self.accent
        products = "".join(self.product(p) for p in b.get("products", []))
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
</style><img class="bg" style="{b.get('bg_style','')}" src="{b.get('bgdir','bg')}/{b['bg']}.png">{b.get('veil','')}{products}{body}"""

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

def scene(x, b):
    """情境圖：Logo＋tag 標籤、name 商品名（<em> 標色）、色條、intro 介紹（每行一句，第一句標色）
    hl 是該香的淺底文字色；left、top 決定文字區位置；寬圖字級自動放大給手機讀；dark 用於深色照片（淺色字）
    背景較暗或較花時調 veil_a（白霧濃度）、veil_hold（維持全濃度的範圍百分比）；veil_dir 設角度改用線性白霧（90 由左往右、180 由上往下），veil_fade 是下緣開始淡出的位置百分比"""
    wide = b["size"][0] >= 2000
    hl = b.get("hl", x.accent)

    def size(k, s, w):
        return b.get(k, w if wide else s)
    lines = "".join(f'<div style="white-space:nowrap{";color:" + hl if i == 0 else ""}">{t}</div>' for i, t in enumerate(b["intro"]))
    tag = (f'<span style="width:2px;align-self:stretch;margin:4px 0;background:{hl};opacity:.5"></span>'
           f'<span style="font-size:{size("tag_size", 46, 50)}px;letter-spacing:.16em;color:{hl}">{b["tag"]}</span>') if b.get("tag") else ""
    dark = b.get("dark")  # 深色照片：淺色字、深色光暈與暗霧、白色 Logo
    glow = "0 0 18px rgba(20,16,14,.75),0 0 40px rgba(20,16,14,.45)" if dark else "0 0 18px rgba(255,252,247,.9),0 0 40px rgba(255,252,247,.6)"
    fog = (lambda a: f"rgba(20,16,14,{a})") if dark else (lambda a: f"rgba(255,252,247,{a})")
    a, hold = b.get('veil_a', .62), b.get('veil_hold', 0)
    if b.get('veil_dir') is not None:  # 線性白霧：寬圖由左往右、方圖由上往下淡出，比圓形自然
        veil = (f'<div class="abs" style="left:0;top:0;width:{size("veil_w", 1000, 1500)}px;height:{size("veil_h", 1000, 1000)}px;'
                f'background:linear-gradient({b["veil_dir"]}deg,{fog(a)} {hold}%,{fog(0)});'
                f'-webkit-mask-image:linear-gradient(180deg,#000 {b.get("veil_fade", 72)}%,transparent)"></div>')  # 下緣淡出，不刷白桌面
    else:
        veil = (f'<div class="abs" style="left:{b.get('left', 80) - 160}px;top:{b.get('top', 80) - 140}px;width:{size('veil_w', 1100, 1500)}px;height:{size('veil_h', 760, 900)}px;'
                f'background:radial-gradient(closest-side,{fog(a)} {hold}%,{fog(0)})"></div>')
    b = dict(b, veil=b.get('veil', '') + veil)  # 白霧放在產品下層，不罩到產品
    tone = ".scene{color:#FBF7F2}.scene .sub{color:#E8E0D6}" if dark else ""
    return x.page(b, f"""<style>.scene em{{font-style:normal;color:{hl}}}{tone}</style>
<div class="copy scene" style="left:{b.get('left', 80)}px;top:{b.get('top', 80)}px;text-shadow:{glow}">
<div style="display:flex;align-items:center;gap:24px">{logo(size('logo', 50, 64), white=bool(dark))}{tag}</div>
<div style="font-size:{size('name_size', 80, 112)}px;font-weight:600;line-height:1.18;margin-top:{size('gap', 26, 34)}px;white-space:nowrap;text-shadow:{glow}{"" if dark else ",0 6px 18px rgba(70,50,40,.22)"}">{b['name']}</div>
<div style="width:{size('bar', 120, 160)}px;height:6px;border-radius:3px;background:linear-gradient(90deg,{hl} 55%,{hl}00);margin-top:{size('gap', 26, 34)}px"></div>
<div class="sub" style="font-size:{size('intro_size', 48, 60)}px;line-height:{b.get('lh', 1.55)};margin-top:{size('gap', 22, 30)}px;letter-spacing:.05em">{lines}</div></div>""")

def listing(x, b):
    """蝦皮商品主圖：右上官方旗艦章（品牌方提供的圖檔）；title、subtitle 置中標題（選填）；labels 產品下方香味標籤 [{x, en, zh, color}]（選填）
    產品去背圖已帶官方原影（listing_cut.py），不另畫投影；彩色布景的產品才用 contact 補貼地影"""
    badge = ('<img class="abs" style="right:34px;top:26px;width:250px" src="../../品牌資料/logo/SW19-官方旗艦-黑.png">')
    title = ""
    if b.get("title") or b.get("subtitle"):
        main_html = (
            f'<div style="position:relative;font-size:{b.get("title_size", 96)}px;font-weight:700;line-height:1.1;font-family:Noto">'
            f'<span class="abs" style="left:-14px;right:-14px;bottom:4px;height:34%;background:{b.get("hl", x.accent)};opacity:.55"></span>'
            f'<span style="position:relative">{b["title"]}</span></div>'
        ) if b.get("title") else ""
        sub_html = (
            f'<div style="display:flex;align-items:center;gap:22px;margin-top:20px;font-family:Noto;font-size:46px;color:#3C3B3A;white-space:nowrap">'
            f'<span style="width:70px;height:2px;background:#3C3B3A"></span>{b["subtitle"]}<span style="width:70px;height:2px;background:#3C3B3A"></span></div>'
        ) if b.get("subtitle") else ""
        title = (
            f'<div class="copy" style="left:0;right:0;top:{b.get("top", 150)}px;align-items:center;text-align:center">'
            f'{main_html}{sub_html}</div>'
        )
    labels = b.get("labels", [])
    top = b.get("label_top", 740)
    cols = "".join(f'<div class="abs" style="left:{lb["x"] - 120}px;top:{top}px;width:240px;display:flex;flex-direction:column;align-items:center">'
                   f'<div style="font-size:46px;font-weight:600;font-style:italic;line-height:1.1;white-space:nowrap">{lb["en"]}</div>'
                   f'<div style="width:64px;height:5px;border-radius:3px;background:{lb["color"]};margin:12px 0 10px"></div>'
                   f'<div class="sub" style="font-family:Noto;font-size:46px;letter-spacing:.04em;white-space:nowrap">{lb["zh"]}</div></div>' for lb in labels)
    rules = "".join(f'<div class="abs" style="left:{(a["x"] + c["x"]) / 2 - 1}px;top:{top + 84}px;width:2px;height:62px;background:#D6D5D3"></div>'
                    for a, c in zip(labels, labels[1:], strict=False))
    return x.page(b, badge + title + cols + rules)

TEMPLATES = dict(promo=promo, home=home, lead=lead, series=series, scent=scent, tile=tile, scene=scene, listing=listing)


def html_of(x, b):
    doc = b["tpl"](x, b)
    small = [float(v) for v in re.findall(r"font-size:\s*(\d+(?:\.\d+)?)px", doc) if float(v) < MIN_FONT]
    if small:
        fmt = [int(v) if v.is_integer() else v for v in small]
        raise ValueError(f"{b['file']} 字級低於 {MIN_FONT}px：{fmt}")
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

def needed_cuts(x, items):
    """僅收集本次建置會用到、且不由本版獨立提供去背圖的品項"""
    needed = []
    seen = set()
    for b in items:
        for p in b.get("products", []):
            cut = p["cut"]
            if cut in seen:
                continue
            seen.add(cut)
            local_trim = (x.dir / "cut" / "trim" / f"{cut}.png").exists()
            if cut == "擴香":
                if not local_trim:
                    needed.append(cut)
            elif cut in BOTTLES:
                local_layers = all((x.dir / "cut" / k / f"{cut}.png").exists() for k in ("glass", "solid"))
                if not (local_trim and local_layers):
                    needed.append(cut)
            elif not local_trim and not (V3 / "cut" / "trim" / f"{cut}.png").exists():
                needed.append(cut)
    return needed


def main():
    if len(sys.argv) < 2:
        raise SystemExit("用法：python3 樣張/build.py <版本> [檔名關鍵字...]")
    version, *keys = sys.argv[1:]
    spec = load(version)
    x = Builder(version, spec)
    (x.dir / "html").mkdir(parents=True, exist_ok=True)
    items = [b for b in spec["banners"] if not keys or any(k in b["file"] for k in keys)]
    cuts = needed_cuts(x, items)
    if cuts:
        prepare_cuts(cuts)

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
