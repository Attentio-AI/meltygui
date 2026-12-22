"""Layers (experiment, core/rendering/gui_layers.py): an effect that reads `behind` in a floating
window sees the app under the window: the root, and the windows below it. Run on a reserved desktop:

    .venv/bin/pytest tests/test_glass_layers.py

A case paints a root on the `stage` of tests/test_style_effect.py, floats a view over it and reads
that view's own texture back as linear floats, top row first.
"""
import pytest

from test_relative_style import light, rules                      # noqa: F401 (`rules`: a fixture)
from test_style_effect import BEHIND, BLURRED, MID, close, effect, seam, stage  # noqa: F401
from meltygui import style
from meltygui.core.rendering import gui_layers

RED, HOT = (1.0, 0.0, 0.0, 1.0), 'return vec4(4.0, 0.0, -0.25, 1.0);'
FAR = 'return behind(p + vec2(-300.0, 0.0));'


def glass(look=BEHIND, width=80, height=40):
    def paint(draw_list):
        with style(effect=look):
            draw_list.add_rect_filled(0, 0, width, height, MID)
    return paint


def floated(stage, name, paint, left, top, width=80, height=40):
    """A view of `paint` as a floating window with no title strip, its corner at `left`, `top`."""
    view = stage.view(name, paint, width, height)
    return lambda: view(melty_window=True, content_offset=(0, 0), initial=dict(left=left, top=top))


def test_glass_in_a_floating_window_shows_the_root_under_it(stage):
    """The window stands at 20, 20 over a seam at x 60: its own pixel 39 is the dark half."""
    pane = floated(stage, 'pane', glass(), 20, 20)

    def paint(draw_list):
        seam(draw_list)
        pane()
    stage.show(paint)
    image = stage.image('pane')
    close(image[20, 10], light(0.2))
    close(image[20, 70], light(0.8))
    close(image[20, 39], light(0.2))
    close(image[20, 40], light(0.8))
    assert image[20, 39, 3] == pytest.approx(1.0, abs=0.01)


def test_without_the_layers_a_floating_window_has_only_its_own_pixels(stage, monkeypatch):
    """The behaviour before: nothing is behind the glass, so it is see-through."""
    monkeypatch.setattr(gui_layers, 'LAYERS', False)
    pane = floated(stage, 'pane', glass(), 20, 20)

    def paint(draw_list):
        seam(draw_list)
        pane()
    stage.show(paint)
    assert stage.image('pane')[20, 39, 3] == pytest.approx(0.0, abs=0.01)


def test_a_window_below_is_behind_the_glass_where_it_overlaps(stage):
    """A red window under the left of the glass: red there, the root past it."""
    def red(draw_list):
        draw_list.add_rect_filled(0, 0, 30, 30, RED)
    card = floated(stage, 'card', red, 10, 25, 30, 30)
    pane = floated(stage, 'pane', glass(), 20, 20)

    def paint(draw_list):
        seam(draw_list)
        card()
        pane()
    stage.show(paint)
    image = stage.image('pane')
    close(image[20, 10], (1.0, 0.0, 0.0))                   # at 30, 40 of the app: inside the red window
    close(image[2, 10], light(0.2))                         # above it
    close(image[20, 25], light(0.2))                        # right of it
    close(image[20, 70], light(0.8))


def test_what_changes_under_the_glass_replays_the_window_and_runs_no_body_of_it(stage):
    tone = [0.2]
    pane = floated(stage, 'pane', glass(), 20, 20)

    def paint(draw_list):
        draw_list.add_rect_filled(0, 0, 120, 80, (tone[0], tone[0], tone[0], 1.0))
        pane()
    stage.show(paint)
    close(stage.image('pane')[20, 40], light(0.2))
    tone[0] = 0.8
    stage.cache.invalidate_id(stage.nodes['root'])
    ran = stage.frame()
    assert 'pane' not in ran
    stage.frame()
    close(stage.image('pane')[20, 40], light(0.8))


def test_nothing_is_replayed_or_painted_when_nothing_changes(stage):
    pane = floated(stage, 'pane', glass(), 20, 20)

    def paint(draw_list):
        seam(draw_list)
        pane()
    stage.show(paint, frames=6)
    layers = stage.cache.layers
    before = layers.paints, layers.replays
    for _ in range(5):
        assert stage.frame() == []
    assert (layers.paints, layers.replays) == before
    assert stage.asked == 0


def test_light_over_white_and_a_colour_under_none_come_through_the_glass(stage):
    """HDR and wide gamut: 4.0 and a negative channel are what the glass returns."""
    pane = floated(stage, 'pane', glass(), 20, 20)

    def paint(draw_list):
        with style(effect=HOT):
            draw_list.add_rect_filled(0, 0, 120, 80, MID)
        pane()
    stage.show(paint)
    pixel = stage.image('pane')[20, 40]
    assert pixel[0] == pytest.approx(4.0, abs=0.02) and pixel[2] == pytest.approx(-0.25, abs=0.02)


def test_a_blur_reads_past_the_edge_of_the_window(stage):
    """The seam is 4 px left of the window: a blur at the window's first pixels blends it in."""
    pane = floated(stage, 'pane', glass(effect(BLURRED, blur=8.0), 50, 40), 64, 20, 50, 40)

    def paint(draw_list):
        seam(draw_list)
        pane()
    stage.show(paint)
    image = stage.image('pane')
    dark, pale = light(0.2)[0], light(0.8)[0]
    assert dark + 0.02 < image[20, 0, 0] < pale - 0.01
    close(image[20, 40], light(0.8), atol=0.03)


@pytest.mark.parametrize('ground', [None, RED])
def test_a_sample_300_px_outside_the_window_is_the_app_there(stage, ground):
    """The window stands at 320 and reads 300 px to its left: its pixel 39 is the app's 59, either
    side of the seam. A fill of its own under the glass is not there: its pass ends at its edge."""
    def paint(draw_list):
        if ground:
            draw_list.add_rect_filled(0, 0, 80, 40, ground)
        with style(effect=FAR):
            draw_list.add_rect_filled(0, 0, 80, 40, MID)
    pane = floated(stage, 'pane', paint, 320, 20)

    def root(draw_list):
        seam(draw_list)
        pane()
    stage.show(root, width=400)
    image = stage.image('pane')
    close(image[20, 39], light(0.2))
    close(image[20, 40], light(0.8))
    close(image[20, 5], light(0.2))
    close(image[20, 75], light(0.8))


def test_inside_the_window_a_fill_of_its_own_is_behind_the_glass(stage):
    def paint(draw_list):
        draw_list.add_rect_filled(0, 0, 80, 40, RED)
        with style(effect=BEHIND):
            draw_list.add_rect_filled(10, 10, 70, 30, MID)
    pane = floated(stage, 'pane', paint, 20, 20)

    def root(draw_list):
        seam(draw_list)
        pane()
    stage.show(root)
    close(stage.image('pane')[20, 40], (1.0, 0.0, 0.0))


def test_a_sample_past_the_app_is_the_app_at_its_edge(stage):
    """300 px left of a window at 20 is outside the app: the scene ends there, as a pass does."""
    pane = floated(stage, 'pane', glass(FAR), 20, 20)

    def root(draw_list):
        seam(draw_list)
        pane()
    stage.show(root)
    close(stage.image('pane')[20, 40], light(0.2))


def test_a_window_below_is_there_300_px_outside_the_glass(stage):
    """A red window at 30..60 of the app, read from a window at 320: its pixels 10..40."""
    def red(draw_list):
        draw_list.add_rect_filled(0, 0, 30, 30, RED)
    card = floated(stage, 'card', red, 30, 25, 30, 30)
    pane = floated(stage, 'pane', glass(FAR), 320, 20)

    def root(draw_list):
        seam(draw_list)
        card()
        pane()
    stage.show(root, width=400)
    image = stage.image('pane')
    close(image[20, 25], (1.0, 0.0, 0.0))
    close(image[20, 5], light(0.2))
    close(image[20, 45], light(0.8))


def test_glass_in_the_root_is_as_it_was(stage):
    """A pass that is no window's has no scene: `behind` is the pass so far."""
    def paint(draw_list):
        seam(draw_list)
        with style(effect=BEHIND):
            draw_list.add_rect_filled(20, 20, 100, 60, MID)
    image = stage.show(paint)
    close(image[40, 59], light(0.2))
    close(image[40, 60], light(0.8))
