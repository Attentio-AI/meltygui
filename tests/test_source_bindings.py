"""Source writeback with explicit origins. Discovery belongs to derivatives()."""

import pytest

from meltygui import Adam, Expression, Source
from meltygui.model.source_file_model import flush


def literal(text, doc=None):
    document = Source(text) if doc is None else doc
    return Source(document, text.partition(' = ')[0])


def test_binding_and_writeback_need_no_python_compiler(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Binding a value or writing it back compiled Python')

    document = Source('scale = 200.0\ngain = 0.5\n')
    # Import lazy modules first, including on a clean interpreter with no bytecode cache.
    Source({})
    assert document['scale'] == 200.
    with monkeypatch.context() as patch:
        patch.setattr('builtins.compile', forbidden)
        scale = Source(document, 'scale')
        gain = Source(document, (2, 7), (2, 10), .5)
        width = Expression(lambda scale, gain: scale * gain ** 2, scale=scale, gain=gain)
        source = Source(dict(width=width, gain=gain), optimizer=Adam)
        source.gain = .75
        source.width = 225
    assert source.width == pytest.approx(225)
    assert gain.value == float(gain.code)
    assert scale.value == float(scale.code)


@pytest.mark.parametrize('optimizer', [None, Adam])
def test_move_away_from_zero(optimizer):
    gain = literal('gain = 0.0')
    width = Expression(lambda gain: 200 * gain ** 2, gain=gain)
    fields = {'width': width}
    source = Source(fields) if optimizer is None else Source(fields, optimizer=optimizer)
    source.width = 225
    assert source.width == pytest.approx(225)
    source.width = 0
    assert source.width == pytest.approx(0, abs=1e-10)
    source.width = 100
    assert source.width == pytest.approx(100)


def test_boolean_and_string_sites_keep_spelling_types_and_offsets():
    doc = Source('enabled = False\nlabel = "雪"\nitems = (True, "snow", 3.)\n')
    enabled = Source(doc, 'enabled')
    label = Source(doc, 'label')
    items = Source(doc, 'items')
    fields = Source({'enabled': enabled, 'label': label, 'items': items})
    fields.enabled = True
    fields.label = ''
    assert doc['enabled'] is True and doc['label'] == '' and 'label = ""' in doc.text
    fields.label = 'λ "ice"\\cold\nline two'
    fields['items'] = (False, 'rain', 4.)
    assert Source(doc.text).tree.plain() == dict(fields)
    assert 'items = (False, "rain", 4.0)' in doc.text
    for key, value in [('enabled', 1), ('label', False), ('items', (0, 'snow', 2.))]:
        with pytest.raises(ValueError):
            fields[key] = value


def test_never_bind_a_prefix_of_a_changed_number():
    document = Source('gain = 0.58')
    with pytest.raises(ValueError):
        Source(document, (1, 7), (1, 10), .5)


def test_rebinding_with_a_pending_tree_read_never_replaces_a_formula():
    document = Source('gain = 0.5\n')
    gain = Source(document, 'gain')
    gain.value = 123.0
    document.text = 'gain = 1+1\n'
    with pytest.raises(ValueError):
        Source(document, 'gain')
    assert document.text == 'gain = 1+1\n'


def test_existing_binding_cannot_overwrite_a_number_extended_in_the_editor():
    document = Source('gain = 0.5')
    gain = literal(document.text, document)
    document.text = 'gain = 0.58'
    with pytest.raises(ValueError):
        gain.value = 1.0
    assert document.text == 'gain = 0.58'


def test_deepest_tries_the_next_input_if_the_first_cannot_reach_the_target():
    scale, gain = literal('scale = 200.0'), literal('gain = 0.5')
    source = Source({'width': Expression(lambda scale, gain: scale * gain ** 2, gain=gain, scale=scale)})
    source.width = -100
    assert source.width == pytest.approx(-100)
    assert scale.value == -400 and gain.value == .5


def test_two_aliases_one_variable_and_one_gradient(tmp_path):
    path = tmp_path / 'mix.py'
    code = ('def app():\n'
            '    some_value = 200.0\n'
            '    some_value_two = 0.5\n'
            '    return some_value * some_value_two ** 2\n')
    path.write_text(code)
    scope = compile(code, str(path), 'exec').co_consts[0]
    scale = Source(scope, (2, 17), (2, 22), 200.)
    gain = Source(scope, (3, 21), (3, 24), .5)
    again = Source(Source(path), ('app', 'locals', 'some_value_two'))
    width = Expression(lambda a, b, c: a * b * c, a=scale, b=gain, c=again)
    view = Source(dict(some_value=scale, some_value_two=gain, gain=again, width=width))
    assert dict(view) == dict(some_value=200., some_value_two=.5, gain=.5, width=50.)
    assert width.gradient == {'a': .25, 'b': 100., 'c': 100.}
    assert width.evaluate({scale: 200., gain: .5}) == (50., {scale: .25, gain: 200.})
    assert width(a=400.) == 100.
    view.width = 100
    assert view.some_value == 400. and view.gain == .5
    view['some_value_two'] = .75
    assert view.gain == .75 and view['width'] == 225.
    flush()
    assert path.read_text() == code.replace('200.0', '400.0').replace('0.5', '0.75')


def test_deepest_nested_input_wins_over_inline_coefficient():
    document = Source('some_value = 1.0\nfactor = 100 * scaler\n')
    coefficient = Source(document, (2, 9), (2, 12), 100)
    caller = Source(document, 'some_value')
    scaler = Expression(lambda x: x, x=caller)
    factor = Expression(lambda k, scaler: k * scaler, k=coefficient, scaler=scaler)
    source = Source({'factor': factor, 'some_value': caller, 'scaler': scaler, 'constant': coefficient})
    source.factor = 150
    assert document.text == 'some_value = 1.5\nfactor = 100 * scaler\n'
    assert source.some_value == source.scaler == 1.5
    source.constant = 200
    assert source.factor == 300.0


def test_adam_edits_once_and_rebases_held_fields():
    document = Source("levels = {'é': 0.5, 'spare': 0.5, 'right': 0.5}\n")
    left, spare, right = [Source(document, ('levels', key)) for key in ('é', 'spare', 'right')]
    product = Expression(lambda a, b: a * b, a=left, b=right)
    source = Source({'product': product}, optimizer=Adam)
    before = document.head
    source.product = 0.49
    assert left.value == right.value == pytest.approx(.7)
    assert document.head == before + 1
    spare.value = -12.0
    right.value = 123.0
    assert document.text == f"levels = {{'é': {left.value}, 'spare': -12.0, 'right': 123.0}}\n"
    assert left.code == str(left.value)
    assert spare.code == '-12.0'
    assert right.code == '123.0'


def test_two_documents_and_unattainable_target():
    a, b = Source('x = 2.0'), Source('y = 2.0')
    x, y = literal(a.text, a), literal(b.text, b)
    expr = Expression(lambda x, y: x ** 2 + y ** 2, x=x, y=y)
    source = Source(dict(result=expr), optimizer=Adam)
    with pytest.raises(ValueError):
        source.result = -1
    assert a.head == b.head == 0
    source.result = 18
    assert a.head == b.head == 1
    assert x.value == y.value == pytest.approx(3)
    assert source.result == pytest.approx(18)


def test_pin_a_dependent_result_while_editing_a_nonlinear_expression():
    """Both signs are valid. Solving must leave the source alone until writeback."""
    from meltygui.model.source_expression_model import Deepest

    x, y = literal('x = 3.'), literal('y = 2.')
    area = Expression(lambda x, y: x * y, x=x, y=y)
    difference = Expression(lambda x, y: x - y, x=x, y=y)
    values = area.solve(12., Deepest, pins=[(difference, difference.value)])
    assert area.evaluate(values)[0] == pytest.approx(12.)
    assert difference.evaluate(values)[0] == pytest.approx(1.)
    assert (x.value, y.value) == (3., 2.)


def test_tuple_reference_batches_channels_and_shares_individual_sites():
    doc = Source('palette = {"ink": (-0.2, 0.5, 0.5, 1.0)}\n')
    ink = Source(doc, ('palette', 'ink'))
    green = Source(doc, ('palette', 'ink', 1))
    alpha = Source(doc, ('palette', 'ink', -1))
    assert ink.value == (-.2, .5, .5, 1.) and type(ink.value) is tuple
    assert green is not Source(doc, ('palette', 'ink', 2))
    assert alpha is Source(doc, ('palette', 'ink', 3))
    start = doc.head
    ink.value = (-.2, 2.25, .5, .8)
    assert doc.head == start + 1 and green.value == 2.25 and alpha.value == .8
    assert doc.text == 'palette = {"ink": (-0.2, 2.25, 0.5, 0.8)}\n'
    green.value = -1.0
    assert ink.value == (-.2, -1., .5, .8)
    assert type(doc['palette']['ink']) is tuple
    for invalid in [(1, 2), (1, 2, 3, float('nan')), (1, 2, 3, True)]:
        with pytest.raises(ValueError):
            ink.value = invalid
    assert doc.head == start + 2


def test_nested_tuple_keeps_shape_and_refuses_stale_indices():
    doc = Source('bounds = ((1,), (2, 3), ())\n')
    bounds = Source(doc, 'bounds')
    lower = Source(doc, ('bounds', 1, 0))
    bounds.value = ((1,), (4, 3), ())
    assert lower.value == 4
    doc.text = 'bounds = ((1,), (4, 4, 3), ())\n'
    with pytest.raises(ValueError):
        lower.value = 8
    with pytest.raises(ValueError):
        bounds.value = ((2,), (8, 3), ())
    assert doc.text == 'bounds = ((1,), (4, 4, 3), ())\n'


def test_bare_tuple_source_paths_and_equal_indices():
    doc = Source('point = 5, 5\nsingle = 7,\n')
    point = Source(doc, 'point')
    single = Source(doc, 'single')
    assert point.value == (5, 5) and single.value == (7,)
    Source(doc, ('point', 1)).value = 8
    single.value = (1,)
    assert point.code == '5, 8'
    assert doc.text == 'point = 5, 8\nsingle = 1,\n'


def test_external_edits_and_empty_mapping():
    assert dict(Source({})) == {}
    document = Source('gain = 1.0')
    gain = literal(document.text, document)
    source = Source({'items': gain, 'gain': gain})
    document.splice(0, 0, 'other = 1.0\n')
    source['items'] = 250.0
    assert document.text == 'other = 1.0\ngain = 250.0'
    assert dict(source.items()) == {'items': 250., 'gain': 250.}
    with pytest.raises(AttributeError):
        source.missing = 0
    with pytest.raises(KeyError):
        source['missing'] = 0
    document.text = 'other = 1.0\ngain = 202.0'
    with pytest.raises(ValueError):
        source.gain = 1.0
    assert document.text == 'other = 1.0\ngain = 202.0'


def test_held_paths_follow_reordered_equal_keys_and_reject_a_rename():
    doc = Source('levels = {"left": 0.5, "right": 0.5}\n')
    left, right = [Source(doc, ('levels', name)) for name in ('left', 'right')]
    doc.text = 'levels = {"right": 0.5, "left": 0.5}\n'
    right.value = 0.625
    assert doc.text == 'levels = {"right": 0.625, "left": 0.5}\n'
    assert Source(doc, ('levels', 'left')) is left
    assert Source(doc, ('levels', 'right')) is right
    doc.text = doc.text.replace('right', 'other')
    with pytest.raises(ValueError):
        right.value = 5
    left.value = 1
    assert doc.text == 'levels = {"other": 0.625, "left": 1}\n'


def test_rename_during_pending_read_cannot_authorize_a_fresh_binding():
    doc = Source("left = 0.5\n")
    old = Source(doc, "left")
    doc.text = "gain = 0.5\n"
    with pytest.raises((LookupError, ValueError)):
        Source(doc, "left").value = 3
    with pytest.raises(ValueError):
        old.value = 4
    assert doc.text == "gain = 0.5\n"


def test_dict_key_cannot_turn_into_a_call_argument():
    doc = Source('levels = {"right": 0.5}\n')
    right = Source(doc, ('levels', 'right'))
    doc.text = 'levels = factory(right=0.5)\n'
    with pytest.raises(ValueError):
        right.value = .8
    assert doc.text == 'levels = factory(right=0.5)\n'


def test_held_assignment_rejects_an_ambiguous_duplicate():
    doc = Source('left = 0.5\n')
    left = Source(doc, 'left')
    doc.splice(0, 0, 'left = 0.5\n')
    with pytest.raises(ValueError):
        left.value = 0.75
    assert doc.text == 'left = 0.5\nleft = 0.5\n'


def test_rebind_after_crossing_zero():
    document = Source('base = 2.0\nwidth = 3.0 ** 2\n')
    a = Source(document, 'base')
    b = Source(document, (2, 8), (2, 11), 3.)
    a.value = -1.0
    b.value = -4.0
    assert document.text == 'base = -1.0\nwidth = (-4.0) ** 2\n'
    assert a is Source(document, (1, 7), (1, 11), -1.)
    assert b is Source(document, (2, 9), (2, 13), -4.)
    assert a.code == '-1.0'
    assert b.code == '-4.0'
    for value in (5.0, -4.0, 5.0, -4.0):
        b.value = value
    assert document.text.count('(') == 1


def test_code_location_lives_in_its_own_function(tmp_path):
    text = 'def first():\n    return 0.5\n\ndef second():\n    return 0.5\n'
    path = tmp_path / 'twins.py'
    path.write_text(text)
    first = compile(text, str(path), 'exec').co_consts[0]
    with pytest.raises(ValueError):
        Source(first, (5, 11), (5, 14), .5)


def test_utf8_column_and_numeric_spelling():
    document = Source('π = 0x1f\nweight = -1.5e+2\n')
    ref = Source(document, (1, 5), (1, 9), 31)
    assert ref is Source(document, 'π')
    with pytest.raises(ValueError):
        Source(document, (1, 5), (1, 9), 32)
    weight = Source(document, (2, 9), (2, 16), -150.)
    weight.value = 1.25
    ref.value = 7
    assert document.text == 'π = 7\nweight = 1.25\n'


def test_stale_operand_cannot_partially_write_other_file():
    left = Source('x = 2.0')
    right = Source('y = 1.0')
    x, y = literal(left.text, left), literal(right.text, right)
    source = Source({'width': Expression(lambda x, y: x + y, x=x, y=y)}, optimizer=Adam)
    right.text = 'y = 12.0'
    with pytest.raises(ValueError):
        source.width = 42
    assert left.text == 'x = 2.0' and right.text == 'y = 12.0'
