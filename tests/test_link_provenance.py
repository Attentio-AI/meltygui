"""`origins`: the address of a scalar argument, read off the call that passed it."""
import sys
from functools import wraps
from types import SimpleNamespace

import pytest

from meltygui.core.rendering.provenance import origins


def draw(value=None, *more, **options):
    if value is None:
        value = options['input_value']
    return origins(sys._getframe(1), value, 'input_value')


def double(result):
    """Takes what draw returned, so calls can nest."""
    return result, origins(sys._getframe(1), result, 'result')


def exact(result, container, key):
    known, [(found, at)] = result
    assert known and found is container and at == key and type(at) is type(key)


def inputs(result, *addresses):
    known, found = result
    assert not known and len(found) == len(addresses)
    assert all(a is c and k == key for (a, k), (c, key) in zip(found, addresses))


UNKNOWN = False, []


@pytest.fixture
def d():
    return {'a': 1.5, 'b': 2.5, 'music': {'gain': .75}, 'list': [.1, .2, .3], (1, 'x'): 4.5}


def test_subscript_and_attribute(d):
    exact(draw(d['a']), d, 'a')
    exact(draw(d['music']['gain']), d['music'], 'gain')
    it = SimpleNamespace(gain=3.5, d=d)
    exact(draw(it.gain), it, 'gain')
    exact(draw(it.d['music']['gain']), d['music'], 'gain')


def test_list_index_and_tuple_key(d):
    i, x = 2, 'x'
    exact(draw(d['list'][1]), d['list'], 1)
    exact(draw(d['list'][i]), d['list'], 2)
    exact(draw(d[1, 'x']), d, (1, 'x'))
    exact(draw(d[1, x]), d, (1, 'x'))


def test_loop_variable(d):
    for key in ('a', 'b'):
        exact(draw(d[key]), d, key)


def test_keyword(d):
    exact(draw(input_value=d['a']), d, 'a')
    exact(draw(label=d['b'], input_value=d['a']), d, 'a')
    assert origins(sys._getframe(), 1.) == UNKNOWN


def test_multi_line(d):
    exact(draw(
        d['music']
         ['gain'],
        'label',
    ), d['music'], 'gain')


def test_multi_line_methods(d):
    seen = []

    class Chain:
        def draw(self, value):
            seen.append(origins(sys._getframe(1), value))
            return self
    (Chain()
     .draw(d['a'])
     .draw(d['b']))
    exact(seen[0], d, 'a')
    exact(seen[1], d, 'b')


def test_calls_on_one_line(d):
    first, second = draw(d['a']), draw(d['b'])
    exact(first, d, 'a')
    exact(second, d, 'b')
    inner, outer = double(draw(d['a']))
    exact(inner, d, 'a')
    inputs(outer, (d, 'a'))


@pytest.mark.parametrize('value', [1.25, 1, True, False])
def test_equal_values_have_their_own_address(value):
    same = {'x': value, 'y': value, 'z': value}
    exact(draw(same['y']), same, 'y')
    exact(draw(same['x']), same, 'x')
    for key in same:
        exact(draw(same[key]), same, key)


def test_variable(d):
    gain = d['music']['gain']
    exact(draw(gain), d['music'], 'gain')
    music = d['music']
    exact(draw(music['gain']), d['music'], 'gain')
    typed: float = d['a']
    again = typed
    exact(draw(again), d, 'a')
    scaled = d['music']['gain'] * 2
    inputs(draw(scaled), (d['music'], 'gain'))


def test_reassigned_variable_does_not_lie():
    d = {'a': 1, 'b': 1}
    gain = d['a']
    gain = d['b']
    assert draw(gain) == UNKNOWN
    key = 'a'
    moved = d[key]
    key = 'b'
    assert draw(moved) == UNKNOWN
    either = d['a'] if d else d['b']
    inputs(draw(either), (d, 'a'), (d, 'b'))


total = 0


def test_variable_that_is_not_the_item():
    global total
    d = {'a': 1, 'b': 1}
    total += d['a']
    assert draw(total) == UNKNOWN
    first, second = d['a'], d['b']
    assert draw(first) == draw(second) == UNKNOWN


def test_stale_variable():
    d = {'a': 1.5}
    gain = d['a']
    d['a'] = 2.5
    assert draw(gain) == UNKNOWN


def panel(value):
    return draw(value)


def outer(first, value):
    return panel(value)


def changed(value, reset=False):
    if reset:
        value = 1
    return draw(value)


def only(*, value=1):
    return draw(value)


class View:
    def panel(self, value):
        return draw(value)


def test_parameter(d):
    exact(panel(d['a']), d, 'a')
    exact(panel(value=d['b']), d, 'b')
    exact(outer(d['b'], d['a']), d, 'a')
    exact(outer(value=d['music']['gain'], first=0), d['music'], 'gain')
    view = View()
    exact(view.panel(d['a']), d, 'a')
    exact(only(value=d['a']), d, 'a')
    gain = d['a']
    exact(panel(gain), d, 'a')
    inputs(panel(d['a'] + d['b']), (d, 'a'), (d, 'b'))


def test_parameter_that_cannot_be_followed(d):
    ones = {'a': 1}
    assert changed(ones['a']) == UNKNOWN
    assert only() == UNKNOWN
    assert panel(*[d['a']]) == UNKNOWN
    assert list(map(panel, d['list'])) == [UNKNOWN] * 3


def decorated(func):
    @wraps(func)
    def wrapper(value, *more, **options):
        return origins(sys._getframe(1), value), func(value, *more, **options)
    return wrapper


@decorated
def body(value, label=''):
    return draw(value)


def test_decorated(d):
    at_the_wrapper, in_the_body = body(d['a'], label='gain')
    exact(at_the_wrapper, d, 'a')
    exact(in_the_body, d, 'a')

    @wraps(panel)
    def trampoline(*args):
        return panel(*args)
    assert trampoline(d['a']) == UNKNOWN


def test_computed(d):
    inputs(draw(d['a'] * d['b']), (d, 'a'), (d, 'b'))
    inputs(draw(d['a'] * d['a']), (d, 'a'))
    inputs(draw(abs(d['music']['gain'])), (d['music'], 'gain'))
    inputs(draw(d['a'].__neg__()), (d, 'a'))
    inputs(draw(d['a'] if 'a' in d else d['missing']), (d, 'a'))
    inputs(draw(f"{d['a']:.2f} dB"), (d, 'a'))
    inputs(draw(sys.float_info.max * d['a']), (sys.float_info, 'max'), (d, 'a'))


def test_no_address(d):
    assert draw(1.5) == UNKNOWN
    assert draw(-1.5) == UNKNOWN
    assert draw(len(d)) == UNKNOWN
    assert draw(sum(d[key] for key in ('a', 'b'))) == UNKNOWN


def test_new_object_on_every_read():
    class Decibels:
        gain = property(lambda self: float('2.5'))
    it = Decibels()
    assert draw(it.gain) == UNKNOWN


def test_non_ascii_before_the_call(d):
    label = '音量 é 🎚'; result = draw(d['a'], 'ü'); assert label
    exact(result, d, 'a')
    d['é'] = 9.5
    exact(draw(d['é']), d, 'é')


def test_comprehension_and_lambda(d):
    for key, result in [(key, draw(d[key])) for key in ('a', 'b')]:
        exact(result, d, key)
    exact(next(draw(d[key]) for key in ('b',)), d, 'b')
    exact((lambda: draw(d['a']))(), d, 'a')
    exact((lambda it: draw(it['a']))(d), d, 'a')


def test_code_without_source(d):
    scope = {'draw': draw, 'd': d}
    exec(compile("result = draw(d['a'])", '<string>', 'exec'), scope)
    assert scope['result'] == UNKNOWN


def test_module_scope(d, tmp_path):
    path = tmp_path / 'app.py'
    many = ''.join(f'x{i} = {i}\n' for i in range(300))  # past 255 names a store takes two instructions
    path.write_text(many + "gain = d['a']\nresults = [draw(gain), draw(d['b']), *[draw(d[k]) for k in ('a',)]]\n")
    scope = {'draw': draw, 'd': d, 'k': 'b'}
    exec(compile(path.read_text(), str(path), 'exec'), scope)
    for result, key in zip(scope['results'], 'aba', strict=True):
        exact(result, d, key)


def test_never_raises():
    class Broken:
        def __getitem__(self, key):
            raise ValueError(key)
    broken = Broken()

    def ask():
        return origins(sys._getframe(1), 1.)
    assert ask() == UNKNOWN
    assert origins(None, 1.) == UNKNOWN
    assert draw(1. if broken else broken['a']) == UNKNOWN
