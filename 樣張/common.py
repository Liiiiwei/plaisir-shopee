# 樣張腳本共用：路徑、Chrome 截圖、Codex 生圖呼叫、平行執行、預覽拼圖與廣告裁切
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "樣張"
WORKERS = int(os.environ.get("WORKERS", 4))
CODEX_TIMEOUT = 420


@lru_cache(maxsize=4)
def _find_chrome(env_chrome):
    """依序找 $CHROME、macOS 預設位置、PATH 上的 Chrome／Chromium"""
    candidates = [
        env_chrome,
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        *(shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise SystemExit("找不到 Chrome：請安裝 Google Chrome，或用環境變數 CHROME 指定執行檔路徑")


def find_chrome():
    return _find_chrome(os.environ.get("CHROME"))


def screenshot(html, out, size):
    """用無頭 Chrome 把 HTML 截成指定尺寸的 PNG；失敗或尺寸不符時直接報錯，不留下舊圖冒充新圖"""
    html, out = Path(html), Path(out)
    w, h = size
    out.unlink(missing_ok=True)
    p = subprocess.run(
        [
            find_chrome(),
            "--headless",
            f"--screenshot={out}",
            f"--window-size={w},{h}",
            "--force-device-scale-factor=1",
            "--hide-scrollbars",
            "--virtual-time-budget=5000",
            html.as_uri(),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if p.returncode != 0 or not out.exists():
        raise RuntimeError(f"{html.name} 截圖失敗 exit={p.returncode}\n{p.stderr[-1500:]}")
    with Image.open(out) as im:
        if im.size != (w, h):
            raise RuntimeError(f"{html.name} 截圖尺寸錯誤：預期 {w}x{h}，實際 {im.size[0]}x{im.size[1]}")
    return out


def codex_image(prompt, refs, result_txt):
    """把提示詞交給 Codex CLI 生圖；回傳 (returncode, 輸出)，逾時回傳 None"""
    cmd = ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(ROOT)]
    for r in refs:
        cmd += ["-i", str(r)]
    cmd += ["-o", str(result_txt), "-"]
    try:
        p = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=CODEX_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None
    return p.returncode, p.stdout[-3000:] + p.stderr[-3000:]


def run_all(fn, items):
    """平行執行，結果依原順序產出；單項失敗只印錯誤，不中斷其他項"""
    def safe(x):
        try:
            return fn(x)
        except Exception as e:
            return e

    with ThreadPoolExecutor(WORKERS) as ex:
        yield from ex.map(safe, items)


def make_preview_sheet(folder, ids, cols=2, tile_size=(800, 400), gap=16, label_h=28, out_name="預覽.jpg"):
    """把 folder/bg/ 的寬圖排成格狀預覽圖，缺圖的格子留灰"""
    folder = Path(folder)
    tw, th = tile_size
    rows = max(1, (len(ids) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * tw + (cols - 1) * gap, rows * (th + label_h)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, name in enumerate(ids):
        x, y = (i % cols) * (tw + gap), (i // cols) * (th + label_h)
        draw.text((x + 6, y + 8), name, fill="red")
        p = folder / "bg" / f"{name}.png"
        if p.exists():
            with Image.open(p) as im:
                tile = im.convert("RGB").resize((tw, th))
        else:
            tile = Image.new("RGB", (tw, th), "#ccc")
        sheet.paste(tile, (x, y + label_h))
    out = folder / out_name
    sheet.save(out, quality=85)
    return out, sheet.size


def css_fragment(src_name, src_size, rect, height, alt="參考圖贈品照片"):
    """用 CSS 視窗取出參考圖局部，保持同一等比縮放"""
    sw, sh = src_size
    x, y, w, h = rect
    scale = height / h
    return (
        f'<div class="fragment" style="width:{w * scale:.3f}px;height:{height}px">'
        f'<img alt="{alt}" src="素材/{src_name}" '
        f'style="width:{sw * scale:.3f}px;height:{sh * scale:.3f}px;'
        f'left:{-x * scale:.3f}px;top:{-y * scale:.3f}px"></div>'
    )


def render_ad_jpg(out_dir, name, doc, size):
    """寫出廣告版位 HTML，截成 PNG 並轉存高畫質 JPG"""
    out_dir = Path(out_dir)
    path = out_dir / f"{name}.html"
    path.write_text(doc, encoding="utf-8")
    png = screenshot(path, out_dir / f"{name}.png", size)
    with Image.open(png) as im:
        im.convert("RGB").save(out_dir / f"{name}.jpg", quality=95, optimize=True, subsampling=0)
    return png
