"""The font atlas on host Metal: bands staged over frames land in their rows, and the one byte
"alpha8" texture samples as white with its coverage as alpha, as the RGBA atlas did. Opt in
after build_metal_test.py, as test_metal.py."""
import importlib.util
import os
import struct
import unittest
from types import SimpleNamespace

from meltygui.platforms.ios import build_directory


@unittest.skipUnless(os.environ.get("MELTY_METAL_TEST") == "1", "requires compiled host Metal test extension")
class FontAtlas(unittest.TestCase):
    def setUp(self):
        extension, = (build_directory() / 'metal-test').glob('_melty_metal*.so')
        spec = importlib.util.spec_from_file_location('_melty_metal', extension)
        native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native)
        import meltygui_imgui as imgui
        from meltygui.core.graphics.metal_renderer import MetalRenderer
        native._test_initialize(str(build_directory() / "metal-test/Melty.metallib"),
                                str(build_directory() / "metal-test/metal-programs.json"))
        self.native, self.imgui = native, imgui
        self.context = imgui.create_context()
        imgui.get_io().ini_file_name = None
        self.renderer = MetalRenderer(native)
        self.renderer.refresh_font_texture()

    def tearDown(self):
        self.renderer.shutdown()
        self.imgui.destroy_context(self.context)

    def test_bands_fill_their_rows_and_sample_as_white_coverage(self):
        r, native = self.renderer, self.native
        width, height = 4, 6
        pixels = bytes(40 * row + column for row in range(height) for column in range(width))
        atlas = SimpleNamespace(texture_width=width, texture_height=height, alpha=lambda: memoryview(pixels))
        job = SimpleNamespace(atlas=atlas, upload=None)
        r.FONT_UPLOAD_BYTES = 2 * width
        self.assertEqual([r.stage_font_texture(job) for _ in range(3)], [False, False, True])
        native._test_flush()
        texture = job.upload[0]
        self.assertEqual(native._test_pixels(texture), pixels)
        target = r.create_texture(width, height, "rgba32f")
        r.copy(texture, target)
        native._test_flush()
        texels = struct.unpack(f"{width * height * 4}f", native._test_pixels(target))
        colors = [texels[n:n + 4] for n in range(0, len(texels), 4)]
        self.assertTrue(all(abs(channel - 1) < 1e-6 for color in colors for channel in color[:3]))
        self.assertEqual(sorted(round(color[3] * 255) for color in colors), sorted(pixels))
        r.take_font_texture(job)
        self.assertEqual(self.imgui.get_io().fonts.texture_id, texture)
