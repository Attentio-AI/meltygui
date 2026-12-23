"""The @os_window title bar uses plain ImGui.

One call a frame, `draw`, from surface_frame.draw_surface_frame after the root view. The buttons
are rects and glyphs on the window's own draw list, hit with pointer maths, and the fps readout
rides the same list. The platform side is titlebar.py's: decoration, geometry and input region sync, the layout the desktop asks for
(`_button_layout`), what a button does (`_activate_button`) and the WM move and resize.

A drag is offered to the host's input handler at the worst priority (`titlebar._STRIP_ID`,
`_RESIZE_ID`), so a view that takes the drag keeps it (RetainedGui.register_host_pointer); the
right drag is consumed at the frame's start by `titlebar.poll_os_window_drag`.

Levers: sizes and places are `titlebar._button_layout`'s, the colours are the constants below,
the fps pill is `titlebar.FPS_*`.
"""
from collections import deque
import colorsys
import sys

import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.windowing import os_frame, titlebar, titlebar_buttons, window_api
from meltygui.model.color_model import _brightness_clamp

# A button's disc and glyph are Toggles.Melty.melty_window_tint at these brightnesses, as a
# Melty window header's close button is. LIFT is added per state: rest, hovered, pressed.
DISC, GLYPH = 0.16, 1.023
DISC_LIFT, GLYPH_LIFT = (0., 0.05, -0.05), (0., 2.2, 2.2)
DISC_MAX = 0.25                 # the disc's perceived brightness never passes this
ROUNDING = 6.0
# The move toggle while the desktop's left drag move is off for this app.
FADED_DISC, FADED_GLYPH = 0.06, (0.4, 0.4, 0.4)
# The settings cog is the app's button: no disc at rest, a faint one under the pointer.
APP_DISC_ALPHA = 0.35
APP_GLYPH = ((0.72, 0.75, 0.8), (0.98, 0.98, 1.0), (0.98, 0.98, 1.0))

# Hyprland's reload pill, with separate inks for the icon, additions and deletions.
_CHANGE_GREEN = (.32, .45, .22)
_CHANGE_INKS = ((4., 4., 4., 1.), (1.5, 3., 1.8, 1.), (3., 1.55, 1.45, 1.))
_CHANGE_EVENTS = ('left_mouse_down', 'left_mouse_up')
_MOVE = ('non_blocking_left_mouse_dragged',)
_MOVE_OR_MAXIMIZE = _MOVE + ('non_blocking_left_mouse_double_clicked',)
_RESIZE = ('non_blocking_right_mouse_dragged', 'non_blocking_right_mouse_double_dragged')


class Bar:
    """One window's title bar between frames, kept on its surface (`surface.title_bar`)."""
    __slots__ = ('pressed', 'moving', 'key', 'buttons', 'band', 'art', 'fps_key', 'fps')

    def __init__(self):
        self.pressed = None     # kind of the button a press armed
        self.moving = False     # the WM move of this press has started
        self.key = None         # what `buttons` and `band` were laid out for
        self.buttons = ()       # (kind, icon, rect, glyph position or badge parts, look)
        self.band = (0., 0.)    # x range between the two button groups: the drag strip
        self.art = {}           # icon path: (its texture, the texture's id in this window)
        self.fps_key = None
        self.fps = None         # this window's readout, created when first shown


def hit(buttons, x, y):
    """Index of the button under the pointer, or None."""
    for index, button in enumerate(buttons):
        x0, y0, x1, y1 = button[2]
        if x0 <= x <= x1 and y0 <= y <= y1:
            return index
    return None


def _change_badge(buttons, band, counts):
    """Use the inner end of the right group. Keep the action when only its icon fits."""
    left, right = band
    gap, pad = Melty.px(6.), Melty.px(8.)
    end = right - gap
    labels = ('\uf2f1', f'+{counts[0]}', f'-{counts[1]}')
    sizes = [imgui.calc_text_size(text) for text in labels]
    width = sum(size.x for size in sizes) + 2 * (pad + gap)
    if end - width < left + gap:
        labels = labels[:1]
        width = sizes[0].x + 2 * pad
        if end - width < left + gap:
            return band
    x, y = end - width, Melty.px(4.)
    rect = (x, y, end, y + sizes[0].y + Melty.px(8.))
    parts = []
    x += pad
    for text, size, ink in zip(labels, sizes, _CHANGE_INKS):
        parts.append((x, y + Melty.px(3.), ink, text))
        x += size.x + gap
    buttons.append(('changes', '', rect, parts, 'changes'))
    return left, rect[0]


def layout(bar, width, maximized, changes):
    """The bar's buttons and strip, rebuilt only when the window, the font or the desktop's
    button setting changed."""
    kinds = titlebar.control_kinds()
    lit = titlebar.hypr_left_drag.enabled()
    system = tuple(map(titlebar_buttons.system_button, kinds[0] + kinds[1]))
    key = (width, maximized, imgui.get_font_size(), Melty.ui_scale, kinds, lit, system, changes)
    if key != bar.key:
        placed = titlebar._button_layout(width, maximized)
        buttons = []
        left, right = 0., width
        for index, (kind, icon, (x0, y0, x1, y1)) in enumerate(placed):
            if index < len(kinds[0]):
                left = x1
            elif index == len(kinds[0]):
                right = x0
            size = imgui.calc_text_size('' if icon.startswith('/') else icon)
            # A glyph sits low and left of its cell: a hair right and up, as a header button's.
            glyph = (x0 + (x1 - x0 - size.x) * 0.5 + Melty.px(2.0), y0 + (y1 - y0 - size.y) * 0.5 - Melty.px(1.0))
            state = (titlebar_buttons.system_button(kind) or {}).get('state')
            look = ('app' if kind == 'settings' else
                    'faded' if not lit and (kind == 'move' or state == 'left_drag_move') else 'window')
            buttons.append((kind, icon, (x0, y0, x1, y1), glyph, look))
        band = (left, right)
        if changes is not None:
            band = _change_badge(buttons, band, changes)
        bar.key, bar.buttons, bar.band = key, buttons, band
    return bar.buttons


def click(bar, buttons, over, window):
    """A button arms on the press and fires on the release over it."""
    kind = buttons[over][0] if over is not None else None
    if kind == 'changes':
        # A short click can land entirely between two ImGui samples.
        Melty.event_handler.register_hovered('titlebar_changes', _CHANGE_EVENTS)
        events = (Melty.events or {}).get('titlebar_changes', {})
        down, up = events.get('left_mouse_down'), events.get('left_mouse_up')
        if down and up:
            bar.pressed = None
            if hit(buttons, down.x, down.y) == over == hit(buttons, up.x, up.y):
                titlebar._activate_button(kind, window)
            return
    if imgui.is_mouse_clicked(0):
        bar.pressed = kind
    elif bar.pressed is not None and imgui.is_mouse_released(0):
        pressed, bar.pressed = bar.pressed, None
        if kind == pressed:
            titlebar._activate_button(kind, window)


def gestures(bar, window, size, at, over, maximized):
    """Edge and corner resize, the strip's move and double click, the right drag's resize.
    The buttons come before all of them, and the handler gives a view's own drag to the view."""
    settings, handler = Toggles.Melty, Melty.event_handler
    wm = titlebar._wm_gestures_available()
    edge = None
    if wm and not maximized and over is None:
        edge = titlebar._edge_at(*at, *size, float(settings.resize_border), float(settings.resize_corner))
    if edge is not None:
        mouse_cursor.request(titlebar._EDGE_CURSOR[edge])
        if imgui.is_mouse_clicked(0) and titlebar._begin_wm_resize(window, edge):
            return
    in_strip = at[1] <= settings.drag_strip_height and bar.band[0] <= at[0] < bar.band[1]
    maximizes = not settings.disable_double_click_maximize
    if wm and edge is None and (in_strip or (over is None and titlebar.drag_anywhere_enabled())):
        handler.register_hovered(
            titlebar._STRIP_ID, _MOVE_OR_MAXIMIZE if in_strip and maximizes else _MOVE,
            priority=titlebar._STRIP_PRIORITY, cursor_gate='left_mouse_dragged',
            cursor=mouse_cursor.MOVE if settings.window_move_cursor else None)
    events = (Melty.events or {}).get(titlebar._STRIP_ID, ())
    if bar.moving and not handler.is_down('left_mouse'):
        bar.moving = False      # the release landed: the next press may move again
    if maximizes and 'non_blocking_left_mouse_double_clicked' in events:
        titlebar._toggle_maximize(window)
    elif not bar.moving and titlebar._move_dragged(handler, events):
        bar.moving = True
        titlebar._begin_wm_move(window)
    if not maximized and over is None and edge is None:
        handler.register_hovered(titlebar._RESIZE_ID, _RESIZE, priority=titlebar._STRIP_PRIORITY)
    if titlebar._rdrag is not None and os_frame.available():
        mouse_cursor.request(titlebar._EDGE_CURSOR[titlebar._CORNER[titlebar._rdrag['index']]])


def shade(value, saturation):
    """The chrome tint at this brightness."""
    return Melty.style_manager.make_color_rgb(0., 0., 0., value=value, factor=1., saturation_scale=saturation,
                                              requested_tint=Toggles.Melty.melty_window_tint)[:3]


_colors = {}    # (look, state, tint): `colors`. Emptied by a hotswap, so an edited constant shows.


def colors(look, state):
    """(disc or None, glyph) of a button: state 0 at rest, 1 hovered, 2 pressed."""
    key = look, state, Toggles.Melty.melty_window_tint
    if key not in _colors:
        _colors[key] = mix(look, state)
    return _colors[key]


def mix(look, state):
    if look == 'app':
        disc = (*_brightness_clamp(*shade(DISC + DISC_LIFT[1], 1.2), 0., DISC_MAX), APP_DISC_ALPHA) if state else None
        return disc, (*APP_GLYPH[state], 1.)
    disc = (*_brightness_clamp(*shade((FADED_DISC if look == 'faded' else DISC) + DISC_LIFT[state], 1.2),
                               0., DISC_MAX), 1.)
    if look == 'faded':
        hue, saturation, value = colorsys.rgb_to_hsv(*FADED_GLYPH)
        return disc, (*colorsys.hsv_to_rgb(hue, saturation, min(1., value + 0.25 * bool(state))), 1.)
    return disc, (*shade(GLYPH + GLYPH_LIFT[state], 0.8), 1.)


def paint(bar, draw_list, buttons, over):
    """Each button a rounded rect and its glyph (or the desktop's own artwork)."""
    rounding = Melty.px(ROUNDING)
    for index, (kind, icon, (x0, y0, x1, y1), glyph, look) in enumerate(buttons):
        state = 0 if index != over else 2 if kind == bar.pressed else 1
        if look == 'changes':
            draw_list.add_rect_filled(x0, y0, x1, y1, (0., _CHANGE_GREEN[state], .09, 1.),
                                      rounding=(y1 - y0) / 2)
            for part in glyph:
                draw_list.add_text(*part)
            continue
        disc, ink = colors(look, state)
        if disc is not None:
            draw_list.add_rect_filled(x0, y0, x1, y1, disc, rounding=rounding)
        if not icon.startswith('/'):
            draw_list.add_text(glyph[0], glyph[1], ink, icon)
            continue
        texture = titlebar_buttons.artwork_texture(icon)
        if texture is not None:
            if bar.art.get(icon, (None,))[0] is not texture:
                bar.art[icon] = texture, int(texture)       # reading the id checks the GL context: once
            scale = imgui.get_font_size() / max(texture.pixels.width, texture.pixels.height)
            w, h = texture.pixels.width * scale, texture.pixels.height * scale
            x, y = (x0 + x1 - w) * 0.5, (y0 + y1 - h) * 0.5
            draw_list.add_image(bar.art[icon][1], (x, y), (x + w, y + h), col=(1, 1, 1, 0.4 if look == 'faded' else 1))


class _Fps:
    def __init__(self):
        self.intervals = deque(maxlen=120)  # ImGui's FramerateSecPerFrame
        self.consecutive = 0

    def rate(self, frame_ms):
        io = imgui.get_io()
        dt = io.delta_time
        # Short input pauses can span several refreshes. Count late callbacks and
        # slow renders, but skip intervals spent ready and waiting for more input.
        window = Melty.glfw_window
        period = getattr(window, 'refresh', 0.)
        wait = dt - frame_ms / 1000
        idle = wait > .050
        if period and getattr(window, 'frame_at', 0.) and dt > 1.5 * period:
            idle = idle or (wait > period and Melty._frame_draw_start - window.frame_at > .5 * period)
        if frame_ms > 0 and dt > 0 and not idle:
            self.intervals.append(dt)
            self.consecutive += 1
        else:
            self.consecutive = 0
        if self.consecutive >= self.intervals.maxlen:
            return io.framerate
        # During warmup or while ImGui still includes a pause, average only active frames.
        return len(self.intervals) / sum(self.intervals) if self.intervals else 0.


def fps_places(right, latency, compact):
    """Where the readout's pill and its right aligned fields sit, ending FPS_GAP before `right`.
    The pill is as wide as the widest label, so nothing moves as digits change; a window too
    narrow for the presentation time drops the frame time, as `compact` (a phone) always does."""
    width = lambda text: imgui.calc_text_size(text).x
    pad, bar_height = Melty.px(titlebar.FPS_PAD_X), Melty.px(titlebar._BTN_H)
    present = '  Present 000.0 ms' if latency else ''
    x1 = right - Melty.px(titlebar.FPS_GAP)
    room = x1 - 2 * pad
    rate, ms = titlebar.FPS_LABEL_TEMPLATE.split('  ')
    if compact:
        rate = '0000 FPS'
    timing = '' if compact else '  ' + ms
    if width(rate + timing + present) > room:
        timing = ''
    potential = '  0000 potential'
    if compact or width(rate + potential + timing + present) > room:
        potential = ''
    size = imgui.calc_text_size(rate + potential + timing + present)
    height = min(bar_height, size.y + Melty.px(6.0))
    x0 = x1 - size.x - 2 * pad
    y0 = (bar_height - height) * 0.5
    fps_right = x0 + pad + width(rate)
    potential_right = fps_right + width(potential) if potential else None
    ms_right = (potential_right or fps_right) + width(timing) if timing else None
    return (x0, y0, x1, y0 + height), (bar_height - size.y) * 0.5, fps_right, potential_right, ms_right


def paint_fps(bar, draw_list, right, counter, compact=False):
    """Show ImGui's active frame rate beside the render-time estimate."""
    from meltygui.core.styling.fonts import Font
    font = Melty.font_mgr.get(Font.JETBRAINS_MONO_14) if Melty.font_mgr else None
    if font is not None:
        imgui.push_font(font)
    try:
        latency = window_api.presentation_latency_ms()
        key = (right, imgui.get_font_size(), Melty.ui_scale, latency is not None, compact)
        if not isinstance(bar.fps, _Fps):
            bar.fps, bar.fps_key = _Fps(), None
        if key != bar.fps_key:
            bar.fps_key, bar.fps.places = key, fps_places(right, latency is not None, compact)
        pill, y, fps_right, potential_right, ms_right = bar.fps.places
        rate = counter.fps if compact else bar.fps.rate(counter.frame_ms)
        if bar.buttons and pill[0] < bar.band[0]:
            return
        color = (*titlebar.FPS_TEXT_COLOR, 1.0)

        def text(right, label, ink=color):
            draw_list.add_text(right - imgui.calc_text_size(label).x, y, ink, label)

        draw_list.add_rect_filled(*pill, titlebar.FPS_PILL_COLOR, rounding=Melty.px(ROUNDING))
        value = f'{min(rate, 9999.0):.0f}' if rate > 0 else '—'
        text(fps_right, value + (' FPS' if compact else ' fps'))
        if potential_right is not None:
            text(potential_right, f'{min(counter.fps, 9999.0):.0f} potential')
        if ms_right is not None:
            text(ms_right, f'{min(counter.frame_ms, 999.9):.1f} ms')
        if latency is not None:
            missed = getattr(Melty.glfw_window, 'presentation_missed', False)
            label = 'Present — ms' if latency < 0 else f'Present {min(latency, 999.9):.1f} ms'
            text(pill[2] - Melty.px(titlebar.FPS_PAD_X), label, (1., .24, .22, 1.) if missed else color)
    finally:
        if font is not None:
            imgui.pop_font()


def draw(surface, draw_list, fps_counter=None, fps_only=False):
    """The whole title bar of a `@gui` window, once a frame after its root view: input first, so
    the paint shows this frame's hover and press. It asks for no frame of its own."""
    bar = getattr(surface, 'title_bar', None)
    if bar is None:
        bar = surface.title_bar = Bar()
    window = surface.window
    custom = titlebar.sync_decoration(window)
    cog = not custom and titlebar.settings_available()
    counter = fps_counter if Toggles.show_fps else None
    if counter is None and isinstance(bar.fps, _Fps):
        bar.fps.consecutive = 0
    if not custom:
        bar.moving = False
        if sys.platform == 'darwin':
            titlebar._draw_native_background_move(window)
        if not cog:
            bar.key, bar.buttons, bar.pressed = None, (), None
            if counter is None:
                return      # the OS draws the frame and the app adds nothing to it
    io = imgui.get_io()
    width, height = io.display_size.x, io.display_size.y
    x, y = io.mouse_pos.x, io.mouse_pos.y
    buttons, over, maximized = (), None, False
    if custom:
        maximized = titlebar._maximized(window)
        titlebar.sync_window_geometry(window)
        titlebar.sync_input_region(window)
        # A desktop setting changed while the app runs lands without a restart.
        titlebar_buttons.refresh_if_stale(Toggles.Melty.titlebar_button_refresh_s)
        titlebar.hypr_left_drag.refresh_if_stale(Toggles.Melty.titlebar_button_refresh_s)
    if custom or cog:
        buttons = layout(bar, width, maximized, titlebar_buttons.changes if custom else None)
        over = hit(buttons, x, y)
        if custom:
            gestures(bar, window, (width, height), (x, y), over, maximized)
        click(bar, buttons, over, window)
    if Melty.channels_split:
        draw_list.channels_set_current(Melty.max_depth - 1)
    paint(bar, draw_list, buttons, over)
    if counter is not None:
        paint_fps(bar, draw_list, bar.band[1] if buttons else width, counter, fps_only)
