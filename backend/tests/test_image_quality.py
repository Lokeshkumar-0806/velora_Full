"""Offline product integrity regression tests. Run from backend with unittest."""
import unittest

import numpy as np
from PIL import Image

from lib import engine


class ProductQuality(unittest.TestCase):
    def test_blur_instructions(self):
        for instruction in ("no blur", "without background blur", "avoid any bokeh"):
            self.assertEqual(engine.build_params("white-studio", prompt=instruction)["blur"], 0)
        self.assertEqual(engine.interpret_prompt("background blur")["blur"], 6)

    def test_placement_and_detail(self):
        # Fine alternating lines make it easy to detect filtering of the foreground.
        pattern = np.indices((140, 210)).sum(axis=0) % 2
        cut = Image.fromarray((pattern * 255).astype("uint8")).convert("RGBA")
        for size in set(engine.FORMATS.values()):
            w, h = (v // 4 for v in size)
            for pos, offset in (("left", -20), ("right", 20)):
                params = engine.build_params("white-studio", dict(
                    position=pos, offset_x=offset, offset_y=offset, blur=6, product_size=95))
                out, bounds = engine.compose_scene(cut, params, (w, h))
                x, y, right, bottom = bounds
                self.assertTrue(0 <= x < right <= w and 0 <= y < bottom <= h, bounds)
                expected = cut.resize((right-x, bottom-y), Image.LANCZOS).convert("RGB")
                self.assertEqual(out.crop(bounds).tobytes(), expected.tobytes())

    def test_thin_wire_and_unconnected_noise(self):
        gray = np.full((300, 300), 246, np.uint8)
        alpha = np.zeros_like(gray)
        alpha[50:180, 100:200] = 255
        gray[50:280, 149:151] = 10
        gray[20:30, 20:30] = 10
        result = engine._restore_details(gray, alpha, 246)
        self.assertGreater(result[250, 150], 150)
        self.assertEqual(result[25, 25], 0)

    def test_transparent_input_preserves_detail(self):
        src = Image.new("RGBA", (128, 128))
        src.paste((27, 32, 41, 255), (20, 20, 100, 110))
        src.putpixel((45, 65), (30, 50, 90, 100))
        for fmt in ("png", "webp"):
            data, _ = engine.encode(src, fmt)
            decoded = engine.validate_image(data)
            cut = engine.remove_background(decoded)
            self.assertEqual(cut.size, (80, 90))
            self.assertEqual(cut.tobytes(), decoded.crop((20, 20, 100, 110)).tobytes())

    def test_blank_and_corrupt_uploads(self):
        for raw in (b"", b"not an image", b"\xff\xd8\xff"):
            with self.assertRaises(engine.ImageValidationError):
                engine.validate_image(raw)

    def test_dark_mask_input_does_not_change_original(self):
        dark = Image.fromarray(np.tile(np.arange(30, 95, dtype=np.uint8), (64, 1))).convert("RGBA")
        original = dark.tobytes()
        adjusted = engine._mask_input(dark)
        self.assertEqual(adjusted.convert("L").getextrema(), (0, 255))
        self.assertEqual(original, dark.tobytes())
        for value in (20, 230):
            flat = Image.new("RGB", (100, 100), (value,) * 3)
            self.assertEqual(engine._mask_input(flat).tobytes(), flat.tobytes())

    def test_pale_frame_on_white(self):
        rgb = np.full((200, 300, 4), 250, np.uint8)
        alpha = np.zeros((200, 300), np.uint8)
        alpha[60:140, 40:125] = 255
        alpha[60:140, 155:240] = 255
        rgb[80:85, 120:160, :3] = (249, 215, 187)
        rgb[10:15, 120:160, :3] = (249, 215, 187)
        gray = np.full_like(alpha, 250)
        result = engine._restore_details(gray, alpha, 250, rgb)
        self.assertEqual(result[82, 140], 255)
        self.assertEqual(result[12, 140], 0)
