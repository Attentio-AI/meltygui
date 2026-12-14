"""The public margin path, including actual ImGui hit positions and wrapped extent."""
import pytest
from editor_host import Host

from meltygui import gui, imgui, style
from meltygui.core.styling import relative_style

ROWS = (("a", "First"), ("b", "Second"), ("c", "Third"))


@pytest.fixture(autouse=True)
def styles():
    saved = relative_style.STYLES.copy()
    relative_style.STYLES["test:sheet"] = dict(relative_style.NOTHING)
    try:
        yield
    finally:
        relative_style.STYLES.clear()
        relative_style.STYLES.update(saved)
        relative_style.EDITS[0] += 1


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


def test_relative_style_owns_the_whole_flow_and_reuses_the_recording():
    view = gui(height=None)(feed)

    def app(delta, rows):
        with style(margin=[0, 0, (0, 0, 0, delta)]):
            return view(rows, name="rows", width=190)

    host = Host(app, rows=ROWS, delta=12)
    try:
        assert not host.cache.executor.end_frame()  # Host draws once at construction.
        settle(host)
        node, scope = scope_of(host, feed)
        assert host.cache.graph.rect(node)[3] == 8 + 3 * (48 + 12)
        first = scope.layout.probe
        assert first is not None and scope.layout.applied
        assert scope.layout.applied.records[-1].values[-1] == 188
        for delta in (4, -5, 0, 13):
            settle(host, delta=delta)
            assert host.cache.graph.rect(node)[3] == 8 + 3 * (48 + delta)
            assert scope.layout.probe is first
        settle(host, rows=ROWS[::-1])
        assert scope.layout.probe is not first
        assert host.cache.graph.rect(node)[3] == 191
        settle(host, rows=())
        assert host.cache.graph.rect(node)[3] == 8
    finally:
        host.close()


def test_box_rule_uses_real_hits_and_skips_the_view():
    def gap(kind, depth):
        return (0, 0, 0, 16 if depth else 0) if kind == "box" else None

    view = style(margin=gap)(gui(height=None)(feed))
    host = Host(lambda: view(ROWS, name="rows", width=190, top=0, left=0))
    try:
        assert not host.cache.executor.end_frame()  # Host draws once at construction.
        settle(host)
        node, scope = scope_of(host, feed)
        assert scope.layout.applied is not None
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
        node, scope = scope_of(host, feed)
        top, bottom = (sides, sides) if isinstance(sides, int) else (sides[1], sides[3])
        # First card is flush with the panel's top. That side already belongs to the panel.
        starts = [0, 48 + bottom + top, 96 + 2 * (bottom + top)]
        placed = scope.layout.applied
        assert placed is not None
        assert [r.values[1] for r in placed.records if r.kind == "invisible"] == starts
        assert host.cache.graph.rect(node)[3] == starts[-1] + 48 + bottom + 8
        assert placed.records[0].values[3] == host.cache.graph.rect(node)[3]
    finally:
        host.close()


def test_native_fallback_for_unsupported_controls_and_no_accidental_double_call():
    runs = []

    @gui(height=None)
    def ordinary(input_value: tuple):
        runs.append(len(input_value))
        imgui.dummy(60, 20)
        imgui.dummy(60, 20)
        return False, input_value

    def app():
        with style(margin=(0, 0, 0, 5)):
            ordinary(ROWS, name="ordinary", width=180)

    host = Host(app)
    try:
        assert not host.cache.executor.end_frame()
        settle(host)
        _, scope = scope_of(host, ordinary.__gui_definition__[0])
        assert not scope.layout.applied
        assert runs == [3]
    finally:
        host.close()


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


@pytest.mark.parametrize("sides", [(0, 6, 0, 3), (0, -3, 0, -2), 4])
def test_distinct_leading_edge_moves_first_control_and_panel(sides):
    view = gui(height=None)(inset_feed)

    def app():
        with style(margin=[0, 0, sides], hierarchy=True):
            return view(ROWS, width=190, name="inset")

    host = Host(app)
    try:
        assert not host.cache.executor.end_frame()
        settle(host)
        node, scope = scope_of(host, inset_feed)
        top, bottom = (sides, sides) if isinstance(sides, int) else (sides[1], sides[3])
        placed = scope.layout.applied
        assert placed
        stride = 48 + top + bottom
        assert [r.values[1] for r in placed.records if r.kind == "invisible"] == [
            10 + top + i * stride for i in range(3)]
        assert host.cache.graph.rect(node)[3] == 18 + 3 * stride
        panel = next(r for r in placed.records if r.kind == "fill")
        assert panel.values[3] == 18 + 3 * stride
    finally:
        host.close()


@pytest.mark.parametrize("margin", [6, [0, 6], [0, 0, (0, 4, 0, 12)]])
def test_first_measurement_matches_warm_frame_even_on_reorder(margin):
    view = gui(height=None)(feed)

    def app(rows):
        with style(margin=margin):
            view(rows, name="rows", width=190)

    host = Host(app, rows=ROWS)
    try:
        node, scope = scope_of(host, feed)
        for rows in (ROWS, ROWS[::-1]):
            if rows is not ROWS:
                host.frame(rows=rows)
            first = host.cache.graph.rect(node)[3]
            assert scope.layout.applied is not None
            assert not host.cache.executor.end_frame()
            host.cache.invalidate(feed)
            settle(host)
            assert host.cache.graph.rect(node)[3] == first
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
        node, scope = scope_of(host, measured.__gui_definition__[0])
        assert scope.layout.applied
        assert first[1][0] == 180
        assert first[1][1].y == scope.layout.applied.records[-1].values[1]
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
        _, scope = scope_of(host, inline.__gui_definition__[0])
        assert scope.layout.applied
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
        _, scope = scope_of(host, strip.__gui_definition__[0])
        placed = scope.layout.applied
        assert placed
        assert [r.values[0] for r in placed.records if r.kind == "invisible"] == [0, 55, 110]
    finally:
        host.close()
