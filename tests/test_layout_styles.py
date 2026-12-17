"""The public margin path, including actual ImGui hit positions and wrapped extent."""
from itertools import pairwise

import pytest
from editor_host import Host

from meltygui import gui, imgui, style

ROWS = (("a", "First"), ("b", "Second"), ("c", "Third"))


@pytest.fixture(autouse=True)
def styles(style_rules):
    return style_rules


def spacing():
    return 8


def extent(row):
    return 40 + spacing()


def paint(row):
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    clicked = imgui.invisible_button(row[0], 160, 40)
    draw.add_rect_filled(x, y, x+160, y+40, 0xff554433)
    draw.add_text(x+8, y+8, 0xffffffff, row[1])
    imgui.dummy(0, spacing())
    return clicked


def feed(input_value: tuple):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
    try:
        total = sum(extent(row) for row in input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 180, total+8, 0xff335588)
        picked = False
        for row in input_value:
            if paint(row):
                picked = True
        imgui.dummy(0, 8)
        return picked, input_value
    finally:
        imgui.pop_style_var()


def settle(host, **params):
    for _ in range(5):
        host.frame(**params)
        assert not host.cache.executor.end_frame()


def scope_of(host, body):
    node, = [node for node, (_, _, fn) in host.cache.records.items() if fn is body]
    return node, host.cache.captures[node]


def fills(capture, color):
    """The rectangles a view painted in `color`, as (left, top, right, bottom) read from its vertices."""
    import ctypes

    found = []
    for draw in capture.draw_lists:
        count = draw.vtx_buffer_size
        if not count:
            continue
        # ImDrawVert: x, y, u, v as floats, then the packed colour.
        floats = (ctypes.c_float * (5 * count)).from_address(draw.vtx_buffer_data)
        words = (ctypes.c_uint32 * (5 * count)).from_address(draw.vtx_buffer_data)
        corners = [i for i in range(count) if words[5 * i + 4] == color]
        for k in range(0, len(corners), 4):
            xs = [floats[5 * i] for i in corners[k:k + 4]]
            ys = [floats[5 * i + 1] for i in corners[k:k + 4]]
            found.append((min(xs), min(ys), max(xs), max(ys)))
    return found


# This module owns its rows. None of the row data crosses the retained call.
GUEST = """
import glfw, imgui

reverse = False
events = []
runs = []
geometry = []
pressed = []
scroll = []
viewport = []

def details(row):
    events.append(row[0])
    return row[1]

def card(row):
    x, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    imgui.push_id(row[0])
    hit = imgui.invisible_button('hit', width, row[1])
    if hit:
        pressed.append(row[0])
    imgui.pop_id()
    if imgui.is_item_visible():
        draw = imgui.get_window_draw_list()
        draw.push_clip_rect(x, y, x + width, y + row[1], True)
        draw.add_rect_filled(x+24, y, x+width-4, y+21, 0xff332211)
        draw.add_circle_filled(x+11, y+10, 6, 0xffffffff)
        draw.add_text(x+26, y+2, 0xffffffff, row[0])
        draw.pop_clip_rect()
    geometry.append((row[0], y, imgui.get_item_rect_min().y, imgui.get_item_rect_max().y))

def panel(rows):
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    height = 0
    for row in rows:
        height += details(row)
    edges = x, y-3, x+196, y+height+3
    viewport.append(draw.vtx_buffer_size)
    draw.add_rect_filled(*edges, 0xff335577)
    draw.add_rect(*edges, 0xffffffff)

def stack():
    groups = [[('a', 30), ('b', 27)], [('c', 33), ('d', 29)]]
    if reverse:
        groups.reverse()
    x, y = imgui.get_cursor_screen_pos()
    draw = imgui.get_window_draw_list()
    viewport.append(draw.vtx_buffer_size)
    draw.add_rect_filled(x, y, x+200, y+240, 0xff112233)
    for group in groups:
        imgui.dummy(0, 6)
        panel(group)
        for row in group:
            card(row)
        imgui.dummy(0, 6)
    scroll.append(imgui.get_cursor_screen_pos().y)

def centered():
    rows = [str(i) for i in range(3)]
    spare = imgui.get_content_region_available().y - len(rows) * (24 + 4)
    if spare > 0:
        imgui.set_cursor_pos((0, spare / 2))
    for key in rows:
        x, y = imgui.get_cursor_screen_pos()
        width = imgui.get_content_region_available().x
        imgui.invisible_button(key, width, 24 + 4)
        if imgui.is_item_visible():
            imgui.get_window_draw_list().add_rect_filled(x, y, x+width, y+24, 0xff335577)
        geometry.append((key, y, imgui.get_item_rect_min().y, imgui.get_item_rect_max().y))

while True:
    glfw.wait_events()
    imgui.new_frame()
    runs.append(len(geometry))
    geometry.clear()
    viewport.clear()
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
    imgui.begin_child('stack', 200, 124, False)
    stack()
    scroll.append(imgui.get_scroll_max_y())
    imgui.end_child()
    imgui.set_cursor_pos((210, 0))
    imgui.begin_child('center', 200, 190, False)
    centered()
    imgui.end_child()
    imgui.pop_style_var()
"""


@pytest.fixture
def guest_rows(tmp_path, top, bottom, nested):
    from meltygui import gui_module

    path = tmp_path / "guest.py"
    path.write_text(GUEST)
    guest = gui_module(path, background=False, live=False)

    def app(reverse):
        with style(margin=[0] * (2 if nested else 1) + [(0, top, 0, bottom)]):
            guest(reverse=reverse, name="guest", left=0, top=0, width=430, height=250)

    host = Host(app, reverse=False)
    try:
        yield host, guest
    finally:
        host.close()


@pytest.mark.parametrize("top, bottom, nested", [(5, 3, False), (-2, -1, False), (3, 2, True)])
def test_guest_local_measurements_and_live_rows(guest_rows, top, bottom, nested):
    import ctypes
    host, guest = guest_rows
    node, capture = scope_of(host, guest.__gui_definition__[0])
    module = next(iter(host.cache.bindings.values())).state.app
    gap = top + bottom
    for frame, reverse in enumerate((False, True, True, False), 1):
        if frame > 1:
            if reverse == host.arguments["reverse"]:
                host.cache.graph.invalidate_node(node)
            host.frame(reverse=reverse)
        assert module.error is None
        ns = module.namespace
        assert len(ns["runs"]) == frame
        assert len(ns["events"]) == 4 * frame
        groups = [[("a", 30), ("b", 27)], [("c", 33), ("d", 29)]]
        y, hits, bounds = 0, [], [(0, 240)]
        for group in reversed(groups) if reverse else groups:
            y += 6
            begin = y
            for key, height in group:
                hits.append((key, y + top, y + top, y + top + height))
                y += height + gap
            bounds.append((begin - 3, y + 3))
            y += 6
        assert ns["geometry"][:4] == hits
        assert ns["scroll"][-2] == y
        if frame > 1:
            assert ns["scroll"][-1] == max(0, y - 124)
        pitch = 28 if nested else 28 + gap
        start = (190 - 3 * pitch) / 2 + (0 if nested else top)
        assert [row[1] for row in ns["geometry"][4:]] == [start + i * pitch for i in range(3)]
        assert all(type(val) is float for row in ns["geometry"] for val in row[1:])
        vertices = capture.draw_lists[1].vtx_buffer_data
        for mark, (a, b) in zip(ns["viewport"], bounds, strict=True):
            assert ctypes.c_float.from_address(vertices + mark * 20 + 4).value == a
            assert ctypes.c_float.from_address(vertices + (mark + 2) * 20 + 4).value == b
    before = len(ns["runs"])
    host.frame()
    assert len(ns["runs"]) == before
    host.click(70, 36 + gap + top + 1)
    assert ns["pressed"] == ["b"]


@pytest.mark.style_internal
@pytest.mark.parametrize("top, bottom, nested", [(5, 3, False), (-2, -1, False), (3, 2, True)])
def test_guest_layout_records_its_rows_panels_and_advance(guest_rows, top, bottom, nested):
    host, guest = guest_rows
    _, capture = scope_of(host, guest.__gui_definition__[0])
    for reverse in (False, True):
        if reverse:
            host.frame(reverse=reverse)
        placed = capture.layout.applied
        assert (placed.rows, placed.panels) == (7, 2)
        assert placed.advance == (4 if nested else 7) * (top + bottom)


# Ten 48 px rows in a 184 px child. Hover, clicks and the extent are the app's own.
HITS = """
import glfw, imgui

pressed = []
hover = []
measured = []
runs = []

def paint():
    hover.clear()
    draw = imgui.get_window_draw_list()
    start = imgui.get_cursor_screen_pos().y
    for index in range(10):
        x, y = imgui.get_cursor_screen_pos()
        width = imgui.get_content_region_available().x
        clicked = imgui.invisible_button(str(index), width, 48)
        if imgui.is_item_hovered():
            hover.append(index)
        if clicked:
            pressed.append(index)
        if imgui.is_item_visible():
            draw.add_rect_filled(x, y, x+width, y+40, 0xff335577)
            draw.add_text(x+4, y+2, 0xffffffff, str(index))
    measured.append((imgui.get_cursor_screen_pos().y - start, imgui.get_scroll_max_y()))

while True:
    glfw.wait_events()
    imgui.new_frame()
    runs.append(len(measured))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
    imgui.begin_child("results", 240, 184)
    paint()
    imgui.end_child()
    imgui.pop_style_var()
"""


@pytest.fixture
def overlapping_rows(tmp_path, boxes):
    from meltygui import gui_module

    path = tmp_path / "hits.py"
    path.write_text(HITS)
    guest = gui_module(path, background=False, live=False)

    def gap(kind):
        return (0, 0, 0, -4) if kind == "box" else None

    def app():
        with style(margin=gap if boxes else [0, (0, 0, 0, -4)]):
            guest(name="results", left=0, top=0, width=240, height=184)

    host = Host(app)
    try:
        yield host, guest
    finally:
        host.close()


@pytest.mark.parametrize("boxes", [False, True])
def test_negative_margin_gives_the_overlapping_hit_to_the_next_row(overlapping_rows):
    host, _ = overlapping_rows
    module = next(iter(host.cache.bindings.values())).state.app
    assert module.error is None
    state = module.namespace
    assert state["runs"] == [0]
    for y, owner in ((91, 2), (87, 1), (88, 2)):
        host.frame(position=(75, y))
        host.click(75, y)
        assert state["pressed"] == [owner]
        assert state["hover"] == [owner]
        state["pressed"].clear()
    assert state["measured"][-1] == (440, 256)


@pytest.mark.style_internal
@pytest.mark.parametrize("boxes", [False, True])
def test_negative_margin_records_the_paint_site(overlapping_rows):
    host, guest = overlapping_rows
    _, capture = scope_of(host, guest.__gui_definition__[0])
    assert capture.layout.applied.sites == ("paint",)
    assert capture.layout.applied.rows == 10
    assert capture.layout.applied.advance == -40


@pytest.fixture
def child_rows():
    frames = []

    @gui(height=None)
    def host_list():
        imgui.begin_child("inside", 180, 96)
        try:
            labels = [str(i) for i in range(3)]
            row = []
            for label in labels:
                x, y = imgui.get_cursor_screen_pos()
                width = imgui.get_content_region_available().x
                imgui.invisible_button(label, width, 24)
                row.append((y, imgui.get_item_rect_min().y))
                imgui.get_window_draw_list().add_text(x, y, 0xffffffff, label)
            frames.append(row)
        finally:
            imgui.end_child()

    def app():
        with style(margin=[0, (0, 3, 0, 4)]):
            host_list(width=190)

    host = Host(app)
    try:
        yield host, host_list, frames
    finally:
        host.close()


def test_internal_rows_in_ordinary_child_keep_native_values(child_rows):
    host, host_list, frames = child_rows
    assert frames == [[(3, 3), (38, 38), (73, 73)]]
    node, _ = scope_of(host, host_list.__gui_definition__[0])
    host.cache.graph.invalidate_node(node)
    host.frame()
    assert len(frames) == 2 and frames[1] == frames[0]


@pytest.mark.style_internal
def test_internal_rows_in_ordinary_child_are_placed_by_the_layout(child_rows):
    host, host_list, _ = child_rows
    _, scope = scope_of(host, host_list.__gui_definition__[0])
    assert scope.layout.applied.rows == 3


@pytest.fixture
def opaque_guest(tmp_path):
    from meltygui import gui_module

    path = tmp_path / "opaque.py"
    path.write_text(GUEST.replace("y+height+3", "y+(height // 2)+3"))
    view = gui_module(path, background=False, live=False)

    def app():
        with style(margin=[0, (0, 5, 0, 3)]):
            view(name="opaque", width=430, height=250)

    host = Host(app)
    try:
        yield host, view
    finally:
        host.close()


def test_unknown_guest_expression_does_not_consume_a_scalar(opaque_guest):
    host, _ = opaque_guest
    module = next(iter(host.cache.bindings.values())).state.app
    assert module.error is None
    assert len(module.namespace["geometry"]) == 7
    assert all(type(val) is float for row in module.namespace["geometry"] for val in row[1:])


@pytest.mark.style_internal
def test_unknown_guest_expression_leaves_the_panel_unplaced(opaque_guest):
    host, view = opaque_guest
    _, capture = scope_of(host, view.__gui_definition__[0])
    assert capture.layout.applied.panels == 0


@pytest.fixture
def signed_feed():
    view = gui(height=None)(feed)

    def app(delta, rows):
        with style(margin=[0, 0, (0, 0, 0, delta)]):
            return view(rows, name="rows", width=190)

    host = Host(app, rows=ROWS, delta=12)
    try:
        yield host
    finally:
        host.close()


def test_relative_style_owns_the_whole_flow_and_reuses_the_recording(signed_feed):
    host = signed_feed
    assert not host.cache.executor.end_frame()  # Host draws once at construction.
    settle(host)
    node, _ = scope_of(host, feed)
    assert host.cache.graph.rect(node)[3] == 8 + 3 * (48 + 12)
    for delta in (4, -5, 0, 13):
        settle(host, delta=delta)
        assert host.cache.graph.rect(node)[3] == 8 + 3 * (48 + delta)
    settle(host, rows=ROWS[::-1])
    assert host.cache.graph.rect(node)[3] == 191
    settle(host, rows=())
    assert host.cache.graph.rect(node)[3] == 8


@pytest.mark.style_internal
def test_relative_style_reuses_one_recording_across_signed_deltas(signed_feed):
    host = signed_feed
    settle(host)
    _, scope = scope_of(host, feed)
    first = scope.layout.probe
    assert first is not None and scope.layout.applied
    assert scope.layout.applied.records[-1].values[-1] == 188
    for delta in (4, -5, 0, 13):
        settle(host, delta=delta)
        assert scope.layout.probe is first
    settle(host, rows=ROWS[::-1])
    assert scope.layout.probe is not first


def test_box_rule_uses_real_hits_and_skips_the_view():
    def gap(kind):
        return (0, 0, 0, 16) if kind == "box" else None

    view = style(margin=gap)(gui(height=None)(feed))
    host = Host(lambda: view(ROWS, name="rows", width=190, top=0, left=0))
    try:
        assert not host.cache.executor.end_frame()  # Host draws once at construction.
        settle(host)
        node, _ = scope_of(host, feed)
        assert host.cache.graph.rect(node)[3] == 200
        assert not host.frame(position=(36, 54), down=True)[0]
        assert not host.frame(position=(36, 54), down=False)[0]
        host.frame(position=(36, 88), down=True)
        assert host.frame(position=(36, 88), down=False)[0]
    finally:
        host.close()


@pytest.mark.parametrize("sides", [(0, 6, 0, 0), (0, 4, 0, 7), (0, -2, 0, 3), 4])
def test_leading_margin_is_inside_the_panel_and_precisely_once_between_rows(sides):
    view = gui(height=None)(feed)

    def app():
        with style(margin=[0, 0, sides]):
            return view(ROWS, width=190, name="cards")

    host = Host(app)
    try:
        assert not host.cache.executor.end_frame()
        settle(host)
        node, capture = scope_of(host, feed)
        top, bottom = (sides, sides) if isinstance(sides, int) else (sides[1], sides[3])
        # First card is flush with the panel's top. That side already belongs to the panel.
        starts = [0, 48 + bottom + top, 96 + 2 * (bottom + top)]
        assert [card[1] for card in fills(capture, 0xff554433)] == starts
        assert host.cache.graph.rect(node)[3] == starts[-1] + 48 + bottom + 8
        panel, = fills(capture, 0xff335588)
        assert panel[3] == host.cache.graph.rect(node)[3]
    finally:
        host.close()


@pytest.fixture
def ordinary_controls():
    gaps = []

    @gui(height=None)
    def ordinary(input_value: tuple):
        imgui.dummy(60, 20)
        first = imgui.get_item_rect_max().y
        imgui.dummy(60, 20)
        gaps.append(imgui.get_item_rect_min().y - first)
        return False, input_value

    def app():
        with style(margin=(0, 0, 0, 5)):
            ordinary(ROWS, name="ordinary", width=180)

    host = Host(app)
    try:
        yield host, ordinary, gaps
    finally:
        host.close()


def test_native_fallback_for_unsupported_controls_and_no_accidental_double_call(ordinary_controls):
    host, _, gaps = ordinary_controls
    assert not host.cache.executor.end_frame()
    settle(host)
    assert gaps == [imgui.get_style().item_spacing.y + 5]


@pytest.mark.style_internal
def test_unsupported_controls_keep_the_measured_layout_out(ordinary_controls):
    host, ordinary, _ = ordinary_controls
    settle(host)
    _, scope = scope_of(host, ordinary.__gui_definition__[0])
    assert not scope.layout.applied


def inset_feed(input_value: tuple):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
    try:
        x, y = imgui.get_cursor_screen_pos()
        total = sum(extent(row) for row in input_value)
        imgui.get_window_draw_list().add_rect_filled(x, y, x + 180, y + total + 18, 0xff335588)
        imgui.dummy(0, 10)
        for row in input_value:
            paint(row)
        imgui.dummy(0, 8)
        return False, input_value
    finally:
        imgui.pop_style_var()


@pytest.mark.parametrize("sides", [(0, 6, 0, 0), (0, 6, 0, 3), (0, -3, 0, -2), 4])
def test_distinct_leading_edge_moves_first_control_and_panel(sides):
    view = gui(height=None)(inset_feed)

    def app():
        with style(margin=[0, 0, sides], hierarchy=True):
            return view(ROWS, width=190, name="inset")

    host = Host(app)
    try:
        assert not host.cache.executor.end_frame()
        settle(host)
        node, capture = scope_of(host, inset_feed)
        top, bottom = (sides, sides) if isinstance(sides, int) else (sides[1], sides[3])
        stride = 48 + top + bottom
        assert [card[1] for card in fills(capture, 0xff554433)] == [
            10 + top + i * stride for i in range(3)]
        assert host.cache.graph.rect(node)[3] == 18 + 3 * stride
        panel, = fills(capture, 0xff335588)
        assert panel[3] == 18 + 3 * stride
    finally:
        host.close()


@pytest.mark.parametrize("margin", [6, [0, 6], [0, 0, (0, 4, 0, 12)]])
def test_first_measurement_matches_warm_frame_even_on_reorder(margin):
    view = gui(height=None)(feed)
    # The cards sit at the third stop. Its last entry holds there.
    sides = margin[-1] if isinstance(margin, list) else margin
    top, bottom = (sides, sides) if isinstance(sides, int) else (sides[1], sides[3])

    def app(rows):
        with style(margin=margin):
            view(rows, name="rows", width=190)

    host = Host(app, rows=ROWS)
    try:
        node, capture = scope_of(host, feed)
        for rows in (ROWS, ROWS[::-1]):
            if rows is not ROWS:
                host.frame(rows=rows)
            first = host.cache.graph.rect(node)[3]
            cards = [card[1] for card in fills(capture, 0xff554433)]
            assert [b - a for a, b in pairwise(cards)] == [48 + top + bottom] * 2
            assert not host.cache.executor.end_frame()
            host.cache.invalidate(feed)
            settle(host)
            assert host.cache.graph.rect(node)[3] == first
            assert [card[1] for card in fills(capture, 0xff554433)] == cards
    finally:
        host.close()


_GAP = 8


@pytest.mark.parametrize("first,second", [(8, 0), (0, 8)])
def test_global_gap_guard_rechecks_the_same_rows(monkeypatch, first, second):
    def guarded(input_value: tuple):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
        try:
            draw = imgui.get_window_draw_list()
            for row in input_value:
                h = row["height"] or 40
                x, y = imgui.get_cursor_screen_pos()
                imgui.invisible_button(row["name"], 160, h)
                draw.add_rect_filled(x, y, x + 160, y + h, 0xff334455)
                draw.add_text(x + 8, y + 4, 0xffffffff, row["name"])
                if _GAP:
                    imgui.dummy(0, _GAP)
            imgui.dummy(0, 8)
        finally:
            imgui.pop_style_var()
        return False, input_value

    view = gui(height=None)(guarded)
    rows = tuple({"name": name, "height": h} for name, h in zip("abcd", (0, 30, None, 50)))

    def app():
        with style(margin=[0, (0, 0, 0, 6)]):
            view(rows, width=190)

    monkeypatch.setitem(globals(), "_GAP", first)
    host = Host(app)
    try:
        node, _ = scope_of(host, guarded)
        assert host.cache.graph.rect(node)[3] == 192 + 4 * first
        monkeypatch.setitem(globals(), "_GAP", second)
        host.cache.invalidate(guarded)
        host.frame()
        assert host.cache.graph.rect(node)[3] == 192 + 4 * second
        host.cache.invalidate(guarded)
        host.frame()
        assert host.cache.graph.rect(node)[3] == 192 + 4 * second
    finally:
        host.close()


def test_measurements_do_not_escape_into_app_state():
    @style(margin=[0, (0, 0, 0, 4)])
    @gui(height=None)
    def measured(input_value: tuple):
        total = sum(extent(row) for row in input_value)
        for row in input_value:
            paint(row)
        return True, (total, imgui.get_cursor_screen_pos())

    host = Host(lambda: measured(ROWS, name="measured", width=190))
    try:
        total, cursor = host.result[1]
        assert float(total) == 144 and float(cursor.y) >= 144
        assert isinstance(total, (int, float)) and isinstance(cursor.y, (int, float))
    finally:
        host.close()


def test_first_run_returns_the_same_measured_values_as_direct_placement():
    @style(margin=[0, 0, (0, 0, 0, 12)])
    @gui(height=None)
    def measured(input_value: tuple):
        total = sum(extent(row) for row in input_value)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 180, total+10, 0xff334455)
        for row in input_value:
            paint(row)
        return True, (total, imgui.get_cursor_screen_pos())

    host = Host(lambda: measured(ROWS, name="measured", width=190))
    try:
        first = host.result
        node, _ = scope_of(host, measured.__gui_definition__[0])
        assert first[1][0] == 180
        host.cache.graph.invalidate_node(node)
        host.frame()
        assert host.result[1] == first[1]
    finally:
        host.close()


def test_inline_row_loop_and_no_work_on_idle_frames():
    @style(margin=[0, (0, 0, 0, 6)])
    @gui(height=None)
    def inline(input_value: tuple):
        draw = imgui.get_window_draw_list()
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            imgui.invisible_button(row[0], 140, 40)
            draw.add_rect_filled(x, y, x+140, y+40, 0xff335588)
            draw.add_text(x+5, y+5, 0xffffffff, row[1])
            imgui.dummy(0, spacing())

    host = Host(lambda: inline(ROWS, width=190))
    try:
        assert not host.cache.executor.end_frame()
        settle(host)
        _, capture = scope_of(host, inline.__gui_definition__[0])
        # Each row is a 40 px button and an 8 px dummy, two item gaps and its 6 px bottom margin.
        gap = imgui.get_style().item_spacing.y
        tops = [fill[1] for fill in fills(capture, 0xff335588)]
        assert [b - a for a, b in pairwise(tops)] == [48 + 2 * gap + 6] * 2
        start = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == start
    finally:
        host.close()


def chip(row):
    x, y = imgui.get_cursor_screen_pos()
    imgui.invisible_button(row[0], 40, 30)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x+40, y+30, 0xff335588)
    draw.add_text(x+4, y+4, 0xffffffff, row[0])
    imgui.same_line(spacing=spacing())


def test_unsupported_arithmetic_stays_on_the_original_body():
    @style(margin=[0, (0, 0, 0, 3)])
    @gui(height=None)
    def split(input_value: tuple, width=0.):
        half = width // 2
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            imgui.get_window_draw_list().add_rect_filled(x, y, x + half, y + 40, 0xff334455)
            imgui.dummy(half, 40 + spacing())
        return True, half

    host = Host(lambda: split(ROWS, width=190))
    try:
        assert host.result == (True, 95)
        assert not host.cache.graph.windows()
    finally:
        host.close()


def test_numeric_loop_bounds_remain_integers():
    @style(margin=[0, (0, 0, 0, 4)])
    @gui(height=None)
    def grid(input_value: tuple):
        draw = imgui.get_window_draw_list()
        count = len(input_value)
        for i in range(count):
            x, y = imgui.get_cursor_screen_pos()
            draw.add_rect_filled(x, y, x + 40 * count, y + 40, 0xff334455)
            draw.add_text(x + 6, y + 6, 0xffffffff, input_value[i][1])
            imgui.dummy(120, 48)
        return True, count

    host = Host(lambda: grid(ROWS, width=190))
    try:
        assert host.result == (True, 3)
        assert not host.cache.graph.windows()
    finally:
        host.close()


@pytest.mark.parametrize("margin", [6, [6, 6], [0, 6]])
def test_direct_and_indexed_rows_have_the_same_margin_at_every_depth(margin):
    @gui(height=None)
    def direct(input_value: tuple):
        draw = imgui.get_window_draw_list()
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            draw.add_rect_filled(x, y, x + 120, y + 40, 0xff334455)
            draw.add_text(x + 6, y + 6, 0xffffffff, row[1])
            imgui.dummy(120, 48)
        return False, input_value

    @gui(height=None)
    def indexed(input_value: tuple):
        draw = imgui.get_window_draw_list()
        count = len(input_value)
        for i in range(count):
            x, y = imgui.get_cursor_screen_pos()
            draw.add_rect_filled(x, y, x + 120, y + 40, 0xff334455)
            draw.add_text(x + 6, y + 6, 0xffffffff, input_value[i][1])
            imgui.dummy(120, 48)
        return False, input_value

    def app(rows):
        with style(margin=margin):
            direct(rows, name="direct", width=190)
            indexed(rows, name="indexed", width=190)

    host = Host(app, rows=ROWS)
    try:
        # Every stop from the rows on is 6 on each side: 12 more than the native stride.
        stride = 48 + imgui.get_style().item_spacing.y + 12
        for rows in (ROWS, ROWS[::-1]):
            if rows is not ROWS:
                host.frame(rows=rows)
            scopes = [scope_of(host, v.__gui_definition__[0]) for v in (direct, indexed)]
            assert len({host.cache.graph.rect(node)[3] for node, _ in scopes}) == 1
            for _, capture in scopes:
                tops = [fill[1] for fill in fills(capture, 0xff334455)]
                assert [b - a for a, b in pairwise(tops)] == [stride] * 2
            assert not host.cache.later
            settle(host)
    finally:
        host.close()


def test_index_only_loop_does_not_need_a_second_frame():
    @style(margin=[0, (0, 0, 0, 4)])
    @gui(height=None)
    def fixed(input_value: tuple):
        draw = imgui.get_window_draw_list()
        count = len(input_value)
        for i in range(count):
            x, y = imgui.get_cursor_screen_pos()
            draw.add_rect_filled(x, y, x + 120, y + 40, 0xff334455)
            draw.add_text(x + 6, y + 6, 0xffffffff, "Item")
            imgui.dummy(120, 48)
        return False, input_value

    host = Host(lambda: fixed(ROWS, width=190))
    try:
        _, capture = scope_of(host, fixed.__gui_definition__[0])
        starts = [i * (48 + imgui.get_style().item_spacing.y + 4) for i in range(3)]
        assert host.result == (False, ROWS)
        assert not host.cache.later
        assert [fill[1] for fill in fills(capture, 0xff334455)] == starts
        settle(host)
        assert [fill[1] for fill in fills(capture, 0xff334455)] == starts
        assert not host.cache.graph.windows()
    finally:
        host.close()


@pytest.fixture
def literal_rows(top):
    @style(margin=[0, (0, top, 0, 7)])
    @gui(height=None)
    def simple(input_value: tuple):
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            draw = imgui.get_window_draw_list()
            draw.add_rect_filled(x, y, x + 120, y + 40, 0xff443322)
            draw.add_text(x + 6, y + 6, 0xffffffff, row[1])
            imgui.dummy(120, 48)
    return simple


@pytest.mark.parametrize("top", [0, 6])
def test_ordinary_style_moves_literal_advance_without_ast(monkeypatch, top, literal_rows):
    import ast
    simple = literal_rows

    calls = []
    original = ast.parse

    def observed(*args, **kwargs):
        if "def simple(" in str(args[0]):
            calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(ast, "parse", observed)
    host = Host(lambda: simple(ROWS, name="simple", width=190))
    try:
        node, capture = scope_of(host, simple.__gui_definition__[0])
        assert not calls
        # Each 48 px advance grows by the row's top and bottom margin, after one item gap.
        starts = [top + i * (48 + imgui.get_style().item_spacing.y + top + 7) for i in range(3)]
        assert [fill[1] for fill in fills(capture, 0xff443322)] == starts
        height = host.cache.graph.rect(node)[3]
        assert not host.cache.later
        for _ in range(2):
            host.cache.graph.invalidate_node(node)
            host.frame()
            assert host.cache.graph.rect(node)[3] == height
            assert [fill[1] for fill in fills(capture, 0xff443322)] == starts
        assert not calls
    finally:
        host.close()


@pytest.mark.style_internal
@pytest.mark.parametrize("top", [0, 6])
def test_literal_advance_is_recorded_as_a_dummy_height_change(literal_rows, top):
    simple = literal_rows

    host = Host(lambda: simple(ROWS, name="simple", width=190))
    try:
        _, scope = scope_of(host, simple.__gui_definition__[0])
        assert scope.layout.applied.changes == {"dummy.height": ((top, 7),)*3}
    finally:
        host.close()


@pytest.fixture
def inline_stack(margin):
    @gui(height=None)
    def stack(input_value: tuple):
        draw = imgui.get_window_draw_list()
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            draw.add_rect_filled(x, y, x+120, y+40, 0xff334455)
            draw.add_text(x+8, y+8, 0xffffffff, row[1])
            imgui.dummy(120, 48)
        return False, input_value

    def app(rows):
        with style(margin=[0, margin]):
            return stack(rows, name="cards", width=190)

    host = Host(app, rows=ROWS)
    try:
        yield host, stack
    finally:
        host.close()


@pytest.mark.parametrize("margin", [(6, 0, 0, 0), (0, 0, 6, 0), 6])
def test_inline_vertical_flow_is_stable_at_first_paint_and_reorder(inline_stack, margin):
    host, stack = inline_stack
    node, capture = scope_of(host, stack.__gui_definition__[0])
    # Side insets leave the vertical flow alone. Margin 6 adds its top and bottom to each row.
    lead = 6 if margin == 6 else 0
    starts = [lead + i * (48 + imgui.get_style().item_spacing.y + 2 * lead) for i in range(3)]
    for rows in (ROWS, ROWS[::-1]):
        if rows is not ROWS:
            host.frame(rows=rows)
        assert not host.cache.later
        assert [fill[1] for fill in fills(capture, 0xff334455)] == starts
        first = host.cache.graph.rect(node)
        settle(host)
        assert host.cache.graph.rect(node) == first
        assert [fill[1] for fill in fills(capture, 0xff334455)] == starts


@pytest.mark.style_internal
@pytest.mark.parametrize("margin", [(6, 0, 0, 0), (0, 0, 6, 0), 6])
def test_side_insets_keep_native_placement(inline_stack, margin):
    host, stack = inline_stack
    _, scope = scope_of(host, stack.__gui_definition__[0])
    for rows in (ROWS, ROWS[::-1]):
        if rows is not ROWS:
            host.frame(rows=rows)
        assert bool(scope.layout.applied) == (margin == 6)


def test_cursor_pair_and_literal_horizontal_spacing():
    @style(margin=[0, (0, 0, 0, 6)])
    @gui(height=None)
    def stack(input_value: tuple):
        draw = imgui.get_window_draw_list()
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            draw.add_rect_filled(x, y, x+120, y+40, 0xff334455)
            draw.add_text(x+8, y+8, 0xffffffff, row[1])
            imgui.set_cursor_screen_pos((x, y+48))

    @style(margin=[0, (0, 0, 7, 0)])
    @gui(height=60)
    def strip(input_value: tuple):
        draw = imgui.get_window_draw_list()
        for row in input_value:
            x, y = imgui.get_cursor_screen_pos()
            imgui.invisible_button(row[0], 40, 30)
            draw.add_rect_filled(x, y, x+40, y+30, 0xff335588)
            draw.add_text(x+4, y+4, 0xffffffff, row[0])
            imgui.same_line(spacing=8)

    def app():
        stack(ROWS, width=200, name="cards")
        strip(ROWS, width=220, name="strip")

    host = Host(app)
    try:
        for view, axis, step, color in ((stack, 1, 54, 0xff334455), (strip, 0, 55, 0xff335588)):
            node, capture = scope_of(host, view.__gui_definition__[0])
            for _ in range(2):
                assert [fill[axis] for fill in fills(capture, color)] == [0, step, 2*step]
                host.cache.graph.invalidate_node(node)
                host.frame()
    finally:
        host.close()


def test_literal_measurement_pass_grows_wrapping_panel():
    @style(margin=[0, 0, (0, 0, 0, 7)])
    @gui(height=None)
    def simple(input_value: tuple):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
        try:
            total = sum(48 for row in input_value)
            draw = imgui.get_window_draw_list()
            draw.add_rect_filled(0, 0, 180, total+8, 0xff335588)
            for row in input_value:
                x, y = imgui.get_cursor_screen_pos()
                draw.add_rect_filled(x, y, x + 120, y + 40, 0xff443322)
                draw.add_text(x + 6, y + 6, 0xffffffff, row[1])
                imgui.dummy(120, 48)
            imgui.dummy(0, 8)
        finally:
            imgui.pop_style_var()

    host = Host(lambda: simple(ROWS, name="simple", width=190))
    try:
        node, capture = scope_of(host, simple.__gui_definition__[0])
        for _ in range(2):
            panel, = fills(capture, 0xff335588)
            assert panel[3] == host.cache.graph.rect(node)[3] == 173
            assert [card[1] for card in fills(capture, 0xff443322)] == [0, 55, 110]
            host.cache.graph.invalidate_node(node)
            host.frame()
    finally:
        host.close()


def test_horizontal_stops_and_nested_style():
    @gui(height=60)
    def strip(input_value: tuple):
        for row in input_value:
            chip(row)
        return False, input_value

    @gui
    def parent(input_value: tuple):
        with style(margin=[0, (0, 0, 7, 0)]):
            strip(input_value, width=220)

    host = Host(lambda: parent(ROWS, width=260, height=100))
    try:
        assert not host.cache.executor.end_frame()
        settle(host)
        _, capture = scope_of(host, strip.__gui_definition__[0])
        assert [box[0] for box in fills(capture, 0xff335588)] == [0, 55, 110]
    finally:
        host.close()
