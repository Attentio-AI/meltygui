"""The matcher of `style(inside=...)` (core/styling/style_table.py): paths, what they name, which
row wins. Plain logic, no window: a row's style is any value here, told apart by itself.

    .venv/bin/pytest tests/test_style_table.py
"""
import pytest

from meltygui.core.rendering.shaped import Shaped
from meltygui.core.styling import style_table
from meltygui.core.styling.style_table import EMPTY, merge, write

pytestmark = pytest.mark.style_internal


class Animal:
    pass


class Dog(Animal):
    pass


def pet():
    pass


def mark():
    pass


def check(style, key):
    if not isinstance(style, str):
        raise TypeError(f'the row of {key!r} is {style!r}, not a style')
    return style


def styles(table, function, value=None, name=None):
    """The styles of the rows that end with a thing, the weakest first."""
    kind = None if value is None else value.__class__
    return [found.style for _, found in table.ending(function, kind, name, value)]


def inside(table, function, value=None, name=None):
    return table.within(function, None if value is None else value.__class__, name, value)


def test_an_entry_is_a_function_a_type_a_name_or_a_shape():
    table = write({pet: 'view', float: 'type', 'age': 'name', Shaped(tuple, (3,), float): 'shape'}, check)
    assert styles(table, pet, Dog()) == ['view']
    assert styles(table, mark, 1.0, 'age') == ['type', 'name']
    assert styles(table, mark, (0.1, 0.2, 0.3)) == ['shape'] and styles(table, mark, (1.0, 2.0)) == []
    assert table.general and table.functions == {pet} and table.names == {'age'}


@pytest.mark.parametrize('key', [5, (Dog, 5), 3.5, (Dog, ()), (), len, ''])
def test_a_key_that_is_no_path_is_refused(key):
    with pytest.raises(TypeError):
        write({key: 'row'}, check)


def test_a_row_that_is_no_style_is_refused_by_the_caller():
    with pytest.raises(TypeError, match='13'):
        write({float: 13}, check)


def test_a_path_is_met_outermost_first_with_anything_between_and_each_entry_another_thing():
    table = write({(list, Dog, float): 'row'}, check)
    in_list = inside(table, pet, [])
    assert in_list is not table and inside(table, pet, {}) is table         # a thing no row waits for changes nothing
    in_dict = inside(in_list, pet, {})
    assert in_dict is in_list
    in_dog = inside(in_dict, pet, Dog())
    assert styles(in_dog, mark, 1.0) == ['row'] and styles(in_list, mark, 1.0) == []
    both = write({(Dog, Dog): 'row'}, check)
    assert styles(both, pet, Dog()) == []                                    # one Dog is not a Dog in a Dog
    assert styles(inside(both, pet, Dog()), pet, Dog()) == ['row']


def test_object_is_anything_and_a_thing_with_no_value_is_named_by_its_function_alone():
    table = write({object: 'any', pet: 'view', 'age': 'name'}, check)
    assert styles(table, mark, 1.0) == ['any']
    assert table.ending(pet, None, 'age', None)[0][1].style == 'view' and len(table.ending(pet, None, 'age', None)) == 1


@pytest.mark.parametrize('order', [0, 1])
def test_which_row_wins(order):
    def last(rows, *thing, within=()):
        table = write(dict(rows[::-1] if order else rows), check)
        for value in within:
            table = inside(table, pet, value)
        return styles(table, *thing)[-1]
    in_dog = dict(within=([], Dog()))
    assert last([((list, Dog, float), 'long'), ('age', 'name')], mark, 1.0, 'age', **in_dog) == 'name'   # a name first
    assert last([((Dog, 'age'), 'long'), ('age', 'short')], mark, 1.0, 'age', **in_dog) == 'long'      # then the longer path
    assert last([((Dog, float), 'long'), (float, 'short')], mark, 1.0, **in_dog) == 'long'
    assert last([(Animal, 'base'), (Dog, 'near')], pet, Dog()) == 'near'                             # then the nearer class
    assert last([(int, 'base'), (bool, 'near')], mark, True) == 'near'
    assert last([(tuple, 'type'), (Shaped(tuple, (2,), float), 'shape')], mark, (1.0, 2.0)) == 'shape'
    assert last([(float, 'a'), (object, 'b')], mark, 1.0) == 'a'
    assert last([('a', 'first'), ('b', 'second')], mark, 1.0, 'a') == 'first'


def test_of_two_rows_as_strong_the_later_wins():
    rows = [((dict, float), 'dict'), ((Dog, float), 'dog')]
    for written, winner in ((rows, 'dog'), (rows[::-1], 'dict')):
        table = inside(inside(write(dict(written), check), pet, {}), pet, Dog())
        assert styles(table, mark, 1.0)[-1] == winner


def test_the_same_rows_are_the_same_table():
    first, second = write({float: 'row', (Dog, 'age'): 'other'}, check), write({float: 'row', (Dog, 'age'): 'other'}, check)
    assert first is second and write({}, check) is EMPTY
    assert write({float: 'another'}, check) is not write({float: 'row'}, check)
    assert inside(first, pet, Dog()) is inside(second, pet, Dog())
    assert dict(first.shown) == {float: 'row', (Dog, 'age'): 'other'}       # the keys as they were written


def test_a_row_handed_on_has_met_what_it_met_and_a_new_one_nothing():
    around = inside(write({(Dog, float): 'big'}, check), pet, Dog())
    answered = merge({**around.shown, (Dog, 'age'): 'small'}, around, check)
    assert styles(answered, mark, 1.0, 'age') == ['big']                    # the new row has not met that Dog
    assert merge(dict(around.shown), around, check) is around
    again = merge({(Dog, float): 'other'}, around, check)                   # another style under the key: a new row
    assert styles(again, mark, 1.0) == []


def test_what_a_table_can_tell_of_a_thing_is_all_its_answers_depend_on():
    table = write({'age': 'name', pet: 'view', float: 'type'}, check)
    assert table.told(mark, float, 'name', 1.0) == table.told(pet.__class__, float, 'other', 2.0) == (None, float, None)
    assert table.told(pet, float, 'age', 1.0) == (pet, float, 'age')
    shaped = write({Shaped(tuple, (3,), float): 'shape'}, check)
    assert shaped.told(mark, tuple, None, (1.0, 2.0, 3.0)) != shaped.told(mark, tuple, None, (1.0, 2.0))
