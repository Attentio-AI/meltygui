"""Levels and StyleFlags as the surface sees them (core/styling/relative_style.py): where each
property steps, how an edit of the flags is seen, and that a view draws the same world styled as
unstyled. The levels themselves are tested in meltygui-imgui (tests/test_style_levels.py).

    .venv/bin/pytest tests/test_style_levels.py
"""
import ctypes
import gc
import math
import sys
import textwrap
import tracemalloc

import pytest

from meltygui.core.styling import relative_style
from meltygui.core.styling.relative_style import style

from test_relative_style import (HOSTS, RAN, Base, named, row, rules, surface, typeface)  # noqa: F401 (fixtures)

KINDS = ('view', 'style', 'id', 'group', 'clip', 'background', 'window', 'widget')
STEPPED = ('background', 'radius', 'outline', 'margin', 'font', 'weight', 'face', 'level')


@pytest.fixture
def flagged():
    """Set StyleFlags for a test: `flagged(font=('style', 'id'))`. Put back as they were afterwards."""
    from meltygui.core.styling.relative_style import StyleFlags
    kept = {name: getattr(StyleFlags, name) for name in vars(StyleFlags) if not name.startswith('_')}

    def put(**given):
        for name, value in given.items():
            setattr(StyleFlags, name, value)
    yield put
    for name in [name for name in vars(StyleFlags) if not name.startswith('_')]:
        if name not in kept:
            delattr(StyleFlags, name)
    for name, value in kept.items():
        setattr(StyleFlags, name, value)


# --- The class -----------------------------------------------------------------------------------

def test_all_is_every_kind_and_the_flags_start_as_designed():
    from meltygui import ALL, StyleFlags
    assert ALL == KINDS
    assert StyleFlags.background is ALL and StyleFlags.radius is ALL and StyleFlags.margin is ALL
    assert StyleFlags.outline == ('background', 'clip')
    assert StyleFlags.font == StyleFlags.weight == StyleFlags.face == StyleFlags.level == ('style',)
    assert relative_style.STEPPED == STEPPED


def test_masks_say_per_property_at_which_kinds_it_steps(flagged):
    flagged(font=('style', 'id'), outline=())
    masks = relative_style.masks()
    every = (1 << len(KINDS)) - 1
    assert masks[STEPPED.index('background')] == every
    assert masks[STEPPED.index('font')] == 1 << KINDS.index('style') | 1 << KINDS.index('id')
    assert masks[STEPPED.index('outline')] == 0


def test_a_property_not_given_steps_at_every_kind(flagged):
    from meltygui.core.styling.relative_style import StyleFlags
    flagged()
    del StyleFlags.radius
    assert relative_style.masks()[STEPPED.index('radius')] == (1 << len(KINDS)) - 1


def test_unknown_names_are_accepted_and_each_said_once(flagged, capsys):
    flagged(not_a_relative_attrib='allow this, adding new attributes should be easy',
            font=('style', 'fonts'), weight=['style'])
    for _ in range(2):
        masks = relative_style.masks()
        relative_style.notice()
    assert masks[STEPPED.index('font')] == 1 << KINDS.index('style')
    assert masks[STEPPED.index('weight')] == 1 << KINDS.index('style')
    said = capsys.readouterr().err.splitlines()
    assert len([line for line in said if "'fonts'" in line]) == 1
    assert len([line for line in said if 'weight' in line]) == 1
    assert not [line for line in said if 'not_a_relative_attrib' in line]    # a string is quiet


# --- Identity ------------------------------------------------------------------------------------

def told_flags(owner):
    sent = []
    owner.imgui.style_flags = lambda *masks: sent.append(masks)
    owner.imgui.style_level_kinds = lambda: KINDS
    return sent


def test_a_replaced_flag_is_seen_and_an_equal_one_runs_no_view(rules, flagged):
    owner, levels = surface({1: 0, 2: 1})
    sent = told_flags(owner)
    levels.refresh()
    del owner.woken[:]
    from meltygui.core.styling.relative_style import StyleFlags
    flagged(font=('style', 'id'))
    assert levels.refresh() and sent and sent[-1][STEPPED.index('font')] & 1 << KINDS.index('id')
    assert sorted(owner.woken) == [1, 2]                    # every view runs once
    del owner.woken[:], sent[:]
    flagged(font=tuple(['style', 'id']))                    # equal, another object
    assert not levels.refresh() and not sent and not owner.woken
    del StyleFlags.font
    StyleFlags.font = ('style', 'id')


def test_an_untouched_class_costs_identity_checks_and_no_allocation(rules):
    owner, levels = surface({1: 0})
    told_flags(owner)
    levels.refresh()
    tracemalloc.start()
    before = tracemalloc.take_snapshot()
    for _ in range(100):
        levels.refresh()
    after = tracemalloc.take_snapshot()
    tracemalloc.stop()
    grown = sum(stat.size_diff for stat in after.compare_to(before, 'filename')
                if stat.traceback[0].filename == relative_style.__file__)
    assert grown <= 0


def test_to_code_writes_a_changed_tuple_and_leaves_all_while_unchanged(tmp_path, monkeypatch):
    from meltygui.core.runtime import app_save
    path = tmp_path / 'flags_copy.py'
    path.write_text(textwrap.dedent('''
        from meltygui import save
        from meltygui.core.styling.relative_style import ALL


        @save(to_code=True)
        class Flags:
            background = ALL
            font = ('style',)
            margin = ALL
    '''))
    monkeypatch.syspath_prepend(str(tmp_path))
    import importlib
    module = importlib.import_module('flags_copy')
    module.Flags.font = ('style', 'id')
    for kept in [kept for key, kept in app_save._kept.items() if key.startswith('flags_copy.')]:
        kept.write()
    written = path.read_text()
    assert "font = ('style', 'id')" in written
    assert 'margin = ALL' in written and 'background = ALL' in written
    for key in [key for key in app_save._kept if key.startswith('flags_copy.')]:
        del app_save._kept[key]
    sys.modules.pop('flags_copy', None)


# --- The real path -------------------------------------------------------------------------------

def glyph_rows(scope):
    """The text a capture drew, row by row from the top: [(top, tallest glyph)]."""
    import meltygui_imgui as imgui
    draw = scope.draw_list
    data, count = draw.vtx_buffer_data, draw.vtx_buffer_size
    white = imgui.get_font_tex_uv_white_pixel()
    rows = {}
    for at in range(0, count - 3, 4):
        quad = [tuple(ctypes.c_float.from_address(data + (at + i) * 20 + 4 * k).value for k in range(4)) for i in range(4)]
        if any(abs(u - white[0]) < 1e-6 and abs(v - white[1]) < 1e-6 for _, _, u, v in quad) or quad[0][2] == quad[2][2]:
            continue
        top, bottom = min(y for _, y, _, _ in quad), max(y for _, y, _, _ in quad)
        key = round(top / 4)
        low, tall = rows.get(key, (top, 0.0))
        rows[key] = (min(low, top), max(tall, bottom - top))
    return sorted(rows.values())


def node_of(host, view, name=None):
    body = view.__gui_definition__[0]
    found = [node for node, record in host.cache.records.items() if record[2] is body]
    return found[0]


def test_a_nested_dict_steps_its_keys_by_id_and_sees_the_same_world(rules, typeface, flagged, monkeypatch):
    """18: draw_any of a dict nested 4 deep under a font rule, with font at ('style', 'id')."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.dict_view import draw_collection
    flagged(font=('style', 'id'))
    nested = {'k0': {'k1': {'k2': {'k3': {'leaf': 1.5}}}}}
    heard = []
    line, size = imgui.get_text_line_height, imgui.calc_text_size
    monkeypatch.setattr(imgui, 'get_text_line_height', lambda: heard.append(('line', line())) or line())
    monkeypatch.setattr(imgui, 'calc_text_size', lambda *a, **k: heard.append(('size', tuple(size(*a, **k)))) or size(*a, **k))
    styled = [False]

    def app():
        if styled[0]:
            with style(font=lambda parent, delta: parent + delta - 1):
                draw_collection(nested, name='dict', left=10.0, top=10.0, width=420.0, height=None, expand=8)
        else:
            draw_collection(nested, name='dict', left=10.0, top=10.0, width=420.0, height=None, expand=8)

    host = typeface(app)
    host.settle()
    plain = list(heard)
    del heard[:]
    styled[0] = True
    host.cache.graph.invalidate_node(node_of(host, draw_collection))
    ran = host.step()
    assert ran.count('dict') <= 1 if 'dict' in ran else True
    assert host.settle() <= 2
    # Every line and size a body asked for under the rule is one it was answered unstyled.
    assert heard and {said for said in heard} <= {said for said in plain}
    rows = glyph_rows(host.cache.captures[node_of(host, draw_collection)])
    keys = [tall for _, tall in rows][:5]
    assert keys == sorted(keys, reverse=True) and len(set(keys)) >= 4     # each depth a step smaller
    assert host.step() == []


def test_a_child_runs_again_once_when_the_level_at_its_call_changes(rules, typeface):
    """19: the stamp is the level at the call."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    deeper = [False]

    @gui(width=None, height=None)
    def leaf(input_value=None):
        RAN.append('leaf')
        imgui.text('leaf')

    @gui(width=None, height=None)
    def holder(input_value=None):
        RAN.append('holder')
        if deeper[0]:
            imgui.push_id('more')
            leaf(name='leaf')
            imgui.pop_id()
        else:
            leaf(name='leaf')

    rules[named(holder)] = row(background=lambda parent, delta: parent + delta + 0.05)
    host = typeface(lambda: holder(deeper[0], name='holder', left=10.0, top=10.0))
    host.settle()
    assert host.step() == []
    deeper[0] = True
    assert sorted(host.step()) == ['holder', 'leaf']
    assert host.step() == []


def test_a_flag_edit_in_a_run_restyles_the_next_frame_with_no_more_input(rules, typeface, flagged):
    """21: every view runs once, then the app is idle."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.core.styling.relative_style import StyleFlags
    edit = [False]

    @gui(width=None, height=None)
    def leaf(input_value=None):
        RAN.append('leaf')
        imgui.text('leaf')

    @gui(width=None, height=None)
    def editor(input_value=None):
        RAN.append('editor')
        if edit[0]:
            StyleFlags.font = ('style', 'id')
            edit[0] = False
        leaf(name='leaf')

    flagged(font=('style',))
    rules[named(editor)] = row(font=lambda parent, delta: parent + delta - 1)
    host = typeface(lambda: editor(edit[0], name='editor', left=10.0, top=10.0))
    host.settle()
    edit[0] = True
    host.cache.graph.invalidate_node(node_of(host, editor))
    assert 'editor' in host.step()
    assert sorted(host.step()) == ['editor', 'leaf']
    assert host.step() == []


def test_a_rule_hotswapped_reruns_its_views_once_and_frames_allocate_nothing(rules, typeface):
    """23."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    shade = [0.05]

    @gui(width=None, height=None)
    def leaf(input_value=None):
        RAN.append('leaf')
        imgui.text('leaf')

    rules[named(leaf)] = row(background=lambda parent, delta: parent + delta + shade[0])
    host = typeface(lambda: leaf(name='leaf', left=10.0, top=10.0))
    host.settle()
    shade[0] = 0.1
    relative_style.EDITS[0] += 1
    assert host.step() == ['leaf']
    assert host.step() == []
    gc.collect()
    tracemalloc.start()
    before = tracemalloc.take_snapshot()
    for _ in range(100):
        host.step()
    after = tracemalloc.take_snapshot()
    tracemalloc.stop()
    grown = sum(stat.size_diff for stat in after.compare_to(before, 'filename')
                if stat.traceback[0].filename == relative_style.__file__)
    assert grown <= 0


def test_a_scrolled_value_row_is_hit_at_its_drawn_point(rules, typeface, flagged):
    """29: in the grown part of a row the pointer is on that row's value view."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.value_view import draw_str
    flagged(font=('style', 'view'))
    hovered = []

    @gui(width=None, height=None)
    def cell(event=None):
        if event is not None and event.is_hovered():
            hovered.append('cell')
        imgui.text('a cell')

    @gui(width=300, height=200)
    def holder(input_value=None):
        with style(font=lambda parent, delta: parent + delta + 8):
            cell(name='cell')

    host = typeface(lambda: holder(name='holder', left=10.0, top=10.0))
    host.settle()
    line = imgui.get_text_line_height()
    # Written the cell is one line tall, drawn 8 taller: the pointer under the written line hits it.
    assert host.cache.graph.rect(node_of(host, cell))[3] == line
    host.step(position=(14.0, 10.0 + line + 3))
    assert hovered


# --- A background wraps what is drawn in it ------------------------------------------------------

def drawn_shapes(scope):
    """What a capture drew, shape by shape (the vertices its triangles share), as drawn:
    [(first vertex, last vertex, (left, top, right, bottom), textured, clip)]. Textured: a glyph or an
    image; clip: the rectangle its command is cut to."""
    import meltygui_imgui as imgui
    draw = scope.draw_list
    vertex, index = draw.vtx_buffer_data, draw.idx_buffer_data
    white = imgui.get_font_tex_uv_white_pixel()

    def at(v, k):
        return ctypes.c_float.from_address(vertex + v * 20 + 4 * k).value

    out, offset = [], 0

    def shape(first, last, clip):
        xs, ys = [at(v, 0) for v in range(first, last + 1)], [at(v, 1) for v in range(first, last + 1)]
        u, v = at(first, 2), at(first, 3)
        textured = (last - first == 3 and u != at(first + 2, 2) and v != at(first + 2, 3)
                    and not (abs(u - white[0]) < 1e-6 and abs(v - white[1]) < 1e-6))
        out.append((first, last, (min(xs), min(ys), max(xs), max(ys)), textured, clip))

    for command in draw.commands:
        clip = tuple(command.clip_rect)
        first = last = -1
        for at_index in range(0, command.elem_count - 2, 3):
            corners = [ctypes.c_uint.from_address(index + (offset + at_index + k) * 4).value for k in range(3)]
            low, high = min(corners), max(corners)
            if first >= 0 and (low > last or high < first):
                shape(first, last, clip)
                first = -1
            first, last = (low, high) if first < 0 else (min(first, low), max(last, high))
        if first >= 0:
            shape(first, last, clip)
        offset += command.elem_count
    return out


def seen(shape):
    """The part of a shape that is seen: its bounds cut by its clip."""
    (left, top, right, bottom), clip = shape[2], shape[4]
    return max(left, clip[0]), max(top, clip[1]), min(right, clip[2]), min(bottom, clip[3])


def bounds(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def recorded(monkeypatch, module, name):
    """Patch `module.name` (a function that draws on the draw list it is given first) to record the
    vertices each call adds: a list of (first, last)."""
    spans, real = [], getattr(module, name)

    def drawing(draw_list, *arguments, **keywords):
        first = draw_list.vtx_buffer_size
        real(draw_list, *arguments, **keywords)
        spans.append((first, draw_list.vtx_buffer_size - 1))

    monkeypatch.setattr(module, name, drawing)
    return spans


def rerun(host, view):
    """Run `view` again alone; its node."""
    node = node_of(host, view)
    host.cache.graph.invalidate_node(node)
    host.step()
    return node


GROWN = lambda parent, delta: parent + delta + 4     # a font rule that draws text larger than written
TINT = lambda parent, delta: parent + delta + 0.05


INSET = lambda kind: 6.0 if kind & {'view', 'clip', 'background'} else None    # the view's own margin: it is inset


@pytest.mark.parametrize('how', ['margin', 'margin and font', 'inset, margin and font'])
def test_a_nested_dict_box_holds_all_its_rows(rules, typeface, monkeypatch, how):
    """Each box of a dict and of the dicts nested in it, as seen (cut by its clip), reaches past its
    last row and across the view when a margin pushes the rows down or a font grows them, and the
    view holds them."""
    from meltygui.view.common import dict_view
    from meltygui.view.common.dict_view import draw_collection
    spans = recorded(monkeypatch, dict_view, 'box')
    data = {'title': 'Quarterly report', 'pages': 42,
            'author': {'name': 'Ada', 'address': {'city': 'Turin', 'zip': 10121}}}
    given = {'background': TINT, 'margin': INSET if 'inset' in how else 6, **({'font': GROWN} if 'font' in how else {})}

    def app():
        with style(**given):
            draw_collection(data, name='dict', left=10.0, top=10.0, width=360.0, height=None, expand=4)

    host = typeface(app)
    host.settle()
    del spans[:]
    node = rerun(host, draw_collection)
    shapes = drawn_shapes(host.cache.captures[node])
    assert len(spans) == 3                              # the dict's, the author's and the address's
    boxes = [bounds([seen(s) for s in shapes if first <= s[0] <= last]) for first, last in spans]
    rows = [s[2] for s in shapes if s[3] and s[0] > spans[-1][1]]       # city and zip: in all three
    assert len(rows) > 6
    for box in boxes:
        assert max(b[3] for b in rows) <= box[3] + 1.0, (boxes, max(b[3] for b in rows))
    assert boxes[0][2] >= host.cache.gpu.image(node)[1] - 1.0, boxes        # the dict's own box: across the view
    assert host.cache.gpu.image(node)[2] >= max(b[3] for b in rows) - 1.0


@pytest.mark.parametrize('how', ['margin', 'margin and font'])
def test_a_button_frame_under_a_margin_holds_its_whole_label(rules, typeface, how):
    """An opaque frame (Melty's theme draws them so) is a level of its own: it holds its whole label
    under a margin, and under a font that grows it, and pushes what follows on its line and under it."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    spans = []

    @gui(height=None)
    def panel(input_value=None):
        draw = imgui.get_window_draw_list()
        imgui.push_style_color(imgui.COLOR_BUTTON, 0.3, 0.3, 0.32, 1.0)
        imgui.push_style_var(imgui.STYLE_FRAME_ROUNDING, 5.0)
        imgui.text('first')
        for label, beside in (('a button', True), ('beside it', False), ('under them', False)):
            first = draw.vtx_buffer_size
            imgui.button(label)
            spans.append((first, draw.vtx_buffer_size - 1))
            if beside:
                imgui.same_line()
        imgui.pop_style_var()
        imgui.pop_style_color()
        return False, input_value

    rules[named(panel)] = row(margin=(12.0, 12.0, 12.0, 12.0), background=TINT, font=GROWN if 'font' in how else None)
    host = typeface(lambda: panel(name='panel', left=0.0, top=0.0, width=300.0))
    host.settle()
    del spans[:]
    shapes = drawn_shapes(host.cache.captures[rerun(host, panel)])
    frames, labels = [], []
    for first, last in spans:
        parts = [s for s in shapes if first <= s[0] <= last]
        frames.append(bounds([seen(s) for s in parts if not s[3]]))
        labels.append(bounds([seen(s) for s in parts if s[3]]))
    for frame, label in zip(frames, labels):
        assert frame[0] <= label[0] and label[2] <= frame[2] and frame[1] <= label[1] and label[3] <= frame[3], (frame, label)
    assert frames[1][0] >= frames[0][2]                 # beside the first, after it
    assert frames[2][1] >= max(frames[0][3], frames[1][3])     # under both


@pytest.mark.parametrize('where', ['view ground', 'box under a margin'])
def test_a_background_under_a_font_that_grows_its_text_holds_the_grown_text(rules, typeface, where):
    """The ground of a view inset by its margin, and a box the body paints around two lines under a
    margin, hold the lines drawn larger."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    spans = []

    @gui(tint=(0.2, 0.2, 0.25, 1.0), height=None)
    def card(input_value=None):
        draw = imgui.get_window_draw_list()
        if where == 'box under a margin':
            first = draw.vtx_buffer_size
            draw.add_rect_filled(0.0, 0.0, 200.0, 56.0, (0.3, 0.3, 0.3))
            spans[:] = [(first, draw.vtx_buffer_size - 1)]
            imgui.set_cursor_pos((8.0, 8.0))
        imgui.text('one line')
        imgui.text('and another')
        return False, input_value

    rules[named(card)] = row(font=lambda parent, delta: parent + delta + 10, background=TINT,
                             margin=(12.0, 12.0, 12.0, 12.0) if where == 'view ground' else lambda kind: 6.0 if 'background' in kind else None)
    host = typeface(lambda: card(name='card', left=0.0, top=0.0, width=300.0))
    host.settle()
    node = rerun(host, card)
    shapes = drawn_shapes(host.cache.captures[node])
    if where == 'view ground':
        box = shapes[0][2]                              # the ground the run paints first (paint)
    else:
        box = bounds([seen(s) for s in shapes if spans[0][0] <= s[0] <= spans[0][1]])
    text = bounds([s[2] for s in shapes if s[3]])
    assert text[3] <= box[3] + 1.0, (box, text)
    assert host.cache.gpu.image(node)[2] >= text[3] - 1.0


# --- The pointer finds what is drawn under it, and the first frame is composed like the next ----

@pytest.fixture
def composed(monkeypatch):
    """`composed(host, node, x, y)`: the point of the surface that shows (x, y) of the node's own
    capture. A child's image is where its parent's run drew it (its quad, after the parent's reflow
    and margins), or where a parent that scrolls composes it (`remap`)."""
    from meltygui.core.rendering import retained_gui_prototype
    quads, real = {}, retained_gui_prototype.RetainedGui._draw_image

    def draw_image(self, draw_list, node, *rect):
        quads[node] = draw_list.vtx_buffer_size
        return real(self, draw_list, node, *rect)

    monkeypatch.setattr(retained_gui_prototype.RetainedGui, '_draw_image', draw_image)

    def at(host, node, x, y):
        graph = host.cache.graph
        while graph.parent(node):
            parent = graph.parent(node)
            capture = host.cache.captures[parent]
            if node in quads:
                data = capture.draw_list.vtx_buffer_data
                corners = [(ctypes.c_float.from_address(data + v * 20).value, ctypes.c_float.from_address(data + v * 20 + 4).value)
                           for v in range(quads[node], quads[node] + 4)]
                corner = min(cx for cx, _ in corners), min(cy for _, cy in corners)
            else:
                rect = graph.rect(node)
                corner = (capture.remap(*rect) if capture.cascaded else rect)[:2]
            x, y, node = x + corner[0], y + corner[1], parent
        left, top = graph.origin(node)
        return x + left, y + top
    return at


def opaque():
    """Push widget colours with no transparency, as Melty's theme draws them: a widget's frame is a
    box (a level of its own) in every state. Pop with `imgui.pop_style_color(len(OPAQUE))`."""
    import meltygui_imgui as imgui
    for name in OPAQUE:
        imgui.push_style_color(getattr(imgui, name), 0.3, 0.3, 0.32, 1.0)


OPAQUE = ('COLOR_BUTTON', 'COLOR_BUTTON_HOVERED', 'COLOR_BUTTON_ACTIVE', 'COLOR_FRAME_BACKGROUND',
          'COLOR_FRAME_BACKGROUND_HOVERED', 'COLOR_FRAME_BACKGROUND_ACTIVE', 'COLOR_SLIDER_GRAB', 'COLOR_SLIDER_GRAB_ACTIVE')


def press(host, at):
    """A left click at `at` of the surface: the pointer comes, the button goes down and up."""
    host.step(position=at)
    host.step(position=at, down=True)
    host.step(position=at, down=False)
    host.step(position=at, down=False)


@pytest.mark.parametrize('target', ['first', 'mid', 'deep', 'last'])
def test_a_button_is_pressed_where_it_is_drawn_in_views_drawn_taller_than_written(rules, typeface, composed, target):
    """The nested style demo's buttons: views called in views whose fonts draw them taller than
    written, under margins. A press at the middle of each button as drawn presses it, the lowest
    in a view and the one under it too. A view drawn taller moves whole, it is not stretched: the
    pointer on its image is on the same point of it (RetainedCapture::unflow)."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    spans, fired = {}, []

    def button(label):
        draw = imgui.get_window_draw_list()
        first = draw.vtx_buffer_size
        opaque()
        if imgui.button(label):
            fired.append(label)
        imgui.pop_style_color(len(OPAQUE))
        spans[label] = HOSTS[-1].cache.stack[-1], first, draw.vtx_buffer_size - 1

    @gui(height=None)
    def deep(input_value=None):
        imgui.text('third level')
        button('deep')

    @gui(height=None)
    def inner(input_value=None):
        for line in ('second level', 'a line', 'and another'):
            imgui.text(line)
        button('mid')
        deep(name='deep')

    @gui(height=None)
    def panel(input_value=None):
        imgui.text('first level')
        button('first')
        inner(name='inner')
        button('last')

    @gui(height=None)
    def holder(input_value=None):
        with style(margin=6, font=GROWN, background=TINT):
            panel(name='panel', left=0.0, top=0.0, width=300.0)

    host = typeface(lambda: holder(name='holder', left=10.0, top=10.0, width=320.0))
    host.settle()
    node, first, last = spans[target]
    frame = bounds([s[2] for s in drawn_shapes(host.cache.captures[node]) if first <= s[0] <= last and not s[3]])
    press(host, composed(host, node, (frame[0] + frame[2]) / 2, (frame[1] + frame[3]) / 2))
    assert fired == [target]


def test_a_dict_branch_in_views_drawn_taller_than_written_opens_and_closes_where_it_is_drawn(rules, typeface, composed):
    """VIOLET's `geo` in the nested style demo: a branch of a dict in a view in a view, each drawn
    taller than written. A press on its chevron as drawn flips it, and again."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.dict_view import draw_collection
    small = {'city': 'Turin', 'zip': 10121, 'geo': {'lat': 45.07, 'lon': 7.69}}

    @gui(height=None)
    def inner(input_value=None):
        imgui.text('second level')
        draw_collection(small, name='small', height=None, expand=3)

    @gui(height=None)
    def panel(input_value=None):
        for line in ('first level', 'a line', 'and another'):
            imgui.text(line)
        inner(name='inner')

    @gui(height=None)
    def holder(input_value=None):
        with style(margin=6, font=GROWN, background=TINT):
            panel(name='panel', left=0.0, top=0.0, width=300.0)

    host = typeface(lambda: holder(name='holder', left=10.0, top=10.0, width=320.0))
    host.settle()
    graph, collection = host.cache.graph, node_of(host, draw_collection)
    geo, = [node for node, record in host.cache.records.items()
            if graph.parent(node) == collection and record[2].__name__ == 'branch']
    _, _, wide, tall = graph.rect(geo)
    for opened in (False, True):
        press(host, composed(host, geo, wide * 0.3, tall * 0.5))
        assert host.cache.invocations[geo][0] is opened


@pytest.mark.parametrize('frame', ['opaque', 'see-through'])
def test_a_slider_dragged_one_way_never_steps_back_under_a_margin(rules, typeface, composed, frame):
    """The nested style demo's `amount`: a slider under a margin. Its grab is a box inside the
    slider, a level with a margin of its own, which moves with the value; the pointer maps through
    the slider's level, not the grab's, so a drag to the right only ever raises the value."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    amount, values, span = [0.4], [], []

    @gui(height=None)
    def panel(input_value=None):
        draw = imgui.get_window_draw_list()
        imgui.text('first level')
        if frame == 'opaque':
            opaque()
        else:
            imgui.push_style_color(imgui.COLOR_SLIDER_GRAB, 0.5, 0.5, 0.55, 1.0)
        first = draw.vtx_buffer_size
        changed, value = imgui.slider_float('amount', amount[0], 0.0, 1.0)
        span[:] = [HOSTS[-1].cache.stack[-1], first, draw.vtx_buffer_size - 1]
        imgui.pop_style_color(len(OPAQUE) if frame == 'opaque' else 1)
        if changed:
            amount[0] = value
            values.append(value)

    rules[named(panel)] = row(margin=(6.0, 6.0, 6.0, 6.0), background=TINT)
    host = typeface(lambda: panel(name='panel', left=10.0, top=10.0, width=320.0))
    host.settle()
    node, first, last = span
    shapes = [s[2] for s in drawn_shapes(host.cache.captures[node]) if first <= s[0] <= last and not s[3]]
    slider = bounds(shapes)
    x, y = composed(host, node, slider[0] + (slider[2] - slider[0]) * 0.2, (slider[1] + slider[3]) / 2)
    host.step(position=(x, y))
    host.step(position=(x, y), down=True)
    for step in range(1, 70):
        host.step(position=(x + 2.0 * step, y), down=True)
    host.step(position=(x + 140.0, y), down=False)
    assert len(values) > 30 and values[-1] > 0.6
    assert all(later >= value for value, later in zip(values, values[1:])), values


def framed(host, composed, span):
    """The frame of the widget a view drew from vertex `first` to `last` (`span`: node, first,
    last), as drawn on the surface: (left, top, right, bottom)."""
    node, first, last = span
    frame = bounds([s[2] for s in drawn_shapes(host.cache.captures[node]) if first <= s[0] <= last and not s[3]])
    left, top = composed(host, node, frame[0], frame[1])
    return left, top, left + frame[2] - frame[0], top + frame[3] - frame[1]


def edges(frame):
    """The pixels at the edges of `frame` and its corners, where a pointer on them is (their top
    left corner): every one is painted by the frame."""
    left, top, right, bottom = (math.ceil(v) for v in frame)
    x, y = (left + right - 1) // 2, (top + bottom - 1) // 2
    return [(x, top), (x, bottom - 1), (left, y), (right - 1, y),
            (left, top), (right - 1, top), (left, bottom - 1), (right - 1, bottom - 1)]


def stepped(rules, typeface, body):
    """The nested style demo as its app draws it: `body` called in a view that draws text of its own
    larger than written (the app's line over its views, under its stops) and has no margin, in the
    app's own view whose font rule draws that text. Its run alone reads the pointer through both."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui

    @gui(height=None)
    def middle(input_value=None):
        with style(margin=6, background=TINT):
            body(name='body', width=300.0)

    @style(font=GROWN)
    @gui
    def app(input_value=None):
        imgui.text('a line over the views, drawn larger than written')
        middle(name='middle')

    return typeface(lambda: app(name='app', left=0.0, top=0.0, width=360.0, height=400.0))


def test_a_press_at_each_edge_of_a_button_grown_in_a_nested_level_presses_it(rules, typeface, composed):
    """VIOLET's `a button` in the nested style demo (tester, wrap2): a press at any pixel of its
    frame as drawn, its edges and corners too, presses it. The view's run alone reads the pointer
    through every view around it that moves what it draws, the app's own text drawn larger
    included, as the hit test does (RetainedGraph.local)."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    spans, fired = {}, []

    @gui(height=None)
    def body(input_value=None):
        imgui.text('second level')
        draw = imgui.get_window_draw_list()
        first = draw.vtx_buffer_size
        opaque()
        if imgui.button('a button'):
            fired.append('a button')
        imgui.pop_style_color(len(OPAQUE))
        spans['a button'] = HOSTS[-1].cache.stack[-1], first, draw.vtx_buffer_size - 1
        imgui.text('a line under it')

    host = stepped(rules, typeface, body)
    host.settle()
    missed = []
    for at in edges(framed(host, composed, spans['a button'])):
        del fired[:]
        press(host, at)
        if fired != ['a button']:
            missed.append(at)
    assert not missed, missed


@pytest.mark.parametrize('frame', ['opaque', 'see-through'])
def test_a_press_on_every_row_of_a_slider_under_a_margin_lands_on_it(rules, typeface, composed, frame):
    """The nested style demo's `amount` (tester, wrap2): every row the slider's frame is drawn on
    takes a press, from the top one to the bottom one, the rows its grab's margins add included."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    span, landed = [], []

    @gui(height=None)
    def body(input_value=None):
        imgui.text('first level')
        draw = imgui.get_window_draw_list()
        if frame == 'opaque':
            opaque()
        else:
            imgui.push_style_color(imgui.COLOR_SLIDER_GRAB, 0.5, 0.5, 0.55, 1.0)
        first = draw.vtx_buffer_size
        imgui.slider_float('amount', 0.4, 0.0, 1.0)
        if imgui.is_item_activated():
            landed.append(True)
        span[:] = [HOSTS[-1].cache.stack[-1], first, draw.vtx_buffer_size - 1]
        imgui.pop_style_color(len(OPAQUE) if frame == 'opaque' else 1)

    host = stepped(rules, typeface, body)
    host.settle()
    left, top, right, bottom = framed(host, composed, span)
    x = math.floor(left + (right - left) * 0.3)
    missed = []
    for y in range(math.ceil(top), math.ceil(bottom)):
        del landed[:]
        press(host, (x, y))
        if not landed:
            missed.append(y)
    assert not missed, (missed, (top, bottom))


@pytest.mark.parametrize('styled', ['as written', 'styled'])
def test_a_branch_flip_in_a_nested_dict_runs_no_body_twice(rules, typeface, composed, styled):
    """VIOLET's `geo` in the nested style demo (tester, wrap2): its view's button pressed, then the
    branch's chevron. The press moves the focus off the view and the branch flips, which changes
    the size of the dict and so of the view: the view runs once in that frame, not once for the
    focus and once more for the size."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.dict_view import draw_collection
    small = {'city': 'Turin', 'zip': 10121, 'geo': {'lat': 45.07, 'lon': 7.69}}
    span = []

    @gui(height=None)
    def inner(input_value=None):
        imgui.text('second level')
        draw = imgui.get_window_draw_list()
        first = draw.vtx_buffer_size
        opaque()
        imgui.button('a button')
        imgui.pop_style_color(len(OPAQUE))
        span[:] = [HOSTS[-1].cache.stack[-1], first, draw.vtx_buffer_size - 1]
        draw_collection(small, name='small', height=None, expand=3)

    @gui
    def holder(input_value=None):
        if styled == 'styled':
            with style(margin=6, font=GROWN, background=TINT):
                inner(name='inner', left=0.0, top=0.0, width=300.0)
        else:
            inner(name='inner', left=0.0, top=0.0, width=300.0)

    host = typeface(lambda: holder(name='holder', left=10.0, top=10.0, width=320.0, height=400.0))
    host.settle()
    graph, executor = host.cache.graph, host.cache.executor
    collection = node_of(host, draw_collection)
    geo, = [node for node, record in host.cache.records.items()
            if graph.parent(node) == collection and record[2].__name__ == 'branch']
    _, _, wide, tall = graph.rect(geo)
    names = {node: record[2].__name__ for node, record in host.cache.records.items()}
    executor.end_frame()
    twice = []
    for opened in (False, True):
        left, top, right, bottom = framed(host, composed, span)
        for at in ((left + right) / 2, (top + bottom) / 2), composed(host, geo, wide * 0.3, tall * 0.5):
            for down in (None, True, False, False):
                host.step(position=at) if down is None else host.step(position=at, down=down)
                twice += [names[node] for node in executor.end_frame() or ()]
        assert host.cache.invocations[geo][0] is opened
    assert not twice, twice


def pixels(host, node):
    """What the GPU holds for `node`: its texture, as float RGBA rows."""
    import numpy
    from OpenGL import GL as gl
    texture, wide, tall = host.cache.gpu.image(node)
    gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
    return numpy.asarray(gl.glGetTexImage(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, gl.GL_FLOAT)).reshape(tall, wide, 4).copy()


def test_a_frame_whose_children_grew_in_their_callers_run_is_composed_like_the_next(rules, typeface):
    """The margin demo's cards (bug 73228c3e696a): when a card grows in the run of the view it is
    called in, the card under it moves, and it is drawn where that run put it, as in the next
    frame: not at the place it was written, before the caller's margins and reflow moved it."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    lines = [0]

    @gui(tint=(0.16, 0.20, 0.30, 1.0), height=None)
    def card(input_value=None):
        imgui.button('a button')
        for _ in range(input_value):
            imgui.text('one more line')

    @gui
    def cards(input_value=None):
        card(0, name='one')
        imgui.button('a widget between them')
        with style(margin=(40, 0, 0, 0)):
            card(input_value, name='three')
        imgui.button('under them')
        card(0, name='last')

    rules[named(cards)] = row(margin=(12.0, 12.0, 12.0, 12.0), font=GROWN)
    host = typeface(lambda: cards(lines[0], name='cards', left=0.0, top=0.0, width=360.0, height=400.0))
    host.settle()
    node = node_of(host, cards)
    lines[0] = 2
    host.step()                         # the card grows in the run of cards
    grown = pixels(host, node)
    host.cache.graph.invalidate_node(node)
    host.step()                         # cards alone: its cards are as they were
    assert numpy_equal(grown, pixels(host, node))


def test_cards_resized_with_their_window_at_launch_are_composed_like_the_next(typeface):
    """The margin demo as it launches (bug 73228c3e696a): the window takes its size after the
    first frame, the cards run again at the new width and are placed where the view they are
    called in drew them, as in its next run: not a pixel or two off."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui

    @gui(tint=(0.16, 0.20, 0.30, 1.0), height=None)
    def card(input_value=None):
        opaque()
        imgui.button('a button')
        imgui.button('another')
        imgui.same_line()
        imgui.button('beside it')
        imgui.pop_style_color(len(OPAQUE))

    @style(margin=12, font=16)
    @gui
    def cards(input_value=None):
        card(name='one')
        card(name='two')
        with style(margin=(40, 0, 0, 0)):
            card(name='three')

    wide = [500.0]
    host = typeface(lambda: cards(name='cards', left=0.0, top=0.0, width=wide[0], height=600.0), booting=True)
    host.step()
    wide[0] = 900.0
    host.settle()
    node = node_of(host, cards)
    launched = pixels(host, node)
    host.cache.graph.invalidate_node(node)
    host.step()
    assert numpy_equal(launched, pixels(host, node))


def numpy_equal(a, b):
    import numpy
    differ = numpy.nonzero((numpy.abs(a - b) > 1e-3).any(axis=(1, 2)))[0]
    assert not len(differ), f'rows {differ[:4]}..{differ[-4:]} differ'
    return True


# --- Margins out of layout (Q27) and the restyle from the record (Q28) ---------------------------

@pytest.mark.xfail(strict=True, reason='Q27 not built: margins are still applied in layout')
def test_a_body_reads_the_same_cursor_and_room_under_a_margin(rules, typeface):
    """30."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    seen = {}
    margined = [False]

    @gui(width=300.0, height=200.0)
    def body(input_value=None):
        RAN.append('body')
        seen[margined[0]] = (tuple(imgui.get_cursor_pos()), tuple(imgui.get_content_region_available()))
        imgui.text_wrapped('a line long enough to wrap at the edge of the room it is given here')
        seen[margined[0]] += (tuple(imgui.get_item_rect_size()),)

    def app():
        if margined[0]:
            with style(margin=8):
                body(margined[0], name='body', left=10.0, top=10.0)
        else:
            body(margined[0], name='body', left=10.0, top=10.0)

    host = typeface(app)
    host.settle()
    margined[0] = True
    host.settle()
    assert seen[True] == seen[False]


@pytest.mark.xfail(strict=True, reason='Q28 not built: a style edit runs every view once')
def test_a_margin_edit_restyles_from_the_record_with_no_body_run(rules, typeface):
    """36."""
    import meltygui_imgui as imgui
    from meltygui.core.rendering.gui_prototype import gui
    room = [4.0]

    @gui(width=None, height=None)
    def leaf(input_value=None):
        RAN.append('leaf')
        imgui.text('leaf')

    rules[named(leaf)] = row(margin=lambda parent: parent + room[0])
    host = typeface(lambda: leaf(name='leaf', left=10.0, top=10.0))
    host.settle()
    room[0] = 8.0
    relative_style.EDITS[0] += 1
    assert host.step() == []
