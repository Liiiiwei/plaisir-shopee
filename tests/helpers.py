"""測試共用：把 樣張/ 加進匯入路徑（腳本之間用 `from common import …` 互相匯入）"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "樣張"
sys.dont_write_bytecode = True
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
