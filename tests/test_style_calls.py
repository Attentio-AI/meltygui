"""Calls under a table (core/styling/style_calls.py), where the cases of test_style_inside.py do
not reach: an app with no other style, a view that runs alone, a body that raises, a swapped view
that is declared again unchanged. The views and probes are that file's. On a reserved desktop:

    .venv/bin/pytest tests/test_style_calls.py
"""
import test_relative_style as base
from test_relative_style import rules, typeface         # fixtures
import test_style_inside as cases
from test_style_inside import probes                    # fixture
from meltygui.core.styling import relative_style, style_calls
from meltygui.core.styling.relative_style import style
from meltygui.core.styling.style_table import EMPTY


def test_a_table_in_an_app_with_no_other_style(typeface):
    """The first frame records with the binding itself, the next with the style engine: the rows hold in both."""
    relative_style.STYLES.clear()
    host = typeface(cases.kennel({float: cases.BIG, (cases.Dog, str): cases.SMALL}))
    host.settle()
    assert cases.fonts() == {**cases.at(22, cases.leaf('age', *cases.PETS)), **cases.at(13, cases.leaf('name', *cases.DOGS))}
    assert host.step() == [] and style_calls.TABLE[0] is EMPTY


def test_a_table_in_a_body_of_an_app_with_no_other_style(typeface):
    relative_style.STYLES.clear()

    def body():
        with style(inside={(cases.tabs, cases.tab): cases.swap(cases.fancy_tab), (cases.fancy_tab, cases.button): cases.BIG}):
            cases.tabs(cases.TITLES, name='tabs')
    host = typeface(cases.bodied(body))
    host.settle()
    assert cases.DREW['tab one'] == 'fancy_tab'
    assert cases.fonts() == cases.at(22, {'one close', 'one label', 'two close', 'two label'})
    assert host.step() == []


def test_a_view_that_runs_alone_is_where_it_was(typeface):
    """A view is run by itself, with none of its callers running: what it draws has the rows of
    the path through the list and the dict above it, and no table is left in force after."""
    host = typeface(cases.kennel({(list, dict, cases.Dog, float): cases.BIG, 'name': cases.SMALL}))
    host.settle()
    want = {**cases.at(22, cases.leaf('age', 'rex', 'pip', 'bo')), **cases.at(13, cases.leaf('name', *cases.PETS))}
    assert cases.fonts() == want
    for tag in ('rex', 'root/0', 'pip', 'rex.age'):
        base.SEEN.clear()
        host.cache.graph.invalidate_node(base.NODES[tag])
        host.settle()
        assert tag in base.SEEN and cases.fonts() == {key: size for key, size in want.items() if key in base.SEEN}, tag
    assert style_calls.TABLE[0] is EMPTY


def test_a_body_that_raises_leaves_no_table_in_force(typeface):
    def body():
        with style(inside={float: cases.BIG}):
            cases.pet(cases.TOM, key='tom')
            raise ValueError('the body of the case')
    try:
        typeface(cases.bodied(body))
    except ValueError:
        pass
    assert style_calls.TABLE[0] is EMPTY and relative_style.OPEN[0] == 0


def test_the_rule_of_a_table_above_a_view_is_asked_as_its_run_begins(typeface):
    look = [False]
    style(inside=lambda parent: parent | ({float: cases.SMALL} if look[0] else {}))(cases.pet)
    host = typeface(cases.kennel())
    host.settle()
    assert cases.fonts() == {}
    look[0] = True
    host.cache.graph.invalidate_node(base.NODES['tom'])
    host.settle()                                               # (the new size is baked, which runs every view)
    assert cases.fonts() == cases.at(13, cases.leaf('age', *cases.PETS))
    assert host.step() == []


def test_a_swapped_view_is_declared_again_without_running(typeface):
    def body():
        with style(inside={(cases.tabs, cases.tab): cases.swap(cases.fancy_tab)}):
            cases.tabs(cases.TITLES, name='tabs')
    host = typeface(cases.bodied(body))
    host.settle()
    host.cache.graph.invalidate_node(base.NODES['tabs'])
    assert host.step() == ['tabs']                              # the tabs it calls are the views they were swapped for
    host.cache.graph.invalidate_node(base.NODES['yard'])
    assert host.step() == ['yard']
    assert cases.DREW['tab one'] == 'fancy_tab'


def test_the_rows_that_name_a_view_open_no_block_in_the_body_that_calls_it(typeface):
    """Nothing of the caller's body is drawn inside the call of a view: the row is that view's
    own, and the body that calls it has pushed nothing."""
    host = typeface(cases.kennel({float: cases.BIG}))
    host.settle()
    levels = host.cache.levels
    assert base.NODES['rex'] not in levels.spans and levels.pushed[base.NODES['rex.age']].get('own')
    host.cache.graph.invalidate_node(base.NODES['rex'])
    assert host.step() == ['rex']                               # its leaves are declared again, and none runs
    assert cases.fonts() == cases.at(22, cases.leaf('age', *cases.PETS))


def test_a_rule_in_a_row_is_asked_once_for_the_thing_as_above_its_view(typeface):
    """The Cat's view is 2 larger than the view around it, and each view in it 2 larger again."""
    host = typeface(cases.kennel({cases.Cat: style(font=lambda parent: parent + 2)}))
    host.settle()
    assert cases.fonts() == {'tom': 20, 'tom.name': 22, 'tom.age': 22}


def test_a_view_a_surface_made_is_seen_by_a_table_that_names_things_by_what_they_are():
    """Made with `RetainedGui.gui`, not `@gui`: a row for `object` names its call all the same."""
    from test_style_effect import Stage
    from conftest import _ensure_gl_context
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    _ensure_gl_context()
    stage, swapped = Stage(RetainedGui(calibration=False)), []
    try:
        chip = stage.view('chip', lambda draw_list: None, 30, 20)

        def paint(draw_list):
            with style(inside={object: style(view=lambda *values, **arguments: swapped.append(arguments))}):
                chip(left=60, top=10)
            chip(left=10, top=10, name='as written')
        stage.show(paint, frames=2)
        assert swapped and swapped[0] == {'left': 60, 'top': 10} and 'chip' in stage.nodes
    finally:
        stage.cache.close()


def test_a_view_swapped_for_one_that_scrolls_and_back_is_composed(typeface):
    """A Dog under `draw_any` is a card, then the collection `draw_any` picks (a view that
    scrolls: the raster keeps the rows it holds), then a card again. The rows went with the
    collection: the raster must not name them for the card."""
    from meltygui.core.rendering.gui_any import draw_any
    cards = [True]

    def body():
        with style(inside=lambda parent: parent | ({cases.Dog: cases.swap(cases.card)} if cards[0] else {})):
            draw_any(cases.MAX, name='in', width=200.0, height=90.0)
    host = typeface(cases.bodied(body))
    host.settle()
    assert cases.DREW.get('card max') == 'card'
    for cards[0] in (False, True, False, True):
        cases.DREW.clear()
        host.settle()
        assert ('card max' in cases.DREW) is cards[0]
    assert host.step() == []
