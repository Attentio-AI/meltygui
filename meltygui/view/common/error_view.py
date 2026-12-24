"""Local diagnostics float above their caller without advancing its cursor."""
import traceback

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.input.context_menu import context_menu
from meltygui.core.rendering.gui_layout_prototype import columns
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.gui_readers import Readers
from meltygui.model.error_model import Failure
from meltygui.rust import draw_tabs

PAD = 10.
DETAIL = (640., 440.)
_renderer = None
_readers = Readers()


def on_error(renderer):
    """Use renderer(failure) inside every local error window. Pass None to restore draw_error."""
    global _renderer
    if renderer is not None and not callable(renderer):
        raise TypeError('on_error expects a callable or None')
    if renderer is not _renderer:
        _renderer = renderer
        if _readers.found:
            _readers.wake()
    return renderer


def _copy(input_value):
    if input_value:
        imgui.set_clipboard_text(input_value.traceback)


@gui(height=None, cursor=mouse_cursor.HAND)
def _summary(input_value: str, expanded=False, width=0., event=None):
    pressed = event.left_mouse_clicked()
    event.reach(0., 0., min(width, imgui.calc_text_size(input_value).x + 30.), 1e8)
    icon = f'' if expanded else f''  # noqa: F541
    imgui.text_colored(icon, 1., .55, .4)
    imgui.same_line()
    imgui.push_text_wrap_pos(width)
    try:
        imgui.text_wrapped(input_value)
    finally:
        imgui.pop_text_wrap_pos()
    return pressed, input_value


@gui
def _frames(input_value: Failure, selected: list):
    from meltygui.rust import draw_frame

    selected[:] = [i for i in selected if i < len(input_value.frames)]
    if not selected:
        selected.append(len(input_value.frames) - 1)
    _, selected = draw_tabs(selected, options=input_value.tabs)
    if len(selected) == 1:
        draw_frame(input_value.frames[selected[0]], key=selected[0])
    elif selected:
        _compare(input_value, selection=tuple(selected))


@gui
def _compare(input_value: Failure, selection=()):
    from meltygui.rust import draw_frame

    for pane, index in zip(columns(selection), selection):
        with pane:
            draw_frame(input_value.frames[index], key=index)


@context_menu({'Copy traceback': _copy})
@gui(scroll=True)
def draw_error(input_value: Failure = None, expanded=False, draw_state=None, width=0., height=0.):
    """Inspect a Failure. Click the summary to expand and Shift-click frame tabs to compare."""
    if input_value is None:
        return
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0., 0., width, height if not expanded else 34., (.15, .08, .09, 1.))
    ink.add_rect_filled(0., 0., 3., height, (1., .38, .32, 1.))
    if not input_value.frames:
        imgui.text_wrapped(input_value.summary)
        return
    pressed, _ = _summary(input_value.summary, expanded=expanded, left=PAD, top=PAD,
                          width=max(1., width - 2 * PAD))
    if pressed:
        draw_state.expanded = not expanded
    elif expanded:
        _frames(input_value, left=6., top=imgui.get_cursor_screen_pos().y + PAD, min_height=156.)


def _resize(cache, node, width, height):
    wide, tall = imgui.get_io().display_size
    width, height = min(width, wide), min(height, max(1., tall - cache.origin[1]))
    rect = cache.graph.rect(node)
    origin = cache._fit(cache.graph.parent(node), *rect[:2], width, height)
    geometry = cache.geometry
    for axis, (near, far) in enumerate(geometry.window(node)):
        graph = geometry.axes[axis]
        geometry.translate_window(node, axis, origin[axis] - rect[axis])
        graph.solve(far, graph.position(near) + (width, height)[axis], [near])
    geometry.apply()


@gui(scroll=True, tint=(.055, .055, .065, 1.))
def _error(input_value: str, failure: Failure = None):
    _render(failure)


@gui(scroll=True)
def _render(input_value: Failure, large=None, compact=(420., 48.), detail=DETAIL, shrink=False,
            draw_state=None, cache=None, width=0., height=0.):
    # The automatic dialog owns its rectangle. Embedded renderers use their caller's room.
    _readers.note()
    renderer = _renderer if _renderer is not None else draw_error
    if renderer is draw_error:
        _, _, state = draw_error(input_value, return_extras=True)
        cache.watch(state)
        expand = state.expanded
    else:
        expand = True
    if shrink:
        # The previous renderer's dividers have retired, so their minima no longer hold the window open.
        draw_state.shrink = False
        _resize(cache, cache.graph.parent(cache.current), *compact)
    if expand != large:
        draw_state.large = expand
        if large is not None:
            if expand:
                draw_state.compact = width, height
                _resize(cache, cache.graph.parent(cache.current), *detail)
            else:
                draw_state.detail = width, height
                draw_state.shrink = True
            cache.wake_next(cache.current)
            return
    if renderer is not draw_error:
        renderer(input_value)


def report(view, error, cache, name):
    # A cached renderer can fail on a later input, outside the original exception handler.
    node = cache.current if cache.stack else 0
    while node and cache.records[node][2] is not _error.__wrapped__:
        node = cache.graph.parent(node)
    if node or cache.reporting:
        traceback.print_exception(error)
        if node:
            imgui.text_wrapped(cache.invocations[node][0])
        return
    cache.reporting = True
    try:
        show_error(Failure(error, view), cache, name)
    finally:
        cache.reporting = False


def show_error(failure, cache, name=''):
    message = failure.summary
    wide, tall = imgui.get_io().display_size
    width = max(64., min(420., wide - 2 * PAD))
    lines = imgui.calc_text_size(message, wrap_width=width - 2 * PAD - 24.).y
    height = max(48., min(lines + 2 * PAD, 280., tall - 2 * PAD))
    if _renderer is not None and _renderer is not draw_error:
        width, height = min(DETAIL[0], wide), min(DETAIL[1], max(1., tall - cache.origin[1]))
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
    _error(message, failure=failure, name=name, melty_window=True, content_offset=(0., 0.),
           initial={'left': left, 'top': top, 'width': width, 'height': height})
    if not parent and cache.frame_roots is None:
        # The host's frame failed. Present just the diagnostic without replaying the failed scene.
        for node in cache.root_ids:
            if cache.records[node][2] is _error.__wrapped__ and node in cache.backgrounds:
                cache._image(imgui.get_window_draw_list(), node, cache.origin)
