# 樣張腳本共用：路徑、Chrome 截圖、Codex 生圖呼叫、平行執行
import os, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "樣張"
WORKERS = int(os.environ.get("WORKERS", 4))
CODEX_TIMEOUT = 420

def find_chrome():
    """依序找 $CHROME、macOS 預設位置、PATH 上的 Chrome／Chromium"""
    candidates = [os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  *(shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"))]
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise SystemExit("找不到 Chrome：請安裝 Google Chrome，或用環境變數 CHROME 指定執行檔路徑")

def screenshot(html, out, size):
    """用無頭 Chrome 把 HTML 截成指定尺寸的 PNG；失敗時直接報錯，不留下舊圖冒充新圖"""
    w, h = size
    out.unlink(missing_ok=True)
    p = subprocess.run([find_chrome(), "--headless", f"--screenshot={out}", f"--window-size={w},{h}", "--force-device-scale-factor=1",
                        "--hide-scrollbars", "--virtual-time-budget=5000", html.as_uri()], capture_output=True, text=True, timeout=120)
    if not out.exists():
        raise RuntimeError(f"{html.name} 截圖失敗 exit={p.returncode}\n{p.stderr[-1500:]}")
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

def stale(target, *sources):
    """目標不存在、或任一來源比它新就需要重做；容許 2 秒誤差，剛 clone 下來的檔案不會被誤判"""
    if not target.exists():
        return True
    t = target.stat().st_mtime + 2
    return any(Path(s).stat().st_mtime > t for s in sources)

def run_all(fn, items):
    """平行執行，結果依原順序產出；單項失敗只印錯誤，不中斷其他項"""
    def safe(x):
        try:
            return fn(x)
        except Exception as e:
            return e
    with ThreadPoolExecutor(WORKERS) as ex:
        yield from ex.map(safe, items)
