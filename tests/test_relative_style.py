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

    def rules(self, rule, radius=None):
        self.told.append(('now', rule, radius))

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
        imgui=SimpleNamespace(DrawCapture=Base, forget_styles=lambda: None, forget_style=lambda address: None, style_arguments=lambda rule=None: ('parent', 'delta'), set_style_curve=lambda *curve: None,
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
    relative_style.SURFACES.clear()         # a stand-in left with a running view is no surface of the next test
    del relative_style.LOOSE[:]
    relative_style.OPEN[0] = 0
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


def test_a_pushed_style_is_told_for_the_rest_of_the_run_and_popped_last_first(rules):
    owner, levels = surface({1: 0})
    own, lift, square = (lambda parent, delta: parent), (lambda parent, delta: parent + 1), (lambda parent, delta: 0.0)
    rules['app:view1'] = row(own)
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    raised, squared = style(background=lift), style(radius=square)
    with raised:
        assert scope.told[-1] == ('now', lift, None)
        squared.push()                                          # only a radius: the background under it holds
        assert scope.told[-1] == ('now', lift, square)
        with pytest.raises(RuntimeError):
            raised.pop()                                        # not the last one pushed
        squared.pop()
        assert scope.told[-1] == ('now', lift, None)
    assert scope.told[-1] == ('now', own, None)                 # what the run began with
    with pytest.raises(RuntimeError):
        raised.pop()                                            # not pushed
    with pytest.raises(TypeError):
        style(base=(0.1, 0.1, 0.1)).push()                      # nothing to paint in a part of a body
    raised.push()                                               # left on: it ends with the body
    assert relative_style.OPEN[0] == 1
    scope.end_view(True)
    assert relative_style.OPEN[0] == 0 and not levels.stacks


def test_rules_with_the_same_code_and_captures_are_one_rule(rules):
    def made(step):
        return style(background=lambda parent, delta: parent + delta + step)
    assert made(0.1).background is made(0.1).background         # a lambda written in a body, run after run
    assert made(0.1).background is not made(0.2).background
    holds = lambda parent, delta, table=[]: parent              # what it captured has no hash: it is itself
    assert style(background=holds).background is holds


def test_a_view_called_under_a_pushed_style_has_it_until_it_is_called_without(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2})
    own, lift = (lambda parent, delta: parent), (lambda parent, delta: parent + 1)
    rules['app:view1'] = row(own)
    for node in (1, 2, 3):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    owner.stack.append(1)
    assert not levels.tell(2, 1)                                # nothing pushed: nothing to tell
    with style(background=lift):
        assert levels.tell(2, 1) and owner.woken == [2, 3]      # it and the view inside it run again
        assert not levels.tell(2, 1)                            # the same rule in the next run: nothing new
    for node in (2, 3):
        owner.captures[node].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        assert owner.captures[node].told[-1] == (lift, None, False)
    assert levels.tell(2, 1) and not levels.pushed              # called outside the block again
    owner.captures[3].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[3].told[-1] == (own, None, False)


def test_a_style_pushed_outside_a_view_is_for_the_views_called_there(rules):
    owner, levels = surface({1: 0})
    lift = lambda parent, delta: parent + 1
    with style(background=lift):                                # the body of an immediate root: no view runs
        assert levels.tell(1, 0)
    owner.captures[1].begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert owner.captures[1].told[-1] == (lift, None, False)
    assert not relative_style.LOOSE and relative_style.OPEN[0] == 0


def test_a_view_under_no_style_is_styled_from_the_run_after_its_first_push(rules):
    owner, levels = surface({1: 0})
    lift = lambda parent, delta: parent + 1
    scope = owner.captures[1]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert scope.told == [(None, None, False)]                  # as written, and nothing to push on
    owner.stack.append(1)
    with style(background=lift):
        pass
    assert owner.later == [1] and scope.told == [(None, None, False)]
    scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
    assert scope.told[-1] == (relative_style.written, None, False)
    with style(background=lift):
        assert scope.told[-1] == ('now', lift, None)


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


@pytest.mark.parametrize('bare', [False, True])
def test_a_pushed_style_reaches_the_raster(rules, monkeypatch, bare):
    """The real path, under no `@style`, and (`bare`) in an app that has none at all: a block and a
    push style the fills drawn in them and the view called there, and nothing else."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    if bare:
        rules.clear()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []
    cache.melty_colors()
    lift = style(background=lambda parent, delta: parent + delta + 0.1)

    @cache.gui(width=20, height=20)
    def chip(input_value: str):
        nodes[input_value] = cache.current
        runs.append(input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=200, height=40)
    def card():
        nodes['card'] = cache.current
        runs.append('card')
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(0, 0, 40, 40, (0.2, 0.2, 0.2, 1.0))           # before the block: as written
        with style(background=lambda parent, delta: parent + delta + 0.1):      # written here, in every run
            draw_list.add_rect_filled(50, 0, 90, 40, (0.2, 0.2, 0.2, 1.0))
            chip('in', left=60, top=10)
        lift.push()
        draw_list.add_rect_filled(100, 0, 140, 40, (0.2, 0.2, 0.2, 1.0))
        lift.pop()
        draw_list.add_rect_filled(150, 0, 190, 40, (0.2, 0.2, 0.2, 1.0))        # after: as written
        chip('out', left=160, top=10)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    try:
        for _ in range(4):
            frame()
        image = pixels(cache, nodes['card'], 200, 40)
        numpy.testing.assert_allclose(image[20, 20, :3], light(0.2), atol=0.02)
        numpy.testing.assert_allclose(image[20, 55, :3], light(0.3), atol=0.02)     # in the block: a step
        numpy.testing.assert_allclose(image[20, 120, :3], light(0.3), atol=0.02)    # between push and pop: a step
        numpy.testing.assert_allclose(image[20, 155, :3], light(0.2), atol=0.02)
        # The view called in the block sits on the styled box and has the rule: one more step. The other is as written.
        numpy.testing.assert_allclose(pixels(cache, nodes['in'], 20, 20)[10, 10, :3], light(0.4), atol=0.02)
        numpy.testing.assert_allclose(pixels(cache, nodes['out'], 20, 20)[10, 10, :3], light(0.2), atol=0.02)
        assert relative_style.OPEN[0] == 0
        del runs[:]
        frame()
        assert runs == []                                                           # settled: nothing runs when idle
        cache.invalidate(card)
        frame()
        assert runs == ['card']                                 # the lambda of the block is the same rule: its view stays
    finally:
        cache.close()


@pytest.mark.parametrize('how', ['block', 'captured', 'decorator'])
def test_a_rule_that_reads_a_live_value_shows_it_when_its_body_runs(rules, monkeypatch, how):
    """A rule reads a setting instead of capturing it: when the body that pushes it (or the view
    under its `@style`) runs again, what was drawn with the old answers is drawn with the new ones,
    the view inside included, and nothing runs after that."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.gui_prototype import _renderer_name
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs = RetainedGui(calibration=False), {}, []

    class Setting:
        step = 0.1

    cache.melty_colors()
    imgui.forget_styles()

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    def content():
        imgui.get_window_draw_list().add_rect_filled(0, 0, 100, 40, (0.2, 0.2, 0.2, 1.0))
        chip(left=40, top=10)

    @cache.gui(width=100, height=40)
    def card():
        nodes['card'] = cache.current
        runs.append('card')
        if how == 'block':
            with style(background=lambda parent, delta: parent + delta + Setting.step):
                content()
        elif how == 'captured':
            step = Setting.step                     # read in the body: each value is another rule
            with style(background=lambda parent, delta: parent + delta + step):
                content()                           # the view called here is told, though its call is the same
        else:
            content()

    if how == 'decorator':
        rules[_renderer_name(card)] = row(lambda parent, delta: parent + delta + Setting.step)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    def shown():
        return (pixels(cache, nodes['card'], 100, 40)[20, 10, :3], pixels(cache, nodes['chip'], 20, 20)[10, 10, :3])

    try:
        for _ in range(4):
            frame()
        box, inner = shown()
        numpy.testing.assert_allclose(box, light(0.3), atol=0.02)
        numpy.testing.assert_allclose(inner, light(0.4), atol=0.02)
        Setting.step = 0.2                                     # the setting changes, and its view runs
        cache.invalidate(card)
        del runs[:]
        frame()
        frame()
        box, inner = shown()
        numpy.testing.assert_allclose(box, light(0.4), atol=0.02)
        numpy.testing.assert_allclose(inner, light(0.6), atol=0.02)
        assert runs.count('card') == 1
        del runs[:]
        frame()
        assert runs == []                                   # the same answers: nothing runs
    finally:
        cache.close()


def test_a_view_is_told_when_the_push_around_its_call_comes_or_goes(rules, monkeypatch):
    """The call of the view inside is the same in every run, so it is finished natively and never
    reaches the wrapper that tells it: a body that pushes another number of styles than in its last
    run runs once more, in the next frame, with all it calls told anew."""
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes, runs, lifted = RetainedGui(calibration=False), {}, [], [False]
    cache.melty_colors()
    lift = style(background=lambda parent, delta: parent + delta + 0.1)

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        runs.append('chip')
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.2, 0.2, 0.2, 1.0))

    @cache.gui(width=100, height=40)
    def card():
        runs.append('card')
        if lifted[0]:
            lift.push()
        chip(left=40, top=10)

    def frame():
        cache._take_later()
        cache.flush()
        with cache.frame():
            card()
        cache.flush()

    def shown():
        return pixels(cache, nodes['chip'], 20, 20)[10, 10, :3]

    try:
        for _ in range(3):
            frame()
        numpy.testing.assert_allclose(shown(), light(0.2), atol=0.02)
        for lifted[0], grey in ((True, 0.3), (False, 0.2)):
            cache.invalidate(card)
            frame()
            frame()
            numpy.testing.assert_allclose(shown(), light(grey), atol=0.02)
            del runs[:]
            frame()
            frame()
            assert runs == []                               # told, and the native path again
    finally:
        cache.close()


def test_a_rule_goes_with_the_last_thing_that_holds_it(rules, monkeypatch):
    import sys
    gone = []
    monkeypatch.setitem(sys.modules, 'meltygui_imgui', SimpleNamespace(forget_style=gone.append))
    edits, known = relative_style.EDITS[0], len(relative_style.RULES)
    held = None
    for step in range(5000):                # a slider dragged: every value it passes is another rule
        held = style(background=lambda parent, delta, step=step: parent + delta + step)
    assert len(relative_style.RULES) == known + 1               # only the one a style still holds
    assert len(gone) == 4999                                    # the binding dropped the others' answers
    assert relative_style.EDITS[0] == edits                     # and no view ran again for it
    last = id(held.background)
    del held
    assert gone[-1] == last and len(relative_style.RULES) == known


def test_a_pushed_rule_is_kept_until_the_body_pushes_another(rules, monkeypatch):
    import sys
    gone = []
    monkeypatch.setitem(sys.modules, 'meltygui_imgui', SimpleNamespace(forget_style=gone.append))
    owner, levels = surface({1: 0})
    rules['app:view1'] = row(lambda parent, delta: parent)
    scope = owner.captures[1]

    def run(step):
        """The body of view 1, with a block whose rule captured `step`."""
        scope.begin_view(10.0, 10.0, 0.0, 0.0, b'view')
        owner.stack.append(1)
        with style(background=lambda parent, delta: parent + delta + step):
            told = scope.told[-1][1]
        owner.stack.pop()
        scope.end_view(True)
        del scope.told[:]                       # the stand-in's notes hold the rules it was told
        return id(told)

    first = run(0.1)
    assert run(0.1) == first and not gone       # the same rule run after run: its answers are kept
    second = run(0.2)
    assert gone == [first]                      # the body pushes another: the old one goes
    assert run(0.2) == second and gone == [first]


def test_a_rule_that_is_no_function_is_itself(rules, monkeypatch):
    import functools
    import sys
    gone = []
    monkeypatch.setitem(sys.modules, 'meltygui_imgui', SimpleNamespace(forget_style=gone.append))

    class Fixed:
        __slots__ = ()                          # takes no weak reference

        def __call__(self, parent, delta):
            return parent

    fixed = Fixed()
    assert style(background=fixed).background is fixed
    part = functools.partial(lambda step, parent, delta: parent + delta + step, 0.1)
    watched = len(relative_style.WATCHED)
    for run in range(3):                        # a named one, given to a style in every run
        assert style(background=part).background is part
    assert len(relative_style.WATCHED) == watched + 1
    last = id(part)
    del part
    assert gone == [last] and len(relative_style.WATCHED) == watched


def test_a_rule_names_its_arguments():
    """A rule is given the arguments its signature names (meltygui-imgui: `style_arguments`), and a
    name that is none of them is refused where the style is written."""
    style(background=lambda parent: parent, radius=lambda: 2.0)
    style(background=lambda delta, parent, lift=0.1: parent + delta + lift)
    with pytest.raises(TypeError, match='parent, delta'):
        style(background=lambda parent, depth: parent)
    with pytest.raises(TypeError, match='parent, delta'):
        style(radius=lambda corner: corner)
