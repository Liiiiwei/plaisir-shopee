"""export.py（PNG → 上架 JPG）與 cutout.py 的輸入雜湊記錄"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from tests.helpers import SCRIPTS

import cutout


def run_export(folder, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "export.py"), str(folder), *args],
                          cwd=SCRIPTS, capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        Image.new("RGB", (400, 200), (200, 180, 160)).save(self.dir / "素材-01.png")
        Image.effect_noise((600, 600), 100).convert("RGB").save(self.dir / "雜訊-02.png")

    def tearDown(self):
        self.tmp.cleanup()

    def test_exports_jpg_under_limit(self):
        p = run_export(self.dir, "素材")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = self.dir / "上架" / "素材-01.jpg"
        self.assertTrue(out.exists())
        self.assertFalse((self.dir / "上架" / "雜訊-02.jpg").exists(), "關鍵字沒選到的檔不該輸出")
        with Image.open(out) as im:
            self.assertEqual((im.format, im.size), ("JPEG", (400, 200)))
        self.assertLessEqual(out.stat().st_size, 2048 * 1024)

    def test_over_limit_fails_without_output(self):
        p = run_export(self.dir, "--max-kb", "1", "雜訊")
        self.assertEqual(p.returncode, 1)
        self.assertIn("未輸出", p.stdout)
        self.assertFalse((self.dir / "上架" / "雜訊-02.jpg").exists())

    def test_lowers_quality_to_fit(self):
        full = run_export(self.dir, "雜訊")
        self.assertEqual(full.returncode, 0, full.stdout + full.stderr)
        size = (self.dir / "上架" / "雜訊-02.jpg").stat().st_size
        limit_kb = size // 1024 - 1  # 比最高品質的檔小一點，逼它降品質
        p = run_export(self.dir, "--max-kb", str(limit_kb), "雜訊")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertLessEqual((self.dir / "上架" / "雜訊-02.jpg").stat().st_size, limit_kb * 1024)


class LedgerTest(unittest.TestCase):
    def test_fresh_tracks_input_content_not_mtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src, target = tmp / "來源.jpg", tmp / "產物.png"
            src.write_bytes(b"v1")
            with mock.patch.object(cutout.Ledger, "path", tmp / "inputs.json"):
                led = cutout.Ledger()
                self.assertFalse(led.fresh("k", [target], [src]), "產物不存在就要重做")
                target.write_bytes(b"out")
                led.record("k", [src])
                led.save()
                led = cutout.Ledger()
                self.assertTrue(led.fresh("k", [target], [src]))
                os.utime(src, (1, 1))
                self.assertTrue(led.fresh("k", [target], [src]), "只改時間不算變動")
                src.write_bytes(b"v2")
                self.assertFalse(led.fresh("k", [target], [src]), "內容變了要重做")

    def test_recorded_ledger_entries_are_hash_chains(self):
        """進版控的 v2/cut/inputs.json：每筆都是 16 碼雜湊以 + 串接"""
        import json, re
        data = json.loads(cutout.Ledger.path.read_text(encoding="utf-8"))
        self.assertTrue(data)
        for k, v in data.items():
            with self.subTest(key=k):
                self.assertRegex(v, re.compile(r"^[0-9a-f]{16}(\+[0-9a-f]{16})*$"))

    def test_bottle_coordinates_are_ordered_boxes(self):
        for name, (body, cap) in cutout.BOTTLES.items():
            with self.subTest(bottle=name):
                for x0, y0, x1, y1 in (body, cap):
                    self.assertTrue(x0 < x1 and y0 < y1)
                self.assertLess(cap[1], body[1], "瓶蓋應在瓶身上方")


if __name__ == "__main__":
    unittest.main()
