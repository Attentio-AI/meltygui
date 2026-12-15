"""Local diagnostics float above their caller without advancing its cursor."""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui

PAD = 10.


@gui(height=None)
def _message(input_value: str, width=0.):
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()


@gui(scroll=True, tint=(.15, .08, .09, 1.))
def _error(input_value: str, width=0., height=0.):
    imgui.get_window_draw_list().add_rect_filled(0., 0., 3., height, (1., .38, .32, 1.))
    _message(input_value, left=PAD, top=PAD, width=max(1., width - 2 * PAD))


def show_error(message, cache, name=''):
    wide, tall = imgui.get_io().display_size
    width = max(64., min(420., wide - 2 * PAD))
    lines = imgui.calc_text_size(message, wrap_width=width - 2 * PAD).y
    height = max(48., min(lines + 2 * PAD, 280., tall - 2 * PAD))
    x, y = imgui.get_cursor_screen_pos()
    parent = cache.current if cache.stack else 0
    left, top = cache._fit(parent, x + PAD, y + imgui.get_text_line_height_with_spacing(), width, height)
    if parent:
        # Prefer the side of a narrow caller, leaving its controls accessible.
        beside = cache.graph.rect(parent)[2] + PAD
        side, _ = cache._fit(parent, beside, top, width, height)
        if side >= beside or side + width <= 0:
            left = side
    # Several checks can fail at the same cursor. Start in the nearest free vertical gap.
    occupied = []
    for node in cache.graph.windows():
        if cache.records[node][2] is _error.__wrapped__:
            x, y = cache.position(node, relative_to=parent, content=True)
            _, _, w, h = cache.graph.rect(node)
            if x < left + width and left < x + w:
                occupied.append((y, y + h))
    if occupied:
        above = below = top
        for start, end in sorted(occupied):
            if below < end + PAD and below + height + PAD > start:
                below = end + PAD
        for start, end in sorted(occupied, reverse=True):
            if above < end + PAD and above + height + PAD > start:
                above = start - height - PAD
        for candidate in sorted((below, above), key=lambda y: abs(y - top)):
            if cache._fit(parent, left, candidate, width, height)[1] == candidate:
                top = candidate
                break
    _error(message, name=name, melty_window=True, content_offset=(0., 0.),
           initial={'left': left, 'top': top, 'width': width, 'height': height})
    if not parent and cache.frame_roots is None:
        # The host's frame failed. Present just the diagnostic without replaying the failed scene.
        for node in cache.root_ids:
            if cache.records[node][2] is _error.__wrapped__ and node in cache.backgrounds:
                cache._image(imgui.get_window_draw_list(), node, cache.origin)
