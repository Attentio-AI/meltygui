"""Whole submissions must agree with a single joint replay on both axes."""
import pytest
import test_layout_inverse
from editor_host import Host
from meltygui_imgui.layout import Recorder
from test_layout_styles import fills, scope_of, solved, styles  # noqa: F401

from meltygui import gui, imgui, style
from meltygui.core.styling.layout_basis import prepare


def boxes(records, kind="fill"):
    return [r.values for r in records if r.kind == kind]


def verify(frame, plan, move, *args):
    def place():
        with Recorder() as actual:
            plan.place(move, *args)
        return actual.records

    for after, expected in zip(frame(place), move.records, strict=True):
        assert (after.kind, after.scope) == (expected.kind, expected.scope)
        assert after.values == pytest.approx(expected.values, abs=.001)


def cell(key, x, y, w, h):
    imgui.set_cursor_screen_pos((x, y))
    imgui.invisible_button(key, w, h)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x+w, y+h, 0xff447799)
    draw.add_text(x+5, y+4, 0xffffffff, key)

def tile(row):
    x, y = imgui.get_cursor_screen_pos()
    w = row["w"]
    h = row["h"] + w / 2
    imgui.invisible_button(row["id"], w, h)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x+w, y+h, 0xff776644)
    draw.add_text(x+w/2, y+h/2, 0xffffffff, row["id"])
    imgui.dummy(0, row["pad"])


def length(row):
    return 40 + row["gap"]


def anchored(rows, anchor, scale):
    height = sum(length(row) for row in rows)
    top = 180 - height * anchor
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, top, 220, top + height * scale + 90, 0xff224466)
    imgui.set_cursor_screen_pos((8, top+8))
    for row in rows:
        x, y = imgui.get_cursor_screen_pos()
        draw.add_rect_filled(x, y, x+140, y+40, 0xff886655)
        imgui.dummy(140, length(row))


def partition(input_value: tuple, width=0., fraction=.5, minimum=0.):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, width, 88, 0xff123456)
    fixed = 40
    room = width - fixed - sum(row["gap"] for row in input_value)
    first = max(minimum, room * fraction)
    x = 0
    picked = False
    for i, row in enumerate(input_value):
        w = first if i == 0 else fixed if i == 1 else room - first
        imgui.set_cursor_screen_pos((x, 8))
        if imgui.invisible_button(row["id"], w, 72):
            picked = True
        draw.add_rect_filled(x, 8, x+w, 80, 0xff664455)
        draw.add_text(x+w/2, 20, 0xffffffff, row["id"])
        x += w + row["gap"]
    return picked, input_value


def columns():
    return tuple({"id": name, "gap": gap} for name, gap in zip("abc", (10, 10, 0)))


@pytest.mark.style_internal
class TestInverse:
    @pytest.fixture
    def frame(self):
        yield from test_layout_inverse.frame.__wrapped__()

    @pytest.mark.parametrize("anchor", [0., .25, .5, 1.])
    def test_shared_dimensions_across_perpendicular_siblings(self, frame, anchor):
        def aligned(model, bias):
            width = 80 + model["extra"]
            height = 36 + model["rise"]
            x = (200 - width) * bias
            y = (120 - height) * (1 - bias)
            cell("Primary", x, y, width, height)
            cell("Side", x + width + 8, y, 60, height)
            cell("Caption", x, y + height + 4, width, 22)

        plan = prepare(aligned, visual=True)
        model = {"extra": 20, "rise": 4}
        probe = frame(lambda: plan(model, anchor))
        for dx, dy in ((8, 0), (0, 4), (8, 4), (-4, -2)):
            move = probe.solve(1, width=dx, height=dy)
            assert move
            x = (100-dx)*anchor
            y = (80-dy)*(1-anchor)
            r, b = x+100+dx, y+40+dy
            assert boxes(move.records) == boxes(move.records, "invisible") == [
                (x, y, r, b), (r+8, y, r+68, b), (x, b+4, r, b+26)]
            verify(frame, plan, move, model, anchor)
        assert model == {"extra": 20, "rise": 4}

    @pytest.mark.parametrize("share", [.25, .5, .75])
    def test_fixed_local_span_and_shared_footer(self, frame, share):
        def panes(model, fraction):
            span = 320
            free = span - 48 - model["space"]
            first = free * fraction
            next_x = first + model["space"]
            cell("First", 0, 0, first, 50)
            cell("Fixed", next_x, 0, 40, 50)
            cell("Last", next_x + 48, 0, free - first, 50)
            cell("Full", 0, 50 + model["below"], span, 28)

        plan = prepare(panes, visual=True)
        model = {"space": 12, "below": 6}
        probe = frame(lambda: plan(model, share))
        for dx, dy in ((16, 0), (0, 8), (16, 8), (-4, -3)):
            move = probe.solve(1, right=dx, bottom=dy)
            assert move
            first = (260 - dx) * share
            middle = first + 12 + dx
            assert boxes(move.records) == boxes(move.records, "invisible") == [
                (0, 0, first, 50), (middle, 0, middle+40, 50), (middle+48, 0, 320, 50),
                (0, 56+dy, 320, 84+dy)]
            verify(frame, plan, move, model, share)
        assert model == {"space": 12, "below": 6}

    def test_coupled_size_and_gap(self, frame):
        def stack(rows):
            for row in rows:
                tile(row)

        rows = [{"id": name, "w": 60., "h": 10., "pad": 8.} for name in "ab"]
        plan = prepare(stack, visual=True)
        probe = frame(lambda: plan(rows))
        target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "text")
        move = probe.solve(target, width=12, height=4, bottom=3)
        assert move
        assert move.changes == pytest.approx({'row["w"]': 12, 'row["h"]': -2, 'row["pad"]': 3})
        assert boxes(move.records) == boxes(move.records, "invisible") == [(0, 0, 72, 44), (0, 55, 60, 95)]
        assert boxes(move.records, "text")[0][:2] == (36, 22)
        verify(frame, plan, move, rows)


    @pytest.mark.parametrize("anchor,scale", [(.5, 1.), (1., 1.), (.25, .5), (0., 1.25)])
    def test_measured_anchor_and_growth(self, frame, anchor, scale):
        rows = [{"gap": 8} for _ in range(3)]
        plan = prepare(anchored, visual=True)
        probe = frame(lambda: plan(rows, anchor, scale))
        target = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][2]
        move = probe.solve(target, bottom=12)
        assert move
        before = boxes(probe.tape.records)
        panel, *faces = boxes(move.records)
        assert panel[1] == pytest.approx(before[0][1] - anchor*12)
        assert panel[3] == pytest.approx(before[0][3] + (scale-anchor)*12)
        assert [r[1] for r in faces] == pytest.approx([188-156*anchor+i for i in (0, 48, 108)])
        verify(frame, plan, move, rows, anchor, scale)


    @pytest.mark.parametrize("fraction,minimum,expected", [(.5, 0, 110), (.25, 0, 55), (.25, 58, 58)])
    def test_share_a_single_gap_and_reallocate_at_clamp(self, frame, fraction, minimum, expected):
        rows = columns()
        args = rows, 300., fraction, minimum
        plan = prepare(partition, visual=True)
        probe = frame(lambda: plan(*args))
        target = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
        assert "width" in probe.inputs
        move = probe.solve(target, right=20)
        assert move
        panel, *faces = boxes(move.records)
        assert panel == (0, 0, 300, 88)
        assert faces == boxes(move.records, "invisible") == [
            (0, 8, expected, 80), (expected+30, 8, expected+70, 80), (expected+80, 8, 300, 80)]
        assert [x for x, *_ in boxes(move.records, "text")] == pytest.approx([(x+r)/2 for x, _, r, _ in faces])
        assert rows == columns()
        verify(frame, plan, move, *args)
        assert probe.solve(target, right=245) is None

    def test_reopen_the_clamped_share_at_a_tie(self, frame):
        rows = columns()
        args = rows, 300., .25, 60.
        plan = prepare(partition, visual=True)
        probe = frame(lambda: plan(*args))
        first = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
        for change, widths in ((8, (60, 40, 172)), (-8, (62, 40, 186))):
            move = probe.solve(first, right=change)
            assert move
            assert tuple(r-x for x, _, r, _ in boxes(move.records)[1:]) == widths
            verify(frame, plan, move, *args)

    @pytest.mark.parametrize("anchor,scale", [(0., .5), (.5, 1.), (1., 1.)])
    def test_independent_summary_keeps_signed_edge_gains(self, frame, anchor, scale):
        rows = ("a", "b", "c")
        plan = prepare(summary, visual=True)
        probe = frame(lambda: plan(rows, anchor, scale))
        first = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
        move = probe.solve(first, bottom=8)
        assert move
        panel, *cards = boxes(move.records)
        top = 180-152*anchor
        assert panel == (0, top, 220, top+152*scale+90)
        assert [r[1] for r in cards] == [top+8, top+64, top+112]
        verify(frame, plan, move, rows, anchor, scale)

    def test_implicit_budget_is_measured_before_an_unrelated_fixed_extent(self, frame):
        plan = prepare(available, visual=True)
        rows = ("first", "middle", "last")
        probe = frame(lambda: plan(rows))
        target = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
        assert "available.y" in probe.inputs
        assert boxes(probe.tape.forward(**{"available.y": 1}))[1:] == [
            (0, 0, 0, .5), (0, .5, 0, .5), (0, .5, 0, 1)]
        move = probe.solve(target, bottom=20)
        assert move
        panel, first, middle, last = boxes(move.records)
        assert panel == (0, 0, 180, 480)
        assert (first[3], middle[1], middle[3], last[1], last[3]) == (200, 230, 270, 280, 480)
        verify(frame, plan, move, rows)

    def test_all_four_goals_and_a_joint_guard_after_the_last_draw(self, frame):
        events = []

        def layout(rows):
            draw = imgui.get_window_draw_list()
            for item in rows:
                w = item["w"]
                h = item["h"]
                x = w + item["space_x"]
                y = h + item["space_y"]
                draw.add_rect_filled(0, 0, w, h, 0xff667788)
                draw.add_rect_filled(x, 0, x+40, 30, 0xff337788)
                draw.add_rect_filled(0, y, 50, y+30, 0xff773355)
                if x+y > 160:
                    events.append("crossed")

        rows = [{"w": 70, "h": 40, "space_x": 10, "space_y": 8}]
        plan = prepare(layout, visual=True)
        probe = frame(lambda: plan(rows))
        move = probe.solve(0, width=6, height=4, right=12, bottom=8)
        assert move
        assert boxes(move.records) == [(0, 0, 76, 44), (98, 0, 138, 30), (0, 60, 50, 90)]
        verify(frame, plan, move, rows)
        assert probe.solve(0, width=6, height=4, right=12, bottom=12) is None
        assert not events

    def test_stroke_cannot_detach_from_a_resized_face(self, frame):
        def outlined(rows):
            draw = imgui.get_window_draw_list()
            for item in rows:
                draw.add_rect_filled(0, 0, item["w"], item["h"], 0xff667788)
                draw.add_rect(0, 0, 80, 44, 0xffeeeeee)
                imgui.dummy(item["w"], item["h"])

        plan = prepare(outlined, visual=True)
        rows = [{"w": 80, "h": 44}]
        probe = frame(lambda: plan(rows))
        move = probe.solve(0, width=8, height=6)
        assert move
        assert boxes(move.records) == boxes(move.records, "outline") == [(0, 0, 88, 50)]
        verify(frame, plan, move, rows)

    def test_unobservable_right_gap_cannot_be_discarded_in_a_joint_solve(self, frame):
        def single(rows):
            for row in rows:
                tile(row)

        plan = prepare(single, visual=True)
        rows = [{"id": "single", "w": 60., "h": 10., "pad": 8.}]
        probe = frame(lambda: plan(rows))
        target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "fill")
        assert probe.solve(target, right=8, width=4, height=4) is None


def summary(input_value: tuple, anchor=0., scale=1.):
    total = sum(48 for row in input_value)
    top = 180 - total*anchor
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, top, 220, top+total*scale+90, 0xff335577)
    imgui.set_cursor_screen_pos((0, top+8))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
    for row in input_value:
        x, y = imgui.get_cursor_screen_pos()
        draw.add_rect_filled(x, y, x+160, y+40, 0xff224466)
        draw.add_text(x+4, y+8, 0xffffffff, row)
        imgui.dummy(160, 48)
    imgui.pop_style_var()


@pytest.mark.parametrize("anchor,scale", [(0., .5), (.5, 1.), (1., 1.)])
def test_solved_independent_summary(anchor, scale):
    view = gui(height=500)(solved(summary))

    def app():
        with style(margin=[0, 0, (0, 0, 0, 8)]):
            view(("a", "b", "c"), width=240, anchor=anchor, scale=scale)

    host = Host(app)
    try:
        _, capture = scope_of(host, view.__gui_definition__[0])
        top = 180-168*anchor
        assert fills(capture, 0xff335577) == [(0, top, 220, top+168*scale+90)]
        assert [r[1] for r in fills(capture, 0xff224466)] == [top+8, top+64, top+120]
    finally:
        host.close()

def available(input_value: tuple):
    height = imgui.get_content_region_available().y
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0, 0, 180, height, 0xff335577)
    each = (height - 60) / 2
    y = 0
    for n, row in enumerate(input_value):
        h = 40 if n == 1 else each
        imgui.set_cursor_screen_pos((8, y))
        imgui.invisible_button(row, 160, h)
        draw.add_rect_filled(8, y, 168, y+h, 0xff224466)
        draw.add_text(20, y+h/2, 0xffffffff, row)
        y += h + 10


def test_solved_margin_and_available_height():
    view = gui(solved(available))

    def app(height):
        with style(margin=[0, 0, (0, 0, 0, 10)]):
            view(("first", "middle", "last"), width=180, height=height)

    host = Host(app, height=480)
    try:
        node, capture = scope_of(host, view.__gui_definition__[0])
        for _ in range(2):
            assert fills(capture, 0xff335577) == [(0, 0, 180, 480)]
            first, middle, last = fills(capture, 0xff224466)
            assert (first[3], middle[1], middle[3], last[1], last[3]) == (200, 220, 260, 280, 480)
            host.cache.graph.invalidate_node(node)
            host.frame()
        host.frame(height=460)
        assert fills(capture, 0xff224466)[-1] == (8, 270, 168, 460)
    finally:
        host.close()

def test_relative_style_consumes_internal_edges_once_and_hits_follow():
    view = gui(height=100)(solved(partition))
    rows = columns()

    def app(delta):
        with style(margin=[0, 0, (0, 0, delta, 0)]):
            return view(rows, name="partition", width=300, left=0, top=0)

    host = Host(app, delta=10)
    try:
        node, capture = scope_of(host, view.__gui_definition__[0])
        for delta in (10, -4, 10):
            if host.arguments["delta"] != delta:
                host.frame(delta=delta)
            for _ in range(2):
                assert fills(capture, 0xff123456) == [(0, 0, 300, 88)]
                assert fills(capture, 0xff664455) == [
                    (0, 8, 120-delta, 80), (130, 8, 170, 80), (180+delta, 8, 300, 80)]
                host.cache.graph.invalidate_node(node)
                host.frame()
            # Hits follow the paint: both gaps miss, 2 px inside each moved edge hits.
            for x, hit in ((125-delta/2, False), (175+delta/2, False), (118-delta, True), (182+delta, True)):
                host.click(x, 34)
                assert host.result[0] == hit
        host.click(116, 34)
        assert not host.result[0]
        host.click(105, 34)
        assert host.result[0]
    finally:
        host.close()


def paired(input_value: tuple, width=0.):
    draw = imgui.get_window_draw_list()
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))
    picked = False
    try:
        x = 0
        for lane in input_value:
            total = sum(length(row) for row in lane["rows"])
            w = lane["width"]
            top = 90 - total / 2
            draw.add_rect_filled(x, top, x+w, top+total+12, 0xff342315)
            imgui.set_cursor_screen_pos((x+4, top+6))
            for row in lane["rows"]:
                y = imgui.get_cursor_screen_pos().y
                imgui.set_cursor_screen_pos((x+4, y))
                if imgui.invisible_button(row["id"], w-8, 40):
                    picked = True
                draw.add_rect_filled(x+4, y, x+w-4, y+40, 0xff668844)
                draw.add_text(x+8, y+5, 0xffffffff, row["id"])
                imgui.dummy(0, row["gap"])
            x += w + lane["gap"]
    finally:
        imgui.pop_style_var()
    return picked, input_value


@pytest.mark.parametrize("lead", [0, 2])
def test_relative_nested_families_in_both_axes(lead):
    view = gui(height=230)(solved(paired))
    data = tuple({"rows": tuple({"id": k, "gap": 8} for k in ids), "width": 100, "gap": 10}
                 for ids in ("ab", "cde"))

    def app(items):
        with style(margin=[0, 0, (0, lead, 12, 6-lead), (0, lead, 0, 6-lead)]):
            return view(items, width=260, left=0, top=0)

    host = Host(app, items=data)
    try:
        node, capture = scope_of(host, view.__gui_definition__[0])
        for items in (data, data[::-1]):
            host.frame(items=items)
            for _ in range(2):
                expected = []
                for i, lane in enumerate(items):
                    x = 122*i
                    n = len(lane["rows"])
                    top = 90-27*n
                    expected.append((x, top, x+100, top+54*n+12))
                    expected.extend((x+4, top+6+lead+54*j, x+96, top+46+lead+54*j) for j in range(n))
                rows = [b for b in expected if b[2]-b[0] == 92]
                assert fills(capture, 0xff342315) == [b for b in expected if b[2]-b[0] == 100]
                assert fills(capture, 0xff668844) == rows
                host.cache.graph.invalidate_node(node)
                host.frame()
            # Hits follow the second lane's paint: the gap below its first row misses, its corner hits.
            first, second = [b for b in rows if b[0] > 100][:2]
            host.click((first[0]+first[2])/2, (first[3]+second[1])/2)
            assert not host.result[0]
            host.click(first[2]-2, first[3]-2)
            assert host.result[0]
    finally:
        host.close()


# `//` is outside the traced arithmetic: True pins this engine's native fallback.
@pytest.mark.parametrize("opaque", [False, pytest.param(True, marks=pytest.mark.style_internal)])
def test_hosted_sequence_preserves_explicit_child_sizes(tmp_path, opaque):
    from meltygui import gui_module

    path = tmp_path / "sequence.py"
    path.write_text("""
import imgui
import glfw
calls = []
windows = []


def positions(span):
    calls.append("called")
    free = span - 40 - 20
    first = max(58, free / 4)
    lengths = (first, 40, free-first)
    boxes, left = [], 0
    for key, w in zip(("a", "b", "c"), lengths):
        boxes.append((key, left, w))
        left += w + 10
    return boxes


def draw():
    for key, x, w in positions(300):
        imgui.set_cursor_pos((x, 0))
        imgui.begin_child(key, w, 80)
        windows.append((x, w, imgui.get_window_width()))
        imgui.end_child()


while True:
    glfw.wait_events()
    imgui.new_frame()
    draw()
""".replace("free / 4", "free // 4" if opaque else "free / 4"))
    guest = gui_module(path, live=False, background=False)
    def app(delta):
        with style(margin=[0, (0, 0, delta, 0)]):
            guest(name="embedded", width=300, height=150)

    host = Host(app, delta=10)
    try:
        module = next(iter(host.cache.bindings.values())).state.app
        assert not module.error, module.error
        ns = module.namespace
        assert ns["calls"] == ["called"]
        # Ordinary styles leave both forms of the caller's arithmetic alone.
        assert ns["windows"] == [(0, 60, 60), (70, 40, 40), (120, 180, 180)]
        assert all(type(v) in (int, float) for w in ns["windows"] for v in w)
        host.frame()
        assert ns["calls"] == ["called"]
    finally:
        host.close()
