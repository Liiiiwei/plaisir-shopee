"""情境BN v2 選圖提案拼圖。

讀同資料夾的「選圖表.md」，每個品項一列：
首選裁 2:1（寬 600）、首選裁 1:1（寬 300）、備選縮圖（高 300），
並以半透明白框標出文字區；超出原圖的裁切範圍以斜線底標示「需延伸背景」。

用法（專案根目錄）：
    .context/venv/bin/python 樣張/情境BN-v2/選圖/proposal_sheet.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

Image.MAX_IMAGE_PIXELS = None

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
SRC = PROJECT / '品牌資料/客戶來件/drive-情境素材-20261113'
FONT_PATH = PROJECT / '.context/fonts/NotoSansCJKtc-VF.otf'
TABLE = HERE / '選圖表.md'

W2, H2 = 600, 300      # 2:1 裁切預覽
S1 = 300               # 1:1 裁切預覽
BH = 300               # 備選縮圖高
LABEL_W = 230
GAP = 16
ROW_H = 300 + 44       # 圖高＋圖下說明列
BG = (246, 244, 240)
INK = (47, 42, 38)
SUB = (110, 100, 92)


def font(size, weight='Regular'):
    if not FONT_PATH.exists():
        return ImageFont.load_default()
    f = ImageFont.truetype(str(FONT_PATH), size)
    try:
        f.set_variation_by_name(weight)
    except (OSError, ValueError):
        pass
    return f


def placeholder(w, h, text, f_text):
    """無法裁切（例如改由他版生成或缺檔）時繪製佔位格"""
    tile = hatch(w, h)
    d = ImageDraw.Draw(tile)
    d.rectangle([0, 0, w - 1, h - 1], outline=(170, 162, 154), width=2)
    lines = wrap(text, f_text, w - 32, d)
    ty = max(16, (h - len(lines) * 24) // 2)
    for line in lines:
        tw = d.textlength(line, font=f_text)
        d.text(((w - tw) / 2, ty), line, fill=INK, font=f_text)
        ty += 24
    return tile


def parse_table():
    rows = []
    for line in TABLE.read_text(encoding='utf-8').splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) != 8 or not cells[0].isdigit():
            continue
        no, name, main, alt, box2, box1, todo, why = cells
        rows.append({
            'no': no, 'name': name, 'main': main, 'alt': alt,
            'box2': tuple(int(v) for v in box2.split(',')),
            'box1': tuple(int(v) for v in box1.split(',')),
            'todo': todo, 'why': why,
        })
    return rows


def oriented_size(path):
    im = Image.open(path)
    w, h = im.size
    if im.getexif().get(274, 1) in (5, 6, 7, 8):
        w, h = h, w
    return w, h


def load_scaled(path, scale):
    """以 JPEG draft 快速縮小讀入；回傳影像與實際縮放比。"""
    ow, oh = oriented_size(path)
    im = Image.open(path)
    if im.format == 'JPEG' and scale < 1:
        im.draft('RGB', (max(1, int(im.size[0] * scale)), max(1, int(im.size[1] * scale))))
    im = ImageOps.exif_transpose(im).convert('RGB')
    return im, im.size[0] / ow


def hatch(w, h):
    """延伸背景區的斜線底。"""
    tile = Image.new('RGB', (w, h), (225, 225, 225))
    d = ImageDraw.Draw(tile)
    for k in range(-h, w, 14):
        d.line([(k, 0), (k + h, h)], fill=(196, 196, 196), width=3)
    return tile


def render_crop(im, k, box, out_w, out_h):
    """box 為原圖座標；k 為 im 相對原圖的縮放比。"""
    x, y, w, h = box
    bx = [round(v * k) for v in (x, y, x + w, y + h)]
    canvas = hatch(bx[2] - bx[0], bx[3] - bx[1])
    sx0, sy0 = max(bx[0], 0), max(bx[1], 0)
    sx1, sy1 = min(bx[2], im.size[0]), min(bx[3], im.size[1])
    if sx1 > sx0 and sy1 > sy0:
        canvas.paste(im.crop((sx0, sy0, sx1, sy1)), (sx0 - bx[0], sy0 - bx[1]))
    return canvas.resize((out_w, out_h), Image.LANCZOS)


def text_zone(img, rect):
    """半透明白底＋白框標文字區。rect 為比例 (x0, y0, x1, y1)。"""
    w, h = img.size
    r = [int(rect[0] * w), int(rect[1] * h), int(rect[2] * w) - 1, int(rect[3] * h) - 1]
    over = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    d.rectangle(r, fill=(255, 255, 255, 70), outline=(255, 255, 255, 235), width=3)
    return Image.alpha_composite(img.convert('RGBA'), over).convert('RGB')


def upscale_note(box, out_w):
    """裁切框實際原圖寬度不足時回報放大倍率（以正式 2000／1000 寬計）。"""
    return out_w / box[2]


def wrap(text, f, width, draw):
    lines, cur = [], ''
    for ch in text:
        if draw.textlength(cur + ch, font=f) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def build(rows, out_path, title):
    alt_w = 460
    sheet_w = LABEL_W + W2 + S1 + alt_w + GAP * 5
    head_h = 96
    sheet = Image.new('RGB', (sheet_w, head_h + ROW_H * len(rows) + GAP), BG)
    d = ImageDraw.Draw(sheet)
    f_title, f_no, f_name = font(30, 'Bold'), font(34, 'Bold'), font(19, 'Medium')
    f_small, f_cap = font(15), font(14)
    d.text((GAP, 18), title, fill=INK, font=f_title)
    cx2 = LABEL_W + GAP * 2
    cx1 = cx2 + W2 + GAP
    cxa = cx1 + S1 + GAP
    d.text((cx2, 66), '首選 2:1（左 45% 文字區）', fill=SUB, font=f_small)
    d.text((cx1, 66), '首選 1:1（上 35% 文字區）', fill=SUB, font=f_small)
    d.text((cxa, 66), '備選', fill=SUB, font=f_small)

    for i, r in enumerate(rows):
        y = head_h + i * ROW_H
        # 列首：編號、品名、需處理
        d.text((GAP, y), r['no'], fill=INK, font=f_no)
        ty = y + 46
        for line in wrap(r['name'], f_name, LABEL_W - 4, d):
            d.text((GAP, ty), line, fill=INK, font=f_name)
            ty += 26
        ty += 6
        for line in wrap('需處理：' + r['todo'], f_small, LABEL_W - 4, d):
            d.text((GAP, ty), line, fill=(150, 70, 60) if r['todo'] != '無' else SUB, font=f_small)
            ty += 21

        # 首選：一次讀入足夠解析度，裁兩種比例；若無原圖或裁切框為 0 改繪佔位格
        main = SRC / r['main']
        valid_box = r['box2'][2] > 0 and r['box2'][3] > 0 and r['box1'][2] > 0 and r['box1'][3] > 0
        if valid_box and main.exists():
            need = max(W2 / r['box2'][2], S1 / r['box1'][2]) * 1.6
            im, k = load_scaled(main, min(1.0, need))
            c2 = text_zone(render_crop(im, k, r['box2'], W2, H2), (0, 0, 0.45, 1))
            c1 = text_zone(render_crop(im, k, r['box1'], S1, S1), (0, 0, 1, 0.35))
            up2 = upscale_note(r['box2'], 2000)
            up1 = upscale_note(r['box1'], 1000)
            cap = f"{r['main']}　縮放 2:1 {up2:.2f}×／1:1 {up1:.2f}×"
        else:
            note = f"{r['main']}（{r['todo']}）" if r['todo'] and r['todo'] != '無' else r['main']
            c2 = placeholder(W2, H2, note, f_small)
            c1 = placeholder(S1, S1, note, f_small)
            cap = f"{r['main']}（無裁切框，改繪佔位格）"
        sheet.paste(c2, (cx2, y))
        sheet.paste(c1, (cx1, y))
        d.text((cx2, y + H2 + 4), cap[:80], fill=SUB, font=f_cap)

        # 備選縮圖
        alt = SRC / r['alt']
        if alt.exists():
            alt_im, _ = load_scaled(alt, 0.15)
            alt_im.thumbnail((alt_w, BH))
            sheet.paste(alt_im, (cxa, y))
        else:
            sheet.paste(placeholder(alt_w, BH, f"缺備選：{r['alt']}", f_small), (cxa, y))
        d.text((cxa, y + BH + 4), r['alt'][-48:], fill=SUB, font=f_cap)

        if i:
            d.line([(GAP, y - 8), (sheet_w - GAP, y - 8)], fill=(220, 214, 206), width=1)

    sheet.save(out_path, quality=88)
    print(out_path)


def main():
    rows = parse_table()
    if len(rows) != 24:
        raise ValueError(f'選圖表應有 24 列，讀到 {len(rows)} 列')
    build(rows[:12], HERE / '提案-01-12.jpg', 'SW19 情境BN v2 選圖提案｜01–12（斜線底＝需延伸背景）')
    build(rows[12:], HERE / '提案-13-24.jpg', 'SW19 情境BN v2 選圖提案｜13–24（斜線底＝需延伸背景）')


if __name__ == '__main__':
    main()
