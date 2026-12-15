"""A5. Real retained declarations and measurements in the GL host."""
from contextlib import nullcontext

import pytest
from test_relative_style import rules, typeface  # noqa: F401

from meltygui import gui, imgui, style

# ruff: noqa: F811


def scene(make, transpose=False):
    ids, seen = {}, []
    orient = lambda a, b: (b, a) if transpose else (a, b)

    @gui
    def chip(input_value: tuple, width=0., height=0., canvas=None, cache=None):
        ids['chip'] = cache.current
        seen.append((width, height, canvas.width, canvas.height))
        imgui.dummy(*orient(*input_value))

    @gui
    def panel(input_value=None, outer=None, inner=None, content=None, at=None, request=None, limits=None, cache=None):
        ids['panel'] = cache.current
        x, y = orient(*at)
        w, h = orient(*request)
        with outer or nullcontext(), inner or nullcontext():
            chip(content, name='chip', left=x, top=y, width=w, height=h, **limits)

    def app(parent=None, size=(320, 200), **params):
        with parent or nullcontext():
            panel(None, name='panel', width=size[0], height=size[1], left=0, top=0, **params)

    host = make(app, size=orient(320, 200), at=(40, 20), request=(120, 36), content=(96, 24), limits={})

    def measure(key='chip'):
        return host.cache.graph.info(ids[key])['rect']

    def draw(**kwargs):
        seen.clear()
        host.step(**kwargs)
        assert len(seen) <= 1
        rect = measure()
        host.step()
        assert measure() == rect
        assert len(seen) <= 1
        return rect

    return draw, measure, seen


@pytest.mark.parametrize('transpose', [False, True])
def test_modes_and_reversal(typeface, transpose):
    draw, _, seen = scene(typeface, transpose)
    axis = lambda x, y: (y, x) if transpose else (x, y)
    offset = style(width=axis(12, -4)[0], height=axis(12, -4)[1])
    for outer, expected in [(None, (120, 36)), (style(), (120, 36)), (style(width=0, height=0), (120, 36)),
                            (offset, (132, 32)), (style(width=None, height=None), (96, 24)),
                            (style(width=1e8, height=1e6), (280, 180))]:
        assert draw(outer=outer) == axis(40, 20) + axis(*expected)
    assert draw(size=axis(400, 200)) == axis(40, 20) + axis(360, 180)
    assert draw(outer=style(width=0, height=0))[2:] == axis(120, 36)
    assert draw(outer=style(width=lambda: 0, height=lambda: 0))[2:] == (1, 0)
    assert draw(outer=offset)[2:] == axis(132, 32)
    assert draw(outer=None)[2:] == axis(120, 36)
    assert draw()[2:] == axis(120, 36) and not seen


def test_relative_modes_measured_once(typeface):
    draw, _, seen = scene(typeface)
    outer = style(width=1e8, height=lambda: None)
    assert draw(outer=outer, inner=style(width=-12, height=12))[2:] == (268, 36)
    assert seen == [(268, 180, 1e8, None)]
    assert draw(size=(400, 200), content=(35, 60))[2:] == (348, 72)
    assert draw(inner=None)[2:] == (360, 60)
    assert draw(outer=style(width=None, height=1e8), inner=style(width=12, height=-12))[2:] == (47, 168)
    assert draw(content=(96, 24))[2:] == (108, 168)
    assert draw(content=(0, 0))[2:] == (12, 168)
    assert draw(outer=None, inner=None, request=(None, 1e8), content=(96, 24))[2:] == (96, 180)
    assert draw(inner=style(width=12, height=-12))[2:] == (108, 168)
    assert draw()[2:] == (108, 168) and not seen


def test_parent_delta_and_binding(typeface):
    draw, _, _ = scene(typeface)
    calls = []

    def follow(parent, delta):
        calls.append((parent, delta))
        return parent + delta

    child = style(width=follow, height=follow)
    assert draw(outer=child)[2:] == (120, 36)
    assert calls[-2:] == [(320, -200), (200, -164)]
    assert draw(parent=style(width=40, height=20))[2:] == (160, 56)
    assert calls[-2:] == [(360, -200), (220, -164)]
    assert draw(outer=style(width=0, height=0))[2:] == (120, 36)
    assert draw(parent=None, outer=child, size=(400, 200), at=(0, 0))[2:] == (120, 36)
    assert calls[-2:] == [(400, -280), (200, -164)]
    assert draw(outer=style(width=1e8, height=1e8), at=(400, 200))[2:] == (1, 0)
    assert draw(inner=style(width=12, height=12))[2:] == (12, 12)
    assert draw(inner=None)[2:] == (1, 0)
    assert draw(outer=style(width=-24, height=-8), limits={'min_width': 112, 'min_height': 32})[2:] == (112, 32)
    assert draw(outer=style(width=0, height=0))[2:] == (120, 36)


def test_stops_inside_live_and_fallback(typeface):
    class Look:
        width = None

    draw, measure, _ = scene(typeface)
    assert draw(parent=style(width=[40, 12], height=[0, None]))[2:] == (132, 24)
    assert measure('panel')[2:] == (360, 200)
    outer = style(inside={'chip': style(Look)})
    assert draw(parent=None, outer=outer)[2:] == (96, 36)
    Look.width = 1e8
    assert draw()[2:] == (280, 36)
    del Look.width
    assert draw()[2:] == (120, 36)
    assert draw(parent=style(width=None, height=None), outer=style(width=1e8, height=1e8))[2:] == (96, 24)
    assert measure('panel')[2:] == (136, 44)
    assert draw(parent=None, outer=None)[2:] == (120, 36)


def test_sweep_reflows_before_following_hit_and_clip(typeface):
    ids, runs, clicked = {}, [], []
    line = 'A longer label should wrap as the inspector gets narrower.'

    @gui
    def paragraph(input_value: str, cache=None, width=0.):
        ids['paragraph'] = cache.current
        runs.append(width)
        imgui.push_text_wrap_pos(width)
        imgui.text_unformatted(input_value)
        imgui.pop_text_wrap_pos()

    @gui
    def following(cache=None, event=None):
        ids['after'] = cache.current
        if event.left_mouse_down():
            clicked.append(True)

    @gui
    def panel(input_value: int):
        with style(width=1e8, height=None), style(width=input_value):
            paragraph(line, left=40, top=20, width=120, height=36)
        following(left=40, width=64, height=22)

    def app(shift=-12):
        panel(shift, left=0, top=0, width=320, height=200)

    host = typeface(app)
    host.step()

    def check(delta):
        runs.clear()
        host.step(shift=delta)
        rect, after = (host.cache.graph.info(ids[key])['rect'] for key in ('paragraph', 'after'))
        assert runs == [max(1, 280 + delta)]
        assert after[1] >= rect[1] + rect[3]
        host.step()
        assert len(runs) == 1
        return rect, after

    mid = check(-76)
    small = check(-170)
    assert small[0][3] > mid[0][3]
    assert check(-76) == mid
    check(90)
    assert check(-76) == mid
    host.click(45, mid[1][1] + 5)
    host.click(45, small[1][1] + 5)
    host.click(45, 205)
    assert clicked == [True]


def test_live_decorator_and_held_geometry(typeface):
    class Look:
        width = 12

    ids = []

    @style(Look)
    @gui(width=120, height=36)
    def box(cache=None):
        ids.append(cache.current)
        imgui.dummy(96, 24)

    @gui
    def parent():
        box(left=40, top=20)

    def app():
        parent(width=320, height=200)

    host = typeface(app)
    assert host.cache.graph.info(ids[-1])['rect'][2:] == (132, 36)
    host.cache.states[ids[-1]].width = 160
    for value, expected in [(None, 96), (1e8, 280), (12, 132), (0, 160)]:
        Look.width = value
        host.step()
        assert host.cache.graph.info(ids[-1])['rect'][2:] == (expected, 36)


def test_floor_binds_while_dragging_and_recovers(typeface):
    draw, _, _ = scene(typeface)
    for delta, expected in [(-1, 159), (-32, 128), (-64, 128), (-16, 144), (-64, 128)]:
        assert draw(request=(160, 160), limits={'min_width': 128, 'min_height': 128},
                    outer=style(width=delta, height=delta))[2:] == (expected, expected)
    assert draw(limits={'min_width': 96, 'min_height': 96})[2:] == (96, 96)


def test_fixed_call_and_user_window(typeface):
    ids = {}

    @gui
    def chip(cache=None):
        ids['content'] = cache.current
        imgui.dummy(96, 24)

    @gui
    def floating(cache=None):
        ids['window'] = cache.current
        with style(width=None, height=None):
            chip(width=120, height=36)

    def app():
        with style(width=1e8, height=None):
            floating(melty_window=True, initial={'left': 50, 'top': 20, 'width': 240, 'height': 180})

    host = typeface(app)
    host.step()
    assert host.cache.graph.info(ids['content'])['rect'][2:] == (96, 24)
    assert host.cache.graph.info(ids['window'])['rect'][2:] == (240, 180)
    assert 'fixed_width' not in host.cache.invocations[ids['window']][1]
    assert 'fixed_height' not in host.cache.invocations[ids['window']][1]
