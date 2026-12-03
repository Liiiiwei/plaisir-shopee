"""5pm 系列與 Midnight 小香水重新選圖提案。

用法：.context/venv/bin/python 樣張/情境BN-v2/選圖/repick_sheet.py
每列一品項，左到右為 現行成品（寬圖）、首選原圖、備選原圖。
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DRIVE = ROOT / "品牌資料/客戶來件/drive-情境素材-20261113"
BN = ROOT / "樣張/情境BN-v2"
FONT = ROOT / ".context/fonts/NotoSansCJKtc-VF.otf"

ROWS = [
    ("03", "5pm 迷你淡香精 0.8ml", "5PM/s_0069.jpg", "5PM/s_0113.jpg", "白底粉玫瑰，小樣合成斜躺花間；左側白底好延伸好疊字"),
    ("08", "5pm 淡香精 50ml", "5PM/s_0028.jpg", "5PM/s_0126.jpg", "小蒼蘭＋玫瑰＋50ml 原拍，正好對上文案「綠葉與小蒼蘭、玫瑰」"),
    ("13", "5pm 淡香精 12ml", "5PM/sw1655.jpg", "5PM/sw1666.jpg", "芭蕾鞋木地板，出門約會前的悸動；地上 50ml 換成 12ml"),
    ("23", "5pm 香氛護手禮盒組", "5PM/s_0078.jpg", "5PM/s_0206.jpg", "玫瑰花盒的送禮感；盒中換成 12ml＋白色 10ml 護手霜"),
    ("24", "5pm 香水及護手霜組合", "5PM/SW19 5pm 護手霜 (50ml)_形象圖 (2).jpg", "5PM/s_0100.jpg", "粉底長枝玫瑰＋護手霜與外盒，旁邊加入 50ml 淡香精"),
    ("04", "Midnight 迷你淡香精 0.8ml", "MIDNIGHT/sw_1785.jpg", "MIDNIGHT/sw_1062.jpg", "口金包俯拍，小樣隨身放包包；包內物件換成 0.8ml 小樣"),
    ("14", "Midnight 淡香精 12ml", "MIDNIGHT/sw_1747 2.jpg", "MIDNIGHT/sw_1753.jpg", "金色葉形托盤裡就是 Midnight 12ml 原拍，不用合成，只延伸背景"),
]
H, GAP, LABEL = 420, 14, 300


def font(s):
    if not FONT.exists():
        return ImageFont.load_default()
    f = ImageFont.truetype(str(FONT), s)
    try:
        f.set_variation_by_axes([600])
    except (OSError, ValueError):
        pass
    return f


def thumb(p):
    im = Image.open(p)
    im.draft("RGB", (H * 3, H * 3))
    im = ImageOps.exif_transpose(im).convert("RGB")
    return im.resize((int(im.width * H / im.height), H), Image.LANCZOS)


def main():
    cells = []
    for no, name, pick, alt, why in ROWS:
        cur = next(BN.glob(f"SW19_情境BN_{no}_*_2000x1000.png"))
        cells.append((no, name, why, [thumb(cur), thumb(DRIVE / pick), thumb(DRIVE / alt)], [cur.name, pick, alt]))
    W = LABEL + max(sum(t.width + GAP for t in c[3]) for c in cells)
    HEAD = 70
    s = Image.new("RGB", (W, HEAD + len(cells) * (H + 70 + GAP)), "white")
    d = ImageDraw.Draw(s)
    x0 = LABEL
    offsets = [0, cells[0][3][0].width + GAP, cells[0][3][0].width + cells[0][3][1].width + 2 * GAP]
    for i, t in enumerate(["現行成品", "首選原圖", "備選原圖"]):
        d.text((x0 + offsets[i], 18), t, fill="#222", font=font(34))
    for r, (no, name, why, ims, names) in enumerate(cells):
        y = HEAD + r * (H + 70 + GAP)
        d.text((20, y + 10), no, fill="#222", font=font(56))
        words, line, yy = list(name), "", y + 90
        for ch in words:
            if d.textlength(line + ch, font=font(28)) > LABEL - 40:
                d.text((20, yy), line, fill="#222", font=font(28))
                yy += 38
                line = ""
            line += ch
        d.text((20, yy), line, fill="#222", font=font(28))
        x = LABEL
        for t, n in zip(ims, names, strict=True):
            s.paste(t, (x, y))
            d.text((x, y + H + 6), Path(n).name[:40], fill="#666", font=font(22))
            x += t.width + GAP
        d.text((LABEL, y + H + 34), why, fill="#8A3A5A", font=font(26))
    out = HERE / "提案-重選-5pm-Midnight.jpg"
    s.save(out, quality=88)
    print(out, s.size)


if __name__ == "__main__":
    main()
