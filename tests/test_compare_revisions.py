"""examples/compare_revisions.py: a third view that relates two real editors (`shown`, `Pane.scroll_to`, `Pane.put`)."""
import runpy
from pathlib import Path

import pytest

import meltygui
from editor_host import Host
from meltygui import Source, columns
from meltygui.core.rendering.gui_prototype import gui
from meltygui.rust import draw_editor

OLD = ''.join(f'line {n}\n' for n in range(200))
NEW = OLD.replace('line 60\n', 'line 60\n' + ''.join(f'added {n}\n' for n in range(100))).replace('line 150\n', 'LINE 150\n')
OVER_OLD, OVER_STRIP, OVER_NEW = (150, 300), (400, 300), (650, 300)


def build(monkeypatch, texts, height, editors=True):
    # The real example, without its OS window: its root is a plain view then.
    monkeypatch.setattr(meltygui, 'os_window', lambda **kw: gui)
    demo = runpy.run_path(str(Path(__file__).parents[1] / 'examples/compare_revisions.py'))
    old, new = Source(texts[0], 'old.txt'), Source(texts[1], 'new.txt')

    @gui
    def root(input_value, editors=True):
        with columns(('old', 'changes', 'new'), fixed=(None, 92, None), padding=0) as panes:
            with panes.cell('old'):
                if editors:
                    draw_editor(old, language=None)
            with panes.cell('changes'):
                demo['changes'](old, new)
            with panes.cell('new'):
                if editors:
                    draw_editor(new, language=None)

    host = Host(root, input_value=None, name='root', left=0., top=0., width=800., height=height, editors=editors)
    host.old, host.new, host.demo = old, new, demo
    if editors:
        settle(host)
    return host


@pytest.fixture(params=[True])
def app(monkeypatch, request):
    host = build(monkeypatch, (OLD, NEW), 600., request.param)
    yield host
    host.close()


@pytest.fixture
def common(monkeypatch):
    """The shared 170 and 196 line sample, in an 800 by 480 window."""
    sample = Path(__file__).parents[1] / '.essential/transfer/revisions.py'
    if not sample.exists():
        pytest.skip('the shared sample is not in this checkout')
    host = build(monkeypatch, runpy.run_path(str(sample))['revisions'](), 480.)
    yield host
    host.close()


def nodes(host, name):
    return [node for node, record in host.cache.records.items() if record[2].__name__ == name]


def link(host):
    return host.cache.states[nodes(host, 'changes')[0]].link


def settle(host):
    """Frames until the changes are read (their thread is waited for, not slept for) and nothing asks for another."""
    for _ in range(40):
        host.frame()
        found = link(host) if nodes(host, 'changes') else None
        if found is not None and found.reading is not None:
            found.reading.result()
        elif found is not None and found.read is not None and not host.cache.later and not host.cache.woken:
            return
    raise AssertionError('the comparison did not settle')


def runs(host):
    return {name: sum(host.cache.graph.info(node)['executions'] for node in nodes(host, name))
            for name in ('draw_editor', 'changes')}


def scrolls(host):
    return [session.handle.scroll[1] for session in (*host.old.sessions, *host.new.sessions)]




def test_compare_joins_changes_over_a_shared_blank_line(app):
    ops, marks = app.demo['compare']('a\nkeep b here\n\nkeep c here\nd\n', 'a\nkeep B here\n\nkeep C here\nd\n')
    assert ops == [('equal', 0, 1, 0, 1), ('replace', 1, 4, 1, 4), ('equal', 4, 6, 4, 6)]
    assert [line for line, mark in marks[0] if mark.shape == 'band'] == [1, 2, 3]
    assert [(line, mark.low, mark.high) for line, mark in marks[1] if mark.shape == 'wash'] == [(1, 5, 6), (3, 5, 6)]


def test_both_editors_wear_the_changes(app):
    found = link(app)
    assert [op for op in found.ops if op[0] != 'equal'] == [('insert', 61, 61, 61, 161), ('replace', 150, 151, 250, 251)]
    old, new = (next(iter(source.sessions)) for source in (app.old, app.new))
    assert len(old.marks['changes']) == 2 and old.marks['changes'].on(150)[0][1].shape == 'band'
    assert len(new.marks['changes'].on(61, 160)) == 100


def test_an_editor_that_scrolls_leads_the_other_in_the_same_frame_and_no_view_runs_twice(app):
    before = runs(app)
    app.cache.executor.end_frame()
    app.frame(OVER_NEW, wheel=-30)                              # 1200 px down the new text: into the lines only it has
    old, new = scrolls(app)
    assert new == 1200. and 0. < old < 1200.
    assert runs(app) == {'draw_editor': before['draw_editor'] + 2, 'changes': before['changes'] + 1}
    assert app.cache.executor.end_frame() is None               # one run each: the picture is of this frame's scroll
    app.frame()                                                 # the one look the third view takes after the follower ran
    assert runs(app) == {'draw_editor': before['draw_editor'] + 2, 'changes': before['changes'] + 2}
    assert scrolls(app) == [old, new]


def test_the_wheel_over_the_text_that_lacks_a_change_moves_the_other_through_it(app):
    app.frame(OVER_OLD, wheel=-4)
    app.frame()
    old, new = scrolls(app)
    before = runs(app)
    app.cache.executor.end_frame()
    for _ in range(5):                                          # 600 px on: the old text reaches the added lines on the way
        app.frame(OVER_OLD, wheel=-3)
        assert app.cache.executor.end_frame() is None           # held back before it drew: no view ran twice
    held, moved = scrolls(app)
    assert moved == new + 600. and held < old + 600.            # every notch moved the comparison as far as it turned
    app.frame(OVER_OLD, wheel=-3)
    assert scrolls(app) == [held, moved + 120.]                 # inside them the old text waits
    assert runs(app)['draw_editor'] == before['draw_editor'] + 12
    for _ in range(6):
        app.frame(OVER_OLD, wheel=3)
    app.frame()
    assert scrolls(app) == [old, new]                           # and back the same way


def test_nothing_runs_when_idle(app):
    app.frame(OVER_NEW, wheel=-10)
    app.frame()
    before = runs(app), app.cache.executor.runs
    for _ in range(5):
        app.frame()
    assert (runs(app), app.cache.executor.runs) == before


def test_the_wheel_over_the_strip_moves_through_the_comparison_and_the_shorter_side_waits(app):
    app.frame(OVER_STRIP, wheel=-20)                            # well into the 100 added lines
    app.frame()
    old, new = scrolls(app)
    app.frame(OVER_STRIP, wheel=-5)
    assert scrolls(app) == [old, new + 200.]                    # the old text has nothing of them: it waits
    app.frame(OVER_STRIP, wheel=5)
    assert scrolls(app) == [old, new]                           # and back the same way


@pytest.mark.parametrize('app', [False], indirect=True)
def test_without_the_editors_the_strip_waits_and_finds_them_when_they_come(app):
    app.frame()
    assert not app.old.sessions and link(app).read is None      # nothing to relate: it drew nothing and read nothing
    app.arguments['editors'] = True
    settle(app)
    assert [op[0] for op in link(app).ops if op[0] != 'equal'] == ['insert', 'replace']


def test_an_edit_in_either_text_is_followed(app):
    app.old.splice(0, 0, 'zero\n')
    settle(app)
    assert link(app).ops[0] == ('delete', 0, 1, 0, 0)
    assert next(iter(app.old.sessions)).marks['changes'].on(0)[0][1].shape == 'band'




@pytest.mark.parametrize('start', [0, 1])
def test_ordinary_wheel_motion_over_either_editor_comes_back_to_the_top(common, start):
    over = (OVER_OLD, OVER_NEW)
    assert scrolls(common) == [0., 0.]
    seen, steps = [scrolls(common)], [(start, -1)] * 22 + [(start, -1)] * 7 + [(1 - start, 1)] * 7 + [(start, 1)] * 22
    common.cache.executor.end_frame()
    for side, wheel in steps:
        common.frame(over[side], wheel=wheel)
        assert common.cache.executor.end_frame() is None        # no view ran twice
        seen.append(scrolls(common))
    # No row is skipped: neither text ever moves further in a frame than the wheel turned.
    assert max(abs(b - a) for before, after in zip(seen, seen[1:]) for a, b in zip(before, after)) <= 40.
    assert scrolls(common) == [0., 0.]                          # the same from either side
    common.frame()
    assert scrolls(common) == [0., 0.]


@pytest.mark.parametrize('start', [0, 1])
def test_the_two_texts_are_level_after_every_wheel_step(common, start):
    over = (OVER_OLD, OVER_NEW)
    for side, wheel in [(start, -1)] * 60 + [(1 - start, 1)] * 60:
        common.frame(over[side], wheel=wheel)
        old, new = scrolls(common)
        spans, t = link(common).spans, link(common).t
        # Each is where the comparison's place puts it, within its own range: whole pixels, as an editor scrolls.
        wanted = [int(max(y - .4 * 480., 0.)) for y in common.demo['where'](spans, t)]
        reach = [next(iter(source.sessions)).reach for source in (common.old, common.new)]
        assert [old, new] == [min(float(want), far) for want, far in zip(wanted, reach)]


@pytest.mark.parametrize('start', [0, 1])
def test_steps_of_a_fraction_of_a_pixel_keep_the_texts_together(common, start):
    over = (OVER_OLD, OVER_NEW)
    for _ in range(6):
        common.frame(over[start], wheel=-1)                     # off the top, in text both have
    common.frame()
    began, errors = scrolls(common), 0
    for step in range(80):
        common.frame(over[start], wheel=(-.375 if step % 2 == 0 else .375) / 40.)
        old, new = scrolls(common)
        errors += (old - began[0]) != (new - began[1])
    assert errors == 0
    assert scrolls(common) == began
