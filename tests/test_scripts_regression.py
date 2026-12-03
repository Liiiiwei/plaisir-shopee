"""針對健檢修補項目（H2–H4、M1–M3、M5–M6、L1–L4、O3–O4）的回歸測試"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

from tests.helpers import SCRIPTS

import common
import compose_v4
import contact_sheets
import contrast_scan
import generate_bg
import listing_cut
import ship


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ListingCutTest(unittest.TestCase):
    def test_box_mean_returns_true_average_and_respects_threshold(self):
        ones = np.ones((25, 25, 1), dtype=np.float32)
        mean = listing_cut.box_mean(ones, 9)
        self.assertTrue(np.allclose(mean, 1.0))

        # 9x9 視窗內只有 1 個有效像素時，比例應為 1/81（遠小於 0.12 門檻）
        single = np.zeros((25, 25, 1), dtype=np.float32)
        single[12, 12, 0] = 1.0
        den = listing_cut.box_mean(single, 9)
        self.assertAlmostEqual(float(den[12, 12, 0]), 1.0 / 81.0, places=5)
        self.assertLess(float(den[12, 12, 0]), 0.12)


class ProposalSheetTest(unittest.TestCase):
    def test_zero_crop_row_renders_placeholder_without_crashing(self):
        mod = load_module("proposal_sheet", SCRIPTS / "情境BN-v2/選圖/proposal_sheet.py")
        rows = mod.parse_table()
        row04 = next(r for r in rows if r["no"] == "04")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            out = tmp / "out.jpg"
            with mock.patch.object(mod, "SRC", tmp):
                mod.build([row04], out, "測試")
            self.assertTrue(out.exists())


class CleanCutTest(unittest.TestCase):
    def setUp(self):
        self.mod = load_module("clean_cut", SCRIPTS / "情境BN/clean_cut.py")

    def test_left_edge_foreground_does_not_wipe_image(self):
        # 黑色瓶蓋貼在 x=0 時，vial 不該用負索引抹掉整張圖
        a = np.zeros((40, 40, 4), dtype=np.uint8)
        a[:, 0:10, 3] = 255
        a[0:10, 0:10, :3] = 20
        out = self.mod.vial(a.copy())
        self.assertGreater((out[:, 0:10, 3] > 0).sum(), 0)

        # slim 貼左緣也不該被負索引清零
        out_slim = self.mod.slim(a.copy())
        self.assertGreater((out_slim[:, 0:10, 3] > 0).sum(), 0)

    def test_bottle_left_edge_and_empty_inputs_safe(self):
        empty = np.zeros((30, 30, 4), dtype=np.uint8)
        self.assertEqual(self.mod.vial(empty.copy()).shape, (30, 30, 4))
        self.assertEqual(self.mod.slim(empty.copy()).shape, (30, 30, 4))
        self.assertEqual(self.mod.bottle(empty.copy()).shape, (30, 30, 4))

        # 瓶身與壓頭都貼近 x=0
        b = np.zeros((60, 40, 4), dtype=np.uint8)
        b[25:55, 0:20] = (230, 220, 200, 255)  # cream bottle body
        b[5:25, 0:12] = (240, 240, 240, 255)   # bright white pump at x=0
        out = self.mod.bottle(b.copy())
        self.assertGreater((out[5:25, 0:12, 3] > 0).sum(), 0)

    def test_main_creates_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src_dir, out_dir = tmp / "src", tmp / "nested/out"
            src_dir.mkdir()
            img = Image.new("RGBA", (40, 80), (0, 0, 0, 0))
            arr = np.asarray(img).copy()
            arr[10:70, 10:30] = (40, 40, 40, 255)
            Image.fromarray(arr).save(src_dir / "test-0.8ml.png")
            with mock.patch.object(self.mod, "SRC", src_dir), mock.patch.object(self.mod, "OUT", out_dir):
                self.mod.main(["test-0.8ml"])
            self.assertTrue((out_dir / "test-0.8ml.png").exists())


class ShipAndComposeV4Test(unittest.TestCase):
    def test_ship_uses_current_python_and_validates_cli(self):
        self.assertEqual(ship.PY, sys.executable)
        with self.assertRaises(SystemExit) as cm:
            ship.main([])
        self.assertIn("ship.py", str(cm.exception))
        with self.assertRaises(SystemExit) as cm2:
            ship.main(["情境BN-v2", "--commit"])
        self.assertIn("--commit", str(cm2.exception))

    def test_compose_v4_series_applies_panel_width_and_sizes(self):
        b = dict(
            size=(2000, 1000),
            bg="s06-oblique-scene",
            title="車香",
            en="CAR FRAGRANCE",
            panel_width=860,
            top=240,
            title_size=98,
            en_size=58,
            list_size=52,
            list=["晨曦白露 White Dawn", "單行項目"],
        )
        doc = compose_v4.series(b)
        self.assertIn("width:860px", doc)
        self.assertIn("top:240px", doc)
        self.assertIn("font-size:98px", doc)
        self.assertIn("font-size:58px", doc)
        self.assertIn("font-size:52px", doc)


class GenerateBgTest(unittest.TestCase):
    def test_missing_args_raises_system_exit(self):
        with self.assertRaises(SystemExit):
            generate_bg.main([])

    def test_missing_ref_or_timeout_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "樣張").mkdir()
            spec = {
                "tail": "無文字",
                "items": [
                    {"id": "missing-ref", "ratio": "2:1", "prompt": "p", "refs": ["不存在.jpg"]},
                    {"id": "timeout-item", "ratio": "2:1", "prompt": "p", "refs": []},
                ],
            }
            (tmp / "樣張" / "demo-bg.json").write_text(json.dumps(spec), encoding="utf-8")
            with mock.patch.object(generate_bg, "ROOT", tmp), \
                    mock.patch.object(generate_bg, "codex_image", return_value=None) as mocked, \
                    contextlib.redirect_stdout(io.StringIO()):
                code = generate_bg.main(["demo"])
            self.assertEqual(code, 1)
            self.assertEqual(mocked.call_count, 1, "缺少參考圖的項目不該呼叫 codex_image")


class ScenarioBnV2ToolsTest(unittest.TestCase):
    def test_prep_open_rgb_applies_exif_transpose(self):
        mod = load_module("bn_v2_prep", SCRIPTS / "情境BN-v2/prep.py")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "rot.jpg"
            im = Image.new("RGB", (40, 20), (120, 130, 140))
            exif = im.getexif()
            exif[274] = 6  # 順時針 90 度：讀回轉正後應為 20x40
            im.save(p, exif=exif)
            out = mod.open_rgb(p)
            self.assertEqual(out.size, (20, 40))

    def test_paste_back_ncc_matcher_and_clamp_box(self):
        mod = load_module("paste_back", SCRIPTS / "情境BN-v2/paste_back.py")
        rng = np.random.default_rng(42)
        target = rng.normal(0, 1, (80, 100)).astype(np.float32)
        tpl = target[22:42, 35:60].copy()
        s1, pos1 = mod.ncc(target, tpl)
        matcher = mod.NCCMatcher(target, fft_shape=(256, 256))
        s2, pos2 = matcher.match(tpl)
        self.assertEqual(pos1, (35, 22))
        self.assertEqual(pos2, (35, 22))
        self.assertAlmostEqual(s1, s2, places=4)

        self.assertEqual(mod.clamp_box(95, 75, 20, 20, 100, 80), (80, 60, 20, 20))
        self.assertEqual(mod.clamp_box(-5, -3, 20, 20, 100, 80), (0, 0, 20, 20))

        # 來源遠大於底圖時，沒有合法倍率應明確報錯（而非解包 None）
        tiny_bg = Image.new("RGB", (10, 10), (100, 100, 100))
        big_ref = Image.new("RGB", (400, 400), (100, 100, 100))
        with self.assertRaises(ValueError):
            mod.paste_region(tiny_bg, big_ref, [0, 0, 1, 1])

    def test_shrink_obj_patch_near_border_keeps_uniform_color(self):
        mod = load_module("shrink_obj", SCRIPTS / "情境BN-v2/shrink_obj.py")
        im = Image.new("RGB", (80, 80), (180, 170, 160))
        mod.apply_patch(im, 0, 0, 30, 30, 40, 0, m=10)
        arr = np.asarray(im)
        self.assertTrue(np.all(np.abs(arr.astype(int) - np.array([180, 170, 160])) <= 1))


class PromptPrepAndToolsTest(unittest.TestCase):
    def test_usage_prep_lotion_allows_two_hands(self):
        mod = load_module("usage_prep", SCRIPTS / "情境圖-使用情境/prep.py")
        spec = mod.build_spec()
        by_id = {it["id"]: it["prompt"] for it in spec["items"]}
        self.assertIn("只允許雙手與前臂入鏡", by_id["3pm-lotion-w"])
        self.assertNotIn("只允許一隻手與前臂入鏡", by_id["3pm-lotion-w"])
        self.assertIn("只允許一隻手與前臂入鏡", by_id["8am-50-w"])

    def test_water_prep_wash_and_lotion_use_dynamic_scent_name(self):
        mod = load_module("water_prep", SCRIPTS / "情境圖-水面/prep.py")
        spec = mod.build_spec([("8am", "wash"), ("5pm", "lotion")])
        by_id = {it["id"]: it["prompt"] for it in spec["items"]}
        self.assertIn("上方 8am、中間 HAND & BODY WASH", by_id["8am-wash-w"])
        self.assertIn("上方 5pm、中間 HAND & BODY LOTION", by_id["5pm-lotion-w"])

    def test_contrast_scan_skips_empty_ring_and_raises_after_retries(self):
        # 全黑遮罩：ring 為空，不該拋出 IndexError
        mask = Image.new("L", (40, 40), 0)
        prod = Image.new("RGB", (40, 40), (200, 200, 200))
        self.assertEqual(contrast_scan.analyze_mask(mask, prod, "SW19_情境BN_01_test"), [])

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            html_file = tmp / "SW19_情境BN_01_test_100x100.html"
            html_file.write_text('<base href="../">', encoding="utf-8")
            with mock.patch.object(contrast_scan, "D", tmp), \
                    mock.patch.object(contrast_scan, "OUT", tmp), \
                    mock.patch.object(contrast_scan, "screenshot", side_effect=RuntimeError("boom")), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    contrast_scan.scan_one(html_file)

    def test_contact_sheets_handles_more_than_8_square_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src, out = tmp / "v2", tmp / "out"
            src.mkdir()
            for i in range(9):
                Image.new("RGB", (1000, 1000), (200, 200, 200)).save(src / f"雙11開館-{i:02d}.png")
            wide_out, sq_out = contact_sheets.build_sheets(src, out)
            self.assertTrue(wide_out.exists())
            with Image.open(sq_out) as sq_im:
                self.assertEqual(sq_im.size, (4 * 480, 3 * 480))

    def test_common_screenshot_checks_returncode_and_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            html = tmp / "a.html"
            html.write_text("<html></html>", encoding="utf-8")
            out = tmp / "a.png"

            def fake_wrong_size(*args, **kwargs):
                Image.new("RGB", (50, 50), "white").save(out)
                return mock.Mock(returncode=0, stderr="")

            with mock.patch.object(common, "find_chrome", return_value="/bin/echo"), \
                    mock.patch.object(common.subprocess, "run", side_effect=fake_wrong_size):
                with self.assertRaises(RuntimeError) as cm:
                    common.screenshot(html, out, (100, 100))
                self.assertIn("尺寸錯誤", str(cm.exception))

            def fake_nonzero(*args, **kwargs):
                Image.new("RGB", (100, 100), "white").save(out)
                return mock.Mock(returncode=1, stderr="crash")

            with mock.patch.object(common, "find_chrome", return_value="/bin/echo"), \
                    mock.patch.object(common.subprocess, "run", side_effect=fake_nonzero):
                with self.assertRaises(RuntimeError):
                    common.screenshot(html, out, (100, 100))


if __name__ == "__main__":
    unittest.main()
