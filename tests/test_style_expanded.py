"""F11 trial (docs/GUI_STYLING_TRIALS.md, Disclosure): `style(expanded=True)` and
`style(expanded=False)` hold existing branches open or shut behind a locked header.

Three values stay apart: what the user saved (`Tree.flipped`, ImGui's stored open state), what
the app asks for (`expand=`, `set_next_item_open`) and what is displayed (the style). Run on a
reserved desktop, with the private binding (meltygui-imgui: disclosure.h):

    .venv/bin/pytest tests/test_style_expanded.py

To add a case: `scene(...)` is a collection under a block, `Controls` a body of plain ImGui calls.
"""
import meltygui_imgui as imgui
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.styling import relative_style
from meltygui.core.styling.relative_style import style
from meltygui.view.common import dict_view
from meltygui.view.common.dict_view import GAP, Tree
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP         # a collection's row at the test context's font
RUNS = [0]                                  # how often the collection under test ran its rows


def camera():
    return {'Scene': 'Blue hour',
            'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
            'Grade': {'Exposure': 0.65}}


@pytest.fixture(autouse=True)
def rules():
    kept = dict(relative_style.STYLES)
    relative_style.STYLES.clear()
    relative_style.STYLES['another app'] = dict(relative_style.NOTHING)
    yield
    relative_style.SURFACES.clear()
    relative_style.LOOSE.set(())
    relative_style.OPEN[0] = 0
    relative_style.hold(imgui, None)
    relative_style.STYLES.clear()
    relative_style.STYLES.update(kept)


@pytest.fixture
def hosts():
    made = []
    yield made
    for host in made:
        host.close()


@gui
def scene(input_value: dict, look=None, tree: Tree = None, expand=1):
    """A collection in a block of the caller's style: the body that pushes is a view."""
    if look is None:
        return draw_any(input_value, name='shot', tree=tree, expand=expand, left=0., top=0., width=400., height=260.)
    with look:
        return draw_any(input_value, name='shot', tree=tree, expand=expand, left=0., top=0., width=400., height=260.)


def loose(input_value, look=None, tree=None, expand=1):
    """The same from an immediate root: the style is pushed outside any view."""
    if look is None:
        return draw_any(input_value, name='shot', tree=tree, expand=expand, left=0., top=0., width=400., height=260.)
    with look:
        return draw_any(input_value, name='shot', tree=tree, expand=expand, left=0., top=0., width=400., height=260.)


def shown(host):
    """The keys of the rows of the collection, top to bottom, each with whether a style holds it."""
    rows = host.tree.rows
    out = []
    for _, node, index in rows.window(0, rows.count):
        lock = node.locks.get(index) if node.locks else None
        out.append(str(node.keys[index]) + ('' if lock is None else ' held open' if lock else ' held shut'))
    return out


def collection(hosts, view, data, flipped=(), **arguments):
    tree = Tree()
    tree.flipped = [tuple(path) for path in flipped]
    if view is scene:
        host = Host(view, input_value=data, name='scene', left=0., top=0., width=400., height=260., tree=tree, **arguments)
    else:
        host = Host(view, input_value=data, tree=tree, **arguments)
    host.tree = tree
    hosts.append(host)
    return host


ROUTES = pytest.mark.parametrize('view', [scene, loose], ids=['block in a view', 'block at the root'])
CHOICES = pytest.mark.parametrize('flipped', [(), (('Camera',),)], ids=['saved shut', 'saved open'])
OPEN, SHUT = style(expanded=True), style(expanded=False)


@ROUTES
@CHOICES
def test_a_style_holds_every_branch_and_the_saved_choice_returns(hosts, view, flipped):
    data = camera()
    host = collection(hosts, view, data, flipped)
    plain = shown(host)
    assert plain == (['Scene', 'Camera', 'Aperture', 'Focus', 'Grade'] if flipped else ['Scene', 'Camera', 'Grade'])
    saved = list(host.tree.flipped)
    host.frame(look=OPEN)
    assert shown(host) == ['Scene', 'Camera held open', 'Aperture', 'Focus held open', 'Tracking', 'Distance',
                           'Grade held open', 'Exposure']
    host.frame(look=SHUT)                                       # the other direction, with no frame between
    assert shown(host) == ['Scene', 'Camera held shut', 'Grade held shut']
    assert host.tree.flipped == saved
    host.frame(look=None)
    assert shown(host) == plain and host.tree.flipped == saved


@ROUTES
def test_a_press_on_a_held_header_changes_nothing_and_is_the_windows(hosts, view):
    from test_gui_any_view import taken
    data = camera()
    host = collection(hosts, view, data, look=SHUT)
    records = len(host.cache.records)
    host.click(30., ROW * 1.5)                                  # Camera's key and chevron
    host.click(8., ROW * 1.5)
    assert shown(host) == ['Scene', 'Camera held shut', 'Grade held shut'] and host.tree.flipped == []
    assert len(host.cache.records) == records
    assert not taken(host, 30., ROW * 1.5), 'a held header is no control: the drag moves the window'
    host.frame(look=OPEN)
    host.click(30., ROW * 1.5)
    assert shown(host)[1] == 'Camera held open' and host.tree.flipped == []
    assert not taken(host, 30., ROW * 1.5)
    host.frame(look=None)
    host.frame((31., ROW * 1.5))                                # (a view under a resting pointer: see the test below)
    assert taken(host, 30., ROW * 1.5), 'a control again when the style goes'
    host.click(30., ROW * 1.5)
    assert host.tree.flipped == [('Camera',)]


@ROUTES
def test_a_header_freed_under_a_resting_pointer_takes_the_next_press(hosts, view):
    host = collection(hosts, view, camera(), look=SHUT)
    host.frame((30., ROW * 1.5))
    host.frame(look=None)
    host.click(30., ROW * 1.5)
    assert host.tree.flipped == [('Camera',)]


def test_a_header_freed_after_a_press_on_it_takes_the_next_press_without_a_move(hosts):
    host = collection(hosts, scene, camera(), look=SHUT)
    host.click(30., ROW * 1.5)                                  # tried while held: nothing, as it should
    host.frame(look=None)
    host.click(30., ROW * 1.5)                                  # tried again where the pointer rests
    assert host.tree.flipped == [('Camera',)]


@ROUTES
def test_values_stay_editable_under_a_hold(hosts, view):
    data = camera()
    host = collection(hosts, view, data, look=OPEN)
    edited = host.frame((200., ROW * 4.5), True)                # Tracking, the fifth row, is a chip
    host.frame((200., ROW * 4.5), False)
    assert edited[0] and data['Camera']['Focus']['Tracking'] is False
    assert shown(host)[3] == 'Focus held open'


def test_the_apps_default_changes_under_a_hold_and_shows_when_it_goes(hosts):
    data = camera()
    host = collection(hosts, scene, data, look=SHUT, expand=1)
    host.frame(expand=3)                                        # the app asks for three levels
    assert shown(host) == ['Scene', 'Camera held shut', 'Grade held shut']
    host.frame(look=None)
    assert shown(host) == ['Scene', 'Camera', 'Aperture', 'Focus', 'Tracking', 'Distance', 'Grade', 'Exposure']
    host.frame(look=SHUT, expand=1)
    host.frame(look=None)
    assert shown(host) == ['Scene', 'Camera', 'Grade']


def test_a_row_of_a_table_holds_one_branch(hosts):
    data = camera()
    host = collection(hosts, scene, data, (('Camera',), ('Camera', 'Focus')),
                      look=style(inside={'Focus': style(expanded=False)}))
    assert shown(host) == ['Scene', 'Camera', 'Aperture', 'Focus held shut', 'Grade']
    host.click(30., ROW * 1.5)                                  # Camera is the user's still
    assert shown(host) == ['Scene', 'Camera', 'Grade'] and host.tree.flipped == [('Camera', 'Focus')]
    host.click(30., ROW * 1.5)
    host.frame(look=style(inside={('Camera', dict): style(expanded=True)}))
    assert shown(host) == ['Scene', 'Camera', 'Aperture', 'Focus held open', 'Tracking', 'Distance', 'Grade']
    host.frame(look=style(inside={'Camera': style(expanded=True)}))
    assert shown(host)[:4] == ['Scene', 'Camera held open', 'Aperture', 'Focus held open'], 'a held dict holds the dicts inside it'
    host.frame(look=style(expanded=False, inside={'Grade': style(expanded=True)}))
    assert shown(host) == ['Scene', 'Camera held shut', 'Grade held open', 'Exposure']
    host.frame(look=None)
    assert shown(host) == ['Scene', 'Camera', 'Aperture', 'Focus', 'Tracking', 'Distance', 'Grade']


def test_a_parent_held_shut_hides_a_child_held_open_until_it_opens(hosts):
    data = camera()
    host = collection(hosts, scene, data, (('Camera',),),
                      look=style(inside={'Camera': style(expanded=False), 'Focus': style(expanded=True)}))
    assert shown(host) == ['Scene', 'Camera held shut', 'Grade']
    host.frame(look=style(inside={'Focus': style(expanded=True)}))      # Camera is the user's again, who had it open
    assert shown(host) == ['Scene', 'Camera', 'Aperture', 'Focus held open', 'Tracking', 'Distance', 'Grade']
    host.click(30., ROW * 1.5)                                  # shut by the user: the held child goes with it
    assert shown(host) == ['Scene', 'Camera', 'Grade'] and host.tree.flipped == []


def test_a_dict_that_changes_outside_is_followed_under_a_hold(hosts):
    data = camera()
    host = collection(hosts, scene, data, look=OPEN)
    data['Lens'] = {'Zoom': {'Range': 3}}
    host.cache.invalidate(data)
    host.frame()
    assert shown(host)[-3:] == ['Lens held open', 'Zoom held open', 'Range']
    del data['Camera']
    host.cache.invalidate(data)
    host.frame()
    assert shown(host) == ['Scene', 'Grade held open', 'Exposure', 'Lens held open', 'Zoom held open', 'Range']
    data.clear()
    host.cache.invalidate(data)
    host.frame()
    assert shown(host) == [] and host.tree.flipped == []


@pytest.mark.parametrize('empty', [{}, (), []])
def test_nothing_to_hold(hosts, empty):
    host = collection(hosts, scene, empty, look=OPEN)
    assert shown(host) == []
    host.frame(look=SHUT)
    host.frame(look=None)


def test_a_hold_costs_an_idle_frame_nothing(hosts):
    data = camera()
    host = collection(hosts, scene, data, look=OPEN)
    host.frame()
    runs = host.cache.executor.runs
    for _ in range(3):
        host.frame()
    assert host.cache.executor.runs == runs, 'no view runs in a frame with no input and no edit'


def test_the_first_style_of_an_app_holds_in_the_frame_it_comes(hosts):
    relative_style.STYLES.clear()                               # an app with no style: its views have the binding's own recorder
    host = collection(hosts, scene, camera())
    assert shown(host) == ['Scene', 'Camera', 'Grade']
    host.frame(look=OPEN)
    assert shown(host)[1:4] == ['Camera held open', 'Aperture', 'Focus held open']
    panel_host = controls(hosts)
    held = step(panel_host)
    step(panel_host, look=SHUT)
    assert held.opened == {'Today': False, 'Later': False, 'Folder': False, 'Other': False}


def test_a_hold_that_comes_or_goes_runs_each_body_once(hosts, monkeypatch):
    listed = []
    window = dict_view.Rows.window
    monkeypatch.setattr(dict_view.Rows, 'window', lambda self, first, count: listed.append(1) or window(self, first, count))
    host = collection(hosts, scene, camera())
    panel_host = controls(hosts)
    held = step(panel_host)
    for look in (OPEN, SHUT, None):
        del listed[:]
        host.frame(look=look)
        # A block that goes after another style stood in its place (A, a frame, B, then none) is told
        # to the views under it a frame late, with `margin` on the reference too: the probe
        # melty-wave1-results/F11/probe/probe3.py. So the frame of the change is asked only of a hold that comes.
        assert len(listed) == 1 or look is None, 'the collection lists its rows once in the frame a hold comes'
        host.frame()
        assert len(listed) == 1, 'and once in all'
        host.frame()
        assert len(listed) == 1
        draws = held.draws
        step(panel_host, look=look)
        assert held.draws == draws + 1


def test_expanded_takes_true_false_or_none():
    with pytest.raises(TypeError):
        style(expanded=1)
    assert style(expanded=None).expanded is None and not style(expanded=None).gives
    assert style(expanded=False).gives == relative_style.OPENS

    class Look:
        expanded = True
    assert style(Look).expanded is True
    Look.expanded = False
    assert style(Look).expanded is False


# Plain ImGui calls in a view: a header whose app writes the returned bit to its model and asks with
# it again (gauntlet 136, 118), a tree whose open state only ImGui keeps, and a leaf.

class Controls:
    def __init__(self):
        self.model = {'Today': True, 'Later': False}
        self.notes, self.noted = False, False       # a disclosure written by hand: a bool and a Python `if`
        self.at, self.opened, self.clicked, self.pressed, self.kept, self.draws = {}, {}, set(), 0, {}, 0

    def draw(self):
        self.clicked, self.opened = set(), {}
        self.draws += 1
        for title in self.model:
            imgui.set_next_item_open(self.model[title])
            self.model[title], _ = imgui.collapsing_header(title, None)
            self.at[title] = imgui.get_item_rect_min()
            self.opened[title] = self.model[title]
            if self.model[title]:
                imgui.text(f'rows of {title}')
        for name in ('Folder', 'Other'):
            opened = imgui.tree_node(name)
            self.at[name] = imgui.get_item_rect_min()
            self.opened[name] = opened
            if imgui.is_item_clicked():
                self.clicked.add(name)
            if opened:
                inner = imgui.tree_node('Inner')
                self.opened[name + '/Inner'] = inner
                if inner:
                    imgui.tree_node('File', imgui.TREE_NODE_LEAF | imgui.TREE_NODE_NO_TREE_PUSH_ON_OPEN)
                    imgui.tree_pop()
                imgui.tree_pop()
            self.kept[name] = imgui.tree_choice(name)
        if imgui.button('Unrelated'):
            self.pressed += 1
        self.at['Unrelated'] = imgui.get_item_rect_min()
        _, self.notes = imgui.checkbox('Show notes', self.notes)
        self.noted = False
        if self.notes:
            imgui.text('notes')
            self.noted = True


@gui
def panel(input_value: Controls, look=None, tick=0):
    if look is None:
        return input_value.draw()
    with look:
        input_value.draw()


def controls(hosts, **arguments):
    held = Controls()
    host = Host(panel, input_value=held, name='panel', left=0., top=0., width=300., height=300., **arguments)
    host.held, host.tick = held, 0
    hosts.append(host)
    return host


def step(host, **arguments):
    """A frame in which the panel's body runs: plain ImGui calls are immediate, the view is retained."""
    host.tick += 1
    host.frame(tick=host.tick, **arguments)
    return host.held


def press(host, name):
    """A click on a control. Returns the items that reported the click in the frame of the press."""
    x, y = host.held.at[name]
    host.tick += 1
    host.frame((x + 40., y + 6.), True, tick=host.tick)
    clicked = set(host.held.clicked)
    host.tick += 1
    host.frame((x + 40., y + 6.), False, tick=host.tick)
    step(host)
    return clicked


def test_plain_controls_toggle_with_no_style(hosts):
    host = controls(hosts)
    held = step(host)
    assert held.opened == {'Today': True, 'Later': False, 'Folder': False, 'Other': False}
    press(host, 'Later')
    press(host, 'Folder')
    assert held.model == {'Today': True, 'Later': True} and held.opened['Folder'] and 'Folder/Inner' in held.opened
    press(host, 'Unrelated')
    assert held.pressed == 1


def test_a_hold_shows_over_the_saved_state_and_the_model_and_both_return(hosts):
    host = controls(hosts)
    held = step(host)
    press(host, 'Folder')                                       # the user's choice, saved by ImGui: Folder open
    assert held.kept['Folder'] == (True, None) and held.kept['Other'] == (None, None)
    step(host, look=SHUT)
    assert held.opened == {'Today': False, 'Later': False, 'Folder': False, 'Other': False}
    assert held.kept['Folder'] == (True, None) and held.kept['Other'] == (None, None), 'the saved state is as it was'
    assert held.model == {'Today': False, 'Later': False}, 'the app wrote the displayed bit to its model'
    step(host, look=OPEN)                                       # the other direction, with no frame between
    assert all(held.opened[name] for name in ('Today', 'Later', 'Folder', 'Other', 'Folder/Inner', 'Other/Inner'))
    assert held.kept['Folder'] == (True, None) and held.kept['Other'] == (None, None)
    step(host, look=None)
    assert held.model == {'Today': True, 'Later': False}, 'the model is given back its own choice'
    assert held.opened['Folder'] and not held.opened['Other'] and not held.opened['Folder/Inner']


@pytest.mark.parametrize('look', [SHUT, OPEN], ids=['held shut', 'held open'])
def test_no_press_gets_past_a_hold_and_the_rest_still_works(hosts, look):
    host = controls(hosts, look=look)
    held = step(host)
    was = dict(held.opened)
    assert press(host, 'Today') == set() and press(host, 'Later') == set()
    assert press(host, 'Folder') == {'Folder'}, 'a held tree row still reports the click an app selects by'
    assert {name: held.opened[name] for name in was} == was
    assert held.kept['Folder'] == (None, None), 'and the press saved nothing'
    press(host, 'Unrelated')
    assert held.pressed == 1


def test_a_branch_written_as_a_python_if_is_past_what_a_hold_reaches(hosts):
    """The first unsupported scope: a bool the app flips and an `if` are no branch a style can see."""
    host = controls(hosts, look=OPEN)
    held = step(host)
    assert all(held.opened.values()) and not held.noted
    held.notes = True
    step(host, look=SHUT)
    assert not any(held.opened.values()) and held.noted


def test_an_app_that_asks_again_and_again_does_not_get_past_a_hold(hosts):
    host = controls(hosts, look=SHUT)
    held = step(host)
    for _ in range(3):
        held.model['Later'] = True                              # the app's own edit, against the hold
        step(host)
        assert not held.opened['Later'] and held.model['Later'] is False
    step(host, look=None)
    assert held.model == {'Today': True, 'Later': True}, 'its last edit under the hold is what shows when the hold goes'


def test_an_edit_that_equals_the_held_direction_is_lost(hosts):
    """The limit of a hold at this boundary: the app's ask is the answer it was given."""
    host = controls(hosts, look=OPEN)
    held = step(host)
    held.model['Later'] = True                                  # "Expand all", while everything is held open
    step(host)
    step(host, look=None)
    assert held.model['Later'] is False, 'documented loss: the edit cannot be told from the echo'


# The binding alone, in a plain ImGui context (no view, no style): keys, and the gauntlet's screens
# with their own models.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'gauntlet'))


@pytest.fixture
def plain():
    import gauntlet
    made = []

    def make(size=(320, 400)):
        host = gauntlet.Host(size)
        io = imgui.get_io()
        io.config_flags |= imgui.CONFIG_NAV_ENABLE_KEYBOARD
        for code, name in enumerate(('LEFT_ARROW', 'RIGHT_ARROW', 'UP_ARROW', 'DOWN_ARROW', 'SPACE', 'ENTER'), 300):
            io.key_map[getattr(imgui, 'KEY_' + name)] = code
        made.append(host)
        return host
    yield make
    imgui.style_expanded(None)
    for host in made:
        host.__exit__()


def key(host, draw, name=None):
    """A frame with `name` down, and one with it up."""
    io = imgui.get_io()
    code = io.key_map[getattr(imgui, 'KEY_' + name)] if name else None
    if code is not None:
        io.keys_down[code] = True
    host.frame(draw)
    if code is not None:
        io.keys_down[code] = False
    host.frame(draw)


def test_no_key_gets_past_a_hold(plain):
    host = plain()
    seen = {}

    def draw():
        imgui.button('Above')
        seen['open'] = imgui.tree_node('Folder')
        seen['at'] = imgui.get_item_rect_min()
        seen['focus'] = imgui.is_item_focused()
        if seen['open']:
            imgui.text('inside')
            imgui.tree_pop()
        seen['saved'] = imgui.tree_choice('Folder')[0]

    io = imgui.get_io()
    host.frame(draw)
    io.mouse_pos = seen['at'][0] + 30, seen['at'][1] + 5        # a click focuses the node, and opens it
    io.mouse_down[0] = True
    host.frame(draw)
    io.mouse_down[0] = False
    host.frame(draw)
    host.frame(draw)
    io.mouse_pos = -100, -100
    assert seen['open'] and seen['focus']
    key(host, draw, 'UP_ARROW')                                 # away and back: the keyboard has the focus now
    key(host, draw, 'DOWN_ARROW')
    assert seen['focus']
    key(host, draw, 'LEFT_ARROW')
    assert not seen['open'], 'with no hold the left arrow closes the node: the keys reach it here'
    key(host, draw, 'RIGHT_ARROW')
    assert seen['open']
    key(host, draw, 'SPACE')
    assert not seen['open'] and seen['saved'] is False
    for forced, keys in ((True, ('LEFT_ARROW', 'SPACE')), (False, ('RIGHT_ARROW', 'SPACE'))):
        imgui.style_expanded(forced)
        host.frame(draw)
        for name in keys:
            key(host, draw, name)
            assert seen['open'] is forced and seen['saved'] is False, name
            assert seen['focus'], 'the held node keeps the keyboard focus'
    imgui.style_expanded(None)
    host.frame(draw)
    assert not seen['open']
    key(host, draw, 'RIGHT_ARROW')
    assert seen['open'], 'and the keys work again'


def screen(plain, name):
    import gauntlet
    module = gauntlet.load(name)
    host = plain(module.SIZE)

    def frame(forced=None, times=2):
        before = imgui.style_expanded(forced)
        try:
            for _ in range(times):
                host.frame(module.draw)
        finally:
            imgui.style_expanded(before)
        return module.STATE
    return module, frame


def test_tasks_sections_come_back_as_the_model_had_them(plain):
    """136 Tasks: `s["open"], _ = imgui.collapsing_header(...)` after `set_next_item_open(s["open"])`."""
    module, frame = screen(plain, '136_tasks_branches')
    opened = lambda: [section['open'] for section in module.STATE['sections']]
    assert opened() == [True, True, False] and frame() and opened() == [True, True, False]
    frame(False)
    assert opened() == [False, False, False], 'displayed, and written to the model by the screen itself'
    frame(True)
    assert opened() == [True, True, True]
    module.STATE['sections'][0]['open'] = False                 # an edit from outside, against the hold
    frame(True)
    assert opened() == [True, True, True]
    frame(None)
    assert opened() == [False, True, False], 'the edit, and the two choices the hold never touched'


def folders(module, item=None, out=None):
    """{name: its model} of the folders the explorer can show."""
    item, out = module.STATE['tree'] if item is None else item, {} if out is None else out
    if item['kind'] == 'folder':
        out[item['name']] = item['is_open']
        for child in module.shown_children(item):
            folders(module, child, out)
    return out


def test_file_explorer_folders_and_details_come_back(plain):
    """165 File Explorer: `tree_node` in a table, folders by their model, files as leaves, a click selects."""
    module, frame = screen(plain, '165_file_explorer_trees')
    frame()
    was, details, selected = folders(module), module.STATE['details_open'], module.STATE['selected']
    assert True in was.values() and False in was.values()
    frame(False)
    now = folders(module)
    assert now.pop('Home') is False and module.STATE['details_open'] is False
    assert now == {name: is_open for name, is_open in was.items() if name != 'Home'}, 'a folder that is not drawn keeps its model'
    frame(True, times=8)                                        # each frame draws one level more
    assert all(folders(module).values()) and module.STATE['details_open'] is True
    frame(False)
    frame(True, times=8)
    assert all(folders(module).values())
    frame(None, times=8)
    assert folders(module) == was and module.STATE['details_open'] is details
    assert module.STATE['selected'] == selected


def nodes(items, out=None):
    out = {} if out is None else out
    for item in items:
        if item['children']:
            out[item['id']] = item['is_open']
            nodes(item['children'], out)
    return out


def test_outliner_expand_all_under_a_hold(plain):
    """166 Outliner: Expand all and Collapse all write every node's model."""
    module, frame = screen(plain, '166_outliner_trees')
    frame()
    was = nodes(module.STATE['scene'])
    assert True in was.values() and False in was.values()
    roots = [item['id'] for item in module.STATE['scene'] if item['children']]
    top = lambda: {nodes(module.STATE['scene'])[name] for name in roots}
    frame(False)
    assert top() == {False}
    module.set_all_open(module.STATE['scene'], True)            # Expand all, against a hold shut: an edit
    frame(False)
    assert top() == {False}, 'still shut'
    frame(None, times=8)
    assert set(nodes(module.STATE['scene']).values()) == {True}, 'Expand all shows when the hold goes'
    module.set_all_open(module.STATE['scene'], False)
    frame()
    frame(True, times=8)
    assert set(nodes(module.STATE['scene']).values()) == {True}
    module.set_all_open(module.STATE['scene'], True)            # Expand all under a hold open: the echo
    frame(True)
    frame(None)
    assert top() == {False}, 'documented loss: it equals the held direction'


def test_settings_advanced_header(plain):
    """118 Settings: one model-driven header among ordinary controls."""
    module, frame = screen(plain, '118_settings_typeset')
    module.STATE['section'] = next(name for name, groups in module.SECTIONS.items() if any('open' in g for g in groups))
    frame()
    assert module.STATE['advanced_open'] is False
    kept = {key: value for key, value in module.STATE.items() if key != 'advanced_open' and not key.startswith('measured')}
    frame(True)
    assert module.STATE['advanced_open'] is True
    frame(None)
    assert module.STATE['advanced_open'] is False
    assert {key: module.STATE[key] for key in kept} == kept


# A guest app (gui_module) under a block of its host: the screen's own model, through the hosted route.

@pytest.mark.parametrize('ordinary', [False, True], ids=['child exits routed through the host (diagnostic)', 'ordinary hosting'])
@pytest.mark.parametrize('name, read', [
    ('136_tasks_branches', lambda state: [section['open'] for section in state['sections']]),
    ('166_outliner_trees', lambda state: [item['is_open'] for item in state['scene'] if item['children']]),
], ids=['136 tasks', '166 outliner'])
def test_a_guest_app_is_held_by_a_block_of_its_host(hosts, tmp_path, name, read, ordinary):
    import contextlib
    import gauntlet
    import readout
    from meltygui import gui_module
    path = tmp_path / f'{name}.py'
    path.write_text((gauntlet.SCREENS / f'{name}.py').read_text() + readout.LOOP)
    guest = gui_module(path, background=False, live=False)
    size = gauntlet.target(name)['size']
    looks = [None]

    def app():
        if looks[0] is None:
            return guest(name='guest', left=0, top=0, width=size[0], height=size[1])
        with looks[0]:
            return guest(name='guest', left=0, top=0, width=size[0], height=size[1])

    with contextlib.nullcontext() if ordinary else readout.counted_children():
        host = Host(app)
        hosts.append(host)
        module = next(iter(host.cache.bindings.values())).state.app

        def frame(look):
            looks[0] = look
            for _ in range(3):                                  # the style alone runs the guest again: nothing is invalidated here
                host.frame()
            assert not module.error, module.error
            return read(module.namespace['STATE'])

        host.frame()
        if ordinary and module.error:
            pytest.xfail('with no style either: gui_module loses count of `with imgui.begin_child` (docs/DEVELOPMENT.md, hosting caveat)')
        was = frame(None)
        assert True in was
        assert set(frame(SHUT)) == {False}
        assert set(frame(OPEN)) == {True}
        assert frame(None) == was
