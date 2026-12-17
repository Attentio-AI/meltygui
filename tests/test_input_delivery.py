"""Input deliveries keep their tile ids and wake the right cached consumers."""
from types import SimpleNamespace
from unittest.mock import Mock
import pytest

from meltygui.core.input.input_handler import InputHandler


def test_pass_through_deliveries_own_separate_tile_ids():
    handler = InputHandler()
    handler.register_hovered('child', ['non_blocking_right_mouse_clicked'], 0, tile_id='child-tile')
    handler.register_hovered('parent', ['right_mouse_clicked'], 1, tile_id='parent-tile')
    handler.feed_down('right_mouse', 10, 10)
    handler.feed_up('right_mouse', 10, 10)
    events = handler.process_frame()[0]
    child = events['child']['non_blocking_right_mouse_clicked']
    parent = events['parent']['right_mouse_clicked']
    assert child.tile_id == 'child-tile'
    assert parent.tile_id == 'parent-tile'
    assert child is not parent


def test_hover_keeps_non_invalidating_sentinel():
    handler = InputHandler()
    handler.register_hovered('text', ['cursor_hover'], tile_id='text-tile')
    event = handler.process_frame()[0]['text']['cursor_hover']
    assert event.tile_id == 'hovered'


def test_click_invalidates_ancestors_even_after_hover(monkeypatch):
    from meltygui.core import melty
    from meltygui.core.melty import Melty
    from meltygui.core.input.input_handler import InputEvent
    invalidate = Mock()
    monkeypatch.setattr(Melty, 'cache', SimpleNamespace(invalidate=invalidate))
    monkeypatch.setattr(Melty, 'on_scroll', False)
    monkeypatch.setattr(Melty, 'space_mouse_drag', False)
    monkeypatch.setattr(melty.imgui, 'is_mouse_down', lambda button: False)
    monkeypatch.setattr(Melty, 'events', {'text': {
        'cursor_hover': InputEvent('cursor', None, 'hovered'),
        'right_mouse_clicked': InputEvent('right_mouse', 'clicked', 'text-tile'),
        'right_mouse_up': InputEvent('right_mouse', 'up', 'text-tile'),
    }})
    Melty.invalidate_event_targets()
    invalidate.assert_called_once_with('text-tile', force=True)
    invalidate.reset_mock()
    Melty.events['text'] = {'cursor_hover': InputEvent('cursor', None, 'hovered')}
    Melty.invalidate_event_targets()
    invalidate.assert_not_called()


def test_native_first_press_wakes_cached_consumer_without_waking_held_drag(monkeypatch):
    from meltygui.core import melty
    from meltygui.core.melty import Melty
    from meltygui.core.input.input_handler import InputEvent
    invalidate = Mock()
    monkeypatch.setattr(Melty, 'cache', SimpleNamespace(invalidate=invalidate))
    monkeypatch.setattr(Melty, 'native_surface', object())
    monkeypatch.setattr(Melty, 'on_scroll', False)
    monkeypatch.setattr(Melty, 'space_mouse_drag', False)
    monkeypatch.setattr(melty.imgui, 'is_mouse_down', lambda button: button == 0)
    monkeypatch.setattr(Melty, 'events', {'text': {
        'left_mouse_down': InputEvent('left_mouse', 'down', 'text-tile'),
        'left_mouse_drag': InputEvent('left_mouse', 'dragged', 'drag-tile'),
    }})
    Melty.invalidate_event_targets()
    invalidate.assert_called_once_with('text-tile', force=True)
    invalidate.reset_mock()
    del Melty.events['text']['left_mouse_down']
    Melty.invalidate_event_targets()
    invalidate.assert_not_called()
    monkeypatch.setattr(Melty, 'native_surface', None)
    Melty.events['text']['left_mouse_down'] = InputEvent('left_mouse', 'down', 'text-tile')
    Melty.invalidate_event_targets()
    invalidate.assert_not_called()


@pytest.mark.parametrize('action', ['up', 'clicked', 'double_clicked',
                                  'drag_released', 'double_drag_released'])
def test_native_release_wakes_cached_consumer_during_recent_scroll(monkeypatch, action):
    from meltygui.core import melty
    from meltygui.core.melty import Melty
    from meltygui.core.input.input_handler import InputEvent
    invalidate = Mock()
    monkeypatch.setattr(Melty, 'cache', SimpleNamespace(invalidate=invalidate))
    monkeypatch.setattr(Melty, 'native_surface', object())
    monkeypatch.setattr(Melty, 'on_scroll', True)
    monkeypatch.setattr(Melty, 'space_mouse_drag', False)
    monkeypatch.setattr(melty.imgui, 'is_mouse_down', lambda button: False)
    monkeypatch.setattr(Melty, 'events', {'control': {
        'edge': InputEvent('left_mouse', action, 'control-tile'),
        'held': InputEvent('left_mouse', 'held', 'held-tile'),
        'drag': InputEvent('left_mouse', 'dragged', 'drag-tile'),
    }})
    Melty.invalidate_event_targets()
    invalidate.assert_called_once_with('control-tile', force=True)
