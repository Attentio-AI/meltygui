"""Relative styles (core/styling/relative_style.py): what the surface tells the binding, on stand-ins
with no window, and at the end the real path through capture and raster, which needs a reserved
desktop. The styling itself is tested in meltygui-imgui (tests/test_relative_style.py).

    .venv/bin/pytest tests/test_relative_style.py
"""
import math
from types import SimpleNamespace

import numpy
import pytest

from meltygui.core.styling import relative_style
from meltygui.core.styling.relative_style import Levels, recorder, style


class Base:
    """What the styles use of the binding's DrawCapture."""
    moved = False
    tint = None

    def __init__(self, identity):
        self.told = []
        self.seats = {}

    def restyle(self, rule, tint=None, portal=False, base=None, radius=None):
        told = (rule, tint, portal)
        if base is not None or radius is not None:
            told += (base,)
        if radius is not None:
            told += (radius,)
        self.told.append(told)

    def begin_view(self, width, height, x, y, label):
        pass

    def end_view(self, end_if_idle):
        return 1.0, 1.0, False, ()

    def seat(self, child, x, y):
        return self.seats.get(child.node, 0)

    def close(self):
        pass


def surface(parents, portals=()):
    """A RetainedGui as far as the styles read it: `parents` is node -> parent."""
    owner = SimpleNamespace(
        captures={}, stack=[], states={}, invocations={}, capture_children={}, woken=[], later=[],
        records={node: (None, None, SimpleNamespace(__module__='app', __qualname__=f'view{node}')) for node in parents},
        imgui_input=SimpleNamespace(root=None), executor=SimpleNamespace(forget_capture=lambda node: None),
        imgui=SimpleNamespace(DrawCapture=Base, forget_styles=lambda: None, set_style_curve=lambda *curve: None,
                              STYLE_RADIUS=True),
        graph=SimpleNamespace(parent=parents.__getitem__, is_portal=lambda node: node in portals,
                              origin=lambda node: (10.0 * node, 0.0)))
    owner.graph.invalidate_node = owner.woken.append
    owner.wake_next = owner.later.append
    levels = Levels(owner)
    for node, parent in parents.items():
        owner.captures[node] = levels.capture(node)
        owner.capture_children.setdefault(parent, set()).add(node)
    return owner, levels


def row(background=None, radius=None, base=None):
    """What a `@style` writes for its view."""
    return {'background': background, 'radius': radius, 'base': base}


@pytest.fixture(autouse=True)
def rules():
    """Each test writes its own rows; one is there from the start, so views get a styled recorder."""
    kept = dict(relative_style.STYLES)
    relative_style.STYLES.clear()
    relative_style.STYLES['another app'] = dict(relative_style.NOTHING)
    yield relative_style.STYLES
    relative_style.STYLES.clear()
    relative_style.STYLES.update(kept)


def test_style_writes_a_row_by_view_name():
    def view():
        pass
    view.__gui__ = True
    view.__gui_definition__ = (view, {})
    before = relative_style.EDITS[0]
    rule = lambda parent, delta: parent
    assert style(background=rule)(view) is view
    assert relative_style.STYLES[f'{view.__module__}:{view.__qualname__}'] == {'background': rule, 'radius': None, 'base': None}
    assert relative_style.EDITS[0] == before + 1
    with pytest.raises(TypeError):
        style(background=0.5)
    with pytest.raises(TypeError):
        style(radius=4.0)
    with pytest.raises(TypeError):
        style(background=rule)(lambda: None)


def test_a_run_is_told_the_nearest_rule_its_tint_and_whether_it_floats(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2, 4: 0}, portals={3})
    outer, inner = (lambda parent, delta: parent), (lambda parent, delta: delta)
    rules['app:view1'], rules['app:view3'] = row(outer), row(inner)
    owner.invocations[2] = (None, {'tint': (0.1, 0.2, 0.3, 1.0)})
    owner.invocations[1] = (None, {'tint': (0.1, 0.2, 0.3, 0.5)})      # see-through: no level of its own
    for node in owner.captures:
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(outer, None, False)]
    assert owner.captures[2].told == [(outer, (0.1, 0.2, 0.3, 1.0), False)]
    assert owner.captures[3].told == [(inner, None, True)]             # a rule further in
    assert owner.captures[4].told == [(None, None, False)]             # no @style above it: as written


def test_each_property_is_found_by_itself(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2})
    tone, outer, inner = (lambda parent, delta: parent), (lambda parent, delta: 4.0), (lambda parent, delta: 0.0)
    rules['app:view1'] = row(tone, radius=outer)
    rules['app:view2'] = row(radius=inner)                      # only a radius: the background of view1 stays
    for node in owner.captures:
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(tone, None, False, None, outer)]
    assert owner.captures[3].told == [(tone, None, False, None, inner)]
    rules.clear()
    rules['app:view1'] = row(radius=outer)                      # a radius alone: colours as written
    relative_style.EDITS[0] += 1
    owner.captures[2].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[2].told[-1] == (relative_style.written, None, False, None, outer)


def test_a_base_is_told_to_the_view_it_was_given_to(rules):
    def view():
        pass
    view.__gui__ = True
    view.__gui_definition__ = (view, {})
    view.__module__, view.__qualname__ = 'app', 'view1'
    style(base=(0.9, 0.9, 0.9))(view)
    owner, levels = surface({1: 0, 2: 1})
    for node in owner.captures:
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(relative_style.written, None, False, (0.9, 0.9, 0.9))]
    assert owner.captures[2].told == [(relative_style.written, None, False)]      # the views inside follow it
    with pytest.raises(TypeError):
        style(base=0.5)


def test_an_immediate_root_gives_its_rule_to_every_view(rules):
    owner, levels = surface({1: 0})
    rule = lambda parent, delta: parent
    rules['app:root'] = row(rule)
    owner.imgui_input.root = 'app:root'
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told == [(rule, None, False)]


def test_a_tint_is_the_one_its_run_styled_as_bright_and_wide_as_the_rule_made_it(rules):
    owner, levels = surface({1: 0})
    owner.stack.append(1)
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == (0.2, 0.2, 0.2, 1.0)
    owner.captures[1].tint = (0.3, 1.4, -0.1)
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == (0.3, 1.4, -0.1, 1.0)
    assert levels.tint((0.2, 0.2, 0.2, 0.5)) == (0.2, 0.2, 0.2, 0.5)


def test_views_inside_are_seated_when_the_fills_changed(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 1, 4: 1})
    parent = owner.captures[1]
    parent.seats = {2: 1, 3: 2}
    parent.end_view(True)
    assert owner.woken == [] and owner.later == []                     # the same fills as last time
    parent.moved = True
    parent.end_view(True)
    assert owner.woken == [2]                                          # styled on another level: runs now
    assert owner.later == [3]                                          # ran in this frame already: runs in the next


def test_an_edited_rule_runs_every_view_again(rules):
    owner, levels = surface({1: 0, 2: 1})
    levels.refresh()
    assert owner.woken == []
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert sorted(owner.woken) == [1, 2]


def test_a_view_recorded_before_the_first_style_gets_a_recorder_that_takes_one(rules):
    owner, levels = surface({1: 0})
    closed = []
    owner.captures[1] = SimpleNamespace(close=lambda: closed.append(1))     # the binding's own recorder
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert closed == [1] and 1 not in owner.captures and owner.woken == [1]


def test_an_app_without_a_style_records_with_the_binding(rules):
    owner, levels = surface({1: 0})
    rules.clear()
    assert type(levels.capture(1)) is Base


def pixels(cache, node, width, height):
    """A view's texture as linear RGBA floats, top row first."""
    from OpenGL import GL as gl
    previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
    gl.glBindTexture(gl.GL_TEXTURE_2D, cache.gpu.texture(node))
    try:
        data = gl.glGetTexImage(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, gl.GL_FLOAT)
        return numpy.flipud(numpy.frombuffer(data, dtype=numpy.float32).reshape(height, width, 4))
    finally:
        gl.glBindTexture(gl.GL_TEXTURE_2D, previous)


def light(grey):
    from meltygui import hdr_color
    return [hdr_color.srgb_to_linear(grey)] * 3


def test_styled_views_reach_the_raster(rules, monkeypatch):
    """The real path: a tinted view, a box in it, text and a child view in the box, a wide colour."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.gui_prototype import _renderer_name
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes = RetainedGui(calibration=False), {}
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=120, height=40, tint=(0.2, 0.2, 0.2, 1.0))
    def card():
        nodes['card'] = cache.current
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(40, 0, 120, 40, (0.2, 0.2, 0.2, 1.0))        # a box: a level on the tint
        draw_list.add_rect_filled(50, 4, 53, 36, (0.5, 0.5, 0.5, 1.0))         # thin: a mark on the box
        draw_list.add_rect_filled(4, 4, 14, 36, (0.9, 0.9, 0.9, 1.0))          # a level on the tint, past white
        chip(left=90, top=10)

    rules[_renderer_name(card)] = row(lambda parent, delta: parent + delta + 0.1)
    try:
        card()
        image = pixels(cache, nodes['card'], 120, 40)
        numpy.testing.assert_allclose(image[20, 30, :3], light(0.3), atol=0.02)     # the tint: a step over the window
        numpy.testing.assert_allclose(image[20, 70, :3], light(0.4), atol=0.02)     # the box in it: another
        numpy.testing.assert_allclose(image[20, 51, :3], light(0.7), atol=0.02)     # a mark keeps its 0.3 over the box
        numpy.testing.assert_allclose(image[20, 9, :3], light(1.1), rtol=0.05)      # 0.7 over the tint, a step: past white
        assert image[20, 9, 0] > 1.0                                                # and not held at white
        # The child sits on the box, 0.4: its own fill of the same colour is one more step.
        numpy.testing.assert_allclose(pixels(cache, nodes['chip'], 20, 20)[10, 10, :3], light(0.5), atol=0.02)
    finally:
        cache.close()


def test_a_view_mounted_after_its_parent_ran_sits_on_the_parent_fill(rules, monkeypatch):
    """A list that grows (a dict row opened): the view it mounts below its old height runs after it,
    alone, and is styled on the box that holds it once the next frame has run it again."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.gui_prototype import _renderer_name
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, opened, alone = RetainedGui(calibration=False), {}, [False], []
    cache.melty_colors()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        alone.append(len(cache.stack) == 1)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=120, height=None, scroll=True)
    def column():
        nodes['column'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 120, 60 if opened[0] else 20, (0.2, 0.2, 0.2, 1.0))
        imgui.dummy(120, 20)
        if opened[0]:
            chip(left=10, top=30)
            imgui.dummy(120, 40)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            column()
        cache.flush()

    rules[_renderer_name(column)] = row(lambda parent, delta: parent + delta + 0.1)
    try:
        frame()
        opened[0] = True
        cache.invalidate(column)
        frame()
        assert alone == [True]                              # mounted after the column's run, on its own
        frame()
        # The box is a step over the window, 0.3; the chip's own fill of the same colour one more over the box.
        numpy.testing.assert_allclose(pixels(cache, nodes['column'], 120, math.ceil(cache.graph.rect(nodes['column'])[3]))[45, 60, :3], light(0.3), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['chip'], 20, 20)[10, 10, :3], light(0.4), atol=0.02)
    finally:
        cache.close()
