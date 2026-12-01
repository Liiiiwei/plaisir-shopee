"""build.py：版面設定 → HTML 這一段（不需要 Chrome、字型、Codex）"""
import re
import unittest

from tests.helpers import SCRIPTS

import build


def versions():
    return sorted(p.name[: -len("-layout.json")] for p in SCRIPTS.glob("*-layout.json"))


class ExpandTest(unittest.TestCase):
    def test_presets_apply_in_order_and_own_fields_win(self):
        presets = {"A": {"contact": 0.1, "grade": "a"}, "B": {"contact": 0.2}}
        out = build.expand({"cut": "x", "use": ["A", "B"], "grade": "own"}, presets)
        self.assertEqual(out, {"contact": 0.2, "grade": "own", "cut": "x"})

    def test_without_use_returns_fields_unchanged(self):
        self.assertEqual(build.expand({"cut": "x", "h": 500}, {}), {"cut": "x", "h": 500})

    def test_unknown_preset_raises(self):
        with self.assertRaises(KeyError):
            build.expand({"use": ["沒有這個"]}, {})


class LoadTest(unittest.TestCase):
    def test_missing_layout_exits_with_hint(self):
        with self.assertRaises(SystemExit) as cm:
            build.load("不存在的版本")
        self.assertIn("不存在的版本-layout.json", str(cm.exception))


class HtmlTest(unittest.TestCase):
    def test_every_banner_renders_html_with_existing_assets(self):
        """每一版每一張圖都能產出 HTML，而且 HTML 引用的底圖、去背圖、Logo 都在 repo 裡"""
        total = 0
        for v in versions():
            spec = build.load(v)
            x = build.Builder(v, spec)
            for b in spec["banners"]:
                with self.subTest(version=v, banner=b["file"]):
                    doc = build.html_of(x, b)
                    w, h = b["size"]
                    self.assertIn(f"width:{w}px;height:{h}px", doc)
                    srcs = re.findall(r'src="([^"]+)"', doc)
                    self.assertTrue(srcs)
                    for s in srcs:  # <base href="../">：相對於版本資料夾
                        self.assertTrue((x.dir / s).resolve().exists(), f"引用的檔案不存在：{s}")
                    total += 1
        self.assertGreater(total, 0)

    def test_font_below_minimum_is_rejected(self):
        v = versions()[0]
        spec = build.load(v)
        x = build.Builder(v, spec)
        small = build.MIN_FONT - 1
        fake = {"file": "測試", "size": [1000, 1000], "bg": "x", "tpl": lambda x, b: f'<div style="font-size:{small}px">a</div>'}
        with self.assertRaises(ValueError) as cm:
            build.html_of(x, fake)
        self.assertIn(str(small), str(cm.exception))
        fake["tpl"] = lambda x, b: f'<div style="font-size:{build.MIN_FONT}px">a</div>'
        self.assertIn(f"font-size:{build.MIN_FONT}px", build.html_of(x, fake))

    def test_overview_lists_every_banner(self):
        v = versions()[0]
        spec = build.load(v)
        doc = build.overview(build.Builder(v, spec), v)
        for b in spec["banners"]:
            self.assertIn(f'src="{b["file"]}.png"', doc)


if __name__ == "__main__":
    unittest.main()
