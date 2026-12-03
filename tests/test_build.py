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
        # 小數字級與冒號後空白也應被抓到
        for css in ("font-size:45.5px", "font-size: 30px", "font-size:  45.9px"):
            with self.subTest(css=css):
                fake["tpl"] = lambda x, b, c=css: f'<div style="{c}">a</div>'
                with self.assertRaises(ValueError):
                    build.html_of(x, fake)

    def test_listing_template_supports_optional_subtitle(self):
        spec = build.load("商品主圖")
        x = build.Builder("商品主圖", spec)
        b = {"file": "測試主圖", "size": [1000, 1000], "bg": "paper", "tpl": build.listing, "title": "純標題無副標"}
        doc = build.html_of(x, b)
        self.assertIn("純標題無副標", doc)

    def test_needed_cuts_only_requests_shared_cuts_used_by_items(self):
        spec_bn = build.load("情境BN-v2")
        self.assertEqual(build.needed_cuts(build.Builder("情境BN-v2", spec_bn), spec_bn["banners"]), [])
        spec_listing = build.load("商品主圖")
        self.assertEqual(build.needed_cuts(build.Builder("商品主圖", spec_listing), spec_listing["banners"]), [])
        spec_v3 = build.load("v3")
        x_v3 = build.Builder("v3", spec_v3)
        only_scent = [b for b in spec_v3["banners"] if "8am" in b["file"]]
        self.assertEqual(build.needed_cuts(x_v3, only_scent), ["8am-淡香精50ml"])

    def test_layer_prefers_version_override_and_errors_when_missing(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        spec = build.load("v3")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            x = build.Builder("v3", spec)
            x.dir = tmp / "custom"
            v3_dir = tmp / "v3"
            (x.dir / "cut" / "glass").mkdir(parents=True)
            override = x.dir / "cut" / "glass" / "8am-淡香精50ml.png"
            override.write_bytes(b"x")
            with mock.patch.object(build, "V3", v3_dir):
                self.assertEqual(x.layer("glass", "8am-淡香精50ml"), override)
                with self.assertRaises(FileNotFoundError):
                    x.layer("solid", "8am-淡香精50ml")

    def test_overview_lists_every_banner(self):
        v = versions()[0]
        spec = build.load(v)
        doc = build.overview(build.Builder(v, spec), v)
        for b in spec["banners"]:
            self.assertIn(f'src="{b["file"]}.png"', doc)


if __name__ == "__main__":
    unittest.main()
