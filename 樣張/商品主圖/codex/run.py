# 用法：python3 樣張/商品主圖/codex/run.py a b ...；每個名稱各跑一次，輸出 02-<名稱>.png
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import ROOT, codex_image, run_all

D = ROOT / "樣張" / "商品主圖" / "codex"
REFS = [ROOT / "品牌資料/官方產品照/midnight-護手霜50ml-外盒.jpg", ROOT / "品牌資料/官方產品照/5pm-護手霜50ml-外盒.jpg",
        ROOT / "樣張/商品主圖/SW19_商品主圖_02_護手霜50ml_1000x1000.png", ROOT / "品牌資料/客戶來件/官方旗艦-20261112.png"]

def run(name):
    target = D / f"02-{name}.png"
    prompt = (D / "prompt-02.txt").read_text(encoding="utf-8").replace("02-@@.png", f"02-{name}.png")
    res = codex_image(prompt, REFS, D / f"02-{name}.result.txt")
    if res is None:
        return name, "逾時"
    return name, "完成" if target.exists() else f"失敗 exit={res[0]} {res[1][-300:]}"

for r in run_all(run, sys.argv[1:]):
    print(*(("錯誤", r) if isinstance(r, Exception) else r), flush=True)
