"""Styling trial F12: `style(expanded=True | False)` forces a disclosure and takes its toggle away
(core/styling/disclosure.py). Driven through a hidden window, on a reserved desktop:

    .venv/bin/pytest tests/test_style_disclosure.py

Each case draws one caller under `HELD[0]` (None: no style), on a dict (`inspector`), on ImGui's own
tree nodes and headers in a view's body (`controls`) or in a hosted app (`GUEST`). To add a case,
`hold(host, a_style)` and compare `keys(host)`, `host.tree.flipped` or the model the guest writes.
"""
import pickle

import meltygui_imgui as imgui
import pytest

from editor_host import Host
from meltygui.core.rendering.gui_module import gui_module
from meltygui.core.rendering.gui_prototype import _renderer_name, gui
from meltygui.core.styling import disclosure, relative_style
from meltygui.core.styling.relative_style import style
from meltygui.view.common import dict_view
from meltygui.view.common.dict_view import GAP, Tree, draw_collection
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP     # a collection's row at the test context's font (test_gui_any_view.py)
HELD = [None]                           # the style the callers below draw under
SEEN = {}                               # what the body of `controls` saw in its last run
OPENED, CLOSED = style(expanded=True), style(expanded=False)


@pytest.fixture(autouse=True)
def rules():
    """A row from the start, so views get a styled recorder; the levers and the held style as they were."""
    kept = dict(relative_style.STYLES)
    relative_style.STYLES.clear()
    relative_style.STYLES['another app'] = dict(relative_style.NOTHING)
    HELD[0] = None
    SEEN.clear()
    yield
    disclosure.OPEN[0], disclosure.SUMMARY[0], disclosure.ASKED[0] = 'label', 'count', None
    relative_style.SURFACES.clear()
    relative_style.LOOSE.set(())
    relative_style.OPEN[0] = 0
    relative_style.STYLES.clear()
    relative_style.STYLES.update(kept)


@pytest.fixture
def show():
    hosts = []

    def make(view, value, width=400., height=260., **arguments):
        hosts.append(Host(view, input_value=value, name='value', left=0., top=0., width=width, height=height, turn=0,
                          **arguments))
        return hosts[-1]
    yield make
    for host in hosts:
        host.close()


@gui
def inspector(input_value: dict = None, turn=0, tree=None, expand=1, width=0.0, height=0.0):
    """A caller of `draw_collection`, unchanged by the style: `turn` is another number when HELD is another style."""
    held = HELD[0]
    if held is not None:
        held.push()
    result = draw_collection(input_value, tree=tree, expand=expand, name='data', left=0., top=0., width=width, height=height)
    if held is not None:
        held.pop()
    return result


@gui
def controls(input_value: dict = None, turn=0, width=0.0, height=0.0):
    """Ordinary ImGui disclosures in a view's body: one whose bit the code owns and writes back (`owned`),
    one ImGui's storage keeps (`Stored`), a header, a leaf the code wrote, and a handwritten `if`."""
    model, held = input_value, HELD[0]
    if held is not None:
        held.push()
    start = imgui.get_cursor_pos()[0]
    ran = SEEN['ran'] = []
    imgui.set_next_item_open(model['owned'])
    model['owned'] = imgui.tree_node('Owned')
    SEEN['Owned'] = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    if model['owned']:
        ran.append('owned')
        imgui.text('inside owned')
        imgui.tree_pop()
    if imgui.tree_node('Stored'):
        ran.append('stored')
        SEEN['inside'] = imgui.get_cursor_pos()[0] - start
        imgui.text('inside stored')
        imgui.tree_pop()
    SEEN['Stored'] = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    opened, _ = imgui.collapsing_header('Details', None)
    SEEN['Details'] = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    if opened:
        ran.append('details')
        imgui.text('inside details')
    if imgui.tree_node('Leaf', imgui.TREE_NODE_LEAF):
        ran.append('leaf')
        imgui.tree_pop()
    if imgui.button('by hand'):
        model['hand'] = not model['hand']
    if model['hand']:                       # a disclosure nobody but this code knows of
        ran.append('hand')
        imgui.text('inside hand')
    SEEN['indent'] = imgui.get_cursor_pos()[0] - start
    if held is not None:
        held.pop()
    return False, model


def hold(host, held):
    """Another style holds from here on (None: none): the caller runs again, then the frames settle."""
    HELD[0] = held
    host.frame(turn=host.arguments['turn'] + 1)
    for _ in range(3):
        host.frame()


def collection(show, data, **arguments):
    tree = Tree()
    host = show(inspector, data, tree=tree, **arguments)
    host.tree = tree
    return host


def keys(host):
    """The keys of the rows the collection shows, top to bottom."""
    return [node.keys[index] for _, node, index in host.tree.rows.window(0, 99)]


def chevrons(host):
    """How many branches have a toggle."""
    return sum(_renderer_name(record[2]).endswith(':branch') for record in host.cache.records.values())


def press(host, row):
    host.click(30., row * ROW + ROW * .5)


def middle(box):
    (left, top), (right, bottom) = box
    return left + 24., (top + bottom) * .5


CAMERA = {'Scene': 'Blue hour', 'Camera': {'Aperture': 2.8, 'Lens': {'Focus': 1.2, 'Zoom': 2.0}}, 'Grade': {'Exposure': 0.65}}


def camera():
    return {'Scene': 'Blue hour', 'Camera': {'Aperture': 2.8, 'Lens': {'Focus': 1.2, 'Zoom': 2.0}}, 'Grade': {'Exposure': 0.65}}


def test_expanded_takes_true_or_false():
    assert style(expanded=True).expanded is True and style(expanded=False).expanded is False
    assert style().expanded is None and style(expanded=None).expanded is None
    with pytest.raises(TypeError):
        style(expanded=1)


@pytest.mark.parametrize('stored', (False, True))
def test_forced_open_and_closed_keep_the_stored_choice(show, stored):
    host = collection(show, camera())
    if stored:
        press(host, 1)                                      # the user opened Camera
    before, shown = list(host.tree.flipped), keys(host)
    assert before == ([('Camera',)] if stored else []) and chevrons(host) == (3 if stored else 2)
    hold(host, OPENED)
    assert keys(host) == ['Scene', 'Camera', 'Aperture', 'Lens', 'Focus', 'Zoom', 'Grade', 'Exposure']
    assert chevrons(host) == 0 and host.tree.flipped == before
    for row in (1, 3, 6):                                   # a press where each chevron was, and a key over it
        press(host, row)
        host.frame(keys=[(32, 0), (257, 0), (262, 0), (263, 0)])       # Space, Enter, Right, Left
    assert len(keys(host)) == 8 and host.tree.flipped == before
    hold(host, CLOSED)                                      # the other direction, with no stop between
    assert keys(host) == ['Scene', 'Camera', 'Grade'] and chevrons(host) == 0 and host.tree.flipped == before
    press(host, 1)
    assert keys(host) == ['Scene', 'Camera', 'Grade'] and host.tree.flipped == before
    hold(host, None)
    assert keys(host) == shown and host.tree.flipped == before and chevrons(host) == (3 if stored else 2)
    press(host, 1)                                          # and the toggle works again, where it was
    assert (('Camera',) in map(tuple, host.tree.flipped)) is not stored


def test_a_row_forces_the_branch_it_names_and_no_other(show):
    host = collection(show, camera())
    hold(host, style(inside={'Camera': OPENED}))
    assert keys(host) == ['Scene', 'Camera', 'Aperture', 'Lens', 'Grade'] and host.tree.flipped == []
    assert chevrons(host) == 2                              # Lens, inside it, and its sibling Grade keep theirs
    press(host, 4)                                          # the sibling still toggles, and that is stored
    assert keys(host)[-1] == 'Exposure' and host.tree.flipped == [('Grade',)]
    press(host, 3)                                          # so does the branch inside the forced one
    assert 'Focus' in keys(host) and ('Camera', 'Lens') in map(tuple, host.tree.flipped)
    press(host, 1)                                          # the forced one does not
    assert 'Aperture' in keys(host)
    hold(host, None)
    assert keys(host) == ['Scene', 'Camera', 'Grade', 'Exposure']       # Camera is as the user left it: shut


def test_one_rule_opens_to_a_depth_whatever_was_stored(show):
    host = collection(show, camera())
    press(host, 2)                                          # the user opened Grade
    stored = list(host.tree.flipped)

    def depth(levels):
        return style(expanded=True, inside={(draw_collection,) + (dict,) * (levels + 1): CLOSED})

    seen = []
    for levels in (0, 1, 2, 1, 0):                          # a sweep and back
        hold(host, depth(levels))
        seen.append(len(keys(host)))
        assert host.tree.flipped == stored and chevrons(host) == 0
    assert seen == [3, 6, 8, 6, 3]
    hold(host, None)
    assert keys(host) == ['Scene', 'Camera', 'Grade', 'Exposure'] and host.tree.flipped == stored


def test_the_app_changes_what_is_under_a_forced_branch(show):
    data = camera()
    host = collection(show, data)
    hold(host, OPENED)
    data['Camera']['Shutter'] = 0.01                         # a key more, from outside
    host.cache.invalidate(data)
    host.frame()
    assert 'Shutter' in keys(host)
    data['Grade'] = {'Exposure': 0.5, 'Tint': {'Warm': 1.0}}  # another dict under the key
    host.cache.invalidate(data)
    host.frame()
    host.frame()
    assert keys(host)[-4:] == ['Grade', 'Exposure', 'Tint', 'Warm']
    hold(host, None)
    assert keys(host) == ['Scene', 'Camera', 'Grade'] and host.tree.flipped == []
    hold(host, CLOSED)
    host.frame(expand=3)                                    # the app asks for more levels open: still shut
    assert keys(host) == ['Scene', 'Camera', 'Grade']
    hold(host, None)
    assert len(keys(host)) == 11 and host.tree.flipped == []  # and its ask holds when the style goes


def test_an_edit_inside_a_forced_branch_is_written_into_its_dict(show):
    data = camera()
    lens = data['Camera']['Lens']
    host = collection(show, data)
    hold(host, OPENED)
    host.click(200., 4 * ROW + ROW * .5)                    # Focus, row 4
    host.frame(text='9')
    host.frame(keys=[(257, 0)])                             # Enter
    assert lens['Focus'] == 9 and data['Camera']['Lens'] is lens


def test_no_header_keeps_the_rows_and_returns_the_header_where_it_was(show):
    host = collection(show, camera())
    labelled = None
    for lever in ('label', 'none', 'label'):
        disclosure.lever('OPEN', lever)
        hold(host, OPENED)
        if lever == 'none':
            assert keys(host) == ['Scene', 'Aperture', 'Focus', 'Zoom', 'Exposure']    # no group can be told
            assert host.tree.rows.count == 5 and host.tree.rows.above(3) == []
        else:
            labelled = labelled or keys(host)
            assert keys(host) == labelled and host.tree.rows.count == 8
    assert [key for _, node, index in host.tree.rows.window(2, 3) for key in [node.keys[index]]] == ['Aperture', 'Lens', 'Focus']


def test_a_dict_inside_itself_is_forced_open_once(show):
    data = {'name': 'loop', 'inner': {'value': 1}}
    data['inner']['back'] = data
    host = collection(show, data)
    hold(host, OPENED)
    assert keys(host) == ['name', 'inner', 'value', 'back']


def test_a_forced_collection_is_idle_without_input(show, monkeypatch):
    host = collection(show, camera())
    runs, window = [], dict_view.Rows.window
    monkeypatch.setattr(dict_view.Rows, 'window', lambda *args: runs.append(1) or window(*args))    # once a body run
    for held in (OPENED, CLOSED, style(inside={'Camera': OPENED}), None):
        hold(host, held)
        del runs[:]
        for _ in range(4):
            host.frame()
        assert not runs


def model():
    return {'owned': False, 'hand': False}


def test_forced_tree_nodes_and_headers_in_a_body(show):
    data = model()
    host = show(controls, data)
    host.click(*middle(SEEN['Stored']))                      # the user opens the one ImGui keeps
    host.frame()
    assert SEEN['ran'] == ['stored', 'leaf'] and data['owned'] is False
    flat = SEEN['indent']
    hold(host, OPENED)
    assert SEEN['ran'] == ['owned', 'stored', 'details', 'leaf'] and SEEN['indent'] == flat and SEEN['inside'] > 0
    for name in ('Owned', 'Stored', 'Details'):             # a press on each does nothing, nor a key over it
        host.click(*middle(SEEN[name]))
        host.frame(keys=[(32, 0), (257, 0), (262, 0), (263, 0)])       # Space, Enter, Right, Left
    host.frame()
    assert SEEN['ran'] == ['owned', 'stored', 'details', 'leaf']
    hold(host, CLOSED)
    assert SEEN['ran'] == ['leaf'] and SEEN['indent'] == flat   # the leaf the code wrote is no disclosure
    for name in ('Owned', 'Stored', 'Details'):
        host.click(*middle(SEEN[name]))
    host.frame()
    assert SEEN['ran'] == ['leaf']
    hold(host, None)
    assert SEEN['ran'] == ['stored', 'leaf'] and data['owned'] is False    # ImGui's storage and the model, as they were
    host.click(*middle(SEEN['Owned']))                       # and the toggle is back
    host.frame()
    assert data['owned'] is True and SEEN['ran'][0] == 'owned'


def test_a_model_that_stores_the_bit_gets_it_back(show):
    data = model()
    host = show(controls, data)
    hold(host, OPENED)
    assert data['owned'] == True and type(data['owned']) is disclosure.Echo and data['owned'].kept is False
    assert pickle.loads(pickle.dumps(data['owned'])).kept is False
    hold(host, CLOSED)                                      # the other direction keeps what the model had
    assert data['owned'] == False and data['owned'].kept is False
    data['owned'] = True                                    # the app itself opens it meanwhile
    host.cache.invalidate(data)
    host.frame()
    assert data['owned'] == False and data['owned'].kept is True and 'owned' not in SEEN['ran']
    hold(host, None)
    assert data['owned'] is True and SEEN['ran'][0] == 'owned'
    hold(host, OPENED)
    data['owned'] = True                                    # an edit that is the forced value is still an edit
    host.cache.invalidate(data)
    host.frame()
    hold(host, None)
    assert data['owned'] is True


def test_a_label_row_forces_one_and_a_handwritten_if_is_out_of_reach(show):
    data = model()
    host = show(controls, data)
    hold(host, style(inside={'Details': OPENED}))
    assert SEEN['ran'] == ['details', 'leaf'] and data['owned'] is False
    host.click(*middle(SEEN['Owned']))                       # its sibling toggles as ever
    host.frame()
    assert data['owned'] is True
    hold(host, OPENED)
    assert 'hand' not in SEEN['ran']                         # nothing says that `if` is a disclosure


GUEST = '''
import glfw, imgui
model = {}
tick = 0
while True:
    glfw.poll_events()
    imgui.new_frame()
    imgui.set_next_item_open(model['folder'])
    opened = imgui.tree_node('Folder')
    model['folder'] = opened
    if opened:
        model['ran'] += 1
        imgui.text('a file')
        imgui.tree_pop()
    imgui.set_next_item_open(model['details'])
    model['details'], _ = imgui.collapsing_header('Details', None)
    if model['details']:
        imgui.text('some details')
'''


def test_a_hosted_app_is_forced_and_its_model_returns(show, tmp_path):
    path = tmp_path / 'guest.py'
    path.write_text(GUEST)
    hosted = gui_module(path, background=False)
    data = {'folder': False, 'details': True, 'ran': 0}

    @gui
    def caller(input_value: dict = None, turn=0, width=0.0, height=0.0):
        held = HELD[0]
        if held is not None:
            held.push()
        hosted(model=input_value, tick=turn, name='guest', left=0., top=0., width=width, height=height)
        if held is not None:
            held.pop()

    host = show(caller, data)
    for _ in range(3):
        host.frame()
    assert data['folder'] is False and data['details'] is True and data['ran'] == 0
    # The app's module keeps each name it asked for: it has these from its start, not from the first style on.
    kept = next(found for found in (getattr(binding.state, 'app', None) for binding in host.cache.bindings.values())
                if found is not None).namespace['imgui']
    assert kept.tree_node is disclosure.tree_node and kept.collapsing_header is disclosure.collapsing_header
    hold(host, OPENED)
    assert data['folder'] == True and data['details'] == True and data['ran'] > 0
    hold(host, CLOSED)
    ran = data['ran']
    host.frame()
    assert data['folder'] == False and data['details'] == False and data['ran'] == ran
    data['folder'] = True                                   # the app's own Expand all, while forced shut
    host.frame(turn=host.arguments['turn'] + 1)
    assert data['folder'] == False and data['ran'] == ran
    hold(host, None)
    assert data['folder'] is True and data['details'] is True and data['ran'] > ran


def test_a_style_class_holds_the_force_and_an_assignment_moves_it(show):
    class Look:
        expanded = True

    host = collection(show, camera())
    press(host, 2)                                          # the user opened Grade
    hold(host, style(Look))
    assert len(keys(host)) == 8 and chevrons(host) == 0
    for value, rows in ((False, 3), (None, 4), (True, 8)):  # the class is the dial: shut, the user's own, open
        Look.expanded = value
        hold(host, HELD[0])
        assert len(keys(host)) == rows and host.tree.flipped == [('Grade',)]
