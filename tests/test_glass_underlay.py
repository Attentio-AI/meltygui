"""Experiment (glass-replay): what a floating window's `behind` reads (glass_underlay.py).

    .venv/bin/python -m pytest tests/test_glass_underlay.py -q

Two windows over a root with a seam: `low` shows what is behind it and paints a green mark, `top`
shows what is behind it 10 px to its left. Pixels are read from each window's own texture.
"""
import numpy
import pytest

from test_style_effect import stage, rules, seam, effect, close, light, pixels      # noqa: F401 (fixtures)
from meltygui import style
from meltygui.core.rendering import glass_underlay

GREEN, BLUE = (0.0, 1.0, 0.0, 1.0), (0.0, 0.0, 1.0, 1.0)


def native(stage):
    return hasattr(stage.cache._ensure_gpu(), 'underlay')


@pytest.fixture(params=['native', 'quads'])
def mode(request, monkeypatch, stage):
    """Both ways a window is given the layers under it (glass_underlay.py: `MODE`)."""
    if request.param == 'native' and not native(stage):
        pytest.skip('this raster was built without `underlay`')
    monkeypatch.setattr(glass_underlay, 'MODE', request.param)
    return request.param


def scene(stage, places):
    """The root with its two windows, and `image(name)`: a window's texture as it is presented."""
    here = style(effect=effect('return behind(p);'))
    shifted = style(effect=effect('return behind(p + shift);', shift=(-10.0, 0.0)))
    mark = [BLUE]

    def low(draw_list):
        with here:
            draw_list.add_rect_filled(0, 0, 40, 30, GREEN)
        draw_list.add_rect_filled(5, 10, 15, 20, GREEN)

    def top(draw_list):
        with shifted:
            draw_list.add_rect_filled(0, 0, 40, 30, GREEN)

    views = {'low': stage.view('low', low, 40, 30), 'top': stage.view('top', top, 40, 30)}

    def paint(draw_list):
        seam(draw_list)                                         # grey left of x 60, pale right of it
        draw_list.add_rect_filled(0, 0, 120, 6, mark[0])
        for name, view in views.items():
            view(key=name, melty_window=True, content_offset=(0, 0), initial=dict(left=places[name][0], top=places[name][1]))
    stage.show(paint)
    return mark


def test_a_window_reads_the_root_and_the_window_under_it(stage, mode):
    scene(stage, {'low': (30, 20), 'top': (40, 30)})
    low, top = stage.image('low'), stage.image('top')
    close(low[5, 10], light(0.2))                   # the root's grey at x 40
    close(low[5, 35], light(0.8))                   # and its pale half at x 65
    close(low[15, 10], GREEN[:3])                   # the mark it paints itself, at x 35 to 45 and y 30 to 40
    close(top[5, 12], GREEN[:3])                    # that mark, 10 px left of x 52, through `low`
    close(top[15, 15], light(0.2))                  # the root's grey, as `low` shows it
    close(top[15, 38], light(0.8))                  # and its pale half
    close(top[25, 15], light(0.2))                  # past `low` (y 55): the root alone
    close(top[25, 38], light(0.8))


def test_a_move_and_a_redraw_below_replay_the_window_without_its_body(stage, mode):
    mark = scene(stage, {'low': (30, 20), 'top': (40, 30)})
    cache, nodes = stage.cache, stage.nodes
    stage.frame()
    idle = cache.underlay.renders
    stage.frame()
    assert cache.underlay.renders == idle           # nothing moved: no pass is drawn again
    cache.states[nodes['top']].left = 20            # `top` now reads the root's grey alone
    cache.states[nodes['top']].top = 60
    ran = stage.frame()
    assert 'top' not in ran and 'low' not in ran
    close(stage.image('top')[5, 5], light(0.2))
    assert cache.underlay.renders > idle
    cache.states[nodes['top']].top = 0              # over the root's mark, which then changes colour
    stage.frame()
    close(stage.image('top')[2, 30], BLUE[:3])
    close(stage.image('top')[20, 30], light(0.2))
    mark[0] = GREEN
    ran = stage.frame() if cache.invalidate_id(nodes['root']) or True else None
    assert ran == ['root']                          # the windows over it are replayed, not run
    close(stage.image('top')[2, 30], GREEN[:3])


def test_the_window_above_is_not_under_the_one_below(stage, mode):
    scene(stage, {'low': (30, 20), 'top': (30, 20)})
    cache, nodes = stage.cache, stage.nodes
    close(stage.image('top')[15, 20], GREEN[:3])                # `low`'s mark, 10 px left of x 50
    cache.graph.raise_window(nodes['low'])                      # `low` on top: it now reads `top`, which no longer reads it
    for _ in range(3):
        stage.frame()
    close(stage.image('top')[15, 20], light(0.2))               # the root alone, at x 40
    close(stage.image('low')[25, 5], light(0.2))


@pytest.mark.parametrize('lever', ['toggle', 'module'])
def test_the_original_window_holds_only_its_own_pixels(stage, monkeypatch, lever):
    if lever == 'module':
        monkeypatch.setattr(glass_underlay, 'MODE', None)
    else:
        from meltygui.core.runtime.toggles import Toggles
        monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    scene(stage, {'low': (30, 20), 'top': (40, 30)})
    low = stage.image('low')
    assert not numpy.allclose(low[5, 35][:3], light(0.8), atol=0.02)    # no pale half of the root in it
    close(low[15, 10], GREEN[:3])
    assert stage.cache.underlay.renders == 0


def reach(stage):
    """A window at x 70 whose left half shows what is 30 px to its left: x 45 of the root, past its edge."""
    far = style(effect=effect('return behind(p + shift);', shift=(-30.0, 0.0)))

    def window(draw_list):
        with far:
            draw_list.add_rect_filled(0, 0, 20, 30, GREEN)
    view = stage.view('low', window, 40, 30)

    def paint(draw_list):
        seam(draw_list)
        view(key='low', melty_window=True, content_offset=(0, 0), initial=dict(left=70, top=20))
    stage.show(paint)
    return stage.image('low')


def test_the_quad_way_stops_at_the_edge_of_the_window(stage, monkeypatch):
    """The tradeoff of `quads`: past the window's own rectangle `behind` is the pixel at its edge."""
    monkeypatch.setattr(glass_underlay, 'MODE', 'quads')
    image = reach(stage)
    close(image[15, 5], light(0.8))                 # the root's pale half at x 70, not its grey at x 45
    close(image[15, 30], light(0.8))                # and its texture is a copy of what is under it


def test_the_native_way_keeps_only_its_own_pixels_and_reads_past_its_edge(stage, monkeypatch):
    if not native(stage):
        pytest.skip('this raster was built without `underlay`')
    monkeypatch.setattr(glass_underlay, 'MODE', 'native')
    image = reach(stage)
    close(image[15, 5], light(0.2))                 # x 45 of the root, 25 px left of the window: its grey half
    assert image[15, 30][3] == 0                    # where it drew nothing it covers nothing
    assert stage.frame() == []                      # and no body ran twice to get there


def test_native_nested_lens_reads_a_lower_window_300_pixels_away(stage, monkeypatch):
    monkeypatch.setattr(glass_underlay, 'MODE', 'native')
    far = style(effect='return behind(p - vec2(300., 0.));')

    def sample(dl):
        with far:
            dl.add_rect_filled(0, 0, 40, 30, BLUE)

    lens = stage.view('lens', sample, 40, 30)
    panel = stage.view('panel', lambda dl: lens(left=12, top=5), 280, 50)
    mark = stage.view('mark', lambda dl: dl.add_rect_filled(0, 0, 40, 30, GREEN), 40, 30)

    def paint(dl):
        mark(melty_window=True, left=32, top=15, content_offset=(0, 0))
        panel(melty_window=True, left=320, top=10, content_offset=(0, 0))

    stage.show(paint, width=640, height=80, tint=BLUE)
    close(stage.image('panel')[20, 32], GREEN[:3])
    stage.cache.graph.raise_window(stage.nodes['mark'])
    assert stage.frame() == []
    close(stage.image('panel')[20, 32], BLUE[:3])


def test_light_over_white_under_a_window_is_read_as_it_is(stage, mode):
    bright = style(effect=effect('return vec4(4.0, 0.0, -0.25, 1.0);'))
    here = style(effect=effect('return behind(p);'))

    def window(draw_list):
        with here:
            draw_list.add_rect_filled(0, 0, 40, 30, GREEN)
    view = stage.view('low', window, 40, 30)

    def paint(draw_list):
        with bright:
            draw_list.add_rect_filled(0, 0, 120, 80, GREEN)
        view(key='low', melty_window=True, content_offset=(0, 0), initial=dict(left=30, top=20))
    stage.show(paint)
    close(stage.image('low')[15, 20], (4.0, 0.0, -0.25))        # HDR and out of gamut, not clipped
