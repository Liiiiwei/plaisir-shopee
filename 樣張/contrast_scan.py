"""情境BN 對比掃描（用法：python3 樣張/contrast_scan.py [檔名關鍵字...]）：每張 banner 另渲一張「只有文字、純黑字白底」的遮罩，
再到成品 PNG 量每行字的字色與字周圍背景的 WCAG 對比"""
import sys, json, re
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from common import screenshot
D = ROOT / '情境BN'
OUT = ROOT / '情境BN' / '.contrast'
OUT.mkdir(exist_ok=True)
MASK_CSS = ('<style>html,body{background:#fff!important}body>*:not(.copy){visibility:hidden!important}'
            '.copy *{color:#000!important;text-shadow:none!important}.copy img{visibility:hidden!important}'
            '.copy span[style*="width:2px"],.copy div[style*="height:6px"]{visibility:hidden!important}</style>')
def rl(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]
keys = sys.argv[1:]
rows = []
for html in sorted((D / 'html').glob('SW19_情境BN_*.html')):
    if keys and not any(k in html.name for k in keys): continue
    size = tuple(int(v) for v in re.search(r'_(\d+)x(\d+)\.html$', html.name).groups())
    mh = OUT / html.name
    mh.write_text(html.read_text(encoding='utf-8').replace('<base href="../">', f'<base href="{D.as_uri()}/">') + MASK_CSS, encoding='utf-8')
    mp = OUT / (html.stem + '.png')
    for _ in range(3):
        try:
            screenshot(mh, mp, size); break
        except Exception as e:
            print('重試', html.name, type(e).__name__)
    m = np.asarray(Image.open(mp).convert('L')) < 128
    img = np.asarray(Image.open(D / (html.stem + '.png')).convert('RGB')).astype(float)
    mi = Image.fromarray((m * 255).astype(np.uint8))
    core = np.asarray(mi.filter(ImageFilter.MinFilter(3))) > 0
    d2 = np.asarray(mi.filter(ImageFilter.MaxFilter(5))) > 0
    d8 = np.asarray(mi.filter(ImageFilter.MaxFilter(17))) > 0
    ring = d8 & ~d2
    # 依列分行
    on = m.any(1); lines = []; y = 0; H = len(on)
    while y < H:
        if on[y]:
            s = y
            while y < H and on[y]: y += 1
            if y - s >= 8: lines.append((s, y))
        y += 1
    L = rl(img)
    for i, (a, b) in enumerate(lines):
        c = core[a:b]; r = ring[max(0, a - 8):b + 8]
        if c.sum() < 20: continue
        lt = np.median(L[a:b][c]); lr = L[max(0, a - 8):b + 8][r]
        lb = np.median(lr); lo = np.percentile(lr, 10) if lt < lb else np.percentile(lr, 90)
        cr = (max(lt, lb) + .05) / (min(lt, lb) + .05)
        worst = (max(lt, lo) + .05) / (min(lt, lo) + .05)
        rows.append(dict(file=html.stem[10:], line=i, y=int(a), h=int(b - a), cr=round(float(cr), 2), worst=round(float(worst), 2)))
json.dump(rows, open(OUT / 'report.json', 'w'), ensure_ascii=False, indent=1)
for r in sorted(rows, key=lambda r: r['cr'])[:40]:
    print(f"{r['cr']:5.2f} {r['worst']:5.2f}  {r['file']}  行{r['line']} y={r['y']} h={r['h']}")
