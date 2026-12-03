# 用法：.context/venv/bin/python 樣張/情境圖-使用情境/preview.py
# 把 bg/ 的 6 張寬圖排成兩欄一張 預覽.jpg，缺圖的格子留灰
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import make_preview_sheet  # noqa: E402

IDS = ["8am-50-w", "3pm-50-w", "5pm-50-w", "midnight-50-w", "midnight-wash-w", "3pm-lotion-w"]

if __name__ == "__main__":
    _, size = make_preview_sheet(HERE, IDS)
    print(size)
