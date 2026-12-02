"""產出 V2 寬圖與方圖總覽拼圖至 .context/v2-wide.jpg、.context/v2-sq.jpg。"""
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def build_sheets(src_dir=None, out_dir=None):
    src_dir = Path(src_dir) if src_dir is not None else HERE / "v2"
    out_dir = Path(out_dir) if out_dir is not None else ROOT / ".context"
    out_dir.mkdir(parents=True, exist_ok=True)
    fs = sorted(src_dir.glob("雙11開館-*.png"))
    wide, sq = [], []
    for f in fs:
        with Image.open(f) as im:
            if im.size[0] == 2000:
                wide.append(f)
            elif im.size[0] == 1000:
                sq.append(f)

    W, H = 640, 320
    cols = 3
    wide_rows = max(1, (len(wide) + cols - 1) // cols)
    wide_sheet = Image.new("RGB", (cols * W, wide_rows * H), "white")
    for i, f in enumerate(wide):
        with Image.open(f) as im:
            tile = im.convert("RGB").resize((W - 6, H - 6))
        wide_sheet.paste(tile, ((i % cols) * W + 3, (i // cols) * H + 3))
    wide_out = out_dir / "v2-wide.jpg"
    wide_sheet.save(wide_out, quality=88)

    sq_cols = 4
    sq_rows = max(1, (len(sq) + sq_cols - 1) // sq_cols)
    sq_sheet = Image.new("RGB", (sq_cols * 480, sq_rows * 480), "white")
    for i, f in enumerate(sq):
        with Image.open(f) as im:
            tile = im.convert("RGB").resize((474, 474))
        sq_sheet.paste(tile, ((i % sq_cols) * 480 + 3, (i // sq_cols) * 480 + 3))
    sq_out = out_dir / "v2-sq.jpg"
    sq_sheet.save(sq_out, quality=88)
    return wide_out, sq_out


if __name__ == "__main__":
    build_sheets()
