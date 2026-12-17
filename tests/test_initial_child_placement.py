"""Initial placement snaps; a later move keeps normal movement."""
from meltygui.core.windowing import geometry_feed as feed


def test_initial_commit_capability_guard_and_normal_move(monkeypatch):
    scripts = []
    monkeypatch.setattr(feed, 'backend', lambda: 'hyprland')
    monkeypatch.setattr(feed, '_window_by_title', lambda _: {'address': '0x123'})
    monkeypatch.setattr(feed, 'hypr_config_is_lua', lambda: True)
    monkeypatch.setattr(feed, 'hypr_honors_geometry', lambda: True)
    monkeypatch.setattr(feed, '_hypr_eval', lambda script, _: scripts.append(script) or True)
    assert feed.place_window('child', (130, 240, 720, 640), resize=False, initial=True)
    assert 'if hl.dsp.window.resize_on_commit and not w.xwayland' in scripts[-1]
    assert 'width = 720, height = 640, dx = 130 - p.x, dy = 240 - p.y' in scripts[-1]
    assert feed.place_window('child', (230, 340, 720, 640), resize=False)
    assert 'resize_on_commit' not in scripts[-1]
    assert 'window.move' in scripts[-1]
