"""measure.py：產品比例換算與判定"""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from tests.helpers import SCRIPTS  # noqa: F401  匯入路徑

import measure

SIZES = {
    "瓶": {"長": 10, "最小佔寬": {"w": 0.2, "s": 0.3}},
    "尺": {"長": 5, "可當尺": True},
    "範圍瓶": {"長": [8, 10]},
    "範圍尺": {"長": [2, 4], "可當尺": True},
    "花": {"長": 5, "可當尺": False},
}


class PureFunctionTest(unittest.TestCase):
    def test_span(self):
        self.assertEqual(measure.span(5), (5, 5))
        self.assertEqual(measure.span([8, 10]), (8, 10))

    def test_fmt_len(self):
        self.assertEqual(measure.fmt_len(5), "5")
        self.assertEqual(measure.fmt_len(8.5), "8.5")
        self.assertEqual(measure.fmt_len([8.5, 10]), "8.5–10")

    def test_expected_single_values_use_tolerance(self):
        lo, hi = measure.expected(SIZES, "瓶", "尺")
        self.assertAlmostEqual(lo, 2 * (1 - measure.TOL))
        self.assertAlmostEqual(hi, 2 * (1 + measure.TOL))

    def test_expected_ranges_use_range_only(self):
        lo, hi = measure.expected(SIZES, "範圍瓶", "範圍尺")
        self.assertAlmostEqual(lo, 8 / 4)
        self.assertAlmostEqual(hi, 10 / 2)


class SizeTableTest(unittest.TestCase):
    """對真的 品牌資料/產品尺寸.json"""

    def test_table_entries_are_well_formed(self):
        sizes = measure.load()
        self.assertTrue(sizes)
        for name, v in sizes.items():
            with self.subTest(name=name):
                lo, hi = measure.span(v["長"])
                self.assertTrue(0 < lo <= hi)
                self.assertTrue(v["量哪裡"])

    def test_products_in_matches_by_filename(self):
        self.assertEqual(measure.products_in(["3pm-淡香精50ml.jpg"]), ["淡香精50ml"])
        self.assertEqual(measure.products_in(["沒有這個產品.jpg"]), [])

    def test_prompt_ratio_matches_table(self):
        sizes = measure.load()
        (p0, p1), (r0, r1) = measure.span(sizes["淡香精12ml"]["長"]), measure.span(sizes["手錶錶殼"]["長"])
        text = measure.prompt_ratio("淡香精12ml", "手錶錶殼")
        self.assertIn(f"{p0 / r1:.1f}–{p1 / r0:.1f} 倍", text)

    def test_brief_lists_product_and_rulers(self):
        lines = measure.brief(["3pm-淡香精50ml.jpg"])
        self.assertTrue(any(line.startswith("淡香精50ml：") for line in lines))
        self.assertTrue(any(line.startswith("手錶錶殼：") for line in lines))

    def test_brief_reads_size_table_only_once(self):
        raw = measure.TABLE.read_text(encoding="utf-8")
        fake_table = mock.Mock()
        fake_table.read_text.return_value = raw
        with mock.patch.object(measure, "TABLE", fake_table):
            measure.brief(["3pm-淡香精50ml.jpg"])
        self.assertEqual(fake_table.read_text.call_count, 1)


class MainTest(unittest.TestCase):
    """main() 的合格／不合格判定；尺寸表與輸出位置換成暫存的，不寫進 repo"""

    def run_main(self, size, pairs):
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "圖.png"
            Image.new("RGB", size, "white").save(img)
            with mock.patch.object(measure, "load", return_value=SIZES), mock.patch.object(measure, "ROOT", Path(tmp)), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                code = measure.main(str(img), pairs)
            self.assertTrue((Path(tmp) / ".context/measure/圖.jpg").exists())
            return code, out.getvalue()

    def test_pass(self):
        code, out = self.run_main((2000, 1000), [("瓶", "0,0,0,500"), ("尺", "0,0,250,0")])
        self.assertEqual(code, 0)
        self.assertIn("合格", out)

    def test_too_big_against_ruler_fails(self):
        code, out = self.run_main((2000, 1000), [("瓶", "0,0,0,500"), ("尺", "0,0,100,0")])
        self.assertEqual(code, 1)
        self.assertIn("偏大", out)

    def test_below_minimum_width_fails(self):
        code, out = self.run_main((2000, 1000), [("瓶", "0,0,0,100"), ("尺", "0,0,50,0")])
        self.assertEqual(code, 1)
        self.assertIn("太小", out)

    def test_square_image_uses_square_threshold(self):
        # 250px 在 1000 寬的方圖只佔 25%，低於方圖門檻 30%
        code, _ = self.run_main((1000, 1000), [("瓶", "0,0,0,250"), ("尺", "0,0,125,0")])
        self.assertEqual(code, 1)

    def test_unstable_reference_does_not_fail(self):
        code, out = self.run_main((2000, 1000), [("瓶", "0,0,0,500"), ("花", "0,0,100,0")])
        self.assertEqual(code, 0)
        self.assertIn("僅供參考", out)

    def test_unknown_name_exits(self):
        with self.assertRaises(SystemExit):
            self.run_main((2000, 1000), [("沒有", "0,0,0,500"), ("尺", "0,0,100,0")])


if __name__ == "__main__":
    unittest.main()
