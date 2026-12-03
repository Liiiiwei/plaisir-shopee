"""情境BN 對比掃描（用法：python3 樣張/contrast_scan.py [檔名關鍵字...]）：每張 banner 另渲一張「只有文字、純黑字白底」的遮罩，
再到成品 PNG 量每行字的字色與字周圍背景的 WCAG 對比"""
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from common import run_all, screenshot  # noqa: E402

D = ROOT / "情境BN"
OUT = ROOT / "情境BN" / ".contrast"
MASK_CSS = (
    "<style>html,body{background:#fff!important}body>*:not(.copy){visibility:hidden!important}"
    ".copy *{color:#000!important;text-shadow:none!important}.copy img{visibility:hidden!important}"
    '.copy span[style*="width:2px"],.copy div[style*="height:6px"]{visibility:hidden!important}</style>'
)


def rl(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def analyze_mask(mask_img, prod_img, stem):
    """依文字遮罩與成品圖計算每行字的 WCAG 對比度（純函式，方便測試）"""
    m = np.asarray(mask_img.convert("L")) < 128
    img = np.asarray(prod_img.convert("RGB")).astype(float)
    mi = Image.fromarray((m * 255).astype(np.uint8))
    core = np.asarray(mi.filter(ImageFilter.MinFilter(3))) > 0
    d2 = np.asarray(mi.filter(ImageFilter.MaxFilter(5))) > 0
    d8 = np.asarray(mi.filter(ImageFilter.MaxFilter(17))) > 0
    ring = d8 & ~d2
    # 依列分行
    on = m.any(1)
    lines = []
    y = 0
    H = len(on)
    while y < H:
        if on[y]:
            s = y
            while y < H and on[y]:
                y += 1
            if y - s >= 8:
                lines.append((s, y))
        y += 1
    L = rl(img)
    rows = []
    for i, (a, b) in enumerate(lines):
        c = core[a:b]
        r = ring[max(0, a - 8):b + 8]
        if c.sum() < 20 or not r.any():
            continue
        lt = np.median(L[a:b][c])
        lr = L[max(0, a - 8):b + 8][r]
        lb = np.median(lr)
        lo = np.percentile(lr, 10) if lt < lb else np.percentile(lr, 90)
        cr = (max(lt, lb) + 0.05) / (min(lt, lb) + 0.05)
        worst = (max(lt, lo) + 0.05) / (min(lt, lo) + 0.05)
        rows.append(dict(file=stem[10:], line=i, y=int(a), h=int(b - a), cr=round(float(cr), 2), worst=round(float(worst), 2)))
    return rows


def scan_one(html_path):
    size = tuple(int(v) for v in re.search(r"_(\d+)x(\d+)\.html$", html_path.name).groups())
    mh = OUT / html_path.name
    mh.write_text(html_path.read_text(encoding="utf-8").replace('<base href="../">', f'<base href="{D.as_uri()}/">') + MASK_CSS, encoding="utf-8")
    mp = OUT / (html_path.stem + ".png")
    last_err = None
    for _ in range(3):
        try:
            screenshot(mh, mp, size)
            break
        except Exception as e:
            last_err = e
            print("重試", html_path.name, type(e).__name__, flush=True)
    else:
        raise last_err
    with Image.open(mp) as mask_im, Image.open(D / (html_path.stem + ".png")) as prod_im:
        return analyze_mask(mask_im, prod_im, html_path.stem)


def main(argv=None):
    keys = list(sys.argv[1:] if argv is None else argv)
    OUT.mkdir(exist_ok=True)
    htmls = [h for h in sorted((D / "html").glob("SW19_情境BN_*.html")) if not keys or any(k in h.name for k in keys)]
    rows = []
    failed = 0
    for res in run_all(scan_one, htmls):
        if isinstance(res, Exception):
            failed += 1
            print("錯誤", res, flush=True)
        else:
            rows.extend(res)
    with open(OUT / "report.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    for r in sorted(rows, key=lambda r: r["cr"])[:40]:
        print(f"{r['cr']:5.2f} {r['worst']:5.2f}  {r['file']}  行{r['line']} y={r['y']} h={r['h']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
