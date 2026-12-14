"""Inverse placement compares whole native submissions, including widget bounds."""
import pytest
from conftest import begin_frame, end_frame
from meltygui_imgui.layout import Recorder

from meltygui import imgui
from meltygui.core.styling.layout_basis import prepare


@pytest.fixture(autouse=True)
def frame():
    begin_frame()
    imgui.begin("inverse")
    capture = imgui.DrawCapture("inverse")
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0., 0.))

    def draw(call):
        capture.begin_view(460, 480, 0, 0, b"panel")
        imgui.core._show_hierarchy(capture, True)
        try:
            return call()
        finally:
            capture.end_view(True)

    try:
        yield draw
    finally:
        capture.close()
        imgui.pop_style_var()
        imgui.end()
        end_frame()


def one():
    return 48


def two():
    return 8


def measure(task):
    return (two() + one()) * 1.25


def card(item):
    h = one() * 1.25
    x, y = imgui.get_cursor_screen_pos()
    clicked = imgui.invisible_button(item["uid"], 240, h)
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x + 240, y + h, 0xff668899)
    draw.add_text(x + 8, y + 10, 0xffffffff, item["uid"])
    imgui.dummy(0, 1.25 * two())
    return clicked


def panel(rows):
    height = sum(measure(task) for task in reversed(rows))
    imgui.get_window_draw_list().add_rect_filled(0, 0, 260, height + 12, 0xff443322)
    for row in rows:
        card(row)
    return imgui.get_cursor_screen_pos().y


def actual(frame, plan, result, rows):
    def run():
        with Recorder() as tape:
            position = plan.place(result, rows)
        return position, tape.records

    position, records = frame(run)
    for current, expected in zip(records, result.records, strict=True):
        assert current.kind == expected.kind
        assert current.values == pytest.approx(expected.values, abs=1e-4)
        if current.kind == "invisible":
            assert current.scope == expected.scope
    return position


@pytest.mark.parametrize("index", [0, 1, 2])
@pytest.mark.parametrize(("bottom", "height"), [(15, 0), (-5, 0), (0, 10), (8, 5)])
def test_equal_cards_and_reversed_measurement_pass(frame, index, bottom, height):
    rows = [{"uid": label} for label in "abc"]
    plan = prepare(panel, visual=True)
    probe = frame(lambda: plan(rows))
    text = [i for i, r in enumerate(probe.tape.records) if r.kind == "text"][index]
    result = probe.solve(text, bottom=bottom, height=height)
    assert result is not None
    assert result.changes == pytest.approx({k: v / 1.25 for k, v in (("two", bottom), ("one", height)) if v})
    cards = [r.values for r in result.records if r.kind == "fill"]
    assert cards[0][3] == pytest.approx(222 + bottom + height)
    for i, (_, y, _, end) in enumerate(cards[1:]):
        assert y == pytest.approx(i * 70 + (bottom + height if i > index else 0))
        assert end - y == pytest.approx(60 + (height if i == index else 0))
    assert actual(frame, plan, result, rows) == pytest.approx(210 + bottom + height)


def test_ambiguous_owners_do_not_move_the_wrong_card(frame):
    row = {"uid": "same"}
    plan = prepare(panel, visual=True)
    probe = frame(lambda: plan([row, row]))
    target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "text")
    assert probe.solve(target, bottom=7) is None


def test_missing_spacing_does_not_stretch_card(frame):
    def fixed(rows):
        for row in rows:
            h = one()
            x, y = imgui.get_cursor_screen_pos()
            imgui.dummy(100, h)
            imgui.get_window_draw_list().add_rect_filled(x, y, x + 100, y + h, 0xffffffff)

    plan = prepare(fixed, visual=True)
    probe = frame(lambda: plan([{}, {}]))
    target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "fill")
    assert probe.solve(target, bottom=8) is None


def test_reject_stale_layout_before_drawing_and_accept_fresh_recording(frame):
    rows = [{"uid": "a"}, {"uid": "b"}]
    plan = prepare(panel, visual=True)
    first = frame(lambda: plan(rows))
    target = next(i for i, r in enumerate(first.tape.records) if r.kind == "text")
    result = first.solve(target, bottom=6)
    rows.reverse()
    with pytest.raises(ValueError, match="record"):
        frame(lambda: plan.place(result, rows))
    second = frame(lambda: plan(rows))
    result = second.solve(target, bottom=6)
    assert actual(frame, plan, result, rows) == pytest.approx(146)


def test_empty_submission(frame):
    plan = prepare(panel, visual=True)
    probe = frame(lambda: plan([]))
    assert probe.solve(0, bottom=10) is None


class Metrics:
    spacing = 6


def open_extent(task):
    return (48 + Metrics.spacing) * 1.25 * task["row"]["part"]


def open_card(row):
    x, y = imgui.get_cursor_screen_pos()
    shown = (48 + Metrics.spacing) * 1.25 * row["part"]
    imgui.invisible_button(row["uid"], 240, max(1, shown))
    draw = imgui.get_window_draw_list()
    draw.push_clip_rect(x, y, x + 240, y + shown, True)
    draw.add_rect_filled(x + 5, y, x + 235, y + 60, 0xffffffff)
    draw.pop_clip_rect()


def opening(tasks):
    total = sum(open_extent(task) for task in tasks)
    imgui.get_window_draw_list().add_rect_filled(0, 0, 260, total + 5, 0xff335588)
    for task in tasks:
        open_card(task["row"])
    return imgui.get_cursor_screen_pos().y


@pytest.mark.parametrize("index", [0, 1])
def test_clipped_cards_use_the_allocation_as_the_boundary(frame, index):
    rows = [{"row": {"uid": k, "part": .5 if i == index else 1.}} for i, k in enumerate("ab")]
    plan = prepare(opening, visual=True)
    probe = frame(lambda: plan(rows))
    face = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1+index]
    result = probe.solve(face, bottom=8)
    assert result.changes == pytest.approx({"Metrics.spacing": 12.8})
    assert actual(frame, plan, result, rows) == pytest.approx(109.25)
    assert probe.solve(face, bottom=-34) is None


def test_fixed_background_stays_fixed(frame):
    def fixed(rows):
        imgui.get_window_draw_list().add_rect_filled(0, 0, 300, 330, 0xff443322)
        for item in rows:
            card(item)
        return imgui.get_cursor_screen_pos().y

    rows = [{"uid": key} for key in "ab"]
    plan = prepare(fixed, visual=True)
    probe = frame(lambda: plan(rows))
    index = next(i for i, r in enumerate(probe.tape.records) if r.kind == "text")
    result = probe.solve(index, bottom=12)
    assert result.records[0].values[3] == 330
    assert actual(frame, plan, result, rows) == pytest.approx(152)


def test_horizontal_sibling_margin(frame):
    def tile(item):
        x, y = imgui.get_cursor_screen_pos()
        imgui.invisible_button(item, 48, 40)
        imgui.get_window_draw_list().add_rect_filled(x, y, x + 48, y + 40, 0xffffffff)
        imgui.same_line(spacing=two())

    def line(items):
        for item in items:
            tile(item)
        return imgui.get_cursor_screen_pos().x

    plan = prepare(line, visual=True)
    items = ("red", "blue", "yellow")
    probe = frame(lambda: plan(items))
    target = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
    result = probe.solve(target, right=12)
    assert result.changes == pytest.approx({"two": 12})
    assert actual(frame, plan, result, items) == pytest.approx(180)


def test_two_indistinguishable_measurements_are_not_guessed(frame):
    def a():
        return 5

    def b():
        return 5

    def tile(row):
        x, y = imgui.get_cursor_screen_pos()
        imgui.get_window_draw_list().add_rect_filled(x, y, x + 100, y + 40, 0xffffffff)
        imgui.dummy(100, 40 + a() + b())

    def stack(items):
        for item in items:
            tile(item)

    probe = frame(lambda: prepare(stack, visual=True)(["A", "B"]))
    assert probe.solve(1, bottom=12) is None


def test_repeated_solve_does_not_rescan_rows(frame, monkeypatch):
    rows = [{"uid": label} for label in "abc"]
    plan = prepare(panel, visual=True)
    probe = frame(lambda: plan(rows))
    target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "text")
    assert probe.solve(target, bottom=3).changes == pytest.approx({"two": 2.4})

    def no_sweep(*args, **kwargs):
        raise AssertionError("Repeated the dependency search")

    monkeypatch.setattr(probe.tape, "sweep", no_sweep)
    assert probe.solve(target, bottom=-3).changes == pytest.approx({"two": -2.4})


def test_smaller_hit_rect_and_extra_dummy_still_allow_gap_to_move(frame):
    def draw(rows):
        for row in rows:
            x, y = imgui.get_cursor_screen_pos()
            imgui.invisible_button(row, 100, 20)
            imgui.get_window_draw_list().add_rect_filled(x, y, x + 100, y + 40, 0xffffffff)
            imgui.dummy(0, 20 + two())
        return imgui.get_cursor_screen_pos().y

    items = ["A", "B"]
    plan = prepare(draw, visual=True)
    probe = frame(lambda: plan(items))
    target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "fill")
    result = probe.solve(target, bottom=6)
    assert result and actual(frame, plan, result, items) == 102


def test_implied_text_group_stops_before_the_following_pair(frame):
    def lines(row):
        x, y = imgui.get_cursor_screen_pos()
        draw = imgui.get_window_draw_list()
        draw.add_text(x + 8, y + 6, 0xffffffff, row["uid"])
        draw.add_text(x + 8, y + 25, 0xffffffff, "Secondary")
        imgui.dummy(120, 60 + two())

    def stack(rows):
        total = sum(60 + two() for row in rows)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 260, total, 0xff443322)
        for row in rows:
            lines(row)
        return imgui.get_cursor_screen_pos().y

    rows = [{"uid": uid} for uid in ("First", "Second", "Third")]
    plan = prepare(stack, visual=True)
    probe = frame(lambda: plan(rows))
    labels = [i for i, r in enumerate(probe.tape.records) if r.kind == "text"]
    result = probe.solve(labels[2], bottom=12)
    assert result and actual(frame, plan, result, rows) == 216
    assert [result.records[i].values[1] - probe.tape.records[i].values[1] for i in labels] == [0, 0, 0, 0, 12, 12]


def test_guard_and_clamped_height_fail_closed(frame):
    def tile(row):
        h = min(70, one())
        x, y = imgui.get_cursor_screen_pos()
        imgui.get_window_draw_list().add_rect_filled(x, y, x + 100, y + h, 0xffffffff)
        imgui.dummy(100, h)
        if h > 65:
            imgui.dummy(20, 8)

    def draw(rows):
        for row in rows:
            tile(row)

    plan = prepare(draw, visual=True)
    probe = frame(lambda: plan(["left", "right"]))
    assert probe.solve(1, height=5)
    assert probe.solve(1, height=18) is None
    assert probe.solve(1, height=24) is None


def test_unshared_data_cannot_fake_a_fixed_background(frame):
    def separate(rows):
        total = sum(measure(task) for task in rows)
        imgui.get_window_draw_list().add_rect_filled(0, 0, 260, total + 12, 0xff334466)
        for row in rows:
            card(dict(row))

    rows = [{"uid": "a"}, {"uid": "b"}]
    probe = frame(lambda: prepare(separate, visual=True)(rows))
    target = next(i for i, r in enumerate(probe.tape.records) if r.kind == "text")
    assert probe.solve(target, bottom=6) is None


def test_reject_in_place_measurement_changes_before_drawing(frame):
    rows = [{"row": {"uid": k, "part": 1.}} for k in "ab"]
    plan = prepare(opening, visual=True)
    probe = frame(lambda: plan(rows))
    face = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
    result = probe.solve(face, bottom=4)
    assert result
    rows[0]["row"]["part"] = .5
    with pytest.raises(ValueError, match="record"):
        frame(lambda: plan.place(result, rows))


def test_class_measurement_change_needs_fresh_geometry(frame, monkeypatch):
    rows = [{"row": {"uid": k, "part": 1.}} for k in "ab"]
    plan = prepare(opening, visual=True)
    probe = frame(lambda: plan(rows))
    face = [i for i, r in enumerate(probe.tape.records) if r.kind == "fill"][1]
    result = probe.solve(face, bottom=4)
    assert result
    monkeypatch.setattr(Metrics, "spacing", 12)
    with pytest.raises(ValueError, match="record"):
        frame(lambda: plan.place(result, rows))
