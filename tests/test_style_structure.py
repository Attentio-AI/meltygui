"""`style(hide=..., branches=...)` as plain logic (core/styling/style_structure.py, and the table
it travels with): who is hidden, where a header stands, what is drawn when the description does
not fit. No window. Trial F10.

    .venv/bin/pytest tests/test_style_structure.py
"""
import pytest

from meltygui.core.styling import style_structure, style_table
from meltygui.core.styling.style_structure import HEADER, HIDDEN, branched, hidden, plan, resolve, structure

CAMERA = {'Scene': 'Blue hour', 'Aperture': 2.8, 'Focus': 4.25, 'Exposure': 0.65}


def described(hide=(), branches=None):
    return structure(hidden(hide), branched(branches or {}))


def rows(found, data, shut=()):
    """The rows of `data` under a description, as text: a key, `[label]` for a header, a member indented."""
    keys = list(data)
    slots, ends, folds, notes = plan(found, keys, data.get, shut)
    shown = [f'[{fold.label}]' if place == HEADER else ('  ' if fold else '') + str(keys[place]) for place, fold, _ in slots]
    return shown, ends, folds, notes


def test_a_hidden_child_has_no_row_and_the_others_keep_their_order():
    shown, _, folds, notes = rows(described(hide=('Exposure', 'Scene')), CAMERA)
    assert shown == ['Aperture', 'Focus'] and not folds and not notes


def test_a_branch_stands_before_its_first_child_and_moves_none():
    shown, ends, folds, notes = rows(described(branches={'Lens': ('Aperture', 'Focus')}), CAMERA)
    assert shown == ['Scene', '[Lens]', '  Aperture', '  Focus', 'Exposure']
    assert ends == {1: 3}                                          # the header's run ends at Focus
    assert folds['Lens'].holds == 2 and folds['Lens'].split is None and not notes


def test_the_order_written_in_the_branch_is_not_the_order_drawn():
    shown, *_ = rows(described(branches={'Lens': ('Focus', 'Aperture')}), CAMERA)
    assert shown == ['Scene', '[Lens]', '  Aperture', '  Focus', 'Exposure']      # the parent's order, as always


def test_a_shut_branch_is_its_header_alone():
    shown, ends, folds, _ = rows(described(branches={'Lens': ('Aperture', 'Focus')}), CAMERA, shut={'Lens'})
    assert shown == ['Scene', '[Lens]', 'Exposure'] and ends[1] == 1
    assert not folds['Lens'].open and folds['Lens'].holds == 2                    # it still says how many it holds


def test_hidden_wins_over_a_branch_and_a_branch_of_nothing_has_no_header():
    shown, _, folds, _ = rows(described(hide=('Aperture',), branches={'Lens': ('Aperture', 'Focus')}), CAMERA)
    assert shown == ['Scene', '[Lens]', '  Focus', 'Exposure'] and folds['Lens'].holds == 1
    shown, _, folds, _ = rows(described(hide=('Aperture', 'Focus'), branches={'Lens': ('Aperture', 'Focus')}), CAMERA)
    assert shown == ['Scene', 'Exposure'] and not folds


def test_a_missing_child_is_left_out_and_said():
    shown, _, folds, notes = rows(described(branches={'Lens': ('Aperture', 'Zoom')}), CAMERA)
    assert shown == ['Scene', '[Lens]', '  Aperture', 'Focus', 'Exposure']
    assert notes == ["Lens: no 'Zoom' here"]
    grown = {**CAMERA, 'Zoom': 35}                                                  # it joins when it comes, where it stands
    shown, _, folds, notes = rows(described(branches={'Lens': ('Aperture', 'Zoom')}), grown)
    assert shown[-1] == '  Zoom' and folds['Lens'].split == 'Exposure' and len(notes) == 1


def test_children_that_do_not_follow_each_other_stay_where_they_are():
    """Scene and Focus are one branch; Aperture stands between them and is no part of it."""
    shown, ends, folds, notes = rows(described(branches={'Shot': ('Scene', 'Focus')}), CAMERA)
    assert shown == ['[Shot]', '  Scene', 'Aperture', '  Focus', 'Exposure']
    assert ends == {0: 1, 3: 3}                                    # two runs: the header's, and Focus alone
    assert folds['Shot'].split == 'Aperture'
    assert notes == ["Shot: 'Aperture' stands between its rows and stays where it is"]
    shown, *_ = rows(described(branches={'Shot': ('Scene', 'Focus')}), CAMERA, shut={'Shot'})
    assert shown == ['[Shot]', 'Aperture', 'Exposure']                             # shut: the row between is still there


def test_a_hidden_row_between_two_children_does_not_split_them():
    shown, _, folds, notes = rows(described(hide=('Aperture',), branches={'Shot': ('Scene', 'Focus')}), CAMERA)
    assert shown == ['[Shot]', '  Scene', '  Focus', 'Exposure'] and folds['Shot'].split is None and not notes


def test_a_child_two_branches_name_stays_in_the_first_written():
    found = described(branches={'Lens': ('Aperture', 'Focus'), 'Glass': ('Focus', 'Exposure')})
    shown, _, _, notes = rows(found, CAMERA)
    assert shown == ['Scene', '[Lens]', '  Aperture', '  Focus', '[Glass]', '  Exposure']
    assert notes == ["Glass: 'Focus' is in Lens, which was written first"]


def test_a_type_names_every_child_of_it_and_one_added_later():
    found = described(hide=(str,), branches={'Numbers': float})
    shown, *_ = rows(found, CAMERA)
    assert shown == ['[Numbers]', '  Aperture', '  Focus', '  Exposure']
    shown, *_ = rows(found, {**CAMERA, 'Gain': 1.5, 'Note': 'later'})
    assert shown[-1] == '  Gain' and 'Note' not in shown                            # no line was rewritten for them


def test_a_description_that_names_nothing_of_a_parent_is_asked_only_its_names():
    found = described(hide=('Exposure',))
    assert not found.kinds and found.names == ('Exposure',)                         # a parent asks for these keys, no pass
    assert found.of('Scene', None) is None and found.of('Exposure', None) is HIDDEN


def test_each_of_the_two_is_found_by_itself_and_a_rule_answers_from_the_one_around():
    around = described(hide=('Exposure',), branches={'Lens': ('Aperture',)})
    assert resolve(around, None, None) is around
    assert resolve(around, hidden(('Scene',)), None) is described(hide=('Scene',), branches={'Lens': ('Aperture',)})
    assert resolve(around, hidden(lambda parent: parent + ('Scene',)), None).hide == ('Exposure', 'Scene')
    more = resolve(around, None, branched(lambda parent: {**parent, 'Lens': ('Aperture', 'Focus')}))
    assert more.hide == ('Exposure',) and dict(more.branches) == {'Lens': ('Aperture', 'Focus')}
    assert resolve(around, hidden(()), None).hide == () and resolve(around, hidden(()), branched({})) is None
    assert resolve(None, hidden(lambda parent: parent + ('a',)), None).hide == ('a',)      # nothing around: an empty one


def test_one_name_alone_and_the_same_description_is_the_same_object():
    assert described(hide='Exposure') is described(hide=('Exposure',))
    assert described(branches={'Lens': 'Focus'}) is described(branches={'Lens': ('Focus',)})
    assert described() is None


@pytest.mark.parametrize('bad', [{'hide': [[1]]}, {'branches': ('Lens', 'Focus')}, {'branches': {3: ('Focus',)}},
                                 {'branches': {'Lens': [{}]}}])
def test_what_names_no_child_is_refused_where_it_is_written(bad):
    with pytest.raises(TypeError):
        hidden(bad['hide']) if 'hide' in bad else branched(bad['branches'])


def test_a_structure_travels_with_its_table_and_is_part_of_what_tells_two_tables_apart():
    check = lambda style, key: style
    table = style_table.write({'age': 'row', (dict, float): 'deep'}, check)
    found = described(hide=('Exposure',))
    held = table.having(found)
    assert held is not table and held.structure is found and held.rows == table.rows
    assert held.having(found) is held and table.having(found) is held and held.having(None) is table
    assert held.within(None, dict, None, {}).structure is found                     # one entry further: the same structure
    assert style_table.merge({'age': 'row'}, held, check).structure is found        # a rule's answer keeps it
    assert held.general and style_table.EMPTY.having(found).general                 # every view call has to be seen
    assert style_table.EMPTY.having(found) is not style_table.EMPTY
