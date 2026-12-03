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

    def test_rgba_transparent_background_composites_onto_white(self):
        im = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
        im.save(self.dir / "透明-03.png")
        p = run_export(self.dir, "透明")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with Image.open(self.dir / "上架" / "透明-03.jpg") as out:
            self.assertEqual(out.getpixel((30, 30)), (255, 255, 255))

    def test_cli_validation_errors(self):
        p = subprocess.run([sys.executable, str(SCRIPTS / "export.py")], cwd=SCRIPTS, capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        p2 = run_export(self.dir / "不存在")
        self.assertNotEqual(p2.returncode, 0)
        p3 = run_export(self.dir, "--max-kb")
        self.assertNotEqual(p3.returncode, 0)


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
        import json
        import re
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

    def test_save_skips_rewrite_when_not_dirty(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src, target = tmp / "來源.jpg", tmp / "產物.png"
            src.write_bytes(b"v1")
            target.write_bytes(b"out")
            ledger_path = tmp / "inputs.json"
            with mock.patch.object(cutout.Ledger, "path", ledger_path):
                led = cutout.Ledger()
                led.record("k", [src])
                led.save()
                os.utime(ledger_path, (1000, 1000))
                led2 = cutout.Ledger()
                self.assertTrue(led2.fresh("k", [target], [src]))
                led2.save()
                self.assertEqual(int(ledger_path.stat().st_mtime), 1000, "內容沒變不該重寫 inputs.json")

    def test_make_raw_failure_does_not_copy_stale_or_pollute_ledger(self):
        """來源更新但去背失敗時，不可把舊檔複製給同群組品項，也不可把新雜湊寫入帳本"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cut_dir = tmp / "cut"
            cut_dir.mkdir()
            src_a, src_b = tmp / "a.jpg", tmp / "b.jpg"
            src_a.write_bytes(b"v1")
            src_b.write_bytes(b"v1")
            stale_a = cut_dir / "a.png"
            stale_a.write_bytes(b"OLD_CUTOUT")
            sibling_b = cut_dir / "b.png"
            ledger_path = cut_dir / "inputs.json"

            sources = {"a": src_a, "b": src_b}
            with mock.patch.object(cutout, "CUT", cut_dir), \
                    mock.patch.object(cutout.Ledger, "path", ledger_path), \
                    mock.patch.object(cutout, "source_of", side_effect=sources.__getitem__), \
                    mock.patch.object(cutout, "backend", return_value="vision"):
                led = cutout.Ledger()
                led.record("raw:a", [src_a])
                led.save()
                # 更新來源圖內容，但模擬 cutout.swift 失敗（未寫出暫存檔）
                src_a.write_bytes(b"v2-new")
                src_b.write_bytes(b"v2-new")
                fake_run = mock.Mock(return_value=mock.Mock(returncode=1))
                with mock.patch.object(cutout.subprocess, "run", fake_run):
                    with self.assertRaises(SystemExit):
                        cutout.make_raw(["a", "b"], led)
                self.assertFalse(sibling_b.exists(), "失敗時不可複製過期去背檔給同群組品項")
                self.assertFalse(led.fresh("raw:a", [stale_a], [src_a]), "失敗時不可將新來源雜湊寫入帳本")
                self.assertNotIn("raw:b", led.data)


if __name__ == "__main__":
    unittest.main()
