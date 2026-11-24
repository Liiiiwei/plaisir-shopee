# 用法：/Users/Mac365/Developer/JOIN-plaisir-shopee/.context/venv/bin/python 樣張/情境圖-使用情境/preview.py
# 把 bg/ 的 6 張寬圖排成兩欄一張 預覽.jpg，缺圖的格子留灰
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
IDS = ["8am-50-w", "3pm-50-w", "5pm-50-w", "midnight-50-w", "midnight-wash-w", "3pm-lotion-w"]
TW, TH, GAP, LABEL = 800, 400, 16, 28
sheet = Image.new("RGB", (2 * TW + GAP, 3 * (TH + LABEL)), "white")
draw = ImageDraw.Draw(sheet)
for i, name in enumerate(IDS):
    x, y = (i % 2) * (TW + GAP), (i // 2) * (TH + LABEL)
    draw.text((x + 6, y + 8), name, fill="red")
    p = HERE / "bg" / f"{name}.png"
    tile = Image.open(p).convert("RGB").resize((TW, TH)) if p.exists() else Image.new("RGB", (TW, TH), "#ccc")
    sheet.paste(tile, (x, y + LABEL))
sheet.save(HERE / "預覽.jpg", quality=85)
print(sheet.size)
