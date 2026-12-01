"""Relative styles (core/styling/relative_style.py): on draw lists built here, with no window and
no GL, and at the end through the real capture and raster, which needs a reserved desktop.

    .venv/bin/pytest tests/test_relative_style.py
"""
from types import SimpleNamespace

import numpy
import pytest

from meltygui.core.styling import relative_style
from meltygui.core.styling.relative_style import Levels, backdrop, recolor, recorder, resolve, style

WHITE = (0.5, 0.25)             # the atlas's white pixel
ATLAS = object()                # the atlas's texture id
OPAQUE = 0xFF000000             # the SDR bit over full alpha
VERTEX = numpy.dtype([('x', '<f4'), ('y', '<f4'), ('u', '<f4'), ('v', '<f4'), ('color', '<u4')])
COMMAND = numpy.dtype({'names': ['clip', 'texture', 'vertex', 'index', 'count'],
                       'formats': ['4<f4', '<u8', '<u4', '<u4', '<u4'], 'offsets': [0, 16, 24, 28, 32], 'itemsize': 56})
IMGUI = SimpleNamespace(get_io=lambda: SimpleNamespace(fonts=SimpleNamespace(texture_id=ATLAS)),
                        get_font_tex_uv_white_pixel=lambda: WHITE,
                        get_style_color_vec_4=lambda which: (0.1, 0.1, 0.1, 1.0), COLOR_WINDOW_BACKGROUND=2)


def packed(red, green, blue, top=0xFF):
    return top << 24 | blue << 16 | green << 8 | red


def drawn(vertices, clip=(0.0, 0.0, 100.0, 20.0), commands=None):
    """A draw list as DrawCapture.buffers lists it, and the arrays that hold its memory.
    `vertices`: (x, y, u, v, colour) rows; `commands`: (texture, first index, index count) rows."""
    held = numpy.array(vertices, VERTEX)
    indices = numpy.arange(len(held), dtype='<u4')
    rows = numpy.zeros(len(commands or [0]), COMMAND)
    for at, (texture, start, count) in enumerate(commands or [(ATLAS, 0, len(held))]):
        rows[at] = (clip, id(texture), 0, start, count)
    item = (rows.ctypes.data, len(rows), held.ctypes.data, len(held), indices.ctypes.data, len(indices))
    return item, (held, indices, rows)


def rectangle(left, top, right, bottom, color, u=WHITE[0], v=WHITE[1]):
    return [(left, top, u, v, color), (right, top, u, v, color), (right, bottom, u, v, color), (left, bottom, u, v, color)]


def surface(parents, portals=()):
    """A RetainedGui as far as the styles read it: `parents` is node -> parent."""
    owner = SimpleNamespace(
        captures={}, stack=[], states={}, invocations={}, capture_children={}, imgui=IMGUI,
        records={node: (None, None, SimpleNamespace(__module__='app', __qualname__=f'view{node}')) for node in parents},
        imgui_input=SimpleNamespace(root=None), woken=[],
        graph=SimpleNamespace(parent=parents.__getitem__, is_portal=lambda node: node in portals))
    owner.graph.invalidate_node = owner.woken.append
    owner.executor = SimpleNamespace(forget_capture=lambda node: None)
    levels = Levels(owner)
    levels.kind = recorder(Base)
    relative_style.STYLES['an app with a style'] = None
    for node, parent in parents.items():
        owner.captures[node] = levels.capture(node)
        owner.capture_children.setdefault(parent, set()).add(node)
    return owner, levels


def run(scope, vertices):
    """One run of a view that drew `vertices`: a fresh draw list, as every run records one."""
    item, scope.memory = drawn(vertices)
    scope.listed = [item]
    scope.end_view(True)
    return scope.memory[0]


class Base:
    """What the styles use of the binding's DrawCapture."""
    listed = ()
    idle = True

    def __init__(self, identity):
        pass

    def end_view(self, end_if_idle):
        return 1.0, 1.0, False, (self.listed if self.idle else None)

    def buffers(self):
        return self.listed


@pytest.fixture(autouse=True)
def rules():
    """Each test writes its own rows."""
    kept = dict(relative_style.STYLES)
    relative_style.STYLES.clear()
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
    assert relative_style.STYLES[f'{view.__module__}:{view.__qualname__}'] is rule
    assert relative_style.EDITS[0] == before + 1
    with pytest.raises(TypeError):
        style(background=0.5)
    with pytest.raises(TypeError):
        style(background=rule)(lambda: None)


def test_recolor_moves_plain_colours_and_keeps_the_rest():
    wide = packed(10, 20, 30, top=0x40)                 # no SDR bit: a wide colour
    vertices = (rectangle(0, 0, 10, 10, packed(10, 250, 100, top=0xC0))        # half see-through
                + rectangle(0, 0, 10, 10, wide)
                + rectangle(0, 0, 10, 10, packed(255, 255, 255), u=0.0, v=0.0))  # an image's corners
    item, (held, _, _) = drawn(vertices, commands=[(ATLAS, 0, 8), (object(), 8, 4)])
    recolor(IMGUI, [item], (0.1, 0.1, -0.5))
    assert held['color'][0] == packed(10 + 26, 255, 0, top=0xC0)        # clipped at both ends, alpha as it was
    assert held['color'][4] == wide
    assert held['color'][8] == packed(255, 255, 255)


def test_backdrop_is_the_tint_or_the_fill_a_view_opens_with():
    owner, _ = surface({1: 0})
    grey = packed(51, 51, 51)
    fill, kept = drawn(rectangle(0, 0, 100, 20, grey) + rectangle(4, 4, 30, 16, packed(255, 0, 0)))
    assert backdrop(owner, 1, [fill]) == (0.2, 0.2, 0.2)
    # A rounded fill is feathered: every second vertex is the same colour, clear.
    corners = rectangle(0, 0, 100, 20, grey)
    feathered, kept_too = drawn([row for corner in corners for row in (corner, corner[:4] + (grey & 0xFFFFFF,))])
    assert backdrop(owner, 1, [feathered]) == (0.2, 0.2, 0.2)
    for other in (rectangle(0, 0, 60, 20, grey),                                        # stops short of the view
                  rectangle(0, 0, 100, 20, grey, u=0.9),                                # text or an image
                  rectangle(0, 0, 100, 20, packed(51, 51, 51, top=0xC0)),               # see-through
                  [(0, 0, *WHITE, grey), (0, 0, *WHITE, grey & 0xFFFFFF), (100, 20, *WHITE, grey & 0xFFFFFF), (0, 20, *WHITE, grey)]):   # an outline
        item, kept_other = drawn(other)
        assert backdrop(owner, 1, [item]) is None
    owner.invocations[1] = (None, {'tint': (0.3, 0.4, 0.5, 1.0)})
    assert backdrop(owner, 1, [fill]) == (0.3, 0.4, 0.5)
    owner.invocations[1] = (None, {'tint': (0.3, 0.4, 0.5, 0.5)})      # a see-through tint is no background
    assert backdrop(owner, 1, [fill]) == (0.2, 0.2, 0.2)


def test_levels_follow_the_rule_from_parent_to_child(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2, 4: 3})
    rules['app:view1'] = lambda parent, delta: parent + delta + 0.05
    first = resolve(levels, owner.captures[1], (0.3, 0.1, 0.1))        # written 0.2 over the window's 0.1
    assert first[1] == pytest.approx((0.35, 0.15, 0.15))
    assert resolve(levels, owner.captures[2], None) == first           # paints nothing: its parent's level
    third = resolve(levels, owner.captures[3], (0.3, 0.1, 0.1))        # the same colour as written: one step on
    assert third[1] == pytest.approx((0.4, 0.2, 0.2))
    rules['app:view4'] = lambda parent, delta: 2.0                     # a rule further in, held to 0..1
    assert resolve(levels, owner.captures[4], (0.0, 0.0, 0.0))[1] == (1.0, 1.0, 1.0)


def test_parent_plus_delta_is_the_app_as_written(rules):
    owner, levels = surface({1: 0, 2: 1})
    rules['app:view1'] = lambda parent, delta: parent + delta
    resolve(levels, owner.captures[1], (0.6, 0.2, 0.0))
    level = resolve(levels, owner.captures[2], (0.1, 0.9, 0.4))
    assert level[1] == pytest.approx(level[0])


def test_a_view_without_a_rule_above_it_is_left_alone(rules):
    owner, levels = surface({1: 0, 2: 0})
    rules['app:view2'] = lambda parent, delta: parent + 0.5
    scope = owner.captures[1]
    held = run(scope, rectangle(0, 0, 100, 20, packed(51, 51, 51)))
    assert scope.shift is None
    assert held['color'][0] == packed(51, 51, 51)


def test_a_popup_sits_where_its_anchor_sits(rules):
    owner, levels = surface({1: 0, 2: 1, 3: 2}, portals={3})
    rules['app:view1'] = lambda parent, delta: parent + delta + 0.05
    resolve(levels, owner.captures[1], (0.1, 0.1, 0.1))
    anchor = resolve(levels, owner.captures[2], (0.1, 0.1, 0.1))
    popup = resolve(levels, owner.captures[3], (0.1, 0.1, 0.1))
    assert popup[1] == pytest.approx(anchor[1])


def test_a_run_restyles_once_and_moves_its_tint(rules):
    owner, levels = surface({1: 0})
    rules['app:view1'] = lambda parent, delta: parent + delta + 0.1
    scope = owner.captures[1]
    item, (held, _, _) = drawn(rectangle(0, 0, 100, 20, packed(51, 51, 51)) + rectangle(4, 4, 30, 16, packed(200, 200, 200)))
    scope.listed = [item]
    scope.idle = False                      # a live widget: the lists are handed over by buffers()
    scope.end_view(False)
    assert held['color'][0] == packed(51, 51, 51)
    scope.buffers()
    scope.buffers()                         # a second read moves nothing
    assert held['color'][0] == packed(77, 77, 77)          # 0.1 written over 0.1: one step over the window
    assert held['color'][4] == packed(226, 226, 226)       # what is drawn on it keeps its offset
    owner.stack.append(1)
    assert levels.tint((0.2, 0.2, 0.2, 1.0)) == pytest.approx((0.3, 0.3, 0.3, 1.0))


def test_children_run_again_when_their_level_moved(rules):
    owner, levels = surface({1: 0, 2: 1})
    rules['app:view1'] = lambda parent, delta: parent + delta + 0.1
    parent, child = owner.captures[1], owner.captures[2]
    run(parent, rectangle(0, 0, 100, 20, packed(51, 51, 51)))
    run(child, rectangle(0, 0, 100, 20, packed(51, 51, 51)))
    run(parent, rectangle(0, 0, 100, 20, packed(51, 51, 51)))          # the same background: nobody runs
    assert owner.woken == []
    run(parent, rectangle(0, 0, 100, 20, packed(102, 102, 102)))
    assert owner.woken == [2]


def test_an_edited_rule_runs_every_view_again(rules):
    owner, levels = surface({1: 0, 2: 1})
    levels.refresh()
    assert owner.woken == []
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert sorted(owner.woken) == [1, 2]


def test_a_view_recorded_before_the_first_style_gets_a_recorder_that_restyles(rules):
    owner, levels = surface({1: 0})
    closed = []
    owner.captures[1] = SimpleNamespace(close=lambda: closed.append(1))     # the binding's own recorder
    relative_style.EDITS[0] += 1
    levels.refresh()
    assert closed == [1] and 1 not in owner.captures and owner.woken == [1]


def test_an_app_without_a_style_records_with_the_binding(rules):
    owner, levels = surface({1: 0})
    rules.clear()
    owner.imgui = SimpleNamespace(DrawCapture=Base)
    assert type(levels.capture(1)) is Base


def test_a_styled_view_reaches_the_raster_moved(rules, monkeypatch):
    """The real path: a tinted view with a child, recorded, restyled and drawn by the Rust raster."""
    from OpenGL import GL as gl
    import meltygui_imgui as imgui
    from conftest import _ensure_gl_context
    from meltygui import hdr_color
    from meltygui.core.rendering.gui_prototype import _renderer_name
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    _ensure_gl_context()
    cache, nodes = RetainedGui(calibration=False), {}
    cache.melty_colors()
    bright = hdr_color.white(2.0)[:3]

    @cache.gui(width=20, height=20)
    def chip():
        nodes['chip'] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 20, 20, (0.3, 0.3, 0.3, 1.0))

    @cache.gui(width=80, height=20, tint=(0.2, 0.2, 0.2, 1.0))
    def card():
        nodes['card'] = cache.current
        draw_list = imgui.get_window_draw_list()
        draw_list.add_rect_filled(0, 0, 20, 20, (0.5, 0.4, 0.3, 1.0))
        draw_list.add_rect_filled(20, 0, 40, 20, (*bright, 1.0))
        chip(left=60, top=0)

    def pixels(node, width, height):
        previous = int(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        gl.glBindTexture(gl.GL_TEXTURE_2D, cache.gpu.texture(node))
        try:
            data = gl.glGetTexImage(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, gl.GL_FLOAT)
            return numpy.flipud(numpy.frombuffer(data, dtype=numpy.float32).reshape(height, width, 4))
        finally:
            gl.glBindTexture(gl.GL_TEXTURE_2D, previous)

    def linear(*color):
        return [hdr_color.srgb_to_linear(channel) for channel in color]

    rules[_renderer_name(card)] = lambda parent, delta: parent + delta + 0.1
    try:
        card()
        image = pixels(nodes['card'], 80, 20)
        numpy.testing.assert_allclose(image[10, 50, :3], linear(0.3, 0.3, 0.3), atol=0.02)      # its tint, a step up
        numpy.testing.assert_allclose(image[10, 10, :3], linear(0.6, 0.5, 0.4), atol=0.02)      # a fill on it, with it
        numpy.testing.assert_allclose(image[10, 30, :3], linear(*bright), rtol=0.05)            # a wide colour, as written
        # The child's fill is 0.1 over the tint as written: 0.1 over the card, and its own step.
        numpy.testing.assert_allclose(pixels(nodes['chip'], 20, 20)[10, 10, :3], linear(0.5, 0.5, 0.5), atol=0.02)
    finally:
        cache.close()
