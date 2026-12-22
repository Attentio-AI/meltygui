"""Relationships use addresses and the presentation geometry of this frame."""
from concurrent.futures import Future

import pytest

from meltygui.core.rendering.links import Frame, crop
from meltygui.editor.document import Document
from meltygui.editor.editor import Editor
from meltygui.editor.links import Background, Page, changes, replace_lines
from meltygui.model.source_model import Source


def test_direct_indexing_follows_the_field_across_reverse_order():
    from meltygui.core.rendering.links import access

    def draw(value, **kwargs):
        return access(view)

    def view(settings):
        name = 'height'
        return (draw(settings[name], key=name), draw(settings['width']),
                draw(settings['width'] + 1), draw(settings['group']['size']))

    assert view(dict(width=12, height=12, group=dict(size=12))) == (
        ('height',), ('width',), None, ('group', 'size'))


def test_far_apart_viewports_project_both_visible_ranges():
    editor = Editor('line\n' * 200)
    page = Page(editor)
    changes = [('replace', (x, x+1), (x, x+1)) for x in range(200)]
    first = Frame((0, 0), (0, 0, 500, 5 * editor.lh))
    last = Frame((500, -188 * editor.lh), (500, 0, 1000, 5 * editor.lh))
    visible = page.visible(changes, 1, first) | page.visible(changes, 2, last)
    assert 0 in visible and 190 in visible and 100 not in visible
    editor.close()

def test_two_equal_literals_on_one_row_move_and_clip_independently():
    text = 'LEVEL = {"gain": 12, "bias": 12}\n'
    source = Source(text, 'level.py')
    row = source.tree['LEVEL']
    editor = Editor(source=source)
    page = Page(editor)
    frame = Frame((30, 40), (30, 40, 600, 200))
    gain = page.field(source, ('LEVEL', 'gain'), frame)
    bias = page.field(row, ('bias',), frame)
    assert gain.box[0] == 30 + editor.x(0, text.index('12'))
    assert bias.box[0] == 30 + editor.x(0, text.rindex('12'))
    assert crop(gain, Frame((30, 40), (bias.box[0], 40, 600, 200))).box is None
    row['gain'] = 12000
    editor.sync()
    moved = page.field(source, ('LEVEL', 'bias'), frame)
    assert moved.box[0] == bias.box[0] + 3 * editor.cw
    editor.close()


def test_retire_stale_diff_before_another_result(monkeypatch):
    jobs, wakes = [], []

    def submit(task):
        work = Future()
        jobs.append((work, task))
        return work

    monkeypatch.setattr(Background, 'submit_io', submit)
    left, right = Page(Editor('first')), Page(Editor('second'))
    def compare():
        return left.compare(right, lambda: wakes.append(True))
    assert not compare()
    first, read = jobs.pop()
    right.ed.source.put('first\nmore')
    right.ed.sync()
    assert not compare() and not jobs
    first.set_result(read())
    assert not compare() and len(jobs) == 1
    last, read = jobs.pop()
    last.set_result(read())
    assert compare() == (('insert', (1, 1, []), (1, 2, [])),)
    assert len(wakes) == 2 and not jobs
    left.ed.close()
    right.ed.close()


@pytest.mark.parametrize('a,b', [
    ('', 'one'), ('one', ''), ('first', 'first\n'), ('first\n', 'first'),
    ('zero\none\ntwo', 'one\nchanged\ntwo\n'), ('one\ntwo', 'one'), ('one', 'one\ntwo'),
    ('one\na\nb\ntwo', 'one\nx\ntwo'), ('one\n', 'one\n\n'),
])
def test_copy_each_change_in_either_direction(a, b):
    for old, new in ((a, b), (b, a)):
        doc = Document(old)
        for _, (start, end, _), (i, j, _) in reversed(list(changes(old, new))):
            replace_lines(doc, start, end, new.split('\n')[i:j])
        assert doc.text == new
