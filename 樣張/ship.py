"""改一張素材後的固定步驟收成一支；提交只加這個版本的資料夾與兩個設定檔，不碰其他檔。

用法：
  .context/venv/bin/python 樣張/ship.py 情境BN-v2 04 21          重排、匯出、版面檢查、預覽拼版，並寫出讀回指令
  .context/venv/bin/python 樣張/ship.py 情境BN-v2 --commit "feat: …"   讀回通過後：提交並推上 main
"""
import json
import os
from pathlib import Path
import subprocess
import sys

import measure

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PY = sys.executable
FOOTER = "Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"


def run(*cmd, **kw):
    print("$", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT, check=True, **kw)


def ship(bn, nos):
    ctx = ROOT / ".context"
    ctx.mkdir(parents=True, exist_ok=True)
    keys = [f"_{n}_" for n in nos]
    run(PY, str(HERE / "build.py"), bn, *keys)
    run(PY, str(HERE / "export.py"), bn, *keys)
    jpgs = sorted(str(p) for n in nos for p in (HERE / bn / "上架").glob(f"SW19_情境BN_{n}_*.jpg") if " " not in p.name)
    vc = subprocess.run(
        [PY, str(Path.home() / ".claude/scripts/visual-check.py"), *jpgs, "--out-dir", str(ctx / f"vc-{bn}")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    summary = [line for line in vc.stdout.splitlines() if line.startswith("error:")]
    detail = summary[0] if summary else (vc.stdout.strip()[-300:] or vc.stderr.strip()[-300:])
    print("版面檢查：", detail or f"exit={vc.returncode}")
    sheet = ctx / f"預覽-{bn}-{'-'.join(nos)}.jpg"
    run(PY, str(HERE / "bn_sheet.py"), str(sheet), *nos, env={**os.environ, "BN": bn})
    print("預覽：", sheet)
    prompt = readback_prompt(bn, nos, jpgs)
    out = ctx / f"讀回指令-{bn}-{'-'.join(nos)}.md"
    out.write_text(prompt, encoding="utf-8")
    print("讀回指令：", out)
    return vc.returncode


def readback_prompt(bn, nos, jpgs):
    """依範本填入受審檔、官方原照、官方產品照、尺寸基準；特別交代留給派工時補"""
    spec = json.loads((HERE / f"{bn}-bg.json").read_text(encoding="utf-8"))
    refs = {}
    for it in spec["items"]:
        no = it["id"].split("-")[0]
        if no in nos:
            refs.setdefault(no, set()).update(it["refs"])
    lines = []
    for no in nos:
        lines.append(f"- {no}：")
        lines += [f"  - 受審：`{p}`" for p in jpgs if f"_{no}_" in p]
        lines += [f"  - 參考：`{ROOT / r}`" for r in sorted(refs.get(no, []))]
    sizes = "\n".join(f"- {line}" for line in measure.brief([*jpgs, *(r for v in refs.values() for r in v)]))
    tpl = (HERE / "讀回範本.md").read_text(encoding="utf-8")
    return tpl.replace("{{檔案}}", "\n".join(lines)).replace("{{尺寸}}", sizes).replace("{{根目錄}}", str(ROOT))


def commit(bn, message):
    paths = [f"樣張/{bn}", f"樣張/{bn}-bg.json", f"樣張/{bn}-layout.json"]
    run("git", "add", *[p for p in paths if (ROOT / p).exists()])
    run("git", "commit", "-q", "-m", f"{message}\n\n{FOOTER}")
    run("git", "push", "-q", "origin", "HEAD:main")
    run("git", "log", "--oneline", "-1")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2:
        raise SystemExit((__doc__ or "用法見檔頭").strip())
    bn = args.pop(0)
    if args[0] == "--commit":
        if len(args) < 2 or not args[1].strip():
            raise SystemExit("用法：ship.py <版本> --commit \"<提交訊息>\"")
        commit(bn, args[1])
        return 0
    return ship(bn, args)


if __name__ == "__main__":
    sys.exit(main())
