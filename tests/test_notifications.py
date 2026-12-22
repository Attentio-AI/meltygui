from collections import defaultdict, deque

from meltygui import imgui
from meltygui.core.diagnostics import notifications


def test_worker_wake_during_notification_paint(monkeypatch):
    center = notifications.NotificationCenter
    monkeypatch.setattr(center, 'tagged_notifications', defaultdict(deque))
    monkeypatch.setattr(center, 'live_values', {})
    monkeypatch.setattr(notifications, '_scroll_state', {})
    tag = 'request_render'
    notifications.notify('editor', tag=tag, jump=('example.py', 12))

    def wake(path):
        notifications.notify('diff ready', tag=tag)

    monkeypatch.setattr(notifications, '_file_tint', wake)
    imgui.new_frame()
    try:
        notifications.draw_notifications()
        assert len(center.tagged_notifications[tag]) == 2
    finally:
        imgui.end_frame()
