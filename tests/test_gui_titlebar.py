"""The `@gui` window's title bar: plain pointer maths, rects on the draw list, nothing of the old pass."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from meltygui.core.input.input_handler import InputHandler
from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles
from meltygui.core.styling.style_core import ImGuiStyleManager
from meltygui.core.windowing import glfw_utils, gui_titlebar, titlebar

BUTTONS = [('minimize', '-', (300., 4., 330., 28.)), ('close', 'x', (333., 4., 363., 28.))]


class Pointer:
    """What the bar reads of ImGui: the display, the pointer and its left button."""

    def __init__(self, size=(400., 300.)):
        self.size, self.at, self.clicked, self.released = size, (-1., -1.), False, False
        self.delta_time = 1 / 144

    def get_io(self):
        return SimpleNamespace(delta_time=self.delta_time, display_size=SimpleNamespace(x=self.size[0], y=self.size[1]),
                               mouse_pos=SimpleNamespace(x=self.at[0], y=self.at[1]))

    def is_mouse_clicked(self, button):
        return self.clicked and button == 0

    def is_mouse_released(self, button):
        return self.released and button == 0

    def get_font_size(self):
        return 16.

    def calc_text_size(self, text):
        return SimpleNamespace(x=8. * len(text), y=16.)


@pytest.fixture
def bar(monkeypatch):
    """A custom title bar on a window that can hand gestures to the window manager."""
    pointer, handler = Pointer(), InputHandler()
    calls = SimpleNamespace(pointer=pointer, handler=handler, activate=Mock(), resize=Mock(return_value=True),
                            move=Mock(return_value=True), maximize=Mock(), layout=Mock(return_value=BUTTONS),
                            wake=Mock(), surface=SimpleNamespace(window=object()), list=Mock())
    monkeypatch.setattr(gui_titlebar, 'imgui', pointer)
    monkeypatch.setattr(Melty, 'event_handler', handler)
    monkeypatch.setattr(Melty, 'events', {}, raising=False)
    monkeypatch.setattr(Melty, 'get_latest_mouse', lambda: pointer.at)
    monkeypatch.setattr(Melty, 'channels_split', False)
    monkeypatch.setattr(Melty, 'root_draw_states', {}, raising=False)
    monkeypatch.setattr(Melty, 'cache', Mock())
    monkeypatch.setattr(Melty, 'style_manager', ImGuiStyleManager())
    monkeypatch.setattr(Toggles, 'show_fps', False)
    for name, value in (('sync_decoration', lambda window: True), ('sync_window_geometry', lambda window: False),
                        ('sync_input_region', lambda window: False), ('_maximized', lambda window: False),
                        ('_wm_gestures_available', lambda: True), ('drag_anywhere_enabled', lambda: False),
                        ('settings_available', lambda: False), ('control_kinds', lambda: ((), ('minimize', 'close'))),
                        ('_button_layout', calls.layout), ('_activate_button', calls.activate),
                        ('_begin_wm_resize', calls.resize), ('_begin_wm_move', calls.move),
                        ('_toggle_maximize', calls.maximize)):
        monkeypatch.setattr(titlebar, name, value)
    monkeypatch.setattr(titlebar.titlebar_buttons, 'refresh_if_stale', lambda interval: None)
    monkeypatch.setattr(titlebar.hypr_left_drag, 'refresh_if_stale', lambda interval: None)
    monkeypatch.setattr(glfw_utils, 'request_render', calls.wake)
    calls.draw = lambda: gui_titlebar.draw(calls.surface, calls.list)
    return calls


def frame(bar, at, *, clicked=False, released=False):
    bar.pointer.at, bar.pointer.clicked, bar.pointer.released = at, clicked, released
    bar.draw()


def test_hit_is_the_button_under_the_pointer():
    assert gui_titlebar.hit(BUTTONS, 310., 10.) == 0
    assert gui_titlebar.hit(BUTTONS, 363., 28.) == 1
    assert gui_titlebar.hit(BUTTONS, 331.5, 10.) is None          # the gap between two buttons
    assert gui_titlebar.hit(BUTTONS, 310., 29.) is None
    assert gui_titlebar.hit(BUTTONS, -1., -1.) is None            # the pointer left the window
    assert gui_titlebar.hit((), 310., 10.) is None


def test_button_fires_on_release_inside(bar):
    frame(bar, (340., 10.), clicked=True)
    bar.activate.assert_not_called()
    frame(bar, (345., 12.), released=True)
    bar.activate.assert_called_once_with('close', bar.surface.window)


def test_release_off_the_button_cancels(bar):
    frame(bar, (340., 10.), clicked=True)
    frame(bar, (310., 10.), released=True)        # on the other button
    frame(bar, (200., 100.), clicked=True)
    frame(bar, (340., 10.), released=True)        # pressed elsewhere, released on a button
    bar.activate.assert_not_called()


def test_buttons_are_rects_on_the_draw_list_with_hover_and_press(bar):
    frame(bar, (200., 150.))
    rest = [call.args for call in bar.list.add_rect_filled.call_args_list]
    assert [args[:4] for args in rest] == [button[2] for button in BUTTONS]
    assert bar.list.add_text.call_count == len(BUTTONS)
    bar.list.reset_mock()
    frame(bar, (340., 10.))
    hover = [call.args for call in bar.list.add_rect_filled.call_args_list]
    assert hover[0][4] == rest[0][4] and hover[1][4] != rest[1][4]
    bar.list.reset_mock()
    frame(bar, (340., 10.), clicked=True)
    press = [call.args for call in bar.list.add_rect_filled.call_args_list]
    assert press[1][4] not in (rest[1][4], hover[1][4])
    Melty.cache.mask_mark_rect.assert_not_called()                # nothing of the old pass


def test_layout_is_built_once_until_what_it_depends_on_changes(bar, monkeypatch):
    for _ in range(3):
        frame(bar, (200., 150.))
    assert bar.layout.call_count == 1
    bar.pointer.size = (500., 300.)
    frame(bar, (200., 150.))
    assert bar.layout.call_count == 2
    monkeypatch.setattr(titlebar, '_maximized', lambda window: True)
    frame(bar, (200., 150.))
    assert bar.layout.call_count == 3
    monkeypatch.setattr(titlebar, 'control_kinds', lambda: (('close',), ()))
    frame(bar, (200., 150.))
    assert bar.layout.call_count == 4


def test_press_on_an_edge_starts_the_resize(bar):
    frame(bar, (399., 150.), clicked=True)
    bar.resize.assert_called_once_with(bar.surface.window, titlebar._SIZE_RIGHT)
    bar.resize.reset_mock()
    frame(bar, (340., 5.), clicked=True)          # a button on the top edge is the button's
    bar.resize.assert_not_called()


def press(bar, at, claimed=False):
    """A left press at `at` after one frame hovering there, as the host's loop feeds it."""
    frame(bar, at)
    if claimed:
        bar.handler.register_hovered('view', ['left_mouse_drag'], priority=0)
    bar.handler.feed_move(*at)
    bar.handler.feed_down('left_mouse', x=at[0], y=at[1])
    Melty.events, _ = bar.handler.process_frame()
    frame(bar, at)


def test_drag_on_the_strip_moves_the_window_once(bar):
    press(bar, (150., 20.))
    bar.move.assert_not_called()                  # a press that never moves stays a click
    bar.handler.feed_move(150.5, 20.)
    frame(bar, (150.5, 20.))
    frame(bar, (180., 40.))
    bar.move.assert_called_once_with(bar.surface.window)


def test_view_that_claims_the_drag_keeps_it(bar):
    press(bar, (150., 20.), claimed=True)
    bar.handler.feed_move(190., 20.)
    frame(bar, (190., 20.))
    bar.move.assert_not_called()


def test_drag_below_the_strip_is_not_a_move(bar):
    press(bar, (150., 200.))
    bar.handler.feed_move(190., 200.)
    frame(bar, (190., 200.))
    bar.move.assert_not_called()


def test_double_click_on_the_strip_maximizes(bar, monkeypatch):
    monkeypatch.setattr(Toggles.Melty, 'disable_double_click_maximize', False)
    frame(bar, (150., 20.))
    Melty.events = {titlebar._STRIP_ID: {'non_blocking_left_mouse_double_clicked': object()}}
    frame(bar, (150., 20.))
    bar.maximize.assert_called_once_with(bar.surface.window)


def test_right_drag_resize_is_offered_off_the_buttons(bar, monkeypatch):
    registered = []

    class Recorder(InputHandler):
        def register_hovered(self, view_id, events, **kwargs):
            registered.append(view_id)

    monkeypatch.setattr(Melty, 'event_handler', Recorder())
    frame(bar, (200., 150.))
    assert registered == [titlebar._RESIZE_ID]
    del registered[:]
    frame(bar, (340., 10.))
    assert registered == []


def test_change_badge_tracks_counts_and_only_reloads_on_release(bar, monkeypatch):
    desktop = titlebar.titlebar_buttons
    monkeypatch.setattr(desktop, 'changes', (23, 1))
    frame(bar, (0., 0.))
    buttons = bar.surface.title_bar.buttons
    assert buttons[-1][0] == 'changes'
    assert {'+23', '-1'} <= {call.args[3] for call in bar.list.add_text.call_args_list}
    left, top, right, bottom = buttons[-1][2]
    assert 0 < left < right < BUTTONS[0][2][0]
    at = ((left + right) / 2, (top + bottom) / 2)
    frame(bar, at, clicked=True)
    bar.activate.assert_not_called()
    frame(bar, at, released=True)
    bar.activate.assert_called_once_with('changes', bar.surface.window)
    assert bar.layout.call_count == 1
    frame(bar, at, clicked=True)
    desktop.changes = None
    frame(bar, at, released=True)
    assert len(bar.surface.title_bar.buttons) == 2
    bar.activate.assert_called_once_with('changes', bar.surface.window)
    bar.wake.assert_not_called()


def test_replacing_a_pressed_badge_cannot_activate_another_control(bar, monkeypatch):
    monkeypatch.setattr(titlebar.titlebar_buttons, 'changes', (1, 2))
    frame(bar, (272., 14.), clicked=True)
    monkeypatch.setattr(titlebar.titlebar_buttons, 'changes', None)
    monkeypatch.setattr(titlebar, 'control_kinds', lambda: ((), ('minimize', 'maximize', 'close')))
    bar.layout.return_value = [('minimize', '-', (200., 4., 230., 28.)),
                               ('maximize', '+', (233., 4., 263., 28.)),
                               ('close', 'x', (266., 4., 296., 28.))]
    frame(bar, (272., 14.), released=True)
    bar.activate.assert_not_called()


def test_change_badge_handles_a_press_and_release_between_frames(bar, monkeypatch):
    monkeypatch.setattr(titlebar.titlebar_buttons, 'changes', (1, 2))
    at = (272., 14.)
    frame(bar, at)
    assert gui_titlebar.hit(bar.surface.title_bar.buttons, *at) == 2
    for start in ((120., 14.), at):
        bar.handler.feed_down('left_mouse', *start)
        bar.handler.feed_up('left_mouse', *at)
        Melty.events, _ = bar.handler.process_frame()
        bar.handler.begin_frame()
        frame(bar, at)
        if start != at:
            bar.activate.assert_not_called()
    bar.activate.assert_called_once_with('changes', bar.surface.window)


def test_change_badge_compacts_before_overlapping_controls(bar, monkeypatch):
    monkeypatch.setattr(titlebar.titlebar_buttons, 'changes', (123456789, 987654321))
    monkeypatch.setattr(titlebar, 'control_kinds', lambda: ((), ('close',)))
    bar.layout.return_value = [('close', 'x', (54., 4., 84., 28.))]
    bar.pointer.size = (88., 100.)
    frame(bar, (0., 0.))
    badge = bar.surface.title_bar.buttons[-1]
    assert badge[0] == 'changes' and 0 <= badge[2][0] < badge[2][2] < 54.
    assert bar.list.add_text.call_count == 2


def test_too_narrow_for_badge_or_fps_keeps_the_controls_clear(bar, monkeypatch):
    monkeypatch.setattr(titlebar.titlebar_buttons, 'changes', (1, 2))
    monkeypatch.setattr(titlebar, 'control_kinds', lambda: (('minimize',), ('close',)))
    bar.layout.return_value = [('minimize', '-', (4., 4., 34., 28.)), ('close', 'x', (54., 4., 84., 28.))]
    bar.pointer.size = (88., 100.)
    monkeypatch.setattr(Toggles, 'show_fps', True)
    monkeypatch.setattr(gui_titlebar.window_api, 'presentation_latency_ms', lambda: None)
    monkeypatch.setattr(Melty, 'font_mgr', None)
    gui_titlebar.draw(bar.surface, bar.list, SimpleNamespace(frame_ms=4.2, fps=120.))
    assert [call.args[3] for call in bar.list.add_text.call_args_list] == ['-', 'x']


def test_idle_frames_ask_for_nothing(bar):
    bar.surface.request_frame = Mock()
    for _ in range(3):
        frame(bar, (200., 150.))
    bar.wake.assert_not_called()
    bar.surface.request_frame.assert_not_called()


def test_os_frame_leaves_only_what_the_app_adds(bar, monkeypatch):
    monkeypatch.setattr(titlebar, 'sync_decoration', lambda window: False)
    frame(bar, (150., 20.), clicked=True)
    bar.layout.assert_not_called()
    bar.list.add_rect_filled.assert_not_called()
    bar.resize.assert_not_called()


def test_fps_readout_ignores_input_wait_but_counts_slow_renders(bar, monkeypatch):
    monkeypatch.setattr(Toggles, 'show_fps', True)
    monkeypatch.setattr(gui_titlebar.window_api, 'presentation_latency_ms', lambda: None)
    overlay = Mock()
    monkeypatch.setattr(Melty, 'overlay_top_channel', overlay)
    monkeypatch.setattr(Melty, 'font_mgr', None)

    def rate(interval, frame_ms=2.5):
        bar.pointer.delta_time = interval
        gui_titlebar.draw(bar.surface, bar.list, SimpleNamespace(frame_ms=frame_ms, fps=400.))
        texts = [call.args[3] for call in bar.list.add_text.call_args_list]
        assert texts[-2:] == ['400 potential', f'{frame_ms:.1f} ms']
        return texts[-3]

    assert rate(1 / 60, 0.) == '— fps'
    assert rate(1 / 120) == '120 fps'
    assert rate(5.) == '120 fps'
    assert rate(1 / 120) == '120 fps'
    window = SimpleNamespace(refresh=1 / 120, frame_at=10.)
    monkeypatch.setattr(Melty, 'glfw_window', window)
    for gap in (2, 3, 5, 2, 4):
        monkeypatch.setattr(Melty, '_frame_draw_start', 10. + (gap - 1) / 120)
        assert rate(gap / 120) == '120 fps'
    # A late frame callback means the window was still busy.
    window.frame_at = Melty._frame_draw_start - .001
    assert rate(2 / 120) == '90 fps'
    assert rate(.083333, 82.) == '34 fps'
    overlay.assert_not_called()
    pill = bar.list.add_rect_filled.call_args_list[-1].args
    assert pill[2] <= BUTTONS[0][2][0]            # ends before the right group


def test_fps_uses_imgui_average_and_recovers_while_idle_gap_is_still_in_it(monkeypatch):
    from meltygui import imgui

    monkeypatch.setattr(gui_titlebar.window_api, 'presentation_latency_ms', lambda: None)
    monkeypatch.setattr(Melty, 'font_mgr', None)
    bar, counter = gui_titlebar.Bar(), SimpleNamespace(fps=400., frame_ms=2.5)
    io = imgui.get_io()
    previous = io.delta_time
    draw = Mock()

    def frame(interval):
        io.delta_time = interval
        imgui.new_frame()
        draw.reset_mock()
        gui_titlebar.paint_fps(bar, draw, 520, counter)
        imgui.end_frame()
        return draw.add_text.call_args_list[0].args[-1]

    try:
        for _ in range(120):
            label = frame(1 / 120)
        assert label == f'{io.framerate:.0f} fps' == '120 fps'
        assert frame(5.) == '120 fps'
        assert io.framerate < 30
        assert frame(1 / 120) == '120 fps'
        for _ in range(60):
            label = frame(1 / 60)
        assert label == '80 fps'
        for _ in range(60):
            label = frame(1 / 60)
        assert label == f'{io.framerate:.0f} fps' == '60 fps'
    finally:
        io.delta_time = previous
