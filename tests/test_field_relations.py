"""Field projections on the real retained graph and editor."""
from time import perf_counter

from editor_host import Host
from meltygui import Source, gui
from meltygui.core.rendering.relations import pairs, paint
from meltygui.editor import syntax
from meltygui.rust import draw_any, draw_editor
from meltygui.state.editor_state import EditorState
from meltygui.view.common.editor_view import FOLD


def visible(host):
    return {key: sorted((a, b)) for key, a, b in pairs(host.cache, (0., 0.))}


def test_source_offsets_follow_edits_folds_and_scoped_roots():
    syntax.tools()
    source = Source('x = 7\nclass Box:\n    x = 7\n    y = 7\ntint = (0.2, 0.4, 0.9)\n')
    state = EditorState()

    def show(scoped=False):
        draw_editor(source, state=state, left=0., top=0., width=380., height=350., fold_defaults=False)
        draw_any(source['Box'] if scoped else source, expand=2, left=400., top=0., width=380., height=350.)

    host = Host(show)
    try:
        source.settle()
        host.frame()
        ed = state.editor
        hits = visible(host)
        assert hits['x',][0][1] == 0
        assert hits['Box', 'x'][0][1] == 2 * ed.lh
        assert hits['Box', 'y'][0][1] == 3 * ed.lh
        assert hits['tint',][0][0] == ed.x(4, 7) - 2 * ed.cw  # include the inline swatch
        source['Box']['x'] = 777
        source.settle()
        host.frame()
        x, _, end, _ = visible(host)['Box', 'x'][0]
        assert end - x == 3 * ed.cw
        host.frame(scoped=True)
        hits = visible(host)
        assert set(hits) == {('Box', 'x'), ('Box', 'y')}
        host.click(ed.gutter - FOLD / 2, 1.5 * ed.lh)
        assert ed.rows.hidden(2) and not visible(host)
        host.click(ed.gutter - FOLD / 2, 1.5 * ed.lh)
        assert visible(host) == hits
    finally:
        host.close()
        source.close()


def test_equal_dictionary_is_not_an_alias():
    data = {1: 7, '1': 7}

    def show(other=None):
        draw_any(data, name='first', width=350., height=200.)
        draw_any(other, name='second', left=400., width=350., height=200.)

    host = Host(show, other=data)
    try:
        hits = visible(host)
        assert set(hits) == {(1,), ('1',)}
        assert hits[1,][0][1] != hits['1',][0][1]
        host.frame(other=data.copy())
        assert not visible(host)
    finally:
        host.close()


def test_same_scalar_same_reads_different_route():
    data = {'one': 7, 'two': 7}

    @gui
    def readout(input_value: int, owner=None, field='', cache=None):
        cache.relate(owner, lambda keys: {path: None for path in keys if path == (field,)})

    def show(reverse=False, declared=False):
        draw_any(data, width=350., height=200.)
        a, b = data['one'], data['two']
        key = 'two' if reverse else 'one'
        readout(b if reverse else a, owner=data if declared else None, field=key if declared else '',
                left=400., width=350., height=80.)

    host = Host(show)
    try:
        for declared in (False, True, False):
            for reverse in (False, True):
                host.frame(reverse=reverse, declared=declared)
                expected = {('two' if reverse else 'one',)} if declared else set()
                assert set(visible(host)) == expected
    finally:
        host.close()


def test_presentation_never_runs_view_bodies():
    import meltygui_imgui as imgui
    from conftest import begin_frame, end_frame

    source = Source(''.join(f'slot_{i} = 7\n' for i in range(80)))

    def show():
        draw_editor(source, left=0., top=0., width=380., height=550.)
        draw_any(source, left=400., top=0., width=380., height=550.)

    host = Host(show)
    try:
        source.settle()
        host.frame()
        cache = host.cache
        count = len(visible(host))
        assert 10 < count < 80
        before = cache.executor.runs
        begin_frame()
        try:
            dl = imgui.get_foreground_draw_list()
            for name, mouse, all_fields in [('away', (-5, -5), False), ('one', (500, 8), False),
                                            ('all', (-5, -5), True)]:
                start = perf_counter()
                for _ in range(15):
                    paint(cache, dl, (0, 0), mouse, all_fields)
                print(f'{count} visible, {name}: {(perf_counter()-start)*1e6/15:.1f} us per overlay')
        finally:
            end_frame()
        assert cache.executor.runs == before
    finally:
        host.close()
        source.close()
