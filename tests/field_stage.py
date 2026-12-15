"""Draws one card under a look on a bare surface and reads its pixels: the stage of trial F15
(tests/test_texture_fields.py, tests/trial_texture_fields.py). Needs a GL context: run on an
agent desktop.

    stage = Stage()
    image = stage.show(mixed((0.5, 0.5, 0.0, 0.0, 0.0)))       # linear RGBA floats, top row first
    stage.close()

`show` takes the look (None: the card as written), the card's place and the backdrop. To draw
another scene, pass `paint(draw_list, look)`.
"""
import contextlib

import meltygui_imgui as imgui
import numpy

from conftest import _ensure_gl_context
from test_relative_style import pixels
from meltygui.core.rendering.retained_gui_prototype import RetainedGui
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.styling.relative_style import style

NEUTRAL = (0.16, 0.16, 0.17, 1.0)                           # the neutral backdrop, and the card's own fill
FILL = (0.22, 0.22, 0.24, 1.0)
WARM, COOL = (0.75, 0.32, 0.18, 1.0), (0.10, 0.25, 0.60, 1.0)   # the two colour gradient, left to right
WIDTH, HEIGHT, EDGE, ROUND = 220, 132, 10, 10.0


class Stage:
    """A surface of its own. Each size of root is one view that reads `self.scene` when it runs."""

    def __init__(self):
        _ensure_gl_context()
        Toggles.Rust.auto_cache = True
        self.cache = RetainedGui(calibration=False)
        self.cache.melty_colors()
        self.cache.request_frame = self.ask
        self.asked, self.runs, self.roots, self.nodes, self.scene = 0, 0, {}, {}, None
        imgui.forget_styles()

    def ask(self):
        self.asked += 1

    def root(self, width, height):
        if (width, height) not in self.roots:
            def body():
                self.nodes[width, height] = self.cache.current
                self.runs += 1
                self.scene(imgui.get_window_draw_list())
            body.__name__ = body.__qualname__ = f'field stage {width}x{height}'
            self.roots[width, height] = self.cache.gui(width=width, height=height, listen=(), tint=NEUTRAL)(body)
        return self.roots[width, height]

    def frame(self, width=WIDTH, height=HEIGHT):
        """One frame of the root of that size. Gives how often its body ran in it."""
        before, self.asked = self.runs, 0
        self.cache._take_later()
        self.cache.flush()
        with self.cache.frame():
            self.root(width, height)()
        self.cache.flush()
        return self.runs - before

    def image(self, width=WIDTH, height=HEIGHT):
        return pixels(self.cache, self.nodes[width, height], width, height).copy()

    def draw(self, paint, width=WIDTH, height=HEIGHT, frames=2):
        """`paint(draw_list)` as the root's body, run anew, and its picture."""
        self.scene = paint
        if (width, height) in self.nodes:
            self.cache.invalidate_id(self.nodes[width, height])
        for _ in range(frames):
            self.frame(width, height)
        return self.image(width, height)

    def show(self, look=None, width=WIDTH, height=HEIGHT, card=None, gradient=False, fill=FILL, radius=ROUND):
        """The card `card` (left, top, right, bottom; all but `EDGE` of the root) under `look`."""
        left, top, right, bottom = card or (EDGE, EDGE, width - EDGE, height - EDGE)

        def paint(draw_list):
            if gradient:
                draw_list.add_rect_filled_multicolor(0, 0, width, height, WARM, COOL, COOL, WARM)
            with contextlib.nullcontext() if look is None else style(effect=look):
                draw_list.add_rect_filled(left, top, right, bottom, fill, radius)
        return self.draw(paint, width, height)

    def close(self):
        self.cache.close()


def encoded(image):
    """Linear floats as sRGB bytes (rows, columns, 3), over black where they are see-through."""
    rgb = numpy.clip(image[..., :3], 0.0, 1.0)
    rgb = numpy.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    return (rgb * 255.0 + 0.5).astype('uint8')
