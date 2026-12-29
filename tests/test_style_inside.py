"""What a style holds for the things drawn inside it: the table of `style(inside=...)`, whose
paths pick a thing by what it is and what it is in, and `style(view=...)`, which swaps the
function that draws it. The selector guide in docs/GUI_STYLING.md covers both views and plain
functions. The baseline cases draw the same views with no table. Run on a reserved desktop:

    .venv/bin/pytest tests/test_style_inside.py

The views are probes: each body says that it ran, which view it is and the font in force, so a
row is told by the size it gives (`SMALL`, `BIG`). To add a case, draw `kennel(table)`, the
`yard` of a body of your own, or a collection (`litter`), and compare `fonts()` or `DREW`.
"""
import dataclasses
import functools
import sys

import meltygui_imgui as imgui
import pytest

import test_relative_style as base
from test_relative_style import rules, typeface         # fixtures: `rules` is for every case here too
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.rendering.shaped import Shaped
from meltygui import style

PLAIN = 18.0                                    # the UI font of the test host: what no row names is drawn at
SMALL, BIG = style(font_size=lambda: 13.0), style(font_size=lambda: 22.0)
BOLD = style(weight=lambda: 700.0)
DREW, SPAN, COUNT, BUMP, DEN = {}, {}, {}, set(), [None]
SHADE, DYE = {}, set()


@dataclasses.dataclass
class Animal:
    name: object = ''
    age: object = 0.0


@dataclasses.dataclass
class Dog(Animal):
    puppies: list = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class Cat(Animal):
    pass


class Tag(str):
    """A leaf of a collection that `mark` draws (`leaves`): its text is its place."""


def seen(view, tag):
    """A body says that it ran as `view`, at which font, and how wide that font draws a line."""
    base.RAN.append(tag)
    base.NODES[tag] = base.HOSTS[-1].cache.current
    base.SEEN[tag] = imgui.get_font_size()
    SPAN[tag] = imgui.calc_text_size(base.LINE).x
    DREW[tag] = view


@gui(width=None, height=None)
def mark(input_value=None, tag='', width=0.0, height=0.0):
    """A leaf, of any value."""
    tag = tag or str(input_value)
    seen('mark', tag)
    imgui.text(tag)
    return False, input_value


@gui(width=None, height=None)
def pet(input_value: Animal = None):
    """An animal: its name and its age, each a leaf under that name, and its puppies as pets."""
    who = str(input_value.name)
    seen('pet', who)
    mark(input_value.name, name='name', tag=f'{who}.name')
    mark(input_value.age, name='age', tag=f'{who}.age')
    for pup in getattr(input_value, 'puppies', ()):
        pet(pup, key=str(pup.name))


@gui(width=None, height=None)
def card(input_value: Animal = None, width=0.0, height=0.0):
    """Another view of an animal. It draws its puppies as `pet`s: under a row that makes a Dog a
    card they are cards again, as deep as the data goes."""
    who = str(input_value.name)
    seen('card', f'card {who}')
    imgui.text(who)
    for pup in getattr(input_value, 'puppies', ()):
        pet(pup, key=str(pup.name))
    return False, input_value


@gui(width=None, height=None)
def group(input_value=None, tag=''):
    """A dict or a list: each item by `show`. One view for both, so a path tells them by type."""
    seen('group', tag)
    items = input_value.items() if isinstance(input_value, dict) else enumerate(input_value)
    for key, item in items:
        show(item, f'{tag}/{key}')


def show(value, tag):
    """`value` by the view that draws it here. A plain function: a step of a path only for a row
    that names it."""
    if isinstance(value, Animal):
        return pet(value, key=tag)
    if isinstance(value, (dict, list)):
        return group(value, key=tag, tag=tag)
    return mark(value, key=tag, tag=tag)


@gui(width=None, height=None)
def badge(input_value=None, tag='', width=0.0, height=0.0):
    """Another leaf: what a row may draw a value with in place of `mark`."""
    tag = tag or str(input_value)
    seen('badge', tag)
    imgui.text(tag)
    return False, input_value


def strip(titles):
    """A plain function that draws: no decorator, so no view and no state of its own."""
    for title in titles:
        chip(title)


def chip(title):
    button(title, key=title, tag=f'{title} chip')


def dot(title):
    """What a row may run in place of `chip`."""
    button(title, key=title, tag=f'{title} dot')


HELD = [chip]                                    # a reference to `chip`, taken as the module loads


def closed(word):
    """A plain function made in another: a closure, which holds `word`."""
    def chip_of(title):
        button(title, key=title, tag=f'{title} {word}')
    return chip_of


PIN = closed('pin')
PINNED = [PIN]                                   # a reference to that closure, taken as the module loads


def pins(titles):
    """As `strip`, calling the closure through that reference."""
    for title in titles:
        PINNED[0](title)


class Stamp:
    """An object that can be called, and one whose method can: what a row may run in place of `chip`."""

    def __init__(self, word):
        self.word = word

    def __call__(self, title):
        button(title, key=title, tag=f'{title} {self.word}')

    def press(self, title):
        button(title, key=title, tag=f'{title} {self.word} pressed')


def faulty(title):
    """A replacement that fails."""
    raise ZeroDivisionError(title)


def worded(word, title):
    button(title, key=title, tag=f'{title} {word}')


def flat(value, tag):
    """What a row may run in place of `show`: a leaf for any value, which says its type."""
    return mark(type(value).__name__, key=tag, tag=tag)


# What a row may run in place of `chip` besides a function: each with the word its buttons say.
RUNS = {'an object': (Stamp('stamp'), 'stamp'), 'a method': (Stamp('stamp').press, 'stamp pressed'),
        'a partial': (functools.partial(worded, 'partial'), 'partial'),
        'a lambda': (lambda title: worded('lambda', title), 'lambda')}


def held(titles):
    """As `strip`, calling `chip` through that reference."""
    for title in titles:
        HELD[0](title)


@gui(width=None, height=None)
def den(input_value: Animal = None):
    """An animal's view whose own body gives a table (`DEN[0]`) to what it draws."""
    who = str(input_value.name)
    seen('den', f'den {who}')
    with style(inside=DEN[0]):
        mark(input_value.age, name='age', tag=f'{who}.age')


@gui(width=None, height=None)
def yard(input_value=None):
    """A view whose body is the case's: `input_value()` calls views and opens blocks."""
    seen('yard', 'yard')
    input_value()


@gui(width=None, height=None)
def button(input_value: str = '', tag=''):
    seen('button', tag)
    imgui.text(tag)


def counted(view, title, count, draw_state):
    """A tab's body: it says the count it holds, and holds one more when the case asks (`BUMP`)."""
    seen(view, f'tab {title}')
    COUNT[title] = count
    if title in BUMP:
        BUMP.discard(title)
        draw_state.count = count + 1


@gui(width=None, height=None)
def tab(input_value: str = '', count=0, draw_state=None):
    counted('tab', input_value, count, draw_state)
    button(input_value, name='label', tag=f'{input_value} label')


@gui(width=None, height=None)
def fancy_tab(input_value: str = '', count=0, shade=0, draw_state=None):
    """Another view of a tab: the same `count`, a parameter `tab` has not, and a button more."""
    counted('fancy_tab', input_value, count, draw_state)
    button('x', name='close', tag=f'{input_value} close')
    button(input_value, name='label', tag=f'{input_value} label')


@gui(width=None, height=None)
def shaded_tab(input_value: str = '', shade=0, count=0, draw_state=None):
    """A third view of a tab, its parameters in another order: the `count` that `tab` holds, and a
    `shade` that only this view has, one more when the case asks (`DYE`)."""
    counted('shaded_tab', input_value, count, draw_state)
    SHADE[input_value] = shade
    if input_value in DYE:
        DYE.discard(input_value)
        draw_state.shade = shade + 1
    button(input_value, name='label', tag=f'{input_value} label')


@gui(width=None, height=None)
def wrapped_tab(input_value: str = ''):
    """A replacement that calls the view it replaced, under a table of its own that ends the
    swap (`WRAPS[WRAP[0]]`)."""
    seen('wrapped_tab', f'wrap {input_value}')
    button('x', name='close', tag=f'{input_value} close')
    with style(inside=WRAPS[WRAP[0]]):
        tab(input_value, name='plain')


DEPTH = [0]


@gui(width=None, height=None)
def endless_tab(input_value: str = ''):
    """A replacement that calls the view it replaced and says nothing else about it: no end."""
    DEPTH[0] += 1
    assert DEPTH[0] < 400, 'a view swapped for itself ran 400 deep and raised no RecursionError'
    tab(input_value, name='again')


@gui(width=None, height=None)
def tabs(input_value: list = None):
    seen('tabs', 'tabs')
    for title in input_value:
        tab(title, key=title)


@functools.cache
def swap(view):
    """The one style that swaps a thing's view for `view`: the same object each time it is asked for."""
    return style(view=view)


# How a replacement says that the tab it calls is a `tab`: each is a table for the body of `wrapped_tab`.
WRAP = ['the same key']
WRAPS = {
    'the same key': lambda parent: parent | {(tabs, tab): swap(tab)},
    'without the row': lambda parent: {key: row for key, row in parent.items() if key != (tabs, tab)},
    'no rows': {},
}


def deep():
    """How many calls deep this one is."""
    frame, count = sys._getframe(), 0
    while frame is not None:
        frame, count = frame.f_back, count + 1
    return count


REX, TOM = Dog('rex', 3.0, [Dog('pip', 0.5)]), Cat('tom', 7.0)
LONE, BO, MAX, SAM = Dog('lone', 9.0), Dog('bo', 1.0), Dog('max', 4.0), Cat('sam', 2.0)
# A list of: a dict of a Dog (with a puppy) and a Cat; a Dog; a dict of a list of a dict of a Dog;
# a dict of values that are no animals.
KENNEL = [{'rex': REX, 'tom': TOM}, LONE, {'deep': [{'bo': BO}]},
          {'tint': (0.2, 0.5, 1.0), 'pair': (1.0, 2.0), 'yes': True, 'three': 3}]
GROUPS = {'root', 'root/0', 'root/2', 'root/2/deep', 'root/2/deep/0', 'root/3'}
VALUES = {'root/3/tint', 'root/3/pair', 'root/3/yes', 'root/3/three'}
PETS = ('rex', 'pip', 'tom', 'lone', 'bo')
DOGS = ('rex', 'pip', 'lone', 'bo')
TITLES = ['one', 'two']


def whole(*names):
    """Each of those pets with the leaves it draws (not its puppies)."""
    return {tag for name in names for tag in (name, f'{name}.name', f'{name}.age')}


def leaf(part, *names):
    return {f'{name}.{part}' for name in names}


def at(size, tags):
    return dict.fromkeys(tags, size)


def kennel(table=None):
    """The app that draws KENNEL: under `table` in an immediate root, or under no style (None)."""
    def app():
        if table is None:
            return group(KENNEL, name='root', tag='root', left=10.0, top=10.0)
        with style(inside=table):
            group(KENNEL, name='root', tag='root', left=10.0, top=10.0)
    return app


def bodied(body):
    """The app that draws the `yard` of `body`."""
    return lambda: yard(body, name='yard', left=10.0, top=10.0)


def fonts():
    """What was drawn at another size than the UI font, by its tag."""
    return {tag: size for tag, size in base.SEEN.items() if size != PLAIN}


def settled(typeface, app):
    host = typeface(app)
    host.settle()
    return host


def oddly():
    """A body of what the kennel has not: a view passed no value, and lists told apart by their shape."""
    mark(name='empty', tag='empty')
    group([[1.0, 2.0], [1.0, 2.0, 3.0], [1, 2]], name='lists', tag='lists')


ODD = {'yard', 'empty', 'lists', 'lists/0', 'lists/1', 'lists/2', 'lists/0/0', 'lists/0/1', 'lists/1/0', 'lists/1/1',
       'lists/1/2', 'lists/2/0', 'lists/2/1'}


def live(host, tag):
    """The view that said `tag` is still in the tree. (`SEEN` and `DREW` keep what a view said
    last, also after it is gone: a case that says a view went away asks this.)"""
    return base.NODES[tag] in host.cache.records


@pytest.fixture(autouse=True)
def probes():
    DREW.clear(), SPAN.clear(), COUNT.clear(), BUMP.clear(), SHADE.clear(), DYE.clear()
    DEN[0], DEPTH[0], WRAP[0] = None, 0, 'the same key'
    swap.cache_clear()
    yield


@pytest.fixture
def leaves(monkeypatch):
    """`draw_any` draws a `Tag` with `mark`, as an app's `@is_default_for(Tag)` would have it."""
    from meltygui.core.rendering import gui_any
    for module in gui_any.BUILT_IN:
        __import__(module)
    monkeypatch.setitem(gui_any.TYPES, Tag, mark)
    gui_any.ROUTES.clear()
    yield
    gui_any.ROUTES.clear()


def litter():
    """A list of: a dict of a Dog (with a puppy) and a Cat; a Dog. Every name and age is a Tag."""
    def made(kind, name, **more):
        return kind(Tag(f'{name}.name'), Tag(f'{name}.age'), **more)
    return [{'rex': made(Dog, 'rex', puppies=[made(Dog, 'pip')]), 'tom': made(Cat, 'tom')}, made(Dog, 'lone')]


def crate():
    """A dict whose keys are not all names: one with the separator a collection joins keys with, a
    number, a tuple, and under 'x' a dict that holds 'y': the tuple ('x', 'y') is a key of the first
    dict, and the way to 'inner' in the second."""
    return {'a/b': Tag('slash'), 7: Tag('seven'), ('x', 'y'): Tag('pair'), 'x': {'y': Tag('inner')}}


CRATE = {'slash', 'seven', 'pair', 'inner'}


def collection(table=None, value=None):
    """The app that draws `litter()` (or `value`) with `draw_any`, every branch open."""
    from meltygui.core.rendering.gui_any import draw_any
    value = litter() if value is None else value

    def app():
        if table is None:
            return draw_any(value, name='litter', expand=8, left=10.0, top=10.0, width=420.0, height=560.0)
        with style(inside=table):
            draw_any(value, name='litter', expand=8, left=10.0, top=10.0, width=420.0, height=560.0)
    return app


LEAVES = leaf('name', 'rex', 'pip', 'tom', 'lone') | leaf('age', 'rex', 'pip', 'tom', 'lone')


# --- As written: what the design leaves alone -----------------------------------------------------

def test_the_kennel_under_no_table_is_as_written(typeface):
    host = settled(typeface, kennel())
    assert set(base.SEEN) == GROUPS | VALUES | whole(*PETS)
    assert fonts() == {}
    assert {DREW[name] for name in PETS} == {'pet'} and {DREW[tag] for tag in GROUPS} == {'group'}
    assert len(set(SPAN.values())) == 1                 # one font: every line is as wide
    assert host.step() == []                            # idle


def test_tabs_under_no_table_are_tabs_and_keep_their_count(typeface):
    def body():
        tabs(TITLES, name='tabs')
        tab('solo', name='other', key='solo')           # a call may have a name and a key
    host = settled(typeface, bodied(body))
    assert {DREW[f'tab {title}'] for title in ('one', 'two', 'solo')} == {'tab'}
    assert set(base.SEEN) == {'yard', 'tabs', 'tab one', 'tab two', 'tab solo', 'one label', 'two label', 'solo label'}
    assert COUNT == {'one': 0, 'two': 0, 'solo': 0}
    count(host, 'one')
    assert COUNT == {'one': 1, 'two': 0, 'solo': 0}


def count(host, title, asked=BUMP):
    """Have the tab `title` hold one more, then run it again so that COUNT says what it holds.
    `asked=DYE`: one more of its shade."""
    asked.add(title)
    for _ in range(2):
        host.cache.graph.invalidate_node(base.NODES[f'tab {title}'])
        host.settle()


def test_a_collection_under_no_table_draws_its_leaves_as_written(typeface, leaves):
    host = settled(typeface, collection())
    assert {tag: base.SEEN.get(tag) for tag in LEAVES} == at(PLAIN, LEAVES)
    assert not any(view == 'card' for view in DREW.values())
    assert host.step() == []


def test_an_app_that_styles_no_view_draws_the_kennel_as_written(typeface, rules):
    """`rules` leaves a style above a view in every case. An app may have none: its first style
    is then a block, which is another way in."""
    rules.clear()
    host = settled(typeface, kennel())
    assert set(base.SEEN) == GROUPS | VALUES | whole(*PETS) and fonts() == {}
    assert host.step() == []


def test_a_view_passed_no_value_and_lists_under_no_table_are_as_written(typeface):
    host = settled(typeface, bodied(oddly))
    assert set(base.SEEN) == ODD and fonts() == {}
    assert host.step() == []


def test_a_crate_under_no_table_draws_its_leaves_as_written(typeface, leaves):
    host = settled(typeface, collection(value=crate()))
    assert {tag: base.SEEN.get(tag) for tag in CRATE} == at(PLAIN, CRATE)
    assert host.step() == []


def test_a_shaded_tab_under_no_table_keeps_its_count_and_its_shade(typeface):
    host = settled(typeface, bodied(lambda: shaded_tab('one', key='one')))
    count(host, 'one'), count(host, 'one', DYE), count(host, 'one')
    assert (DREW['tab one'], COUNT, SHADE) == ('shaded_tab', {'one': 2}, {'one': 1})


def test_two_windows_under_no_table_each_draw_their_own(typeface):
    one = settled(typeface, bodied(lambda: strip(['a'])))
    two = settled(typeface, bodied(lambda: strip(['z'])))
    assert set(base.SEEN) == {'yard', 'a chip', 'z chip'} and fonts() == {}
    assert one.step() == [] and two.step() == []


# --- Paths: a thing is picked by what it is and what it is in -------------------------------------

def test_a_type_picks_the_values_of_it(typeface):
    settled(typeface, kennel({float: BIG}))
    assert fonts() == at(22, leaf('age', *PETS))


def test_a_type_picks_the_values_of_its_subclasses(typeface):
    settled(typeface, kennel({Animal: BIG}))
    assert fonts() == at(22, whole(*PETS))              # and what a pet draws has the font around it


def test_a_row_styles_a_thing_and_what_is_in_it_and_not_what_is_drawn_after_it(typeface):
    """A Dog and all it draws, its puppy too. The Cat after it in the same dict, and the dict of
    plain values after that, are as written: a row is for a branch, never for what follows it."""
    settled(typeface, kennel({Dog: BIG}))
    assert fonts() == at(22, whole(*DOGS))


def test_a_view_picks_what_it_draws(typeface):
    settled(typeface, kennel({pet: BIG}))
    assert fonts() == at(22, whole(*PETS))


def test_a_name_picks_what_is_called_under_it(typeface):
    settled(typeface, kennel({'age': BIG}))
    assert fonts() == at(22, leaf('age', *PETS))


def test_a_shape_picks_the_values_of_it(typeface):
    settled(typeface, kennel({Shaped(tuple, (3,), float): BIG}))
    assert fonts() == {'root/3/tint': 22}               # the pair of floats beside it is no 3-tuple


def test_object_picks_anything(typeface):
    settled(typeface, kennel({object: BIG}))
    assert fonts() == at(22, GROUPS | VALUES | whole(*PETS))


def test_a_path_is_what_a_thing_is_in_outermost_first(typeface):
    """Dogs inside dicts inside lists: rex and bo, and pip inside rex. Not the Dog that is in the
    list itself, and not the Cat."""
    settled(typeface, kennel({(list, dict, Dog): BIG}))
    assert fonts() == at(22, whole('rex', 'pip', 'bo'))


def test_the_entries_of_a_path_are_met_in_their_order(typeface):
    """A dict, then a list in it, then a Dog in that: bo alone. rex is in a dict that is in a list."""
    settled(typeface, kennel({(dict, list, Dog): BIG}))
    assert fonts() == at(22, whole('bo'))


def test_anything_may_lie_between_two_entries(typeface):
    """bo is four views down from the list its path begins with."""
    settled(typeface, kennel({(list, Dog, float): BIG}))
    assert fonts() == at(22, leaf('age', *DOGS))


@pytest.mark.parametrize('path', [(Dog, Dog), (pet, pet), (pet, Dog), (Dog, pet)])
def test_each_entry_of_a_path_is_another_thing(typeface, path):
    """A Dog in a Dog is the puppy, never a Dog by itself, and one thing is never two entries:
    a view called `pet` that draws a Dog is not a Dog in a `pet`."""
    settled(typeface, kennel({path: BIG}))
    assert fonts() == at(22, whole('pip'))


def test_a_path_mixes_views_types_and_names(typeface):
    settled(typeface, kennel({(group, Dog, 'name'): BIG, (dict, pet, float): SMALL}))
    assert fonts() == {**at(22, leaf('name', *DOGS)), **at(13, leaf('age', 'rex', 'pip', 'tom', 'bo'))}


def test_a_name_in_a_path_is_the_name_of_that_step(typeface):
    """The age of the Cat: the ages of the Dogs are under that name too, and in no Cat."""
    settled(typeface, kennel({(Cat, 'age'): SMALL}))
    assert fonts() == {'tom.age': 13}


def test_object_in_a_path_is_any_one_thing(typeface):
    """What is in a pet, whatever it is: its leaves and its puppy, not the pet."""
    settled(typeface, kennel({(pet, object): BIG}))
    assert fonts() == at(22, leaf('name', *PETS) | leaf('age', *PETS) | {'pip'})


@pytest.mark.parametrize('key', [object, mark, 'empty'], ids=['object', 'its view', 'its name'])
def test_a_view_passed_no_value_is_a_thing_that_object_its_view_and_its_name_pick(typeface, key):
    def body():
        with style(inside={key: BIG}):
            oddly()
    settled(typeface, bodied(body))
    assert base.SEEN['empty'] == 22


def test_a_shape_in_a_path_is_a_step_like_a_type(typeface):
    """The floats in a list of two floats: not those in the list of three, nor the ints in a list of two."""
    def body():
        with style(inside={(Shaped(list, (2,), float), float): BIG}):
            oddly()
    settled(typeface, bodied(body))
    assert fonts() == at(22, {'lists/0/0', 'lists/0/1'})


@pytest.mark.parametrize('more, small', [({}, ()), ({(list, dict, Dog, float): SMALL}, ('rex', 'pip', 'bo'))],
                         ids=['alone', 'beside a longer path'])
def test_a_name_before_the_end_of_a_path_is_a_step_and_no_more(typeface, more, small):
    """What is in the thing called 'root/0/rex': its age and its puppy's. Only a row that ends in a
    name comes before a longer path: this one ends in a type, so the longer row has the ages it names."""
    settled(typeface, kennel({('root/0/rex', float): BIG, **more}))
    assert fonts() == {**at(22, leaf('age', 'rex', 'pip')), **at(13, leaf('age', *small))}


def test_a_rule_in_a_row_is_asked_with_what_is_around_the_thing_it_names(typeface):
    """A row is a style written around each call it names. The age of a Dog is 2 larger than the
    font that Dog draws it in, whichever Dog its path was met with: pip's age is in rex too, and
    is 2 larger than pip, which is large."""
    settled(typeface, kennel({'pip': BIG, (Dog, 'age'): style(font_size=lambda parent: parent + 2.0)}))
    assert fonts() == {**at(20, leaf('age', 'rex', 'lone', 'bo')), **at(22, {'pip', 'pip.name'}), 'pip.age': 24}


def test_a_table_in_an_app_that_styles_no_view_is_met_as_in_any_other(typeface, rules):
    """No style above any view (`rules` leaves one in every other case): a path, a view swapped
    and a plain function swapped, in an app whose first style is this block."""
    rules.clear()

    def body():
        with style(inside={(tabs, tab): swap(fancy_tab), (strip, chip): swap(dot), (Cat, float): SMALL}):
            tabs(TITLES, name='tabs')
            strip(['a'])
            pet(TOM, key='tom')
            pet(LONE, key='lone')
    host = settled(typeface, bodied(body))
    assert (DREW['tab one'], DREW['tab two']) == ('fancy_tab', 'fancy_tab') and 'a dot' in base.SEEN
    assert fonts() == {'tom.age': 13}
    assert host.step() == []

def test_a_view_that_runs_alone_is_under_the_table_it_was_called_under(typeface):
    """The body that holds the table does not run again. The pet does, and what it calls is named
    by the rows as before: its age, a str now, is the row's for a str in a Dog."""
    dog = Dog('ace', 1.0)

    def body():
        with style(inside={(Dog, float): SMALL, (Dog, str): BIG}):
            pet(dog, key='ace', width=300.0, height=120.0)      # a size of its own: the body around it has no cause to run
    host = settled(typeface, bodied(body))
    assert fonts() == {'ace.age': 13, 'ace.name': 22}
    dog.age = 'old'
    host.cache.graph.invalidate_node(base.NODES['ace'])
    assert host.step() == ['ace', 'ace.age']
    host.settle()
    assert fonts() == {'ace.age': 22, 'ace.name': 22}


# --- Which row wins -------------------------------------------------------------------------------

def test_a_table_of_many_rows_and_a_long_path_names_what_it_says_and_no_more(typeface):
    """Two hundred rows that name nothing here, rows that nearly name something, and one path of
    six entries: bo's age, down a list, a dict, a list, a dict and a Dog."""
    nothing = {f'none {at}': BIG for at in range(200)}
    nearly = {(Cat, Dog): BIG, (Dog, Cat): BIG, (tabs, pet): BIG, (float, float): BIG, ('age', float): BIG,
              (dict, dict, dict, Dog): BIG, (Dog, Dog, Dog): BIG}
    host = settled(typeface, kennel({**nothing, (list, dict, list, dict, Dog, float): SMALL, **nearly}))
    assert fonts() == {'bo.age': 13}
    assert host.step() == []


def test_a_thing_is_named_by_the_value_it_draws_now(typeface):
    """One call, whose value is a float and then a str: the row that names it is another."""
    live = [1.0]

    def body():
        with style(inside={float: SMALL, str: BIG}):
            mark(live[0], name='live', tag='live')
    host = settled(typeface, bodied(body))
    assert fonts() == {'live': 13}
    live[0] = 'one'
    host.cache.graph.invalidate_node(base.NODES['yard'])
    host.settle()
    assert fonts() == {'live': 22}

@pytest.mark.parametrize('order', [0, 1])
def test_the_longer_path_wins_whichever_is_written_first(typeface, order):
    rows = [((Dog, float), BIG), (float, SMALL)]
    settled(typeface, kennel(dict(rows[::-1] if order else rows)))
    assert fonts() == {**at(22, leaf('age', *DOGS)), 'tom.age': 13}


@pytest.mark.parametrize('order', [0, 1])
@pytest.mark.parametrize('longer', ['types', 'views'])
def test_a_name_wins_over_a_type_and_over_a_view_however_long_their_path(typeface, order, longer):
    """As `draw_any` picks a view: the name a thing is drawn under comes first. The row that ends
    in the name 'age' has every age, though the other row names them with a longer path."""
    rows = [((list, Dog, float) if longer == 'types' else (group, pet, mark), BIG), ('age', SMALL)]
    settled(typeface, kennel(dict(rows[::-1] if order else rows)))
    rest = set() if longer == 'types' else leaf('name', *PETS)
    assert fonts() == {**at(13, leaf('age', *PETS)), **at(22, rest)}


def test_of_two_rows_that_end_in_a_name_the_longer_path_wins(typeface):
    settled(typeface, kennel({(Dog, 'age'): BIG, 'age': SMALL}))
    assert fonts() == {**at(22, leaf('age', *DOGS)), 'tom.age': 13}


def test_a_key_that_is_a_string_is_the_name_of_what_is_called_with_it(typeface):
    """The kennel calls its things with `key=`: the puppy under 'pip', a plain value under its place."""
    settled(typeface, kennel({'pip': BIG, 'root/3/tint': SMALL}))
    assert fonts() == {**at(22, whole('pip')), 'root/3/tint': 13}


def test_the_tab_of_a_title_is_named_by_its_key(typeface):
    """And a name given to the call is its name, whatever key it has as well."""
    def body():
        with style(inside={(tabs, 'one'): BIG, 'solo': BIG, 'other': SMALL}):
            tabs(TITLES, name='tabs')                    # each called as tab(title, key=title)
            tab('solo', name='other', key='solo')
    settled(typeface, bodied(body))
    assert fonts() == {**at(22, {'tab one', 'one label'}), **at(13, {'tab solo', 'solo label'})}

@pytest.mark.parametrize('order', [0, 1])
def test_of_two_paths_as_long_the_later_row_wins(typeface, order):
    """Both rows name the age of a Dog that is in a dict. Only the Dog row names lone's, only the
    dict row the Cat's."""
    rows = [((dict, float), SMALL), ((Dog, float), BIG)]
    settled(typeface, kennel(dict(rows[::-1] if order else rows)))
    assert fonts() == {**at(13 if order else 22, leaf('age', 'rex', 'pip', 'bo')), 'lone.age': 22, 'tom.age': 13}


@pytest.mark.parametrize('order', [0, 1])
def test_the_nearer_class_wins_over_its_base_whichever_is_written_first(typeface, order):
    """A bool is an int in Python: with a row for each, True is the bool's."""
    rows = [(int, SMALL), (bool, BIG)]
    settled(typeface, kennel(dict(rows[::-1] if order else rows)))
    assert fonts() == {'root/3/three': 13, 'root/3/yes': 22}


def test_a_base_class_alone_has_its_subclasses(typeface):
    settled(typeface, kennel({int: SMALL}))
    assert fonts() == {'root/3/three': 13, 'root/3/yes': 13}


def test_rows_that_name_one_thing_give_it_each_property_by_itself(typeface):
    """Every float is bold, a float of a Dog is large as well, and so is every name: a Dog's age
    is as large as its name and wider, the Cat's age is the UI size and wider than a plain line."""
    settled(typeface, kennel({float: BOLD, (Dog, float): BIG, str: BIG}))
    assert fonts() == at(22, leaf('age', *DOGS) | leaf('name', *PETS))
    assert SPAN['rex.age'] > SPAN['rex.name']
    assert SPAN['tom.age'] > SPAN['root/3/yes']


def test_the_view_of_a_thing_is_a_property_like_any_other(typeface):
    """The shorter row gives the view and the longer one the font. Of two rows that give a view
    the one that ends in a name wins: the tab called 'two' is drawn by the view the code called."""
    def body():
        with style(inside={tab: swap(fancy_tab), (tabs, tab): BIG, (tabs, 'two'): swap(tab)}):
            tabs(TITLES, name='tabs')
            tab('solo', name='solo')
    settled(typeface, bodied(body))
    assert (DREW['tab one'], DREW['tab two'], DREW['tab solo']) == ('fancy_tab', 'tab', 'fancy_tab')
    assert fonts() == at(22, {'tab one', 'one close', 'one label', 'tab two', 'two label'})


# --- Tables: as written, or a rule of the table around it -----------------------------------------

def test_a_dict_is_the_table_as_written_and_a_rule_answers_it_from_the_one_around(typeface):
    """In one body: a table, and in it a dict (those rows only), a rule that adds a row, the
    empty table, a rule that takes a row away, and a view after all of them."""
    def body():
        with style(inside={float: SMALL}):
            pet(REX, key='rex')
            with style(inside={str: BIG}):
                pet(TOM, key='tom')
            with style(inside=lambda parent: parent | {str: BIG}):
                pet(LONE, key='lone')
            with style(inside={}):
                pet(BO, key='bo')
            with style(inside=lambda parent: {key: row for key, row in parent.items() if key is not float}):
                pet(SAM, key='sam')
        pet(MAX, key='max')
    host = settled(typeface, bodied(body))
    assert fonts() == {'rex.age': 13, 'pip.age': 13, 'tom.name': 22, 'lone.age': 13, 'lone.name': 22}
    assert host.step() == []


def test_the_same_key_in_a_table_further_in_is_that_row(typeface):
    def body():
        with style(inside={float: SMALL, str: SMALL}):
            with style(inside=lambda parent: parent | {float: BIG}):
                pet(TOM, key='tom')
    settled(typeface, bodied(body))
    assert fonts() == {'tom.age': 22, 'tom.name': 13}


def test_a_rule_is_asked_with_the_table_around_it_which_is_empty_where_there_is_none(typeface):
    asked = []
    outer = {float: SMALL}

    def first(parent):
        asked.append(('first', dict(parent)))
        return outer

    def second(parent):
        asked.append(('second', dict(parent)))
        return parent

    def body():
        with style(inside=first):
            with style(inside=second):
                pet(TOM, key='tom')
    settled(typeface, bodied(body))
    assert ('first', {}) in asked and ('second', outer) in asked
    assert all(parent == {} for name, parent in asked if name == 'first')
    assert all(parent == outer for name, parent in asked if name == 'second')
    assert fonts() == {'tom.age': 13}


def test_the_style_of_a_row_holds_a_table_for_what_is_in_that_thing(typeface):
    """A rule in the Dog's row adds to the table around it: the same as the path (Dog, float),
    and the row for names holds in a Dog as it does outside."""
    settled(typeface, kennel({Dog: style(inside=lambda parent: parent | {float: BIG}), str: SMALL}))
    assert fonts() == {**at(22, leaf('age', *DOGS)), **at(13, leaf('name', *PETS))}


def test_a_dict_in_the_style_of_a_row_is_the_whole_table_in_that_thing(typeface):
    """As written: in a Dog the float row alone, so the row for names is the Cat's only."""
    settled(typeface, kennel({Dog: style(inside={float: BIG}), str: SMALL}))
    assert fonts() == {**at(22, leaf('age', *DOGS)), 'tom.name': 13}


def test_object_in_the_table_of_a_row_is_that_thing_and_not_what_is_in_it(typeface):
    """"This, but not what is inside it": the row's own table names whatever is in a Dog, and puts
    it back. The puppy is in a Dog, where that table is the whole table."""
    settled(typeface, kennel({Dog: style(font_size=lambda: 22.0, inside={object: style(font_size=lambda: PLAIN)})}))
    assert fonts() == at(22, {'rex', 'lone', 'bo'})


@pytest.mark.parametrize('table, names', [({float: SMALL}, ()), (lambda parent: parent | {float: SMALL}, PETS)],
                         ids=['a dict', 'a rule'])
def test_a_table_above_a_view_is_as_written_or_a_rule_of_the_table_around_its_call(typeface, table, names):
    """Above `pet`, under a table that makes every name large: a dict is the whole table in a
    pet, a rule adds its row to the one the pet is called under."""
    style(inside=table)(pet)
    settled(typeface, kennel({str: BIG}))
    assert fonts() == {**at(13, leaf('age', *PETS)), **at(22, leaf('name', *names))}


def test_a_table_above_a_view_is_for_what_every_one_of_them_draws(typeface):
    style(inside={float: SMALL})(pet)
    settled(typeface, kennel())
    assert fonts() == at(13, leaf('age', *PETS))


def test_a_path_is_met_under_the_style_that_holds_it_not_above_it(typeface):
    """The table is given in the body of a view that draws a Dog. That Dog is around the table,
    not under it: (Dog, float) names nothing there, and the row for a float does."""
    DEN[0] = {(Dog, float): BIG, float: SMALL}
    settled(typeface, lambda: den(MAX, name='den', left=10.0, top=10.0))
    assert fonts() == {'max.age': 13}


def test_a_row_handed_on_by_a_rule_has_met_what_it_met_where_it_was_written(typeface):
    """The row (Dog, float) is written around a view that draws a Dog, whose body adds a row of its
    own with a rule. The row handed on has met that Dog already: adding a row loses none."""
    DEN[0] = lambda parent: parent | {(Dog, 'age'): SMALL}

    def app():
        with style(inside={(Dog, float): BIG}):
            den(MAX, name='den', left=10.0, top=10.0)
    settled(typeface, app)
    # (The row the body adds is written under that Dog and so has not met it: were it to, its
    # name would win and the age be 13. Were the handed on row to start anew, the age would be 18.)
    assert fonts() == {'max.age': 22}

def test_a_table_written_in_a_body_comes_to_rest(typeface):
    """A rule that builds its rows anew each time it is asked answers the same table: the views
    drawn with it do not run again."""
    def body():
        with style(inside=lambda parent: parent | {float: style(font_size=lambda: 13.0), (Dog, str): style(font_size=lambda: 22.0)}):
            pet(REX, key='rex')
    host = settled(typeface, bodied(body))
    assert fonts() == {**at(13, leaf('age', 'rex', 'pip')), **at(22, leaf('name', 'rex', 'pip'))}
    assert host.step() == [] and host.step() == []
    host.cache.graph.invalidate_node(base.NODES['yard'])
    assert host.step() == ['yard']                      # its body ran: the same rows, so nothing in it does


# Rows that hold a table of their own, each built anew when asked for.
FRESH = {
    'a table': lambda: {Dog: style(inside={float: style(font_size=lambda: 13.0)})},
    'a rule': lambda: {Dog: style(inside=lambda parent: parent | {float: style(font_size=lambda: 13.0)})},
    'a rule that holds a style made for it': lambda: {Dog: style(inside=(
        lambda small: lambda parent: parent | {float: small})(style(font_size=lambda: 13.0)))},
}


@pytest.mark.parametrize('held', sorted(FRESH))
def test_a_table_whose_rows_hold_tables_built_anew_comes_to_rest(typeface, held):
    """As the case above, one table further in: the row of a Dog is a new style each time, with a
    new table, a new rule, or a new rule around a new style."""
    def body():
        with style(inside=lambda parent: parent | FRESH[held]()):
            pet(REX, key='rex')
    host = settled(typeface, bodied(body))
    assert fonts() == at(13, leaf('age', 'rex', 'pip'))
    assert host.step() == [] and host.step() == []
    host.cache.graph.invalidate_node(base.NODES['yard'])
    assert host.step() == ['yard']


def test_a_row_that_comes_and_goes_with_a_setting_is_followed(typeface):
    look = [False]
    dense = {float: SMALL}

    def body():
        with style(inside=lambda parent: parent | (dense if look[0] else {})):
            pet(TOM, key='tom')
    host = settled(typeface, bodied(body))
    assert fonts() == {}
    look[0] = True
    host.settle()
    assert fonts() == {'tom.age': 13}
    look[0] = False
    host.settle()
    assert fonts() == {} and host.step() == []


@pytest.mark.parametrize('key, named', [(5, '5'), ((Dog, 5), '5'), (3.5, r'3\.5'), ((Dog, ()), r'Dog'), ((), r' \(\)'),
                                        ('', "''")])
def test_a_key_that_is_no_path_is_refused_where_the_style_is_written(key, named):
    with pytest.raises(TypeError, match=named):
        style(inside={key: SMALL})


def test_a_row_that_is_no_style_is_refused_where_the_style_is_written():
    with pytest.raises(TypeError, match='13'):
        style(inside={float: 13})


def test_what_is_no_table_and_no_rule_of_one_is_refused_where_the_style_is_written():
    with pytest.raises(TypeError, match='table'):
        style(inside=5)


# --- A collection: the values a thing is in count, each with or without a view of its own ---------

def test_a_path_follows_the_values_of_a_collection(typeface, leaves):
    """`draw_any` draws the list, its dict and the Dogs as rows of one view. Dogs inside dicts
    inside lists are rex, and pip in rex; lone is in the list itself."""
    settled(typeface, collection({(list, dict, Dog): BIG}))
    assert fonts() == at(22, leaf('name', 'rex', 'pip') | leaf('age', 'rex', 'pip'))


def test_the_key_a_value_is_drawn_under_is_its_name(typeface, leaves):
    settled(typeface, collection({(dict, Dog, 'name'): SMALL, (Cat, 'age'): BIG}))
    assert fonts() == {'rex.name': 13, 'pip.name': 13, 'tom.age': 22}


def test_a_value_in_a_value_of_its_kind_in_a_collection(typeface, leaves):
    settled(typeface, collection({(Dog, Dog, Tag): BIG}))
    assert fonts() == at(22, {'pip.name', 'pip.age'})


@pytest.mark.parametrize('table, drawn', [
    ({'a/b': BIG, 'a': BIG, 'b': BIG, ('x', 'y'): SMALL}, {'slash': 22, 'inner': 13}),
    ({(dict, dict, Tag): SMALL}, {'inner': 13}),
], ids=['names', 'types'])
def test_a_key_of_a_collection_is_one_name_and_a_key_that_is_a_tuple_is_no_way_in(typeface, leaves, table, drawn):
    """'a/b' is the name of one value, whatever a collection joins keys with. ('x', 'y') in a
    table is what is called 'y' in what is called 'x': the value two dicts down, not the one whose
    key in the first dict is that tuple, which is in one dict and has no name."""
    settled(typeface, collection(table, crate()))
    assert fonts() == drawn


# --- A style swaps the view that draws a thing ----------------------------------------------------

def test_a_row_swaps_the_view_of_what_it_names_and_of_nothing_else(typeface):
    def body():
        with style(inside={(tabs, tab): swap(fancy_tab)}):
            tabs(TITLES, name='tabs')
            tab('solo', name='solo')                    # a tab, and in no `tabs`
    host = settled(typeface, bodied(body))
    assert (DREW['tab one'], DREW['tab two'], DREW['tab solo']) == ('fancy_tab', 'fancy_tab', 'tab')
    assert {'one close', 'two close'} <= set(base.SEEN) and 'solo close' not in base.SEEN
    assert host.step() == []


def test_a_row_swaps_the_view_and_styles_it_in_one(typeface):
    def body():
        with style(inside={(tabs, tab): style(view=fancy_tab, font_size=lambda: 22.0)}):
            tabs(TITLES, name='tabs')
    settled(typeface, bodied(body))
    assert DREW['tab one'] == 'fancy_tab'
    assert fonts() == at(22, {'tab one', 'one close', 'one label', 'tab two', 'two close', 'two label'})


def test_a_swapped_thing_is_the_view_that_draws_it(typeface):
    """Nothing keeps the view the code called: a row for the buttons of a `tab` names none in
    the view it was swapped for, and a row for the buttons of that view does. The `tab` row is
    written last: were the swapped thing a `tab` as well, that row would win."""
    def body():
        with style(inside={(tabs, tab): swap(fancy_tab), (fancy_tab, button): BIG, (tab, button): SMALL}):
            tabs(TITLES, name='tabs')
            tab('solo', name='solo')
    settled(typeface, bodied(body))
    assert fonts() == {**at(22, {'one close', 'one label', 'two close', 'two label'}), 'solo label': 13}


def test_the_state_of_a_thing_is_kept_when_its_view_is_swapped_and_swapped_back(typeface):
    """A tab holds a count. Swapped, the other view reads that count and adds to it; swapped
    back, the first reads what the other wrote. The tab beside it holds its own throughout."""
    fancy = [False]

    def body():
        with style(inside=lambda parent: parent | ({(tabs, tab): swap(fancy_tab)} if fancy[0] else {})):
            tabs(TITLES, name='tabs')
    host = settled(typeface, bodied(body))
    count(host, 'one')
    assert (DREW['tab one'], COUNT) == ('tab', {'one': 1, 'two': 0})
    fancy[0] = True
    host.settle()
    assert (DREW['tab one'], DREW['tab two'], COUNT) == ('fancy_tab', 'fancy_tab', {'one': 1, 'two': 0})
    assert 'one close' in base.SEEN
    count(host, 'one')
    assert COUNT == {'one': 2, 'two': 0}
    fancy[0] = False
    host.settle()
    assert (DREW['tab one'], DREW['tab two'], COUNT) == ('tab', 'tab', {'one': 2, 'two': 0})


def test_a_swapped_thing_is_named_by_the_rows_of_the_view_that_draws_it(typeface):
    """The row for `fancy_tab` names the tabs that are swapped for one, and no tab that is not."""
    def body():
        with style(inside={(tabs, tab): swap(fancy_tab), fancy_tab: BIG}):
            tabs(TITLES, name='tabs')
            tab('solo', name='solo')
    settled(typeface, bodied(body))
    assert fonts() == at(22, {'tab one', 'one close', 'one label', 'tab two', 'two close', 'two label'})


def test_a_swap_that_comes_and_goes_draws_the_one_view_each_time_and_drops_the_other(typeface):
    """Three times there and back. What the other view drew is gone from the tree each time: the
    probes keep what a view said last, so the tree is asked."""
    fancy = [False]

    def body():
        with style(inside=lambda parent: parent | ({(tabs, tab): swap(fancy_tab)} if fancy[0] else {})):
            tabs(TITLES, name='tabs')
    host = settled(typeface, bodied(body))
    for _ in range(3):
        for fancy[0] in (True, False):
            DREW.clear()
            host.settle()
            assert (DREW['tab one'], DREW['tab two']) == ('fancy_tab' if fancy[0] else 'tab',) * 2
            assert (live(host, 'one close'), live(host, 'two close')) == (fancy[0], fancy[0])
            assert live(host, 'one label') and host.step() == []


def test_a_field_only_the_other_view_has_is_kept_while_the_first_draws_the_thing(typeface):
    """`shaded_tab` takes `count` in another place than `tab` and holds a `shade` of its own. There,
    back and there again: it reads the count `tab` wrote, and the shade it wrote before `tab` drew
    the thing. The tab beside it holds its own throughout."""
    shaded = [False]

    def body():
        with style(inside=lambda parent: parent | ({(tabs, tab): swap(shaded_tab)} if shaded[0] else {})):
            tabs(TITLES, name='tabs')
    host = settled(typeface, bodied(body))
    count(host, 'one')
    shaded[0] = True
    host.settle()
    count(host, 'one', DYE), count(host, 'one')
    assert (DREW['tab one'], COUNT, SHADE) == ('shaded_tab', {'one': 2, 'two': 0}, {'one': 1, 'two': 0})
    shaded[0] = False
    host.settle()
    count(host, 'two')
    assert (DREW['tab one'], COUNT) == ('tab', {'one': 2, 'two': 1})
    shaded[0] = True
    host.settle()
    assert (DREW['tab one'], COUNT, SHADE) == ('shaded_tab', {'one': 2, 'two': 1}, {'one': 1, 'two': 0})


def test_a_type_row_is_the_view_draw_any_picks_under_it(typeface):
    """`is_default_for` with a scope: in the block a Dog is a card, the Cat beside it and the Dog
    after the block are drawn as `draw_any` draws them everywhere."""
    from meltygui.core.rendering.gui_any import draw_any

    def body():
        with style(inside={Dog: swap(card)}):
            draw_any(MAX, name='in', width=200.0, height=90.0)
            draw_any(TOM, name='beside', width=200.0, height=90.0)
        draw_any(LONE, name='after', width=200.0, height=90.0)
    settled(typeface, bodied(body))
    assert {tag for tag, view in DREW.items() if view == 'card'} == {'card max'}


def test_a_type_row_that_comes_and_goes_swaps_the_view_draw_any_picks_each_time(typeface):
    """The view `draw_any` picks for a Dog scrolls and a card does not: one for the other, twice
    there and back. A card calls a view for the puppy, which is gone from the tree with the card."""
    from meltygui.core.rendering.gui_any import draw_any
    carded = [False]

    def body():
        with style(inside=lambda parent: parent | ({Dog: swap(card)} if carded[0] else {})):
            draw_any(REX, name='in', width=200.0, height=90.0)
    host = settled(typeface, bodied(body))
    for _ in range(2):
        for carded[0] in (True, False):
            DREW.clear()
            host.settle()
            assert ('card rex' in DREW, 'card pip' in DREW) == (carded[0], carded[0])
            assert live(host, 'card pip') == carded[0] and host.step() == []


def test_draw_any_under_no_table_draws_no_card(typeface):
    from meltygui.core.rendering.gui_any import draw_any

    def body():
        draw_any(MAX, name='in', width=200.0, height=90.0)
        draw_any(TOM, name='beside', width=200.0, height=90.0)
    settled(typeface, bodied(body))
    assert set(DREW) == {'yard'}


def test_a_row_swaps_a_nested_collection_editor_before_flattening(typeface, leaves):
    """A card can lay out the puppy however it likes. The replaced fields cannot also be rows."""
    host = settled(typeface, collection({(dict, Dog): swap(card), (card, Dog): BIG}))
    assert DREW['card rex.name'] == DREW['card pip.name'] == 'card'
    assert base.SEEN['card pip.name'] == 22
    assert not (leaf('name', 'rex', 'pip') | leaf('age', 'rex', 'pip')) & DREW.keys()
    assert {DREW[tag] for tag in leaf('name', 'tom', 'lone') | leaf('age', 'tom', 'lone')} == {'mark'}
    assert host.step() == []


def test_a_row_can_still_swap_only_the_leaves_inside_a_branch(typeface, leaves):
    """The collection may flatten any intermediate values that keep their default renderer."""
    settled(typeface, collection({(dict, Dog, Tag): swap(badge)}))
    assert {tag for tag, view in DREW.items() if view == 'badge'} == leaf('name', 'rex', 'pip') | leaf('age', 'rex', 'pip')
    assert {DREW[tag] for tag in leaf('name', 'tom', 'lone') | leaf('age', 'tom', 'lone')} == {'mark'}


def plainly():
    """A body of plain functions: two chips in a strip, one through a held reference, one alone."""
    strip(['a', 'b'])
    held(['c'])
    chip('d')


def test_plain_functions_under_no_table_draw_as_written(typeface):
    host = settled(typeface, bodied(plainly))
    assert set(base.SEEN) == {'yard', 'a chip', 'b chip', 'c chip', 'd chip'} and fonts() == {}
    assert host.step() == []


def pinned():
    """As `plainly`, of the closure: two in `pins`, through the reference taken before, and one alone."""
    pins(['a', 'b'])
    PIN('c')


def test_a_closure_under_no_table_draws_as_written(typeface):
    host = settled(typeface, bodied(pinned))
    assert set(base.SEEN) == {'yard', 'a pin', 'b pin', 'c pin'} and fonts() == {}
    assert host.step() == []


def test_plain_functions_in_a_block_are_drawn_with_its_face_and_weight(typeface):
    """What a row for a plain function is to be: a block written around its call."""
    def body():
        with style(font='JetBrains Mono'):
            strip(['a', 'b'])
        with style(weight=lambda: 700.0):
            held(['c'])
        chip('d')
    settled(typeface, bodied(body))
    assert SPAN['a chip'] == SPAN['b chip'] != SPAN['d chip'] and SPAN['c chip'] > SPAN['d chip'] and fonts() == {}


def test_a_row_for_a_plain_function_gives_what_a_block_around_its_call_does(typeface):
    """Any property of a block: a face for the strip, a weight for the chip that `held` calls."""
    def body():
        with style(inside={strip: style(font='JetBrains Mono'), (held, chip): style(weight=lambda: 700.0)}):
            plainly()
    host = settled(typeface, bodied(body))
    assert SPAN['a chip'] == SPAN['b chip'] != SPAN['d chip'] and SPAN['c chip'] > SPAN['d chip'] and fonts() == {}
    assert host.step() == []


@pytest.mark.parametrize('row, seen, large', [
    (lambda: swap(closed('other')), {'yard', 'a other', 'b other', 'c pin'}, set()),
    (lambda: BIG, {'yard', 'a pin', 'b pin', 'c pin'}, {'a pin', 'b pin'}),
], ids=['swapped', 'styled'])
def test_a_closure_is_a_function_a_row_names_through_a_reference_taken_before(typeface, row, seen, large):
    """A function made in another, which holds a value of it, called through a reference taken as
    the module loaded: a step of a path, swapped for another closure or styled, and as written
    where its path is not met."""
    def body():
        with style(inside={(pins, PIN): row()}):
            pinned()
    host = settled(typeface, bodied(body))
    assert set(base.SEEN) == seen and fonts() == at(22, large)
    assert host.step() == []


@pytest.mark.parametrize('how', sorted(RUNS))
def test_a_replacement_is_anything_that_can_be_called(typeface, how):
    run, word = RUNS[how]

    def body():
        with style(inside={(strip, chip): style(view=run)}):
            plainly()
    host = settled(typeface, bodied(body))
    assert set(base.SEEN) == {'yard', f'a {word}', f'b {word}', 'c chip', 'd chip'}
    assert host.step() == []


def test_a_table_is_for_what_is_drawn_under_it_and_not_for_another_window(typeface):
    """Two windows drawn in turn. The function a row of the first names is swapped and styled
    there, and is as written in the second, which has no table."""
    def styled():
        with style(inside={(strip, chip): swap(dot), strip: BIG}):
            strip(['a'])
    one = settled(typeface, bodied(styled))
    first = base.NODES['yard']
    two = settled(typeface, bodied(lambda: strip(['z'])))
    second = base.NODES['yard']
    for _ in range(2):
        for host, node in ((one, first), (two, second)):
            base.HOSTS[-1] = host                       # (`seen` asks the last host which view is running)
            host.cache.graph.invalidate_node(node)
            assert 'yard' in host.step()
            host.settle()
    base.HOSTS[-2:] = [one, two]
    assert set(base.SEEN) == {'yard', 'a dot', 'z chip'} and fonts() == {'a dot': 22}


def test_a_row_swaps_a_plain_function_where_its_path_is_met(typeface):
    """No decorator on any of them: the call stack is the path. The chip called through a
    reference taken long before is the same function, and the one outside a strip is not swapped."""
    def body():
        with style(inside={(strip, chip): swap(dot), (held, chip): swap(dot)}):
            plainly()
    host = settled(typeface, bodied(body))
    assert set(base.SEEN) == {'yard', 'a dot', 'b dot', 'c dot', 'd chip'}
    assert host.step() == []


def test_a_plain_function_called_in_a_view_is_swapped_when_that_view_runs_alone(typeface):
    """`show` is what a `group` calls for each item: in a group that draws a dict it is swapped
    for a leaf, so no pet is drawn for rex. When that group runs again, and nothing around it
    does, its calls of `show` are swapped as before."""
    host = settled(typeface, kennel({(dict, show): swap(flat)}))
    leaves = {'root/0/rex', 'root/0/tom', 'root/2/deep'} | VALUES
    assert set(base.SEEN) == {'root', 'root/0', 'root/2', 'root/3'} | leaves | whole('lone')
    assert {DREW[tag] for tag in leaves} == {'mark'}
    base.SEEN.clear()
    host.cache.graph.invalidate_node(base.NODES['root/0'])
    assert host.step() == ['root/0'] and host.step() == []


def test_the_row_of_a_plain_function_holds_a_table_for_what_is_drawn_while_it_runs(typeface):
    def body():
        with style(inside={strip: style(inside=lambda parent: parent | {button: BIG})}):
            plainly()
    settled(typeface, bodied(body))
    assert fonts() == at(22, {'a chip', 'b chip'})


@pytest.mark.parametrize('path', [strip, (strip, button), (strip, chip), (strip, chip, button)])
def test_a_plain_function_is_a_thing_a_row_names_and_a_step_of_a_path(typeface, path):
    """A row for a plain function is for all that is drawn while it runs; in a path it is a step
    like a view. The chips of the strip are large, the two outside it are not."""
    def body():
        with style(inside={path: BIG}):
            plainly()
    settled(typeface, bodied(body))
    assert fonts() == at(22, {'a chip', 'b chip'})


def test_a_swap_that_meets_its_own_row_again_ends_with_the_data(typeface):
    """Every Dog is a card, and a card draws its puppies as pets: they are cards again, and the
    last one has no puppy. The Cat is a pet."""
    settled(typeface, kennel({Dog: swap(card)}))
    assert {tag for tag, view in DREW.items() if view == 'card'} == {f'card {name}' for name in DOGS}
    assert DREW['tom'] == 'pet' and not set(DOGS) & set(DREW)


@pytest.mark.parametrize('how', sorted(WRAPS))
def test_a_replacement_calls_the_view_it_replaced_by_saying_so_in_its_own_table(typeface, how):
    """The same key with the view itself, a table without that row, or no rows at all."""
    WRAP[0] = how

    def body():
        with style(inside={(tabs, tab): swap(wrapped_tab)}):
            tabs(TITLES, name='tabs')
    host = settled(typeface, bodied(body))
    assert (DREW['wrap one'], DREW['tab one'], DREW['wrap two'], DREW['tab two']) == ('wrapped_tab', 'tab') * 2
    assert {'one close', 'one label', 'two close', 'two label'} <= set(base.SEEN)
    assert host.step() == []


def test_what_cannot_be_run_or_named_is_refused_where_the_style_is_written():
    """A replacement is anything that can be called. A path names views and plain functions:
    one written in C has no code to swap, and says so."""
    with pytest.raises(TypeError, match='5'):
        style(view=5)
    with pytest.raises(TypeError, match='len'):
        style(inside={len: SMALL})


def test_an_error_in_a_replacement_is_that_error_and_the_function_is_as_written_after_it(typeface):
    """As an error in any function. Under no table afterwards the function a row named is itself."""
    def body():
        with style(inside={(strip, chip): swap(faulty)}):
            plainly()
    host = typeface(bodied(body))
    error, = host.cache.graph.windows()
    assert host.cache.graph.parent(error) == base.NODES['yard']
    assert 'ZeroDivisionError: a' in host.cache.invocations[error][0]
    base.SEEN.clear()
    settled(typeface, bodied(plainly))
    assert set(base.SEEN) == {'yard', 'a chip', 'b chip', 'c chip', 'd chip'} and fonts() == {}


def test_a_swap_with_no_end_is_a_recursion_error_like_a_function_that_calls_itself(typeface):
    """Recursion is allowed: the replacement is swapped again each time it calls the view it
    replaced, until Python's limit. The RecursionError shows in an error window in each tab, as an
    error in any function. The tab after them draws as written, and so does a window opened after."""
    def body():
        with style(inside={(tabs, tab): swap(endless_tab)}):
            tabs(TITLES, name='tabs')
            tab('solo', name='solo')                    # a tab, and in no `tabs`

    def around(node):
        """`node` and the views it is drawn in, nearest first."""
        while node:
            yield node
            node = host.cache.graph.parent(node)
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(deep() + 320)                  # room for a frame of the app, and soon met
    try:
        host = typeface(bodied(body))
    finally:
        sys.setrecursionlimit(limit)
    assert DEPTH[0] > 20
    errors = host.cache.graph.windows()
    assert all('RecursionError' in host.cache.invocations[error][0] for error in errors)
    chains = [list(around(error)) for error in errors]
    assert all(base.NODES['tabs'] in chain for chain in chains)
    assert len({chain[chain.index(base.NODES['tabs']) - 1] for chain in chains}) == len(TITLES)  # in each tab
    assert DREW['tab solo'] == 'tab'
    DREW.clear()
    settled(typeface, bodied(lambda: tabs(TITLES, name='tabs')))
    assert (DREW['tab one'], DREW['tab two']) == ('tab', 'tab')
