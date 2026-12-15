"""Wave A6. GL event tests for real collection rows and named flow calls."""
from copy import deepcopy

import pytest
from editor_host import Host
from test_gui_collection_keys import ROW, frames, typed
from meltygui import gui, style
from meltygui.rust import draw_any, draw_button, draw_dropdown
from meltygui.view.common.dict_view import Tree

SHOT = {'Scene': 'Blue hour', 'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
        'Grade': {'Exposure': 0.65}}


def rules():
    return {'Exposure': style(hidden=True), 'Aperture': style(branch='Lens'), 'Focus': style(branch='Lens')}


@pytest.fixture
def host():
    hosts = []

    def mount(view, data, **args):
        made = Host(view, input_value=data, **args)
        hosts.append(made)
        made.cache.executor.end_frame()
        return made

    yield mount
    for made in hosts:
        made.close()


def show(input_value, tree, table, height=260.0, levels=3, **arguments):
    with style(inside=table):
        return draw_any(input_value, tree=tree, name='shot', expand=levels, left=0.0, top=0.0,
                        width=400.0, height=height, **arguments)


def labels(tree):
    return [str(node.keys[i]) for _, node, i in tree.rows.window(0, 30)]


def click(made, row, x=24.0):
    assert frames(made, *[dict(position=(x, ROW * (row + 0.5)), down=down) for down in (True, False)]) == []
    assert made.result[0] is False


def test_camera(host):
    tree = Tree()
    data = deepcopy(SHOT)
    focus = data['Camera']['Focus']
    made = host(show, data, tree=tree, table={})
    plain = labels(tree)
    assert frames(made, {'table': rules()}) == []
    assert made.result == (False, data)
    assert labels(tree) == ['Scene', 'Camera', 'Lens', 'Aperture', 'Focus', 'Tracking', 'Distance', 'Grade']
    click(made, 2)
    assert labels(tree) == ['Scene', 'Camera', 'Lens', 'Grade']
    click(made, 5, 220)
    assert focus['Tracking'] is True
    data['Camera'] = dict(reversed(data['Camera'].items()), ISO=400)
    made.cache.invalidate(data)
    assert frames(made, {}) == []
    assert labels(tree) == ['Scene', 'Camera', 'Lens', 'ISO', 'Grade']
    click(made, 2)
    assert labels(tree)[3:8] == ['Focus', 'Tracking', 'Distance', 'Aperture', 'ISO']
    assert frames(made, *typed(5, '19.5')) == []
    assert data['Camera']['Focus'] is focus and focus['Distance'] == 19.5
    assert made.frame(table={})[1] is data
    assert labels(tree) == plain[:2] + ['Focus', 'Tracking', 'Distance', 'Aperture', 'ISO'] + plain[-2:]


def test_copies_path_single_and_open_precedence(host):
    trees = Tree(), Tree()
    data = [deepcopy(SHOT), deepcopy(SHOT)]

    def pair(input_value, table):
        with style(inside=table):
            for at, shot in enumerate(input_value):
                draw_any(shot, tree=trees[at], name=str(at), expand=3, left=at * 400.0, top=0.0,
                         width=400.0, height=255.0)
        return False, input_value

    table = {('0', 'Exposure'): style(hidden=True), ('Camera', 'Aperture'): style(branch='Lens')}
    made = host(pair, data, table=table)
    assert 'Exposure' not in labels(trees[0]) and 'Exposure' in labels(trees[1])
    click(made, 2)
    assert 'Aperture' not in labels(trees[0]) and 'Aperture' in labels(trees[1])
    assert 'Distance' in labels(trees[0])
    made.frame(table=table | {('0', 'Camera'): style(branch='All', hidden=True)})
    assert labels(trees[0]) == ['Scene', 'Grade']
    made.frame(table=table)
    assert labels(trees[0])[1:4] == ['Camera', 'Lens', 'Focus']
    assert data == [SHOT, SHOT]


def test_split_runs_and_old_state(host):
    tree = Tree()
    tree.__dict__.pop('folds', None)
    data = {'Aperture': 2.8, 'ISO': 80, 'Focus': {}, 'Other': {'Aperture': 3.2, 'Focus': {}}}
    made = host(show, data, tree=tree, table=rules())
    assert labels(tree) == ['Lens', 'Aperture', 'ISO', 'Lens', 'Focus', 'Other', 'Lens', 'Aperture', 'Focus']
    click(made, 0)
    click(made, 2)
    assert labels(tree) == ['Lens', 'ISO', 'Lens', 'Other', 'Lens', 'Aperture', 'Focus']
    made.frame(input_value={})
    assert tree.rows.count == 0
    made.frame(input_value=data)
    assert labels(tree)[:4] == ['Lens', 'ISO', 'Lens', 'Other']


def test_scroll_survivor(host):
    tree = Tree()
    data = {**deepcopy(SHOT), **{str(i): i for i in range(150)}}
    made = host(show, data, tree=tree, table={}, height=120.0)
    made.frame((125.0, 60.0), wheel=-7.0)
    made.frame()
    state = made.cache.states[next(iter(made.cache.root_ids))]

    def first():
        index = int(state.scroll_offset[1] // ROW)
        assert index > 7
        _, node, i = tree.rows.window(index, 1)[0]
        return node.keys[i], state.scroll_offset[1] % ROW

    anchor = first()
    made.frame(table={'Camera': style(hidden=True)})
    made.frame()
    assert first() == anchor
    made.frame(table={})
    made.frame()
    assert first() == anchor


def test_active_text_retires(host):
    tree = Tree()
    data = deepcopy(SHOT)
    made = host(show, data, tree=tree, table={})
    made.click(220, 10)
    assert made.cache.focus.keyboard is not None
    made.frame(table={'Scene': style(hidden=True)})
    made.frame(text='x')
    assert made.cache.focus.keyboard is None
    assert data == SHOT and 'Scene' not in labels(tree)


@gui
def calls(input_value: str, split=False):
    result = input_value
    for label in ('Exposure', 'Aperture', 'ISO', 'Focus', 'Apply'):
        if label == 'ISO' and not split:
            continue
        pressed, text = draw_button(label, name=label, height=21.0)
        assert text == label
        if pressed:
            result = text
    return result != input_value, result


def panel(input_value, table, body=calls, **kwargs):
    with style(inside=table):
        return body(input_value, name='panel', left=0.0, top=0.0, width=400.0, height=250.0, **kwargs)


def live(made, view):
    return [made.cache.invocations[node][0] for node, (_, _, func) in made.cache.records.items()
            if func.__name__ == view]


def test_named_flow_and_no_false_edit(host):
    made = host(panel, 'start', table=rules())
    assert live(made, 'draw_button') == ['Aperture', 'Focus', 'Apply']
    click(made, 0)
    assert live(made, 'draw_button') == ['Apply']
    assert made.result == (False, 'start')
    made.click(70, 32)
    assert made.arguments['input_value'] == 'Apply'
    made.frame(table={})
    assert set(live(made, 'draw_button')) == {'Exposure', 'Aperture', 'Focus', 'Apply'}
    made.frame(table=rules(), split=True)
    assert 'ISO' in live(made, 'draw_button') and 'Focus' in live(made, 'draw_button')
    assert 'Aperture' not in live(made, 'draw_button')


@gui
def menu(input_value: str):
    return draw_dropdown(input_value, name='Select', choices=('Low', 'High'), height=24.0)


def test_popup_retires(host):
    made = host(panel, 'Low', body=menu, table={})
    made.click(70, 12)
    assert made.cache.focus.stack
    made.frame(table={'Select': style(hidden=True)})
    made.frame()
    assert not made.cache.focus.stack and made.cache.focus.keyboard is None
    assert made.result == (False, 'Low')


def test_large_table_reads_only_matches_and_viewport(host):
    class Data(dict):
        reads = 0

        def __getitem__(self, key):
            self.reads += 1
            return super().__getitem__(key)

    data = Data({f'row {i}': i for i in range(100_000)})
    tree = Tree()
    table = {'row 4': style(hidden=True), 'row 50000': style(branch='Far')}
    made = host(show, data, tree=tree, table=table, levels=1)
    assert 'row 4' not in labels(tree)
    assert tree.rows.count == 100_000
    assert data.reads < 100
    assert frames(made, {'position': (200, 100), 'wheel': -4.0}, {}) == []
    assert data.reads < 200


def test_hidden_wins_and_reverses_across_nested_disclosure(host):
    tree = Tree()
    data = deepcopy(SHOT)
    made = host(show, data, tree=tree, table=rules())
    click(made, 4)
    assert 'Distance' not in labels(tree)
    hidden = rules() | {('Camera', 'Focus'): style(hidden=True)}
    assert frames(made, {'table': hidden}, {'table': rules()}, {'table': {}}) == []
    assert 'Focus' in labels(tree) and 'Distance' not in labels(tree)
    click(made, 3)
    assert 'Distance' in labels(tree)
    assert frames(made, {'table': hidden}) == []
    assert 'Focus' not in labels(tree) and 'Distance' not in labels(tree)
    assert frames(made, {'table': rules()}) == []
    assert 'Distance' in labels(tree) and data == SHOT


def test_repeated_input_class_rule_and_idle(host):
    class Mask:
        hidden = False

    tree = Tree()
    data = deepcopy(SHOT)
    made = host(show, data, tree=tree, table={'Camera': style(Mask)})
    assert 'Focus' in labels(tree)
    Mask.hidden = True
    assert frames(made, {}, {}) == []
    assert labels(tree) == ['Scene', 'Grade', 'Exposure']
    prior = tree.rows
    assert frames(made, {}, {}, {}) == []
    assert tree.rows is prior and not made.cache.graph.dirty_nodes()
    Mask.hidden = False
    assert frames(made, {}, {}) == []
    assert labels(tree)[1:4] == ['Camera', 'Aperture', 'Focus']


def test_same_label_different_keys_and_parents(host):
    @gui
    def repeated(input_value: str, reverse=False):
        for side in (('R', 'L') if reverse else ('L', 'R')):
            draw_button(side, name='Detail', key=side, height=21.0)
            draw_button('End ' + side, name='End', key=('end', side), height=21.0)
        return False, input_value

    made = host(panel, 'item', body=repeated, table={'Detail': style(branch='Lens')})
    click(made, 0)
    assert live(made, 'draw_button') == ['End L', 'R', 'End R']
    assert frames(made, {'reverse': True}) == []
    assert 'R' in live(made, 'draw_button') and 'L' not in live(made, 'draw_button')


def test_named_view_in_window(host):
    made = host(panel, 'item', table=rules(), melty_window=True)
    assert live(made, 'draw_button') == ['Aperture', 'Focus', 'Apply']
    assert len(live(made, 'disclosure')) == 1
    assert frames(made, {'table': {}}, {'table': rules()}) == []
    assert len(live(made, 'disclosure')) == 1


def test_initial_push_in_plain_parent(host, monkeypatch):
    from meltygui.core.styling import relative_style
    monkeypatch.setattr(relative_style, 'STYLES', {})

    @gui
    def cold(input_value: str):
        with style(inside=rules()):
            draw_button('Exposure', name='Exposure')
            draw_button('Aperture', name='Aperture')
            draw_button('Focus', name='Focus')
        return False, input_value

    made = host(cold, 'item', name='plain', width=400, height=260)
    assert not live(made, '_error')
    assert len(live(made, 'disclosure')) == 1
    assert live(made, 'draw_button') == ['Aperture', 'Focus']
    assert frames(made, {}, {}) == []
    assert len(live(made, 'disclosure')) == 1
