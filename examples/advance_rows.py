"""One painter imported as an ordinary view and loaded unchanged by gui_module."""

if __name__ == "__main__":
    import glfw
    import imgui
else:
    from meltygui import imgui

model = ()
observe = None
NAMES = ("Estuary", "Canopy", "Solstice", "Dusk", "Orchid",
         "Horizon", "Canyon", "Cascade", "Prairie", "Glacier")
FACES = (0xff59452e, 0xff685137, 0xff78593b, 0xff624233, 0xff6b4b40,
         0xff675137, 0xff65553c, 0xff74543f, 0xff694432, 0xff50564a)


def paint(input_value: tuple, observe=None):
    order, selected, shared, proof = input_value
    picked = selected
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, 0.0))
    imgui.begin_child("results", 240, 184)
    draw = imgui.get_window_draw_list()
    start = imgui.get_cursor_screen_pos().y
    for index in order:
        size = proof if index == 9 else shared
        x, y = imgui.get_cursor_screen_pos()
        width = imgui.get_content_region_available().x
        clicked = imgui.invisible_button(str(index), width, size)
        hot = imgui.is_item_hovered()
        if clicked:
            picked = index
        if imgui.is_item_visible():
            draw.add_rect_filled(x, y, x + width, y + size, FACES[index])
            ink = 0xff99ffac if index == selected else 0xffffffff
            draw.add_text(x + 10, y + 10, ink, f"{index}    {NAMES[index]}")
            if hot:
                draw.add_text(x + width - 32, y + 10, ink, "<")
        if observe:
            observe(index, y, hot, clicked)
    if observe:
        observe(None, imgui.get_cursor_screen_pos().y - start, imgui.get_scroll_max_y(), imgui.get_scroll_y())
    imgui.end_child()
    imgui.pop_style_var()
    return picked != selected, (order, picked, shared, proof)


if __name__ == "__main__":
    while True:
        glfw.wait_events()
        imgui.new_frame()
        _, model = paint(model, observe)
