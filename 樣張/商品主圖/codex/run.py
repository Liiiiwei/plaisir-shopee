"""護手霜主圖 Codex 生圖批次執行。

用法：python3 樣張/商品主圖/codex/run.py a b ...；每個名稱各跑一次，輸出 02-<名稱>.png
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import ROOT, codex_image, run_all  # noqa: E402

D = ROOT / "樣張" / "商品主圖" / "codex"
REFS = [
    ROOT / "品牌資料/官方產品照/midnight-護手霜50ml-外盒.jpg",
    ROOT / "品牌資料/官方產品照/5pm-護手霜50ml-外盒.jpg",
    ROOT / "樣張/商品主圖/SW19_商品主圖_02_護手霜50ml_1000x1000.png",
    ROOT / "品牌資料/客戶來件/官方旗艦-20261112.png",
]


def run(name):
    missing = [str(r) for r in REFS if not r.exists()]
    if missing:
        return name, f"缺少參考圖：{', '.join(missing)}", False
    target = D / f"02-{name}.png"
    prompt = (D / "prompt-02.txt").read_text(encoding="utf-8").replace("02-@@.png", f"02-{name}.png")
    res = codex_image(prompt, REFS, D / f"02-{name}.result.txt")
    if res is None:
        return name, "逾時", False
    if target.exists():
        return name, "完成", True
    return name, f"失敗 exit={res[0]} {res[1][-300:]}", False


def main(argv=None):
    names = list(sys.argv[1:] if argv is None else argv)
    if not names:
        raise SystemExit("用法：python3 樣張/商品主圖/codex/run.py <名稱...>")
    failed = 0
    for r in run_all(run, names):
        if isinstance(r, Exception):
            failed += 1
            print("錯誤", r, flush=True)
        else:
            name, status, ok = r
            if not ok:
                failed += 1
            print(name, status, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
