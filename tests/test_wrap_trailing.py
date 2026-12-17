"""Run with .venv/bin/python -m pytest -qs tests/test_wrap_trailing.py."""
import pytest
from editor_host import Host
from test_relative_style import typeface as typeface  # noqa: PLC0414

from examples.wrap_trailing import buttons, controls, copied, large, stack
from meltygui import gui, imgui
from meltygui.rust import draw_button, draw_float, draw_str


@pytest.mark.parametrize("wide", [210, 300])
def test_pair(wide):
    h = Host(controls, input_value=(.5, "", 0), left=0, top=0, width=wide)
    c = h.cache
    try:
        def boxes(view):
            return [c.graph.rect(n) for n, rec in c.records.items() if rec[2] is view.__gui_definition__[0]]

        def check(width=wide, captions=("Center", "Clear"), minimum=1):
            assert not c.executor.end_frame()
            a, b, after = boxes(draw_button)
            for field, button, label in ((boxes(draw_float)[0], a, captions[0]), (boxes(draw_str)[0], b, captions[1])):
                assert field[0] == 0 and button[2] == min(width, imgui.calc_text_size(label).x + 12)
                if width - button[2] - 4 >= minimum:
                    assert field[1] == button[1]
                    assert field[2] + 4 == button[0] and button[0] + button[2] == width
                else:
                    assert field[2] == width and button[0] == 0 and button[1] >= field[1] + field[3]
            assert boxes(draw_str)[0][1] >= a[1] + a[3] and after[1] >= b[1] + b[3]
            assert boxes(controls)[0][3] == after[1] + after[3]

        def frame(*args, **kwargs):
            h.frame(*args, **kwargs)
            check()

        def click(box, offset):
            x, y, w, height = box
            point = (x + (offset if offset >= 0 else w + offset), y + height / 2)
            frame(point, True)
            frame(point, False)

        check()
        for labels in (("Center pan", "Clear name"), ("", ""), ("Center", "Clear")):
            h.frame(center=labels[0], clear=labels[1])
            check(captions=labels)
        for width in (300, 210, 101, 55, 38, 101, 210, wide):
            h.frame(width=width, resizing=True)
            check(width)
        model = h.arguments
        click(boxes(draw_str)[0], 8)
        frame(text="Bass")
        assert model["input_value"] == (.5, "Bass", 0)
        click(boxes(draw_button)[1], -2)
        click(boxes(draw_button)[1], 2)
        assert model["input_value"] == (.5, "", 0)
        frame((35, 8), True)
        frame((75, 8), True)
        frame((75, 8), False)
        assert model["input_value"][0] > .5
        click(boxes(draw_button)[0], 2)
        click(boxes(draw_button)[2], 6)
        assert model["input_value"] == (0., "", 1)
        frame((-10, -10))
        frame()
        runs = c.executor.runs
        for _ in range(10):
            frame()
        assert c.executor.runs == runs
        for width in (300, 210, 118, 117, 92, 55, 92, 117, 118, 210, 300):
            h.frame(width=width, layout=stack)
            check(width, minimum=60)
    finally:
        h.close()


@pytest.mark.parametrize("targeted", [False, True])
def test_outside_style(typeface, targeted):
    from contextlib import nullcontext

    look = buttons if targeted else large

    def app(styled=False, caption="Center"):
        with look if styled else nullcontext():
            controls((.5, "A", 0), center=caption, width=210, left=0, top=0)
            draw_button(caption, width=None, left=0, top=170)
            controls((.5, "B", 0), copied, center=caption, width=210, left=300, top=0, key="copy")

    h = typeface(app)
    c = h.cache

    def measure():
        assert not c.executor.end_frame()
        def rects(view):
            return [c.graph.rect(n) for n, r in c.records.items() if r[2] is view.__gui_definition__[0]]
        a, b, after, reference, baseline, _, _ = rects(draw_button)
        assert b[1] >= a[3] and after[1] >= b[1] + b[3]
        field = rects(draw_float)[0]
        assert field[2] + 4 == a[0] and a[0] + a[2] == 210
        assert a[2:] == reference[2:]
        if targeted:
            assert field[3] == 22, (field, a)
        return a[2:], baseline[2:]

    initial, _ = measure()
    for styled, caption in ((True, "Center"), (True, "Center pan"), (False, "Center")):
        h.step(styled=styled, caption=caption)
        measure()
        for _ in range(5):
            h.step()
            size, baseline = measure()
        print("targeted" if targeted else "whole", styled, caption, size, "copied", baseline)
        if styled:
            assert size[0] > initial[0]
        else:
            assert size == initial
    assert h.fonts._baking is None
    runs = c.executor.runs
    for _ in range(5):
        h.step()
        measure()
    assert c.executor.runs == runs


def test_stock_fill():
    @gui(height=None)
    def stock():
        draw_float(.5)
        imgui.same_line(spacing=4)
        draw_button("Center", width=None)

    h = Host(stock, width=210, left=0, top=0)
    try:
        c = h.cache
        rects = {r[2].__name__: c.graph.rect(n) for n, r in c.records.items()}
        print("stock", rects)
        assert rects["draw_float"][2] == 210
        assert rects["draw_button"][0] >= 210
    finally:
        h.close()
