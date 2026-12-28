"""Layer flow: what ordered layers give on the real path, each through public calls.

    .venv/bin/python -m pytest -q tests/test_style_layer_flow.py

Each layer receives the previous layer's resolved values.
"""
from contextlib import ExitStack, nullcontext

import pytest

from meltygui import gui, imgui, style
from test_relative_style import HOSTS, NODES, RAN, SEEN, WIDE, rules, saw, typeface     # noqa: F401 (fixtures)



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


def test_nested_font_layers_preserve_child_on_solo_redraw(typeface):
    def app():
        with ExitStack() as stack:
            for _ in range(16):
                stack.enter_context(style(font_size=1, weight=10))
            CAPTION(name='caption', left=0, top=0)

    host = typeface(app)
    host.settle()
    assert SEEN['caption'] == 34
    host.cache.graph.invalidate_node(NODES['caption'])
    assert host.step() == ['caption']
    assert SEEN['caption'] == 34
    assert host.step() == []


def sizes():
    return SEEN['title'], SEEN['caption'], SEEN['caption pushed']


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
    """Changing the same rule changes both styled siblings and leaves the third alone."""
    from editor_host import Host
    from meltygui.core.runtime.toggles import Toggles
    monkeypatch.setattr(Toggles.Rust, 'auto_cache', False)
    from test_gui_melty_colors import linear_pixels
    gain, runs, nodes, gaps = [1.0], [], {}, {}
    adjust = moved(prop, gain)
    other = 'outline' if prop == 'radius' else 'radius'

    @gui(width=60, height=40)
    def face(input_value: int, cache=None):
        runs.append(input_value)
        nodes[input_value] = cache.current
        if prop == 'margin':
            imgui.dummy(4, 3)
            top = imgui.get_item_rect_min().y
            imgui.dummy(4, 3)
            gaps[input_value] = imgui.get_item_rect_min().y - top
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
        def appearance():
            cache = host.cache
            if prop == 'margin':
                return tuple(gaps[i] for i in range(3))
            return tuple(linear_pixels(cache.gpu.texture(nodes[i]), 60, 40).tobytes() for i in range(3))

        for _ in range(3):
            host.frame()
        host.cache.executor.end_frame()
        original = previous = appearance()
        for tick, gain[0] in enumerate((3.0, 1.0, 1.5), 1):
            del runs[:]
            host.frame(tick=tick)
            assert not host.cache.executor.end_frame()
            host.frame()
            assert not host.cache.executor.end_frame()
            current = appearance()
            assert 2 not in runs
            assert current[0] != previous[0] and current[1] != previous[1]
            assert current[2] == original[2]
            if tick == 2:
                assert current == original
            previous = current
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
    """A rule targeting painted boxes opens `gap` under
    every row however the body advances (item spacing, a spacer, a cursor it sets), the first
    row included; a negative gap overlaps, and 0 is the picture it started from."""
    from editor_host import Host
    picked = []

    def app(gap):
        with style(margin=lambda kind: (0, 0, 0, gap) if kind == 'box' else None):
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


def test_numbers_and_stops_both_reach_plain_items():
    """A list specifies the outer margin and the inner gap separately."""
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
        for margin, gap in (((0, 0, 0, 5), spacing + 5), ([0, (0, 0, 0, 5)], spacing + 5), ([(0, 0, 0, 9), 0], spacing)):
            for _ in range(3):
                host.frame(margin=margin)
            assert gaps[-1] == gap, margin
    finally:
        host.close()



@pytest.mark.parametrize("mode", ["plain", "id", "group", "view", "nested"])
@pytest.mark.parametrize("horizontal", [False, True])
def test_margin_survives_wrappers_and_reversal(mode, horizontal):
    """An inherited margin belongs to the outside and between the buttons, once each."""
    from editor_host import Host
    from test_layout_styles import fills

    nodes, picked = {}, []

    def button(i):
        imgui.push_style_color(imgui.COLOR_BUTTON, .2, 1 / 3, .4, 1.)
        if imgui.button(str(i), 50, 20):
            picked.append(i)
        imgui.pop_style_color()

    @gui(width=None, height=None)
    def item(input_value: int, cache=None):
        nodes[input_value] = cache.current
        button(input_value)

    @gui(width=None, height=None)
    def wrapped(input_value: int):
        with imgui.begin_group():
            imgui.push_id(str(input_value))
            item(input_value)
            imgui.pop_id()

    @gui(width=None, height=None)
    def pair(input_value, cache=None):
        nodes['pair'] = cache.current
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4., 4.))
        with style(margin=input_value):
            for i in range(2):
                if i and horizontal:
                    imgui.same_line()
                if mode == 'nested':
                    wrapped(i, key=i)
                elif mode == 'view':
                    item(i, key=i)
                elif mode == 'group':
                    with imgui.begin_group():
                        button(i)
                elif mode == 'id':
                    imgui.push_id(str(i))
                    button(i)
                    imgui.pop_id()
                else:
                    button(i)
        imgui.pop_style_var()

    host = Host(lambda margin: pair(margin, left=0, top=0), margin=0)
    try:
        graph = host.cache.graph
        for margin, m in ((0, 0), (4, 4), ([4], 4), (-2, -2), (-5, -5), (0, 0), (4, 4)):
            host.frame(margin=margin)
            host.frame()
            edge, gap = max(m, 0), 4 + 2 * m
            expected = [(edge, edge), (edge + 50 + gap, edge) if horizontal else (edge, edge + 20 + gap)]
            boxes = []
            for node in set(nodes.values()):
                x, y = graph.origin(node)
                boxes.extend((x + l, y + t) for l, t, _, _ in fills(host.cache.captures[node], 0xff665533))
            assert sorted(boxes) == expected, margin
            assert graph.rect(nodes['pair'])[2:] == (expected[1][0] + 50 + edge, expected[1][1] + 20 + edge)
            count = host.cache.executor.runs
            host.frame()
            assert host.cache.executor.runs == count
        x, y = expected[1]
        host.click(x + 2, y + 2)
        assert picked == [1]
    finally:
        host.close()


@pytest.mark.parametrize("mode", ["id", "group", "view"])
def test_margin_scope_changes_inner_spacing_only(mode):
    from editor_host import Host
    positions = []

    def contents():
        for i in range(2):
            imgui.button(str(i), 50, 20)
            positions.append(tuple(imgui.get_item_rect_min()))

    @gui(width=None, height=None)
    def card():
        contents()

    @gui(width=None, height=None)
    def row():
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
        with style(margin=[4, 1]):
            if mode == 'view':
                card()
            elif mode == 'group':
                with imgui.begin_group():
                    contents()
            else:
                imgui.push_id("card")
                contents()
                imgui.pop_id()
        imgui.pop_style_var()

    host = Host(lambda: row(left=0, top=0))
    try:
        first = 0 if mode == 'view' else 4
        assert positions == [(first, first), (first, first + 22)]
        root, = host.cache.root_ids
        assert host.cache.graph.rect(root)[2:] == (58, 50)
    finally:
        host.close()


def test_solo_redraw_keeps_caller_spacing_under_a_margin():
    from editor_host import Host
    seen, nodes = [], []

    @gui(width=None, height=None)
    def pair(cache=None):
        nodes.append(cache.current)
        with style(margin=4):
            imgui.button("one", 50, 20)
            imgui.button("two", 50, 20)
            seen.append(tuple(imgui.get_item_rect_min()))

    @gui
    def parent():
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (7., 13.))
        pair()
        imgui.pop_style_var()

    host = Host(lambda: parent(width=250, height=180))
    try:
        assert seen[0] == (4, 45)
        host.cache.graph.invalidate_node(nodes[0])
        host.frame()
        assert seen[-1] == seen[0]
    finally:
        host.close()


def test_explicit_spacing_has_two_facing_sides():
    from editor_host import Host
    seen = []

    @gui
    def pair():
        with style(margin=(2, 3, 5, 7)):
            imgui.button("first", 50, 20)
            imgui.same_line(spacing=0)
            imgui.button("second", 50, 20)
            seen.append(tuple(imgui.get_item_rect_min()))

    host = Host(lambda: pair(width=240, height=120))
    try:
        assert seen == [(59, 3)]
    finally:
        host.close()


def test_capture_without_native_margin_hooks(monkeypatch):
    """A running application may reload the Python code before the native extension."""
    from editor_host import Host
    from meltygui.core.styling import relative_style

    class OlderCapture(imgui.DrawCapture):
        def __getattribute__(self, name):
            if name in ('_scope_margins', '_body_margins', '_caller_spacing'):
                raise AttributeError(name)
            return super().__getattribute__(name)

    monkeypatch.setattr(imgui, "DrawCapture", OlderCapture)
    monkeypatch.delattr(imgui.core, "_margin_depth", raising=False)
    monkeypatch.setattr(relative_style, 'SEEN', [False])
    seen = []

    @gui(height=None)
    def child():
        imgui.button("Test", 50, 20)
        seen.append(imgui.get_item_rect_size())

    @gui
    def parent():
        with style(margin=[4]):
            child()

    host = Host(lambda: parent(width=200, height=160))
    try:
        host.frame()
        assert seen and all(size == (50, 20) for size in seen)
        assert not host.cache.graph.windows()
    finally:
        host.close()


def test_nested_fill_keeps_its_size_through_every_wrapper():
    from editor_host import Host
    rooms = []

    @gui
    def fill(input_value: int, cache=None, width=0., height=0.):
        assert (width, height) == imgui.get_content_region_available()
        rooms.append((cache.current, (width, height)))
        if input_value:
            fill(input_value - 1)

    @gui
    def parent():
        with style(margin=4):
            fill(2)

    host = Host(lambda: parent(width=200, height=120, left=0, top=0))
    try:
        assert [room for _, room in rooms] == [(200, 120)] * 3
        host.cache.graph.invalidate_node(rooms[-1][0])
        host.frame()
        assert rooms[-1][1] == (200, 120)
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
