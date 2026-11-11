"""第二張參考圖排版重整：python3 樣張/build_ad_reference_v2b.py。
版面分三列：上方品牌列、中段折扣與贈品並排、底部券額帶；左側香水照片貫穿上方兩列。"""
from PIL import Image
from common import ROOT, screenshot

OUT = ROOT / "樣張/v4/廣告版位-20261110"
SOURCE = OUT / "素材/使用者提供_88折參考_第二版_2352x1008.jpg"
NAME = "SW19_88折_參考圖分層重排_第二版_排版重整_1200x360"


def fragment(rect, height):
    x, y, w, h = rect
    scale = height / h
    return (f'<div class="fragment" style="width:{w * scale:.3f}px;height:{height}px">'
            f'<img alt="第二版參考圖贈品照片" src="素材/{SOURCE.name}" '
            f'style="width:{2352 * scale:.3f}px;height:{1008 * scale:.3f}px;'
            f'left:{-x * scale:.3f}px;top:{-y * scale:.3f}px"></div>')


GIFT = '''<svg class="icon" width="18" height="20" viewBox="0 0 28 30" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="3" y="11" width="22" height="6" rx="1"/><path d="M5 17v11h18V17M14 11v17M14 11C5 11 5 3 9 3c3 0 5 8 5 8Zm0 0c9 0 9-8 5-8-3 0-5 8-5 8Z"/></svg>'''
TICKET = '''<svg width="22" height="28" viewBox="0 0 26 34" fill="none" stroke="#E9C894" stroke-width="1.8"><path d="M5 2h6c0 5 5 5 5 0h5v10c-5 0-5 7 0 7v13h-5c0-5-5-5-5 0H5V19c5 0 5-7 0-7Z"/><path d="m13 12 1.4 3 3.3.4-2.4 2.3.7 3.2-3-1.6-3 1.6.7-3.2-2.4-2.3 3.3-.4Z"/></svg>'''


def main():
    with Image.open(SOURCE) as im:
        assert im.size == (2352, 1008)
    doc = '''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>SW19 88折廣告｜第二版排版重整｜1200 × 360</title><style>
@font-face{font-family:Noto;src:url(../../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}
@font-face{font-family:Mont;src:url(../../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1200px;height:360px;overflow:hidden;background:linear-gradient(90deg,#EFE8DE,#F3EEE6 60%,#F5F1EA);color:#28231F;font-family:Mont,Noto,sans-serif;font-weight:500}
.photo{position:absolute;left:0;top:0;width:244px;height:312px;overflow:hidden;mask-image:linear-gradient(90deg,#000 84%,transparent),linear-gradient(#000 86%,transparent);mask-composite:intersect}
.photo img{position:absolute;left:0;top:-40px;width:1034.88px;height:443.52px}
.header{position:absolute;left:272px;right:24px;top:16px;height:36px;display:flex;align-items:center;gap:16px;white-space:nowrap}
.header img{display:block;height:31px}.event{font-size:28px;line-height:1;letter-spacing:.02em}
.header .rule{flex:1;height:1px;background:#B7A592;margin:0 4px}.tagline{font-size:19px;letter-spacing:.06em;color:#5A4D40}
.sale{position:absolute;left:272px;top:64px;width:496px;height:228px;color:#FFF9ED}
.blob{position:absolute;inset:0;background:linear-gradient(145deg,#8C4E43,#723E36 75%,#69392F);border-radius:58% 42% 46% 54% / 52% 44% 56% 48%;transform:rotate(-3deg)}
.sale-line{position:absolute;top:2px;left:0;width:100%;display:flex;align-items:baseline;justify-content:center;gap:12px}
.label{font-size:36px;white-space:nowrap}.number{font-size:156px;font-weight:650;line-height:1;letter-spacing:-.055em}
.special{position:absolute;left:0;top:154px;width:100%;text-align:center;font-size:13px;letter-spacing:.4em;color:#E6D3C4;font-weight:400}
.cta{position:absolute;left:50%;top:176px;transform:translateX(-50%);background:#FBF5E9;color:#4C342A;border-radius:40px;width:176px;height:36px;display:flex;align-items:center;justify-content:center;gap:22px;font-size:20px;font-weight:600;white-space:nowrap}.cta span{font-size:26px;line-height:1;font-weight:500}
.gift-card{position:absolute;left:796px;width:380px;height:110px;border-radius:12px;background:linear-gradient(145deg,#FFFCF7,#F9F4EC);box-shadow:0 2px 10px rgba(105,72,55,.08);display:flex;align-items:center;padding:0 16px 0 14px;gap:16px}
.fragment{position:relative;flex:none;overflow:hidden;mix-blend-mode:multiply;mask-image:linear-gradient(90deg,transparent,#000 12%,#000 88%,transparent),linear-gradient(transparent,#000 3%,#000 97%,transparent);mask-composite:intersect}.fragment img{position:absolute;max-width:none}
.chip{display:inline-flex;align-items:center;gap:7px;color:#8C4E43;font-size:18px;font-weight:650;white-space:nowrap}.icon{flex:none}
.gift-title{margin-top:6px;font-size:25px;line-height:1.15;white-space:nowrap}.gift-meta{margin-top:5px;font-size:18px;line-height:1.2;color:#807467;white-space:nowrap}
.coupons{position:absolute;left:24px;top:304px;width:1152px;height:42px;background:linear-gradient(100deg,#67483B,#574237);border-radius:8px;display:flex;align-items:center;color:#FFF7E8}
.coupon{width:50%;height:28px;display:flex;align-items:center;justify-content:center;gap:18px;white-space:nowrap}.coupon+.coupon{border-left:1px solid #B49478}
.threshold{font-size:20px}.divider{width:1px;height:23px;background:#B49478;margin:0 6px}.coupon-value{font-size:20px;display:flex;align-items:center;gap:8px}.coupon-value strong{font-size:30px;font-weight:650;letter-spacing:-.025em;color:#F2D29F}
</style></head><body>
<div class="photo"><img alt="第二版參考圖中的香水與石檯，等比例取景" src="素材/SOURCE_NAME"></div>
<div class="header"><img alt="SW19" src="../../../品牌資料/logo/SW19-logo-黑.svg"><div class="event">雙11開館慶</div><div class="rule"></div><div class="tagline">氣味，讓日常更特別</div></div>
<div class="sale"><div class="blob"></div><div class="sale-line"><span class="label">全館</span><span class="number">88</span><span class="label">折</span></div><div class="special">SPECIAL OFFER</div><div class="cta">立即選購 <span>›</span></div></div>
<div class="gift-card" style="top:64px">SAMPLE<div><div class="chip">GIFT_ICON滿 NT$499 贈</div><div class="gift-title">迷你淡香精單入體驗</div><div class="gift-meta">0.8ml ｜ 市價 NT$100</div></div></div>
<div class="gift-card" style="top:182px">CREAM<div><div class="chip">GIFT_ICON滿 NT$3,000 贈</div><div class="gift-title">護手霜 10ml</div><div class="gift-meta">市價 NT$250</div></div></div>
<div class="coupons"><div class="coupon">TICKET_ICON<span class="threshold">滿 NT$2,000</span><span class="divider"></span><span class="coupon-value">領券再折 <strong>NT$200</strong></span></div><div class="coupon">TICKET_ICON<span class="threshold">滿 NT$4,000</span><span class="divider"></span><span class="coupon-value">領券再折 <strong>NT$400</strong></span></div></div>
</body></html>'''
    doc = (doc.replace("SOURCE_NAME", SOURCE.name).replace("GIFT_ICON", GIFT)
           .replace("TICKET_ICON", TICKET)
           .replace("SAMPLE", fragment((1715, 158, 102, 214), 88))
           .replace("CREAM", fragment((1710, 545, 98, 200), 88)))
    path = OUT / f"{NAME}.html"
    path.write_text(doc)
    png = screenshot(path, OUT / f"{NAME}.png", (1200, 360))
    with Image.open(png) as im:
        assert im.size == (1200, 360)
        im.convert("RGB").save(OUT / f"{NAME}.jpg", quality=95, optimize=True, subsampling=0)
    print(png)


if __name__ == "__main__":
    main()
