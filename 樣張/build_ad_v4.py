"""重排 V4 88 折主視覺為 1200 × 360：python3 樣張/build_ad_v4.py。"""
from PIL import Image
from common import ROOT, screenshot
from compose_v4 import product

OUT = ROOT / "樣張" / "v4" / "廣告版位-20261110"
NAME = "SW19_V4_雙11開館慶88折_1200x360_廣告版位_電商強化"


def main():
    OUT.mkdir(exist_ok=True)
    products = "".join(product(p) for p in [
        dict(cut="midnight-淡香精50ml", h=270, cx=130, bottom=310,
             contact=.35, cast=[-60, .08, 12, .18]),
        dict(cut="midnight-護手霜", h=138, cx=257, bottom=312,
             contact=.3, cast=[-60, .08, 10, .16]),
    ])
    doc = '''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>SW19 雙11開館慶 88 折｜1200 × 360</title><base href="../">
<style>
@font-face{font-family:Noto;src:url(../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}
@font-face{font-family:Mont;src:url(../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1200px;height:360px;overflow:hidden;background:#F3EDE4;color:#2F2A26;font-family:Mont,Noto,sans-serif;font-weight:500}
.abs{position:absolute}.mul{mix-blend-mode:multiply}
.photo{position:absolute;left:0;top:0;width:338px;height:360px;overflow:hidden}
.photo-bg{position:absolute;left:0;top:0;width:720px;height:360px}
.header{position:absolute;left:338px;top:33px;width:346px;height:34px;display:flex;align-items:center;justify-content:center;gap:18px}
.header img{height:32px;display:block}.event{font-size:28px;letter-spacing:.04em;white-space:nowrap}
.discount{position:absolute;left:328px;top:89px;width:360px;height:168px;display:flex;align-items:center;justify-content:center;gap:9px;color:#FFF9F0;background:#793D38;border-radius:10px;box-shadow:0 5px 12px rgba(86,49,41,.12)}
.discount .label{font-size:32px;white-space:nowrap;padding-top:56px}.discount .num{font-size:157px;line-height:1;letter-spacing:-.055em;font-weight:600;margin-top:-9px}
.gift{position:absolute;left:724px;width:448px;height:110px;display:flex;align-items:center;gap:16px;padding:10px 12px;background:#FFFCF7;border:1px solid #E6D8CB;border-radius:8px}
.gift-photo{position:relative;flex:none;width:40px;height:80px;overflow:hidden}.gift-photo img{position:absolute;max-width:none}
.gift-title{font-size:24px;line-height:1.25;white-space:nowrap;margin-top:5px}.gift-meta{font-size:19px;line-height:1.3;margin-top:5px;color:#6B6158;white-space:nowrap}
.gift-label{display:inline-block;font-size:16px;line-height:1.3;color:#FFF9F0;background:#793D38;padding:3px 8px;border-radius:3px;letter-spacing:.02em;font-weight:600}
.cta{position:absolute;left:554px;top:232px;font-size:16px;font-weight:500;color:#FFF9F0;letter-spacing:.02em}
.coupons{position:absolute;left:328px;top:278px;width:844px;height:58px;display:flex;align-items:center;background:#4A4038;color:#FFFDF8;border-radius:4px}
.ticket{flex:1;height:34px;display:flex;align-items:center;justify-content:center;gap:14px}.ticket+.ticket{border-left:1px solid rgba(255,255,255,.3)}
.threshold{font-size:19px;line-height:1.3;color:#ECE4DA;white-space:nowrap}.coupon-value{font-size:19px;line-height:1.25;white-space:nowrap;display:flex;align-items:center;gap:7px}.coupon-value strong{font-size:29px;font-weight:600;color:#FFE4B4;letter-spacing:-.025em}
</style></head><body>
<div class="photo"><img class="photo-bg" alt="V4 淺米色光影背景" src="bg/h01.png">PRODUCTS</div>
<div class="abs" style="left:282px;top:0;width:56px;height:360px;background:linear-gradient(90deg,rgba(243,237,228,0),#F3EDE4)"></div>
<div class="header"><img alt="SW19" src="../../品牌資料/logo/SW19-logo-黑.svg"><div class="event">雙11開館慶</div></div>
<div class="discount"><span class="label">全館</span><span class="num">88</span><span class="label">折</span></div>
<div class="gift" style="top:24px">
<div class="gift-photo"><img alt="0.8ml 迷你淡香精示意" style="height:80px;left:5px;top:0" src="cut/gifts/8am-迷你淡香精0.8ml-去背.png"></div>
<div><div class="gift-label">滿 NT$499 贈</div><div class="gift-title">迷你淡香精單入體驗</div><div class="gift-meta">0.8ml ｜ 市價 NT$100</div></div></div>
<div class="gift" style="top:146px">
<div class="gift-photo"><img alt="護手霜贈品示意" style="height:95px;left:-12px;top:-7px" src="cut/gifts/midnight-護手霜10ml-去背.png"></div>
<div><div class="gift-label">滿 NT$3,000 贈</div><div class="gift-title">護手霜 10ml</div><div class="gift-meta">市價 NT$250</div></div></div>
<div class="cta">立即選購 →</div>
<div class="coupons"><div class="ticket"><div class="threshold">滿 NT$2,000</div><div class="coupon-value">領券再折 <strong>NT$200</strong></div></div>
<div class="ticket"><div class="threshold">滿 NT$4,000</div><div class="coupon-value">領券再折 <strong>NT$400</strong></div></div></div>
</body></html>'''.replace("PRODUCTS", products)
    path = OUT / f"{NAME}.html"
    path.write_text(doc)
    png = screenshot(path, OUT / f"{NAME}.png", (1200, 360))
    with Image.open(png) as im:
        assert im.size == (1200, 360)
        im.convert("RGB").save(OUT / f"{NAME}.jpg", quality=95, optimize=True, subsampling=0)
    print(png)


if __name__ == "__main__":
    main()
