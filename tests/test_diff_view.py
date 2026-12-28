"""Reading a call's returned state, through movement, replacement and retirement."""
from concurrent.futures import Future
from pathlib import Path
from runpy import run_path

from editor_host import Host

from meltygui import Source, gui
from meltygui.core.rendering.gui_imgui_input import WHEEL_PIXELS
from meltygui.core.rendering.retained_gui_prototype import RetainedGui
from meltygui.core.runtime.background import Background
from meltygui.rust import draw_button, draw_diff
from meltygui.view.common.diff_view import draw_ribbon, edits

EDITOR = Path(__file__).parents[1] / 'tools' / 'editor'


def sample():
    def ramp(name, count):
        return ''.join(f'{name}_{i:02} = {i / count:.4f}\n' for i in range(count))

    shared = ramp('shadow', 26)
    common = ramp('mid', 35)
    tail = ramp('highlight', 49)
    old = '"""Camera response"""\nEXPOSURE = 1.0\n\ndef expose(x):\n    return x * EXPOSURE\n\n'
    new = '"""Camera response"""\nEXPOSURE = 1.5\n\ndef expose(x):\n    y = x * EXPOSURE\n    return max(0, y) ** 1.2\n\n'
    return (Source(old + shared + common + ramp('legacy', 47) + tail, 'before.py'),
            Source(new + shared + ramp('toe', 72) + common + tail, 'after.py'))


def test_read_exact_copy_and_replay():
    cache = RetainedGui(graphics=False)
    seen = []
    nodes = {}

    @cache.gui(width=30, height=20)
    def producer(input_value):
        nodes[input_value] = cache.current

    @cache.gui(width=200, height=100, listen=(), through=True)
    def reader(first, other):
        seen.append((first.input_value, first.here, other.here))

    @cache.gui(width=200, height=100)
    def scene(show=True):
        a = producer(1, key='a', left=12, return_extras=True)[2]
        b = producer(2, key='b', left=60, return_extras=True)[2]
        producer(3, key='c', left=90)
        if show:
            reader(a, b, left=4, top=0)

    try:
        scene()
        cache.flush()
        assert seen == [(1, (8, 0, 30, 20), (56, 0, 30, 20))]
        cache.invalidate_id(nodes[3])
        cache.flush()
        assert len(seen) == 1
        cache.invalidate_id(nodes[1])
        cache.flush()
        assert len(seen) == 1  # Neither the scalar nor its box changed.
        cache.states[nodes[2]].top = 20
        cache.flush()
        assert seen[-1][-1] == (56, 20, 30, 20)
        cache.flush()
        assert len(seen) == 2
        scene(False)
        cache.flush()
        assert not cache.through
    finally:
        cache.close()


def test_ribbons_follow_editor_input_between_seams_and_reverse():
    old, new = sample()
    marks = []
    host = Host(draw_diff, before=old, after=new, mark=lambda *args: marks.append(args),
                left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        assert marks[0][0] == 'replace' and marks[0][1].source is old
        a, b = (next(iter(s.sessions)).handle for s in (old, new))
        line = a.line_height
        left, right = (120, 100), (600, 100)
        marks.clear()
        host.frame(left, wheel=-50 * line / WHEEL_PIXELS)
        host.frame()
        assert a.scroll[1] == 32 * line and b.scroll[1] == 50 * line
        assert marks[-1][0] == 'insert' and marks[-1][1].top == marks[-1][1].bottom
        host.frame(right, wheel=-100 * line / WHEEL_PIXELS)
        host.frame()
        assert b.scroll[1] == 140 * line and a.scroll[1] == 77 * line
        assert marks[-1][0] == 'delete'
        host.frame(left, wheel=100 * line / WHEEL_PIXELS)
        host.frame()
        assert a.scroll[1] == 32 * line and b.scroll[1] == 50 * line
        host.frame(right, wheel=50 * line / WHEEL_PIXELS)
        host.frame()
        assert a.scroll[1] == b.scroll[1] == 0
        host.click(*left)
        host.frame(text='Z')
        assert 'Z' in old.text and 'Z' not in new.text
        assert host.result == (True, old)
        host.click(*right)
        host.frame(text='Y')
        assert 'Y' in new.text and 'Y' not in old.text
        assert host.result == (False, old)
    finally:
        host.close()


def test_file_sources_follow_edits_and_scroll(tmp_path):
    from meltygui.model.source_file_model import flush

    text = ''.join(f'gain_{i} = {i}\n' for i in range(80))
    paths = tmp_path / 'before.py', tmp_path / 'after.py'
    for path in paths:
        path.write_text(text)
    old, new = map(Source, paths)
    assert old.text == new.text == text
    marks = []
    host = Host(draw_diff, before=old, after=new, mark=lambda *args: marks.append(args),
                left=0., top=0., width=780., height=390.)
    try:
        new['gain_1'] = 12
        host.frame()
        host.frame()
        assert marks and marks[-1][0] == 'replace'
        assert [(s.source, s.first, s.stop) for s in marks[-1][1:]] == [(s.file, 1, 2) for s in (old, new)]
        host.frame((600, 120), wheel=-2)
        assert [next(iter(s.file.sessions)).handle.scroll[1] for s in (old, new)] == [160, 160]
    finally:
        host.close()
        flush()


def test_ordered_edits_include_both_edges_and_replacements():
    assert list(edits('abcde', 'XabYd')) == [
        ('insert', 0, 0, 0, 1), ('equal', 0, 2, 1, 3), ('replace', 2, 3, 3, 4),
        ('equal', 3, 4, 4, 5), ('delete', 4, 5, 5, 5)]
    assert list(edits('abc', 'abc')) == [('equal', 0, 3, 0, 3)]
    assert list(edits('', 'abc')) == [('insert', 0, 0, 0, 3)]


def test_repeated_lines_without_a_final_newline_keep_the_unchanged_tail():
    old = ['repeat'] * 4500
    new = old[:200] + ['changed'] + old[201:]
    assert [op for op in edits(old, new) if op[0] != 'equal'] == [
        ('replace', 200, 201, 200, 201)]


def test_deep_jump_has_visible_blocks_on_first_frame_both_directions():
    rows = [f'field_{i} = {i}\n' for i in range(1100)]
    extra = [f'added_{i} = {i}\n' for i in range(925)]
    old, new = Source(''.join(rows)), Source(''.join(rows[:91] + extra + rows[91:]))
    host = Host(draw_diff, before=old, after=new, left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        graph = host.cache.graph
        for side in ((120, 100), (620, 100)):
            for wheel in (-183, 183):
                before = {n: graph.info(n)['executions'] for n in graph.nodes()}
                host.frame(side, wheel=wheel)
                assert all(graph.info(n)['executions'] <= before.get(n, 0) + 1 for n in graph.nodes())
                for source in (old, new):
                    ed = next(iter(source.sessions))
                    top = ed.handle.scroll[1]
                    assert ed.shown[0][2] * ed.lh <= top
                    assert sum(ed.shown[-1][2:]) * ed.lh >= top + 390
    finally:
        host.close()


def test_marker_can_place_an_interactive_view_between_the_editors():
    hits = []
    centers = {}

    def mark(kind, old, new):
        draw_ribbon(kind, old, new)
        x = (old.box[0] + old.box[2] + new.box[0]) / 2
        y = (old.top + new.top) / 2
        centers[old.first] = x, y + 12
        delta = (new.stop - new.first) - (old.stop - old.first)
        hit, _ = draw_button(f'{delta:+}', key=(old.first, new.first),
                             left=x-22, top=y, width=44, height=24)
        if hit:
            hits.append((kind, old.first, new.first))

    old, new = sample()
    host = Host(draw_diff, before=old, after=new, mark=mark, left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        host.click(*centers[4])
        assert hits == [('replace', 4, 4)]
    finally:
        host.close()


def test_empty_side_keeps_wheel_motion_and_mapping():
    empty, other = Source(''), Source('x = 1\n' * 70)
    host = Host(draw_diff, before=empty, after=other, left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        host.frame((120, 100), wheel=-4)
        host.frame()
        assert next(iter(other.sessions)).handle.scroll[1] == 320.
        host.frame((600, 100), wheel=4)
        host.frame()
        assert next(iter(other.sessions)).handle.scroll[1] == 0.
    finally:
        host.close()


def test_retired_editors_drop_native_handles_and_restore_scroll():
    old, new = sample()

    @gui
    def scene(show=True):
        if show:
            draw_diff(old, new, left=0., top=0., width=780., height=390.)

    host = Host(scene, show=True, width=780., height=390.)
    try:
        host.frame((120, 100), wheel=-5)
        host.frame()
        editors = [next(iter(s.sessions)) for s in (old, new)]
        offsets = [ed.handle.scroll for ed in editors]
        assert all(y > 0 for x, y in offsets)
        host.frame(show=False)
        assert all(ed.pane is ed.caret is ed.band is None for ed in editors)
        host.frame(show=True)
        host.frame()
        assert all(ed.pane is not None for ed in editors)
        assert [ed.handle.scroll for ed in editors] == offsets
    finally:
        host.close()
    assert all(ed.pane is ed.caret is ed.band is None for ed in editors)


def test_two_pairs_on_the_same_sources_scroll_independently():
    old, new = sample()

    @gui
    def scene():
        draw_diff(old, new, key='top', left=0., top=0., width=780., height=260.)
        draw_diff(old, new, key='bottom', left=0., top=290., width=780., height=260.)

    host = Host(scene, width=780., height=570.)
    try:
        host.frame()
        line = next(iter(old.sessions)).handle.line_height
        host.frame((120, 100), wheel=-2 * line / WHEEL_PIXELS)
        host.frame()
        for source in (old, new):
            assert sorted(s.handle.scroll[1] for s in source.sessions) == [0., 2 * line]
        host.frame((600, 380), wheel=-4 * line / WHEEL_PIXELS)
        host.frame()
        for source in (old, new):
            assert sorted(s.handle.scroll[1] for s in source.sessions) == [2 * line, 4 * line]
    finally:
        host.close()


def test_overview_drives_both_editors_and_follows_the_paused_side_at_idle():
    demo = run_path(str(EDITOR / 'linked_scroll.py'))
    old, new, _ = demo['sample']()
    host = Host(demo['revision'], old=old, new=new, left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        a, b = (next(iter(s.sessions)).handle for s in (old, new))
        host.click(280, 20)
        assert a.scroll[1] == 11 * a.line_height < b.scroll[1]
        track = next(n for n, record in host.cache.records.items() if record[2].__name__ == 'overview')
        count = host.cache.graph.info(track)['executions']
        first = b.scroll[1]
        host.frame((50, 120), wheel=1.)
        assert b.scroll[1] == first - 80 and a.scroll[1] == 11 * a.line_height
        assert host.cache.graph.info(track)['executions'] == count + 1
        host.frame()
        runs = host.cache.executor.runs
        host.frame()
        assert host.cache.executor.runs == runs
    finally:
        host.close()


def test_projection_is_local_and_still_at_idle():
    example = run_path(str(Path(__file__).parents[1] / 'examples/point_pair.py'))
    draw_pair, helix = example['draw_pair'], example['helix']

    cloud = helix(0)
    host = Host(draw_pair, before=cloud, after=cloud, left=0., top=0., width=780., height=390.)
    try:
        host.frame()
        cache = host.cache
        left, right = [cache.states[n] for n, record in cache.records.items() if record[2].__name__ == 'draw_cloud']
        assert left.points == right.points and left.points is not right.points
        host.frame((120, 120), True)
        host.frame((175, 135), True)
        host.frame((175, 135), False)
        assert left.points != right.points
        host.frame()
        count = cache.executor.runs
        host.frame()
        assert cache.executor.runs == count
    finally:
        host.close()


def test_large_edits_coalesce_and_never_show_stale_ranges(monkeypatch):
    jobs, marks = [], []

    def submit(fn, *args):
        job = Future()
        jobs.append((job, fn, args))
        return job

    def finish():
        job, fn, args = jobs.pop()
        job.set_result(fn(*args))

    monkeypatch.setattr(Background, 'submit_io', submit)
    text = 'x = 0\n' * 4500
    old, new = Source(text, 'a.txt'), Source(text, 'b.txt')
    new.splice(0, 0, 'first\n')
    host = Host(draw_diff, before=old, after=new, mark=lambda *args: marks.append(args),
                left=0., top=0., width=780., height=390.)
    try:
        assert len(jobs) == 1 and not marks
        new.splice(0, 0, 'second\n')
        host.frame()
        assert len(jobs) == 1 and not marks
        finish()
        host.frame()
        assert len(jobs) == 1 and not marks
        finish()
        host.frame()
        kind, a, b = marks[-1]
        assert (kind, a.first, a.stop, b.first, b.stop) == ('insert', 0, 0, 0, 2)
        host.frame()
        assert not jobs
    finally:
        host.close()
