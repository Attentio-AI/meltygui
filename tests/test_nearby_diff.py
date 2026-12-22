"""Scroll a pair of real editors in a hidden GL window."""
from editor_host import Host
from examples.nearby_diff import Diff, compare
from examples.scroll_sample import revisions
from meltygui.core.rendering.gui_prototype import _window
from meltygui.editor.editor import Editor


def open_diff(diff):
    def draw():
        compare(diff, left=0., top=0., width=800., height=480.)
        diff.draw(_window.get().cache)
    return Host(draw)


def test_reverse_across_checkpoints(monkeypatch):
    diff = Diff(*revisions())
    host = open_diff(diff)

    windows, draw = [], Editor.window

    def window(ed, y, height):
        windows.append(y)
        draw(ed, y, height)

    monkeypatch.setattr(Editor, 'window', window)
    def scroll(x, steps):
        for _ in range(abs(steps)):
            host.frame((x, 230), wheel=-1 if steps > 0 else 1)
        return diff.pos

    try:
        first = scroll(140, 1)
        assert min(first) > 0 and max(first) == 40
        assert sorted(windows) == sorted(first)
        before = scroll(140, 21)
        after = scroll(140, 7)
        assert after == (before[0], before[1] + 280)
        assert scroll(650, -7) == before
        assert scroll(140, -22) == (0, 0)
    finally:
        host.close()


def test_hidden_line_changes_visible_match():
    # The first three lines look identical across cases. The only match moves.
    for last, end in [('q', (1, 3)), ('z', (3, 3))]:
        diff = Diff('p\nq\nr\nz', 's\nt\nu\n' + last)
        host = open_diff(diff)
        try:
            hunks, _ = diff.nearby(0)
            assert hunks[0] == ('replace', (0, 0), end)
        finally:
            host.close()


def test_empty_pane_drives_the_other_through_a_long_insertion():
    diff = Diff('', 'x\n' * 10000)
    host = open_diff(diff)
    try:
        host.frame((140, 230), wheel=-100.)
        assert diff.pos == (0, 4000)
        assert diff.nearby(0)[0] == [('insert', (0, 0), (0, 10001))]
        host.frame((650, 230), wheel=100.)
        assert diff.pos == (0, 0)
    finally:
        host.close()
