"""Calls under a table (core/styling/relative_style.py), where the cases of test_style_inside.py do
not reach: an app with no other style, a view that runs alone, a body that raises, a swapped view
that is declared again unchanged. The views and probes are that file's. On a reserved desktop:

    .venv/bin/pytest tests/test_style_calls.py
"""
import pytest

import test_relative_style as base
from test_relative_style import rules, typeface         # fixtures
import test_style_inside as cases
from test_style_inside import probes                    # fixture
from meltygui import style


def where():
    """A plain function that a row `where: cases.swap(under)` swaps: it says whether a table is in force."""
    return 'under no table'


def under():
    return 'under a table'


def test_worker_does_not_inherit_a_swap():
    from concurrent.futures import ThreadPoolExecutor

    def title():
        return 'plain'

    with ThreadPoolExecutor(1) as pool:
        with style(inside={title: style(view=lambda: 'local')}):
            assert title() == 'local'
            assert pool.submit(title).result() == 'plain'
        assert title() == 'plain'


def test_failed_open_leaves_the_next_call_outside_the_path():
    import pytest

    def leaf():
        return 'plain'

    def branch():
        return leaf()

    def broken(parent):
        raise ValueError('no table')

    with style(inside={branch: style(inside=broken), (branch, leaf): style(view=lambda: 'inside')}):
        with pytest.raises(ValueError, match='no table'):
            branch()
        assert leaf() == 'plain'


def test_plain_swap_preserves_the_call():
    import inspect
    from meltygui.core.definition_hotswap import patch_function

    def title(text='before', *, size=3):
        return text, size

    def edited(text='after', *, size=4):
        return text, size

    def replacement(*args, **kwargs):
        return args, kwargs

    signature = inspect.signature(title)
    with style(inside={title: style(view=replacement)}):
        assert title(text='a') == ((), {'text': 'a'})
        assert title() == ((), {})
        assert title('a', size=9) == (('a',), {'size': 9})
    assert inspect.signature(title) == signature
    undo = patch_function(title, edited)
    assert inspect.signature(title) == inspect.signature(edited)
    assert title() == ('after', 4)
    undo()
    assert inspect.signature(title) == signature
    assert title() == ('before', 3)
    title.__defaults__ = ('custom',)
    assert title() == ('custom', 3)


def test_a_function_rows_name_and_none_swaps_keeps_its_own_parameters():
    """Only a function a row swaps is handed the call as the caller wrote it, from the table that swaps it on."""
    def step(value, name=None, left=0.0):
        return leaf(value)

    def leaf(value, size=3):
        return value, size

    def other(*args, **kwargs):
        return args, kwargs

    with style(inside={(step, leaf): style()}):
        assert step(1) == (1, 3)
    with style(inside={(step, leaf): style(view=other)}):
        assert step(1) == ((1,), {})                # as written: `size` was not passed
    assert step(1) == (1, 3) and leaf(2, size=5) == (2, 5)


@pytest.mark.style_internal
def test_a_named_function_keeps_its_own_parameters_in_its_dispatcher():
    """Its dispatcher passes the call on as it was bound, with nothing packed again, until a row swaps it."""
    from meltygui.core.runtime import dispatch

    def step(value, name=None, left=0.0):
        return leaf(value)

    def leaf(value, size=3):
        return value, size

    def other(*args, **kwargs):
        return args, kwargs

    with style(inside={(step, leaf): style()}):
        assert step(1) == (1, 3)
    for function in (step, leaf):
        assert not function.__code__.co_flags & (dispatch.VARARGS | dispatch.VARKEYWORDS)
    with style(inside={(step, leaf): style(view=other)}):
        assert step(1) == ((1,), {})
    assert leaf.__code__.co_flags & dispatch.VARARGS and not step.__code__.co_flags & dispatch.VARARGS


def as_written(*args, **kwargs):
    return args, kwargs


def test_a_function_swapped_after_it_was_named_shows_the_defaults_it_has_now():
    """Named first, its defaults assigned, then swapped: inspection follows the function as it is."""
    import inspect

    def leaf(value='old', *, size=3):
        return value, size

    with style(inside={leaf: style()}):
        assert leaf() == ('old', 3)
    leaf.__defaults__, leaf.__kwdefaults__ = ('new',), {'size': 8}
    assert leaf() == ('new', 8)
    expected = inspect.signature(leaf)
    with style(inside={leaf: style(view=as_written)}):
        assert inspect.signature(leaf) == expected
        assert leaf() == ((), {})


def test_undoing_an_edit_made_before_a_swap_keeps_the_signature():
    import inspect
    from meltygui.core.definition_hotswap import patch_function

    def leaf(value='old'):
        return value

    def edited(value='new', *, extra=3):
        return value, extra

    expected = inspect.signature(leaf)
    with style(inside={leaf: style()}):
        assert leaf() == 'old'
    undo = patch_function(leaf, edited)
    swap = style(inside={leaf: style(view=as_written)})
    with swap:
        assert leaf(value='x') == ((), {'value': 'x'})
    undo()
    assert inspect.signature(leaf) == expected
    with swap:
        assert leaf(value='x') == ((), {'value': 'x'})


def test_a_function_whose_parameters_cannot_be_written_out_is_named_all_the_same():
    """The code of a generator expression (a parameter called `.0`), one that captures a name the
    dispatcher uses, and a parameter that is a keyword: each runs with the defaults it has now and
    shows its own signature."""
    import inspect
    import types

    def inner(maker):
        return next(item for item in maker.__code__.co_consts if isinstance(item, types.CodeType))

    code = inner(lambda: (x for x in ()))
    first = types.FunctionType(code, globals(), argdefs=(iter((1,)),))
    expected = inspect.signature(first)
    with style(inside={first: style()}):
        assert list(first()) == [1]
    first.__defaults__ = (iter((2,)),)
    assert list(first()) == [2]
    assert tuple(inspect.signature(first).parameters) == tuple(expected.parameters)

    args = 5
    captured = types.FunctionType(inner(lambda: (x + args for x in ())), globals(), closure=(types.CellType(5),))
    with style(inside={captured: style()}):
        assert list(captured(iter((1,)))) == [6]

    for name in ('class', '__debug__', '\u212a'):        # a keyword, a name no parameter may have, one the compiler respells
        def odd(value):
            return value
        odd.__code__ = odd.__code__.replace(co_varnames=(name,))
        with style(inside={odd: style()}):
            assert odd(**{name: 3}) == 3


def test_edited_function_used_only_as_a_replacement():
    from meltygui.core.definition_hotswap import patch_function

    def called():
        return 'called'

    def original(text='old'):
        return text

    def edited(text='new'):
        return text

    block = style(inside={called: style(view=original), original: style()})
    with block:
        assert called() == 'old'
        patch_function(original, edited)
        assert called() == 'new'


def test_independent_modules_keep_their_own_rule_globals(typeface):
    def module(row):
        namespace = {'small': row}
        exec('def pick(parent): return {float: small}', namespace)
        return style(inside=namespace['pick'])
    first, second = module(cases.SMALL), module(cases.BIG)

    def body():
        with first:
            cases.mark(1.0, tag='first')
        with second:
            cases.mark(2.0, tag='second')
    cases.settled(typeface, cases.bodied(body))
    assert cases.fonts() == {'first': 13.0, 'second': 22.0}


@pytest.mark.style_internal
def test_independent_modules_keep_their_own_rule_globals_in_the_style():
    def module(size):
        namespace = {'small': style(font_size=size)}
        exec('def pick(parent): return {float: small}', namespace)
        return style(inside=namespace['pick'])
    first, second = module(13.0), module(22.0)
    assert first.inside({})[float].font_size == 13.0
    assert second.inside({})[float].font_size == 22.0


def test_shape_changes_in_place(typeface):
    value = [1.0, 2.0]
    block = style(inside={cases.Shaped(list, (2,), float): cases.BIG})

    def body():
        with block:
            cases.mark(value, name='row', tag='row')
    host = cases.settled(typeface, cases.bodied(body))
    assert base.SEEN['row'] == 22
    for other, size in (([3.0], cases.PLAIN), ([], 22)):
        value[2:] = other
        host.cache.graph.invalidate_node(base.NODES['yard'])
        host.settle()
        assert base.SEEN['row'] == size
    assert host.step() == []


def test_shape_swap_after_parent_only_redraw(typeface):
    value = [1.0, 2.0]
    block = style(inside={cases.Shaped(list, (3,), float): style(view=cases.group)})

    def body():
        with block:
            cases.mark(value, name='row', tag='row')
    host = cases.settled(typeface, cases.bodied(body))
    assert cases.DREW['row'] == 'mark'
    for other, view in (([3.0], 'group'), ([], 'mark')):
        value[2:] = other
        host.cache.graph.invalidate_node(base.NODES['yard'])
        host.settle()
        assert cases.DREW['row'] == view
    assert host.step() == []


def test_named_row_rechecks_its_font_rule(typeface):
    size = [13.0]
    block = style(inside={float: style(font_size=lambda: size[0])})

    def body():
        with block:
            cases.mark(1.0, tag='row')
    host = cases.settled(typeface, cases.bodied(body))
    assert base.SEEN['row'] == 13.0
    size[0] = 22.0
    host.cache.graph.invalidate_node(base.NODES['yard'])
    host.settle()
    assert base.SEEN['row'] == 22.0
    assert host.step() == []


def test_a_table_in_an_app_with_no_other_style(typeface, rules):
    """The first frame records with the binding itself, the next with the style engine: the rows hold in both."""
    rules.clear()
    host = typeface(cases.kennel({float: cases.BIG, (cases.Dog, str): cases.SMALL, where: cases.swap(under)}))
    host.settle()
    assert cases.fonts() == {**cases.at(22, cases.leaf('age', *cases.PETS)), **cases.at(13, cases.leaf('name', *cases.DOGS))}
    assert host.step() == [] and where() == 'under no table'


def test_a_table_in_a_body_of_an_app_with_no_other_style(typeface, rules):
    rules.clear()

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
    host = typeface(cases.kennel({(list, dict, cases.Dog, float): cases.BIG, 'name': cases.SMALL, where: cases.swap(under)}))
    host.settle()
    want = {**cases.at(22, cases.leaf('age', 'rex', 'pip', 'bo')), **cases.at(13, cases.leaf('name', *cases.PETS))}
    assert cases.fonts() == want
    for tag in ('rex', 'root/0', 'pip', 'rex.age'):
        base.SEEN.clear()
        host.cache.graph.invalidate_node(base.NODES[tag])
        host.settle()
        assert tag in base.SEEN and cases.fonts() == {key: size for key, size in want.items() if key in base.SEEN}, tag
    assert where() == 'under no table'


@pytest.mark.style_internal
def test_a_view_that_runs_alone_leaves_no_table_in_the_engine(typeface):
    from meltygui.core.styling import relative_style
    from meltygui.core.styling.style_table import EMPTY
    host = typeface(cases.kennel({(list, dict, cases.Dog, float): cases.BIG, 'name': cases.SMALL}))
    host.settle()
    for tag in ('rex', 'root/0', 'pip', 'rex.age'):
        host.cache.graph.invalidate_node(base.NODES[tag])
        host.settle()
    assert relative_style.TABLE.get() is EMPTY


def test_a_body_that_raises_leaves_no_table_in_force(typeface):
    """The body raises in its block, which held a table as it did: after its frame no table is in force."""
    said = []

    def body():
        with style(inside={float: cases.BIG, where: cases.swap(under)}):
            cases.pet(cases.TOM, key='tom')
            said.append(where())
            raise ValueError('the body of the case')
    typeface(cases.bodied(body))
    assert set(said) == {'under a table'} and where() == 'under no table'


@pytest.mark.style_internal
def test_a_body_that_raises_leaves_no_block_open_in_the_engine(typeface):
    from meltygui.core.styling import relative_style
    from meltygui.core.styling.style_table import EMPTY

    def body():
        with style(inside={float: cases.BIG}):
            cases.pet(cases.TOM, key='tom')
            raise ValueError('the body of the case')
    typeface(cases.bodied(body))
    assert relative_style.TABLE.get() is EMPTY and relative_style.NOW[0] is relative_style.ROOT


def test_the_rule_of_a_table_above_a_view_is_asked_as_its_run_begins(typeface):
    """Bake 13 first so a font upload cannot refresh the whole tree for the rule."""
    def small():
        with cases.SMALL:
            cases.mark(1.0, tag='small')
    cases.settled(typeface, cases.bodied(small))
    base.SEEN.clear()
    look = [False]
    style(inside=lambda parent: parent | ({float: cases.SMALL} if look[0] else {}))(cases.pet)
    host = typeface(cases.kennel())
    host.settle()
    assert cases.fonts() == {}
    look[0] = True
    for name in cases.PETS:
        host.cache.graph.invalidate_node(base.NODES[name])
        host.settle()
        assert cases.fonts()[f'{name}.age'] == 13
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
    host.cache.graph.invalidate_node(base.NODES['rex'])
    assert host.step() == ['rex']                               # its leaves are declared again, and none runs
    assert cases.fonts() == cases.at(22, cases.leaf('age', *cases.PETS))


@pytest.mark.style_internal
def test_the_rows_that_name_a_view_are_held_by_that_view_in_the_engine(typeface):
    host = typeface(cases.kennel({float: cases.BIG}))
    host.settle()
    levels = host.cache.levels
    child = levels.contexts[base.NODES['rex.age']]
    assert child.start is not None
    assert child.layers[child.start] is cases.BIG.layer()
    assert cases.BIG.layer() not in levels.contexts[base.NODES['rex']].layers


def test_a_rule_in_a_row_is_asked_once_for_the_thing_as_above_its_view(typeface):
    """The Cat's view is 2 larger than the view around it, and each view in it 2 larger again."""
    host = typeface(cases.kennel({cases.Cat: style(font_size=lambda parent: parent + 2)}))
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
