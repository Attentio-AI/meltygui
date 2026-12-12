"""Dispatchers (core/runtime/dispatch.py): a function's code swapped in place for one that asks
what to run. No window.

    .venv/bin/pytest tests/test_dispatch.py
"""
import pytest

from meltygui.core.runtime import dispatch
from meltygui.core.definition_hotswap import patch_function


class Asker:
    """Hands every call on, and says what it was asked."""

    def __init__(self):
        self.on, self.asked = True, []

    def call(self, record, args, kwargs):
        self.asked.append((record.function.__name__, args, dict(kwargs)))
        return record.original(*args, **kwargs)


def shapes():
    """Functions of every parameter layout, each with a call and what it returns."""
    def plain(a, b=2):
        return a, b

    def only(a, /, b, *, c=3, d):
        return a, b, c, d

    def packed(a, *more, key=None, **rest):
        return a, more, key, rest

    held = [10]

    def closure(step=1):
        held[0] += step
        return held[0]

    return [(plain, (1,), {}, (1, 2)), (only, (1, 2), {'d': 4}, (1, 2, 3, 4)),
            (packed, (1, 2, 3), {'key': 'k', 'z': 0}, (1, (2, 3), 'k', {'z': 0})), (closure, (), {'step': 5}, 15)]


@pytest.mark.parametrize('at', range(4))
def test_an_instrumented_function_is_the_same_object_and_runs_as_before(at):
    function, args, kwargs, result = shapes()[at]
    before, asker = function, Asker()
    asker.on = False
    record = dispatch.instrument(function, asker)
    assert function is before and record.function is function and dispatch.recorded(function) is record
    assert function(*args, **kwargs) == result and asker.asked == []            # off: the original, nobody asked


@pytest.mark.parametrize('at', range(4))
def test_the_asker_is_handed_the_call_as_it_was_made(at):
    function, args, kwargs, result = shapes()[at]
    asker = Asker()
    dispatch.instrument(function, asker)
    assert function(*args, **kwargs) == result
    name, passed, keywords = asker.asked[0]
    assert name == function.__name__
    assert dispatch.recorded(function).original(*passed, **keywords) is not None


def test_a_reference_taken_before_and_a_default_are_the_functions_own():
    def chip(title, size=3):
        return title * size
    taken, asker = [chip], Asker()
    dispatch.instrument(chip, asker)
    assert taken[0]('a') == 'aaa' and asker.asked == [('chip', ('a', 3), {})]
    chip.__defaults__ = (2,)                                    # the live function's defaults are the ones bound
    assert taken[0]('a') == 'aa'


def test_the_asker_runs_what_it_likes():
    def chip(title):
        return f'{title} chip'

    class Swap(Asker):
        def call(self, record, args, kwargs):
            return f'{args[0]} dot'
    dispatch.instrument(chip, Swap())
    assert chip('a') == 'a dot'


def test_a_function_written_in_c_has_no_code_to_swap():
    with pytest.raises(TypeError, match='len'):
        dispatch.instrument(len, Asker())


def test_instrumenting_twice_is_once_and_another_asker_is_refused():
    def chip(title):
        return title
    asker = Asker()
    assert dispatch.instrument(chip, asker) is dispatch.instrument(chip, asker)
    with pytest.raises(ValueError):
        dispatch.instrument(chip, Asker())
    dispatch.restore(chip)
    assert dispatch.recorded(chip) is None and chip('a') == 'a'


def test_a_source_edit_reaches_the_kept_original_and_a_new_signature():
    def chip(title):
        return f'{title} chip'

    def edited(title, mark='!'):
        return f'{title} chip{mark}'
    asker = Asker()
    record = dispatch.instrument(chip, asker)
    restore = patch_function(chip, edited)
    assert dispatch.recorded(chip) is record and dispatch.code(chip) is edited.__code__
    assert chip('a') == 'a chip!' and asker.asked[-1] == ('chip', ('a', '!'), {})
    assert chip('a', mark='?') == 'a chip?'
    restore()
    assert dispatch.recorded(chip) is record and chip('a') == 'a chip'


def test_an_edit_that_arrives_instrumented_gives_its_own_code():
    def chip(title):
        return f'{title} chip'

    def edited(title):
        return f'{title} new'
    dispatch.instrument(edited, Asker())                        # as a view made while every view is watched
    patch_function(chip, edited)
    assert dispatch.recorded(chip) is None and chip('a') == 'a new'

