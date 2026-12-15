"""`style(hide=..., branches=...)` drawn: the rows of a dictionary and the named calls of a body,
through a hidden window (reserved desktop). Trial F10: the parent describes its group.

    .venv/bin/pytest tests/test_style_structure_view.py

The Camera dictionary is the one of docs/GUI_STYLING.md. `shown(host)` is its rows as text, in
order: a key, `[label]` for the header of a branch a style made, a child of one indented. To add
a case, draw `inspect(...)` or `panel(...)` under a style of your own and compare the rows.
"""
import pytest

import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering.gui_any import draw_any
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.styling import style_calls
from meltygui.core.styling.relative_style import style
from meltygui.view.common.dict_view import GAP, Tree, draw_collection
from meltygui.view.common.value_view import LEAD, draw_float

ROW = 13.0 + 2.0 * LEAD + 2.0 * GAP             # a collection's row at the font of the test context
ENTER = (glfw.KEY_ENTER, 0)
LENS = style(hide=('Exposure',), branches={'Lens': ('Aperture', 'Focus')})
RAN = []


def shot():
    return {'Scene': 'Blue hour', 'Camera': {'Aperture': 2.8, 'Focus': {'Tracking': True, 'Distance': 4.25}},
            'Grade': {'Exposure': 0.65}}


class App:
    """An immediate root that draws dictionaries side by side, each under its own style (None: none).
    `looks` and `data` are edited between frames, as a developer edits the code that runs."""

    def __init__(self, *looks, data=None, around=None, **arguments):
        self.looks, self.around = list(looks), around
        self.data = [shot() if data is None else data for _ in looks]
        self.trees = [Tree() for _ in looks]
        self.arguments = {'expand': 3, 'height': 400.0, **arguments}
        self.results = []

    def __call__(self):
        self.results = []
        if self.around is not None:
            self.around.push()
        try:
            for at, look in enumerate(self.looks):
                if look is not None:
                    look.push()
                try:
                    self.results.append(draw_any(self.data[at], name=f'shot {at}', left=at * 400.0, top=0.0, width=400.0,
                                                 tree=self.trees[at], **self.arguments))
                finally:
                    if look is not None:
                        look.pop()
        finally:
            if self.around is not None:
                self.around.pop()


@pytest.fixture
def host():
    made = []

    def make(app):
        made.append(Host(app))
        made[-1].app = app
        return made[-1]
    yield make
    del style_calls.NOTES[:]
    for one in made:
        one.close()


def shown(host, at=0):
    """The rows of dictionary `at`, top to bottom, as text."""
    rows, found = host.app.trees[at].rows, []
    for _, node, index in rows.window(0, 10_000):
        slot = node.slots[index] if node.slots is not None else (0, None, 0)
        if slot[0] < 0:
            found.append('  ' * node.depth + f'[{slot[1].label}]')
        else:
            found.append('  ' * (node.depth + (slot[1] is not None)) + str(node.key(index)))
    return found


def views(host):
    """How many views of each kind are declared."""
    found = {}
    for record in host.cache.records.values():
        found[record[2].__name__] = found.get(record[2].__name__, 0) + 1
    return found


def place(host, text, at=0):
    """(x in the value column, y in the middle) of the row whose text is `text`."""
    return at * 400.0 + 200.0, [row.strip() for row in shown(host, at)].index(text) * ROW + ROW * 0.5


def chevron(host, text, at=0):
    return at * 400.0 + 12.0, place(host, text, at)[1]


def settle(host, frames=3):
    for _ in range(frames):
        host.frame()


PLAIN = ['Scene', 'Camera', '  Aperture', '  Focus', '    Tracking', '    Distance', 'Grade', '  Exposure']
FOLDED = ['Scene', 'Camera', '  [Lens]', '    Aperture', '    Focus', '      Tracking', '      Distance', 'Grade']


# --- The Camera dictionary: hide one row, fold two others, and take it all away again -------------

def test_under_no_structure_the_rows_are_as_written(host):
    one = host(App(None))
    assert shown(one) == PLAIN and views(one) == {'draw_collection': 1, 'end': 1, 'branch': 3, 'draw_str': 1,
                                                  'draw_float': 3, 'draw_bool': 1}


def test_a_hidden_row_is_gone_and_a_branch_stands_before_its_first_child(host):
    one = host(App(LENS))
    assert shown(one) == FOLDED
    # Exposure has no editor; Lens has the chevron a dict's row has, and nothing else is new.
    assert views(one) == {'draw_collection': 1, 'end': 1, 'branch': 4, 'draw_str': 1, 'draw_float': 2, 'draw_bool': 1}
    assert one.app.trees[0].rows.notes == []
    assert one.app.results[0] == (False, one.app.data[0])


def test_two_copies_with_the_same_labels_are_each_their_own(host):
    one = host(App(LENS, None))
    assert shown(one, 0) == FOLDED and shown(one, 1) == PLAIN
    one.click(*chevron(one, '[Lens]', 0))
    settle(one)
    assert shown(one, 0) == ['Scene', 'Camera', '  [Lens]', 'Grade'] and shown(one, 1) == PLAIN
    one.app.looks[1] = LENS                                         # the second copy, later: its own branch, open
    settle(one)
    assert shown(one, 1) == FOLDED and shown(one, 0)[2:] == ['  [Lens]', 'Grade']
    assert one.app.trees[0].folded == [('Camera', 'Lens')] and one.app.trees[1].folded == []


def test_shut_reopen_edit_distance_and_remove_the_style(host):
    one = host(App(LENS))
    data = one.app.data[0]
    before = views(one)
    one.click(*chevron(one, '[Lens]'))
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  [Lens]', 'Grade']
    assert views(one) == {'draw_collection': 1, 'end': 1, 'branch': 3, 'draw_str': 1}      # its children have no views
    assert one.app.trees[0].folded == [('Camera', 'Lens')] and one.app.trees[0].flipped == []
    assert one.app.results[0] == (False, data), 'a shut branch is no edit'
    one.click(*chevron(one, '[Lens]'))
    settle(one)
    assert shown(one) == FOLDED and views(one) == before and one.app.trees[0].folded == []
    one.click(*place(one, 'Distance'))
    one.frame(text='9.5')
    one.frame(keys=[ENTER])
    assert data['Camera']['Focus']['Distance'] == 9.5 and one.app.data[0] is data           # written where it always was
    one.click(*chevron(one, '[Lens]'))
    one.app.looks[0] = None                                         # the style is removed while its branch is shut
    settle(one)
    assert shown(one) == PLAIN and data['Grade'] == {'Exposure': 0.65}
    assert one.app.trees[0].flipped == []                           # the choices made before the style are as they were
    one.app.looks[0] = LENS                                         # and the choice made under it is kept for its return
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  [Lens]', 'Grade']


def test_an_editor_keeps_its_identity_into_a_branch_and_out_of_it(host):
    """A typing session is state of the view of Distance: it lives on when Distance becomes a
    child of Lens and when the style goes, since the view is declared under the same identity."""
    one = host(App(None))
    one.click(*place(one, 'Distance'))
    one.frame(text='7')
    typing = lambda: [state.field for state in one.cache.states.values() if getattr(state, 'field', None) is not None]
    session = typing()
    assert len(session) == 1
    one.app.looks[0] = LENS
    settle(one)
    assert shown(one) == FOLDED and typing() == session and typing()[0] is session[0]
    one.app.looks[0] = None
    settle(one)
    assert typing() and typing()[0] is session[0]
    one.frame(keys=[ENTER])
    assert one.app.data[0]['Camera']['Focus']['Distance'] == 7.0


def test_a_single_child_is_a_branch_too(host):
    one = host(App(style(branches={'Light': 'Exposure'})))
    assert shown(one)[-3:] == ['Grade', '  [Light]', '    Exposure']
    one.click(*chevron(one, '[Light]'))
    settle(one)
    assert shown(one)[-2:] == ['Grade', '  [Light]']


def test_a_dict_that_is_a_child_of_a_branch_keeps_its_own_chevron_and_choice(host):
    one = host(App(LENS))
    one.click(*chevron(one, 'Focus'))                               # the dict Focus, inside Lens: shut by the user
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  [Lens]', '    Aperture', '    Focus', 'Grade']
    assert one.app.trees[0].flipped == [('Camera', 'Focus')] and one.app.trees[0].folded == []
    one.click(*chevron(one, '[Lens]'))
    one.click(*chevron(one, '[Lens]'))
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  [Lens]', '    Aperture', '    Focus', 'Grade']      # still shut inside
    one.app.looks[0] = None
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  Aperture', '  Focus', 'Grade', '  Exposure']


# --- What is drawn when the description does not fit ----------------------------------------------

def test_rows_that_do_not_follow_each_other_are_one_branch_and_nothing_moves(host):
    one = host(App(style(branches={'Look': ('Scene', 'Grade')})))
    assert shown(one) == ['[Look]', '  Scene', 'Camera', '  Aperture', '  Focus', '    Tracking', '    Distance',
                          '  Grade', '    Exposure']
    assert one.app.trees[0].rows.notes == ["Look: 'Camera' stands between its rows and stays where it is"]
    one.click(*chevron(one, '[Look]'))
    settle(one)
    assert shown(one) == ['[Look]', 'Camera', '  Aperture', '  Focus', '    Tracking', '    Distance']
    one.click(*place(one, 'Distance'))                              # the row between is as usable as ever
    one.frame(text='3')
    one.frame(keys=[ENTER])
    assert one.app.data[0]['Camera']['Focus']['Distance'] == 3.0


def test_a_missing_child_and_one_named_twice_are_said_and_drawn(host):
    one = host(App(style(branches={'Lens': ('Aperture', 'Zoom'), 'Glass': ('Aperture', 'Focus')})))
    assert shown(one)[1:5] == ['Camera', '  [Lens]', '    Aperture', '  [Glass]']
    assert sorted(one.app.trees[0].rows.notes) == ["Glass: 'Aperture' is in Lens, which was written first",
                                                   "Lens: no 'Zoom' here"]
    one.app.data[0]['Camera']['Zoom'] = 35.0                        # it comes later, after Focus: it joins where it stands
    one.cache.invalidate(one.app.data[0])                           # (changed in place, outside the view that shows it)
    settle(one)
    assert shown(one)[-3:] == ['    Zoom', 'Grade', '  Exposure'] and '      Distance' in shown(one)


def test_hide_wins_over_a_branch_and_the_reverse_shows_it_again(host):
    one = host(App(LENS, around=style(hide=('Aperture',))))        # the outer hide is replaced by the inner one
    assert shown(one) == FOLDED
    one.app.looks[0] = style(hide=lambda parent: parent + ('Exposure',), branches={'Lens': ('Aperture', 'Focus')})
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  [Lens]', '    Focus', '      Tracking', '      Distance', 'Grade']
    one.app.around = None                                           # the hide is taken away: Aperture is in the open branch
    settle(one)
    assert shown(one) == FOLDED


def test_the_whole_branch_its_last_child_and_its_contents(host):
    one = host(App(style(hide=('Camera',))))                        # the whole dict: its row and all below it
    assert shown(one) == ['Scene', 'Grade', '  Exposure'] and views(one)['branch'] == 1
    one.app.looks[0] = style(hide=('Exposure',))                    # the last child of Grade: its header stays, operable
    settle(one)
    assert shown(one)[-1] == 'Grade' and views(one)['branch'] == 3
    grade = one.app.trees[0].rows.top
    assert one.app.trees[0].rows.hidden(grade, 2, 'Grade', one.app.data[0]['Grade'], draw_collection and
                                        __import__('meltygui.core.rendering.keyed', fromlist=['keyed']).keyed(dict)) == 1
    one.click(*chevron(one, 'Grade'))
    settle(one)
    assert one.app.trees[0].flipped == [('Grade',)]
    one.app.looks[0] = style(hide=(float, bool))                    # by type: every number and flag, wherever it is
    settle(one)
    assert shown(one) == ['Scene', 'Camera', '  Focus', 'Grade']


def test_a_row_of_a_table_holds_one_parent_and_a_type_row_every_one(host):
    one = host(App(style(inside={'Camera': style(branches={'Lens': ('Aperture', 'Focus')}),
                                 'Grade': style(hide=('Exposure',))})))
    assert shown(one) == FOLDED
    wide = {'Scene': 'x', 'Exposure': 1.0, 'Camera': {'Exposure': 2.0, 'Aperture': 2.8}}
    one = host(App(style(inside={'Camera': style(hide=('Exposure',))}), data=wide))
    assert shown(one) == ['Scene', 'Exposure', 'Camera', '  Aperture']     # only the one inside Camera
    one = host(App(style(hide=('Exposure',)), data=wide))
    assert shown(one) == ['Scene', 'Camera', '  Aperture']                  # under the style: every parent's own


# --- Input, scroll, state ---------------------------------------------------------------------------

def taken(host, x, y):
    from test_editor_pointer import kept
    host.frame((x, y))
    return 'left_mouse_dragged' in kept(host, (x, y))


def test_nothing_takes_a_hit_where_a_row_was_hidden_or_folded_away(host):
    one = host(App(None))
    exposure = place(one, 'Exposure')
    assert taken(one, *exposure), 'a number: the drag changes it'
    one.app.looks[0] = LENS
    settle(one)
    assert not taken(one, *exposure), 'the row is gone: the window is moved from here'
    assert taken(one, *chevron(one, '[Lens]')), "the header's chevron and label"
    assert not taken(one, 300.0, place(one, '[Lens]')[1]), 'beside the header'
    aperture = place(one, 'Aperture')
    one.click(*chevron(one, '[Lens]'))
    settle(one)
    assert not taken(one, *aperture), 'no hit where a folded row was'
    assert taken(one, *chevron(one, '[Lens]')), 'a shut branch keeps one operable header'


def test_a_field_that_is_being_typed_in_is_hidden_and_comes_back_clean(host):
    one = host(App(None))
    one.click(*place(one, 'Exposure'))
    one.frame(text='0.9')
    one.app.looks[0] = style(hide=('Exposure',))
    settle(one)
    assert shown(one)[-1] == 'Grade' and one.app.data[0]['Grade']['Exposure'] == 0.65
    one.frame(text='5')                                             # what is typed now goes nowhere
    one.frame(keys=[ENTER])
    one.app.looks[0] = None
    settle(one)
    assert one.app.data[0]['Grade']['Exposure'] == 0.65 and shown(one) == PLAIN


def test_a_long_dictionary_keeps_its_rows_in_view_and_its_place(host):
    data = {f'item {at}': float(at) if at % 2 else at for at in range(2000)}
    one = host(App(style(hide=('item 3',), branches={'Odd': float}), data=data, height=260.0))
    rows = one.app.trees[0].rows
    assert rows.count == 2000 and rows.top.folds['Odd'].holds == 999          # 1998 rows of keys, 1 hidden, 1 header... see below
    assert len(one.cache.records) <= int(260 // ROW) + 2 + 4
    one.frame((200.0, 100.0), wheel=-40.0)
    one.frame()
    assert len(one.cache.records) <= int(260 // ROW) + 2 + 4
    first = int(one.cache.states[next(iter(one.cache.root_ids))].scroll_offset[1] // ROW)
    assert first > 20
    one.click(12.0, ROW * 0.5)                                      # nothing to press there: a row of an even item
    settle(one)
    assert one.app.trees[0].rows.count == 2000


def test_a_state_saved_before_branches_were_known_draws(host):
    app = App(LENS)
    del app.trees[0].__dict__['folded']                             # as loaded from a session that never had it
    one = host(app)
    assert shown(one) == FOLDED
    one.click(*chevron(one, '[Lens]'))
    settle(one)
    assert app.trees[0].folded == [('Camera', 'Lens')]


def test_nothing_and_an_empty_value_draw(host):
    one = host(App(LENS, data={}))
    assert shown(one) == []
    one = host(App(style(hide=(), branches={}), None))
    assert shown(one, 0) == PLAIN == shown(one, 1)


def test_with_no_input_nothing_runs_and_no_body_runs_twice(host):
    one = host(App(LENS, None))
    settle(one)
    runs = one.cache.executor.runs
    settle(one, 5)
    assert one.cache.executor.runs == runs, 'an idle frame ran a view'
    twice = one.cache.executor.end_frame                            # the views that ran more than once since it was asked
    twice()
    x, y = chevron(one, '[Lens]')
    for down in (True, False, True, False):                         # shut it, open it: a frame each
        one.frame((x, y), down)
        assert twice() is None, 'a view ran twice in the frame of a press on a header'
    one.app.looks[1] = LENS                                         # the style comes to the second copy
    one.frame()
    assert twice() is None and shown(one, 1) == FOLDED
    one.app.looks[0] = None                                         # and goes from the first
    one.frame()
    assert twice() is None and shown(one, 0) == PLAIN


def test_a_row_with_an_open_popup_is_hidden_and_the_popup_goes_with_it(host):
    from enum import Enum
    mode = Enum('Mode', {f'A_RATHER_LONG_MEMBER_NAME_{at}': at for at in range(8)})      # too wide for its row: a dropdown
    one = host(App(None, data={'mode': mode(1), 'x': 1.0}))
    one.click(250.0, ROW * 0.5)
    one.frame()
    assert views(one).get('options') == 1 and len(one.cache.focus.stack) == 1
    one.app.looks[0] = style(hide=('mode',))
    settle(one)
    assert shown(one) == ['x'] and 'options' not in views(one) and not one.cache.focus.stack
    one.click(250.0, ROW * 0.5)                                     # where the list was: x is there now, nothing is picked
    one.app.looks[0] = None
    settle(one)
    assert one.app.data[0]['mode'] is mode(1) and shown(one) == ['mode', 'x']


def test_a_style_above_a_view_and_a_class_as_a_live_style_describe_too(host):
    tree = Tree()

    @style(hide=('Scene',), branches={'Lens': ('Aperture', 'Focus')})
    @gui
    def boxed(input_value: dict, width=0.0, height=0.0):
        return draw_any(input_value, name='inner', expand=3, left=0.0, top=0.0, width=width, height=height, tree=tree)

    data = shot()
    app = lambda: boxed(data, name='boxed', left=0.0, top=0.0, width=400.0, height=400.0)
    app.trees = [tree]
    one = host(app)
    settle(one)
    assert shown(one) == ['Camera', '  [Lens]', '    Aperture', '    Focus', '      Tracking', '      Distance', 'Grade',
                          '  Exposure']

    class Look:
        hide = ('Exposure',)
        branches = {'Lens': ('Aperture', 'Focus')}

    one = host(App(style(Look)))
    assert shown(one) == FOLDED
    Look.hide = ()                                                  # assigned while the app runs
    Look.branches = {}
    settle(one)
    assert shown(one) == PLAIN


# --- The named calls of a body: no dictionary, the same description -------------------------------

@gui
def panel(input_value: dict, hand=False, width=0.0, height=0.0):
    """Four named sibling calls in the flow (or placed by hand), as an app writes them."""
    RAN.append('panel')
    changed = False
    for at, name in enumerate(('exposure', 'aperture', 'focus', 'gain')):
        where = {'left': 0.0, 'top': 30.0 * at + 30.0, 'width': 200.0} if hand else {}
        edited, input_value[name] = draw_float(input_value[name], name=name, **where)
        changed = changed or edited
    return changed, input_value


class Calls:
    def __init__(self, look=None, hand=False):
        self.look, self.hand = look, hand
        self.data = {'exposure': 0.65, 'aperture': 2.8, 'focus': 4.25, 'gain': 1.0}

    def __call__(self):
        if self.look is None:
            return panel(self.data, name='panel', hand=self.hand, left=0.0, top=0.0, width=300.0, height=200.0)
        with self.look:
            return panel(self.data, name='panel', hand=self.hand, left=0.0, top=0.0, width=300.0, height=200.0)


def laid(host):
    """[(view, top)] of the views in the panel, top to bottom."""
    cache = host.cache
    return sorted(((record[2].__name__, round(cache.graph.rect(node)[1])) for node, record in cache.records.items()
                   if record[2] is not panel.__gui_definition__[0]), key=lambda found: found[1])


CALLS = style(hide=('exposure',), branches={'Lens': ('aperture', 'focus')})


def test_named_calls_are_hidden_and_folded_like_rows_and_the_flow_closes_up(host):
    one = host(Calls())
    pitch = laid(one)[1][1]
    assert laid(one) == [('draw_float', at * pitch) for at in range(4)]
    one.app.look = CALLS
    settle(one)
    assert laid(one) == [('draw_fold', 0), ('draw_float', pitch), ('draw_float', 2 * pitch), ('draw_float', 3 * pitch)]
    one.click(5.0, 5.0)                                             # the header
    settle(one)
    assert laid(one) == [('draw_fold', 0), ('draw_float', pitch)], 'gain follows the shut header'
    assert one.app.data == {'exposure': 0.65, 'aperture': 2.8, 'focus': 4.25, 'gain': 1.0}
    one.click(5.0, 5.0)
    settle(one)
    assert len(laid(one)) == 4
    one.click(150.0, pitch * 2 + 5.0)                               # focus, inside the open branch
    one.frame(text='8')
    one.frame(keys=[ENTER])
    assert one.app.data['focus'] == 8.0
    one.click(5.0, 5.0)
    one.app.look = None
    settle(one)
    assert laid(one) == [('draw_float', at * pitch) for at in range(4)]
    one.app.look = CALLS                                            # the header's choice was its own state: still shut
    settle(one)
    assert laid(one) == [('draw_fold', 0), ('draw_float', pitch)]


def test_named_calls_run_once_for_an_edit_of_the_style_and_not_when_idle(host):
    one = host(Calls(CALLS))
    settle(one)
    del RAN[:]
    settle(one, 4)
    assert RAN == []
    one.frame((5.0, 5.0), True)
    assert RAN == ['panel'], 'the press runs the parent once, in its frame'
    one.frame((5.0, 5.0), False)
    settle(one)
    del RAN[:]
    one.app.look = style(hide=('exposure', 'gain'), branches={'Lens': ('aperture', 'focus')})
    one.frame()
    assert RAN == ['panel']


def test_calls_placed_by_hand_cannot_be_moved_and_the_header_says_so(host):
    one = host(Calls(CALLS, hand=True))
    settle(one)
    tops = dict((top, view) for view, top in laid(one))
    assert 30 not in tops, 'the hidden call leaves its place empty: its siblings were placed by hand'
    assert tops[60] == 'draw_float' and tops[90] == 'draw_float' and tops[120] == 'draw_float'
    assert [view for view, _ in laid(one)].count('draw_fold') == 1 and laid(one)[0][1] < 60
    assert style_calls.NOTES and 'placed by hand' in style_calls.NOTES[-1]
    one.click(5.0, laid(one)[0][1] + 5.0)
    settle(one)
    assert [view for view, _ in laid(one)] == ['draw_fold', 'draw_float'], 'shut: only gain is left, where it was'
    assert laid(one)[1][1] == 120
