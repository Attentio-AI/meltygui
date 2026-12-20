"""Full-height paints and their hit targets must agree at a signed seam."""
from editor_host import Host

from meltygui import gui, imgui, style


def test_child_advance_before_hit():
    seen = []

    @gui
    def rows(input_value: tuple):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
        imgui.begin_child("rows", 200, 90)
        draw = imgui.get_window_draw_list()
        hot, picked = [], []
        for label, size in input_value:
            x, y = imgui.get_cursor_screen_pos()
            width = imgui.get_content_region_available().x
            if imgui.invisible_button(label, width, size):
                picked.append(label)
            if imgui.is_item_hovered():
                hot.append(label)
            if imgui.is_item_visible():
                draw.add_rect_filled(x, y, x + width, y + size, 0xff445566)
        seen.append((hot, picked, imgui.get_scroll_max_y()))
        imgui.end_child()
        imgui.pop_style_var()
        return False, input_value

    def app(order, gap):
        with style(margin=[0, (0, 0, 0, gap)]):
            rows(order, width=200, height=90, left=0, top=0)

    seq = (("first", 36), ("second", 30), ("third", 46), ("last", 50))
    host = Host(app, order=seq, gap=-6)
    try:
        for order, gap, y, name in (
            (seq, -6, 30, "second"), (seq, -6, 29, "first"),
            (seq[::-1], -6, 44, "third"), (seq[1:], -6, 24, "third"),
            (seq, 8, 40, None), (seq, -6, 54, "third"),
        ):
            host.frame(order=order, gap=gap, position=(65, y))
            host.click(65, y)
            owner = [] if name is None else [name]
            assert seen[-1] == (owner, owner, sum(h + gap for _, h in order) - 90)
            count = len(seen)
            host.frame()
            assert len(seen) == count
    finally:
        host.close()


def test_inherited_gap_keeps_the_resolved_parent():
    gaps = []

    @gui(height=None)
    def stack():
        imgui.dummy(20, 10)
        bottom = imgui.get_item_rect_max().y
        imgui.dummy(20, 10)
        gaps.append(imgui.get_item_rect_min().y - bottom)

    def app():
        with style(margin=lambda parent: parent + 3):
            stack(width=120, left=0, top=0)

    host = Host(app)
    try:
        # The view takes 3 on each side, then its items take 3 + 3.
        assert gaps == [12]
    finally:
        host.close()
