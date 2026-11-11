"""依使用者參考圖分層重排成 1200×360：python3 樣張/build_ad_reference_v4.py。"""
from PIL import Image
from common import ROOT, screenshot

OUT = ROOT / "樣張/v4/廣告版位-20261110"
SOURCE = OUT / "素材/使用者提供_88折參考_2352x1008.jpg"
NAME = "SW19_88折_參考圖分層重排_1200x360"


def fragment(rect, height):
    """用 CSS 視窗取出原圖局部，整張來源保持同一等比縮放。"""
    x, y, w, h = rect
    scale = height / h
    width = w * scale
    return (f'<div class="fragment" style="width:{width:.3f}px;height:{height}px">'
            f'<img alt="參考圖贈品照片" src="素材/{SOURCE.name}" '
            f'style="width:{2352 * scale:.3f}px;height:{1008 * scale:.3f}px;'
            f'left:{-x * scale:.3f}px;top:{-y * scale:.3f}px"></div>')


def main():
    with Image.open(SOURCE) as im:
        assert im.size == (2352, 1008), "來源構圖改變時需重測局部取景座標"
    sample = fragment((1620, 166, 102, 222), 88)
    cream = fragment((1614, 476, 112, 232), 88)
    doc = '''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>SW19 全館88折｜依參考圖重新排版 1200 × 360</title><style>
@font-face{font-family:Noto;src:url(../../../.context/fonts/NotoSansCJKtc-VF.otf);font-weight:100 900}
@font-face{font-family:Mont;src:url(../../../.context/fonts/Montserrat-VF.ttf);font-weight:100 900}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1200px;height:360px;overflow:hidden;background:#F5EFE5;color:#292420;font-family:Mont,Noto,sans-serif;font-weight:500}
.photo{position:absolute;left:0;top:0;width:268px;height:360px;overflow:hidden}
.photo img{position:absolute;width:940.8px;height:403.2px;left:0;top:-16px}
.blend{position:absolute;left:254px;top:0;width:32px;height:360px;background:linear-gradient(90deg,rgba(245,239,229,0),#F5EFE5)}
.header{position:absolute;left:294px;top:19px;width:394px;height:39px;display:flex;justify-content:center;align-items:center;gap:17px}
.header img{height:34px;display:block}.header span{font-size:29px;letter-spacing:.035em;white-space:nowrap}
.sale{position:absolute;left:294px;top:77px;width:394px;height:205px;border-radius:15px;background:linear-gradient(145deg,#9C5F50 0%,#85493F 45%,#653A35 100%);box-shadow:0 10px 20px rgba(82,49,38,.2);color:#FFF9E9}
.sale-line{position:absolute;left:0;top:11px;width:100%;height:145px;display:flex;align-items:baseline;justify-content:center;gap:12px}
.sale-label{font-size:35px;white-space:nowrap}.sale-number{font-size:146px;letter-spacing:-.055em;line-height:1.06;font-weight:650}
.cta{position:absolute;bottom:16px;left:50%;transform:translateX(-50%);padding:5px 22px;background:linear-gradient(130deg,rgba(255,221,191,.19),rgba(255,221,191,.08));border:1px solid rgba(255,240,217,.07);border-radius:30px;font-size:19px;line-height:1.35;white-space:nowrap}
.gift{position:absolute;left:710px;width:466px;height:124px;background:linear-gradient(135deg,#FFFCF6,#F8F1E8);border-radius:13px;box-shadow:0 8px 17px rgba(99,72,49,.11);display:flex;align-items:center;padding:13px 17px;gap:18px}
.fragment{position:relative;overflow:hidden;flex:none;mix-blend-mode:multiply;mask-image:linear-gradient(90deg,transparent,#000 15%,#000 85%,transparent),linear-gradient(transparent,#000 4%,#000 96%,transparent);mask-composite:intersect}.fragment img{position:absolute;max-width:none}
.gift-copy{flex:1;min-width:0}.tag{display:inline-block;padding:3px 10px;border-radius:5px;background:linear-gradient(135deg,#995B4D,#794139);color:#FFF8EF;font-size:18px;font-weight:600;line-height:1.3;white-space:nowrap}
.gift-title{font-size:24px;line-height:1.2;margin-top:8px;white-space:nowrap;letter-spacing:.01em}.gift-meta{font-size:21px;color:#776C61;line-height:1.2;margin-top:6px;white-space:nowrap}
.coupons{position:absolute;left:294px;top:299px;width:882px;height:45px;border-radius:6px;background:linear-gradient(110deg,#55483D,#483F37);box-shadow:0 5px 12px rgba(79,57,40,.11);display:flex;align-items:center;color:#FFF9ED}
.coupon{width:50%;height:26px;display:flex;align-items:center;justify-content:center;gap:12px;white-space:nowrap}.coupon+.coupon{border-left:1px solid rgba(245,224,198,.22)}
.threshold{font-size:18px;color:#EDE3D3}.coupon-value{font-size:18px;display:flex;align-items:center;gap:6px}.coupon-value strong{font-size:28px;font-weight:650;letter-spacing:-.03em;color:#FFE7B1}
</style></head><body>
<div class="photo"><img alt="參考圖中的香水、護手霜與石檯，等比例取景" src="素材/SOURCE_NAME"></div><div class="blend"></div>
<div class="header"><img alt="SW19" src="../../../品牌資料/logo/SW19-logo-黑.svg"><span>雙11開館慶</span></div>
<div class="sale"><div class="sale-line"><span class="sale-label">全館</span><span class="sale-number">88</span><span class="sale-label">折</span></div><div class="cta">立即選購 →</div></div>
<div class="gift" style="top:20px">SAMPLE<div class="gift-copy"><div class="tag">滿 NT$499 贈</div><div class="gift-title">迷你淡香精單入體驗</div><div class="gift-meta">0.8ml ｜ 市價 NT$100</div></div></div>
<div class="gift" style="top:158px">CREAM<div class="gift-copy"><div class="tag">滿 NT$3,000 贈</div><div class="gift-title">護手霜 10ml</div><div class="gift-meta">市價 NT$250</div></div></div>
<div class="coupons"><div class="coupon"><span class="threshold">滿 NT$2,000</span><span class="coupon-value">領券再折 <strong>NT$200</strong></span></div><div class="coupon"><span class="threshold">滿 NT$4,000</span><span class="coupon-value">領券再折 <strong>NT$400</strong></span></div></div>
</body></html>'''.replace("SOURCE_NAME", SOURCE.name).replace("SAMPLE", sample).replace("CREAM", cream)
    path = OUT / f"{NAME}.html"
    path.write_text(doc)
    png = screenshot(path, OUT / f"{NAME}.png", (1200, 360))
    with Image.open(png) as im:
        assert im.size == (1200, 360)
        im.convert("RGB").save(OUT / f"{NAME}.jpg", quality=95, optimize=True, subsampling=0)
    print(png)


if __name__ == "__main__":
    main()
