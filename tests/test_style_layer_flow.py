"""Layer flow: what ordered layers give on the real path, each through public calls.

    .venv/bin/python -m pytest -q tests/test_style_layer_flow.py

Positive controls for the layered stack: the cases marked `layered` compose two rules of one
property, which the stock engine (MELTY_STYLE=stock) answers with the inner rule alone. They
pass here and fail there, so a run that passes them ran the layers.
"""
import os
from contextlib import nullcontext

import pytest

from meltygui import gui, imgui, style
from test_relative_style import HOSTS, NODES, RAN, SEEN, WIDE, rules, saw, typeface     # noqa: F401 (fixtures)

STOCK = os.environ.get('MELTY_STYLE') == 'stock'
layered = pytest.mark.xfail(STOCK, reason='two rules of one property compose only under layers', strict=True)


def caption_body(input_value=''):
    """A child view with no font code of its own, and one font the code pushes (24 pt, 6 over the UI font)."""
    from meltygui.core.melty import Melty
    from meltygui.core.styling.fonts import Font
    RAN.append('caption')
    NODES['caption'] = HOSTS[-1].cache.current
    saw('caption')
    imgui.text('caption')
    large = Melty.font_mgr.get(Font.DEJAVU_SANS_24)
    if large is not None:
        imgui.push_font(large)
        saw('caption pushed')
        imgui.text('large')
        imgui.pop_font()


CAPTION = gui(width=None, height=None)(caption_body)


def title_body(input_value=(True, True, 26)):
    """The heading of examples/next_edit.py: two layers of sizes, the second keeping the first one's difference."""
    first, second, size = input_value
    RAN.append('title')
    base = style(font_size=[lambda: 24, lambda: 16])
    lift = style(font_size=[lambda: size, lambda parent, delta: parent + delta])
    with base if first else nullcontext(), lift if second else nullcontext():
        saw('title')
        imgui.text('title')
        CAPTION(name='caption')


TITLE = gui(width=None, height=None)(title_body)


def sizes():
    return SEEN['title'], SEEN['caption'], SEEN['caption pushed']


@layered
def test_sizes_compose_through_two_layers_and_come_back(typeface):
    """18/18 as written, 24/16 under the first layer, 26/18 under both (the child keeps the -8
    the first layer made), 26/26 under the second alone, and each step back. The font the child's
    code pushes keeps its 6 points over the child at every step."""
    state = [(False, False, 26)]
    host = typeface(lambda: TITLE(state[0], name='title', left=10.0, top=10.0))
    expected = {(False, False): (18, 18, 24), (True, False): (24, 16, 22), (True, True): (26, 18, 24),
                (False, True): (26, 26, 32)}
    for first, second in ((False, False), (True, False), (True, True), (False, True), (True, True), (True, False),
                          (False, False)):
        state[0] = (first, second, 26)
        assert host.settle() <= 4
        assert sizes() == expected[first, second], (first, second)
        assert host.step() == []                    # idle: nothing runs with no input


@layered
def test_a_child_drawn_alone_has_the_sizes_it_has_under_its_parent(typeface):
    state = [(True, True, 26)]
    host = typeface(lambda: TITLE(state[0], name='title', left=10.0, top=10.0))
    host.settle()
    SEEN.clear()
    host.cache.graph.invalidate_node(NODES['caption'])
    assert host.step() == ['caption']
    assert (SEEN['caption'], SEEN['caption pushed']) == (18, 24)
    # The second layer's size is a live edit: 26 to 30 moves the parent and the child by the same 4.
    state[0] = (True, True, 30)
    assert host.settle() <= 4
    assert sizes() == (30, 22, 28)


@layered
def test_weights_compose_like_sizes(typeface):
    """700/400 by the first layer, then 800 and the child's difference kept: 500, which the family
    draws with its regular face where the parent has the bold one. Read from how wide each draws a line."""
    def body(input_value=''):
        RAN.append('weights')
        with style(weight=[lambda: 700, lambda: 400]), style(weight=[lambda: 800, lambda parent, delta: parent + delta]):
            saw('weights')
            imgui.text('heavy')
            CAPTION(name='caption')
    view = gui(width=None, height=None)(body)
    host = typeface(lambda: view(name='weights', left=10.0, top=10.0))
    host.settle()
    assert SEEN['weights'] == SEEN['caption'] == 18
    assert WIDE['weights'][0] > WIDE['caption'][0] + 10


def test_a_live_value_under_a_second_layer_shows_when_its_body_runs_and_then_nothing_runs(typeface):
    """The outer rule reads a setting, the inner layer adds 2 to what it made, for the block's text
    and for the child alike. The setting moves, the body that opens the blocks runs, and the child
    that was drawn with the old answer runs once."""
    size = [14.0]

    def body(input_value=14.0):
        RAN.append('live')
        with style(font_size=lambda: size[0]), style(font_size=2):
            saw('live')
            imgui.text('live')
            CAPTION(name='caption')
    view = gui(width=None, height=None)(body)
    host = typeface(lambda: view(size[0], name='live', left=10.0, top=10.0))
    host.settle()
    assert (SEEN['live'], SEEN['caption']) == (16, 16)
    for size[0] in (15.0, 20.0, 14.0):
        assert host.settle() <= 4                   # (`step` fails on a body that ran twice in a frame)
        assert (SEEN['live'], SEEN['caption']) == (size[0] + 2, size[0] + 2)
        assert host.step() == []


def ladder_body(input_value=''):
    """A view whose body sets its type to 12 and keeps differences, around a child with a pushed font."""
    RAN.append('ladder')
    saw('ladder')
    imgui.text('ladder')
    with style(font_size=lambda delta: 12 + delta):
        saw('block')
        imgui.text('block')
        CAPTION(name='caption')


LADDER = gui(width=None, height=None)(ladder_body)


@layered
def test_an_inner_rule_enters_with_the_difference_the_outer_layer_made(typeface):
    """`12 + delta` keeps the difference a thing has as it enters the layer. With no style around
    the view the child enters level with the block's text and its pushed font 6 over it: 12 and 18.
    A style above the view that makes every new level 1 smaller hands the inner layer a child at
    -1 and a pushed font at +5 over it: 11 and 17. The written 0 and +6 are what the outer layer
    received, not what it passed on; take the outer style away and they flow in again.
    (Stock asks the inner rule alone, with the written differences: 12 and 18 in both cases.)"""
    def read():
        return SEEN['ladder'], SEEN['block'], SEEN['caption'], SEEN['caption pushed']
    host = typeface(lambda: LADDER(name='ladder', left=10.0, top=10.0))
    host.settle()
    assert read() == (18, 12, 12, 18)
    style(font_size=lambda parent, delta: parent + delta - 1)(LADDER)
    host.settle()
    assert read() == (17, 12, 11, 17)
    style(font_size=lambda parent, delta: parent + delta - 2)(LADDER)
    host.settle()
    assert read() == (16, 12, 10, 16)
    style()(LADDER)                                 # an empty style: as written again
    host.settle()
    assert read() == (18, 12, 12, 18)
    assert host.step() == []


def moved(prop, gain):
    """One callable that reads `gain`, as a rule of `prop`."""
    if prop == 'margin':
        return lambda parent, delta: parent + delta + (0, 0, 0, gain[0])
    return lambda parent, delta: parent + delta + gain[0]


@pytest.mark.parametrize('prop', ['background', 'radius', 'outline', 'margin'])
@pytest.mark.parametrize('how', ['two styles', 'one style', 'rows'])
def test_one_callable_moves_every_cached_view_it_styles(monkeypatch, prop, how):
    """A setting drives two cached siblings through one callable: written into two different
    styles (another radius or outline beside it), into one style used twice, or into the rows of a
    table that name each sibling. The body that brings the styles into force runs; every view drawn
    under the callable runs once in that frame or the next, the sibling under no style does not,
    and then nothing runs. The same for every property a rule can answer."""
    from editor_host import Host
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    gain, runs, rects = [1.0], [], {}
    adjust = moved(prop, gain)
    other = 'outline' if prop == 'radius' else 'radius'

    @gui(width=60, height=40)
    def face(input_value: int, cache=None):
        runs.append(input_value)
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(0, 0, 60, 40, (0.2, 0.2, 0.2), 6)
        draw.add_rect(4, 4, 56, 36, (0.8, 0.8, 0.8), 6, 0, 2)

    def one(k):
        return style(**{prop: adjust}) if how == 'one style' else style(**{prop: adjust, other: k})

    @gui(height=None)
    def sample(input_value: int, cache=None):
        if how == 'rows':
            with style(inside={('first',): one(0), ('second',): one(1)}):
                face(0, name='first')
                face(1, name='second')
        else:
            for k in (0, 1):
                with one(k):
                    face(k, key=k)
        face(2, key=2)

    host = Host(lambda tick=0: sample(tick, width=200, left=0, top=0))
    try:
        for _ in range(3):
            host.frame()
        for tick, gain[0] in enumerate((3.0, 1.0, 1.5), 1):
            del runs[:]
            host.frame(tick=tick)
            host.frame()
            assert sorted(runs) == [0, 1], (gain[0], runs)
            del runs[:]
            host.frame()
            assert not runs
    finally:
        host.close()


def test_a_margin_rule_that_reads_a_setting_moves_the_cached_views_after_it(monkeypatch):
    """Three cached rows in a flow under `style(margin=rule)`; the rule reads a setting and no row's
    own input changes. The body that opens the block runs: each row is placed by the new answer
    (its leading side) and keeps the new room after it (its trailing side), so the rows are
    `40 + spacing + gain` apart at every step and back."""
    from editor_host import Host
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    gain, nodes = [0.0], {}

    @gui(width=60, height=40)
    def row(input_value: int, cache=None):
        nodes[input_value] = cache.current
        imgui.get_window_draw_list().add_rect_filled(0, 0, 60, 40, (0.2, 0.2, 0.2))

    @gui(height=None)
    def flow(input_value: int):
        with style(margin=lambda parent, delta: parent + delta + (0, 0, 0, gain[0])):
            for k in range(3):
                row(k, key=k)

    host = Host(lambda tick=0: flow(tick, width=200, left=0, top=0))
    try:
        for _ in range(3):
            host.frame()
        spacing = imgui.get_style().item_spacing.y
        for tick, gain[0] in enumerate((0.0, 10.0, 25.0, -6.0, 0.0)):
            for _ in range(3):
                host.frame(tick=tick)
            tops = [host.cache.graph.rect(nodes[k])[1] for k in range(3)]
            assert [b - a for a, b in zip(tops, tops[1:])] == [40 + spacing + gain[0]] * 2, gain[0]
    finally:
        host.close()


# --- placement: the rows of examples/next_edit.py, written three ways -----------------------------------
HEIGHT, GAP, FACE = 40.0, 12.0, 0xff554433


def card(name, width):
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    pressed = imgui.invisible_button(name, width, HEIGHT)
    draw.add_rect_filled(x, y, x + width, y + HEIGHT, FACE)
    draw.add_text(x + 12, y + 10, 0xffffffff, name)
    return pressed


@gui(height=None)
def stack(input_value: str, names: tuple, mode: str, width=0.0):
    picked = input_value
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, GAP if mode == 'Flow' else 0.0))
    try:
        for name in names:
            x, y = imgui.get_cursor_screen_pos()
            if card(name, width):
                picked = name
            if name == names[-1]:
                continue
            if mode == 'Spacer':
                imgui.dummy(0.0, GAP)
            elif mode == 'Cursor':
                imgui.set_cursor_screen_pos((x, y + HEIGHT + GAP))
    finally:
        imgui.pop_style_var()
    return picked != input_value, picked


def tops(host):
    """Where the view painted each row (the top of every FACE rectangle, read from its vertices), and its height."""
    import ctypes
    node, = [node for node, (_, _, fn) in host.cache.records.items() if fn is stack.__gui_definition__[0]]
    found = []
    for draw in host.cache.captures[node].draw_lists:
        count = draw.vtx_buffer_size
        if count:
            floats = (ctypes.c_float * (5 * count)).from_address(draw.vtx_buffer_data)
            words = (ctypes.c_uint32 * (5 * count)).from_address(draw.vtx_buffer_data)
            corners = [i for i in range(count) if words[5 * i + 4] == FACE]
            found += [min(floats[5 * i + 1] for i in corners[k:k + 4]) for k in range(0, len(corners), 4)]
    return found, host.cache.graph.rect(node)[3]


@pytest.mark.parametrize('mode', ['Flow', 'Spacer', 'Cursor'])
def test_rows_written_three_ways_take_one_gap_each_and_come_back(mode):
    """A list of stops places the boxes a body paints: `[0, (0, 0, 0, gap)]` opens `gap` under
    every row however the body advances (item spacing, a spacer, a cursor it sets), the first
    row included; a negative gap overlaps, and 0 is the picture it started from."""
    from editor_host import Host
    picked = []

    def app(gap):
        with style(margin=[0, (0, 0, 0, gap)]):
            changed, value = stack('c', ('a', 'b', 'c'), mode, width=200, left=0, top=0)
            if changed:
                picked.append(value)

    host = Host(app, gap=0)
    try:
        def settled(gap):
            for _ in range(3):
                host.frame(gap=gap)
            return tops(host)
        plain = settled(0)
        assert plain == ([0, 52, 104], 144)
        for gap in (12, 60, -20, 0):
            rows, height = settled(gap)
            assert rows == [i * (52 + gap) for i in range(3)], gap
            # (The room after the last row grows with the gap; a negative one leaves the row whole.)
            assert height == rows[-1] + HEIGHT + max(gap, 0)
        assert settled(0) == plain
        # Rows overlap by 8 at -20: the point 36 is in a and in b, and the later row takes the press.
        settled(-20)
        host.click(40, 36)
        host.click(40, 10)
        assert picked == ['b', 'a']
    finally:
        host.close()


@pytest.mark.xfail(STOCK, reason='stock spaces the plain items of a body by their view\'s own stop', strict=True)
def test_a_number_and_a_list_reach_what_they_name():
    """Who takes part: a number is for the view, its boxes and its plain items; a list is for
    framed things, one stop each, and leaves plain items their spacing."""
    from editor_host import Host
    gaps = []

    @gui(height=None)
    def plain(input_value: tuple):
        imgui.dummy(60, 20)
        first = imgui.get_item_rect_max().y
        imgui.dummy(60, 20)
        gaps.append(imgui.get_item_rect_min().y - first)
        return False, input_value

    def app(margin):
        with style(margin=margin):
            plain((), name='plain', width=180)

    host = Host(app, margin=(0, 0, 0, 5))
    try:
        spacing = imgui.get_style().item_spacing.y
        for margin, gap in (((0, 0, 0, 5), spacing + 5), ([0, (0, 0, 0, 5)], spacing), ([(0, 0, 0, 9), 0], spacing)):
            for _ in range(3):
                host.frame(margin=margin)
            assert gaps[-1] == gap, margin
    finally:
        host.close()



def test_following_view_moves_when_input_already_drew_wrapping_rows():
    """The click has already run the rows when their caller removes the fourth one."""
    from editor_host import Host
    nodes = {}

    @gui(height=None)
    def cards(input_value: int, cache=None):
        nodes["cards"] = cache.current
        for _ in range(input_value):
            imgui.dummy(120, 40)

    @gui(height=20, listen=())
    def below(input_value: str, cache=None):
        nodes["below"] = cache.current

    @gui(scroll=True, listen=())
    def panel(input_value: int):
        with style(margin=[0, (0, 0, 0, -16)]):
            cards(input_value)
        below("Add" if input_value == 3 else "Remove")

    host = Host(lambda count: panel(count, width=200, height=250), count=4)
    try:
        cache = host.cache
        for _ in range(3):
            host.frame()
        cache.executor.end_frame()
        def top():
            return cache.graph.rect(nodes["below"])[1]
        start = top()
        for count in (3, 4):
            cache.wake(nodes["cards"])
            for _ in range(4):
                host.frame(count=count)
                assert not cache.executor.end_frame()
            height = cache.graph.rect(nodes["cards"])[3]
            assert top() == height + imgui.get_style().item_spacing.y
            assert (top() == start) == (count == 4)
            previous = cache.executor.runs
            host.frame()
            assert cache.executor.runs == previous
    finally:
        host.close()
