"""Levels and StyleFlags as the surface sees them (core/styling/relative_style.py): where each
property steps, how an edit of the flags is seen, and that a view draws the same world styled as
unstyled. The levels themselves are tested in meltygui-imgui (tests/test_style_levels.py).

    .venv/bin/pytest tests/test_style_levels.py
"""
import ctypes
import gc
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
