"""Ownership when a visible press moves onto a covered part of the same button."""
from editor_host import Host

from meltygui import gui, imgui, style


def test_inherited_spacing_continues_from_the_view():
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
        assert gaps == [12]
    finally:
        host.close()


def test_release_under_another_face_cancels_the_click():
    pressed = []
    hovered = []

    @gui
    def stack():
        hovered.clear()
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
        with imgui.begin_child("cards", 216, 130):
            for name, width in (("wide", 200), ("narrow", 84)):
                x, y = imgui.get_cursor_screen_pos()
                if imgui.invisible_button(name, width, 40):
                    pressed.append(name)
                if imgui.is_item_hovered():
                    hovered.append(name)
                imgui.get_window_draw_list().add_rect_filled(x, y, x + width, y + 40, 0xff554433)
        imgui.pop_style_var()

    def app():
        with style(margin=[0, (0, 0, 0, -12)]):
            stack(left=0, top=0, width=220, height=135)

    host = Host(app)
    try:
        host.frame(position=(126, 32))
        host.frame(down=True)
        host.frame(position=(62, 32), down=False)
        assert pressed == []
        for x, owner in ((62, "narrow"), (126, "wide"), (84, "wide"), (83, "narrow")):
            host.frame(position=(x, 32))
            host.click(x, 32)
            assert hovered == pressed == [owner]
            pressed.clear()
        before = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == before
    finally:
        host.close()


def test_covered_rows_keep_their_exposed_bottom():
    from test_layout_styles import fills, scope_of

    from examples import overlap_rows
    from meltygui import gui_module

    for view in (gui(overlap_rows.paint), gui_module(overlap_rows.__file__, background=False, live=False)):
        model = ((8, 9), None, 58, 48)

        def app(view=view, model=model):
            with style(margin=[0, (0, 0, 0, -70)]):
                return view(model, width=240, height=184, left=0, top=0)

        host = Host(app)
        try:
            _, capture = scope_of(host, view.__gui_definition__[0])
            for row, height in ((8, 58), (9, 48)):
                face, = fills(capture, overlap_rows.FACES[row])
                assert face[1::2] == (0, height)
            for y, row in ((47, 9), (48, 8), (57, 8), (58, None)):
                host.frame(position=(60, y))
                host.click(60, y)
                assert host.result[1][1] == row
        finally:
            host.close()
