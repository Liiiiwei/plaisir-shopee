"""情境BN 預覽拼版（用法：python3 樣張/bn_sheet.py 輸出.png 01 02 ...；BN=情境BN-v2 改看其他版本）：每個品項一列，左寬圖右方圖"""
import os
from pathlib import Path
import sys

from PIL import Image


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2:
        raise SystemExit("用法：python3 樣張/bn_sheet.py <輸出.png> <編號...>")
    D = Path(__file__).resolve().parent / os.environ.get("BN", "情境BN")
    out, nos = args[0], args[1:]
    s = Image.new("RGB", (1000 + 10 + 500, len(nos) * 510), "white")
    for k, n in enumerate(nos):
        w = next(D.glob(f"SW19_情境BN_{n}_*_2000x1000.png"))
        q = next(D.glob(f"SW19_情境BN_{n}_*_1000x1000.png"))
        s.paste(Image.open(w).resize((1000, 500)), (0, k * 510))
        s.paste(Image.open(q).resize((500, 500)), (1010, k * 510))
    s.save(out)


if __name__ == "__main__":
    main()
