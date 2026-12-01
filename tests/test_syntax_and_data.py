"""語法與資料檔檢查：所有 Python 腳本能編譯、所有 JSON 能解析、版面設定引用的版型與投影預設都存在"""
import json
import unittest

from tests.helpers import ROOT, SCRIPTS

SKIP_DIRS = {".git", ".context", "__pycache__"}


def files(suffix):
    return sorted(p for p in ROOT.rglob(f"*{suffix}") if not SKIP_DIRS & set(p.relative_to(ROOT).parts))


class SyntaxTest(unittest.TestCase):
    def test_all_python_files_compile(self):
        found = files(".py")
        self.assertGreater(len(found), 20, "找到的 Python 檔太少，路徑可能壞了")
        for p in found:
            with self.subTest(file=str(p.relative_to(ROOT))):
                compile(p.read_text(encoding="utf-8"), str(p), "exec")


class DataTest(unittest.TestCase):
    def test_all_json_files_parse(self):
        found = files(".json")
        self.assertGreater(len(found), 10)
        for p in found:
            with self.subTest(file=str(p.relative_to(ROOT))):
                json.loads(p.read_text(encoding="utf-8"))

    def test_layouts_reference_known_templates_and_presets(self):
        import build

        layouts = sorted(SCRIPTS.glob("*-layout.json"))
        self.assertTrue(layouts)
        for p in layouts:
            spec = json.loads(p.read_text(encoding="utf-8"))
            for key in ("ink", "sub", "paper", "accent"):
                self.assertIn(key, spec["theme"], f"{p.name} theme 缺 {key}")
            names = [b["file"] for b in spec["banners"]]
            self.assertEqual(len(names), len(set(names)), f"{p.name} 有重複的檔名")
            for b in spec["banners"]:
                with self.subTest(layout=p.name, banner=b["file"]):
                    self.assertIn(b["tpl"], build.TEMPLATES)
                    w, h = b["size"]
                    self.assertTrue(isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0)
                    for prod in b.get("products", []):
                        for name in prod.get("use", []):
                            self.assertIn(name, spec.get("presets", {}))

    def test_bg_specs_have_required_fields(self):
        specs = sorted(SCRIPTS.glob("*-bg.json"))
        self.assertTrue(specs)
        for p in specs:
            spec = json.loads(p.read_text(encoding="utf-8"))
            ids = [x["id"] for x in spec["items"]]
            self.assertEqual(len(ids), len(set(ids)), f"{p.name} 有重複的 id")
            for x in spec["items"]:
                with self.subTest(spec=p.name, id=x["id"]):
                    self.assertTrue(x["prompt"].strip())
                    self.assertIn("ratio", x)
                    for r in x.get("refs", []):
                        self.assertTrue((ROOT / r).exists(), f"參考圖不存在：{r}")
                    if not x.get("holds_product"):
                        self.assertIn("tail", spec)


if __name__ == "__main__":
    unittest.main()
