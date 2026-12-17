"""examples/notebook.py: importing it opens no window, and its gesture (open, switch, close one,
find an open note after another search) keeps the right notes. The drawing is checked on a desktop."""
import importlib.util
import pathlib
import sys

import pytest

EXAMPLES = pathlib.Path(__file__).resolve().parents[1] / 'examples'


def load(name):
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def book(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLES))
    module = load('notebook')
    for field, value in (('open', ()), ('current', None), ('query', ''), ('split', None)):
        monkeypatch.setattr(module.Notebook, field, value)
    yield module
    sys.modules.pop('notebook', None)
    sys.modules.pop('notebook_marked', None)


def test_titles_repeat_and_import_starts_nothing(book):
    from meltygui.core.runtime import app
    assert not app._state.get('hooked')
    titles = [note['title'] for note in book.NOTES]
    assert len(set(titles)) < len(titles) // 100
    assert not (EXAMPLES / 'Notebook.pkl').exists()


def test_open_switch_close_keeps_the_others(book):
    same = [at for at, note in enumerate(book.NOTES) if note['title'] == book.NOTES[0]['title']][:3]
    for at in same:
        book.show(at)
    book.show(same[0])                          # opening an open note selects it, no second tab
    assert book.Notebook.open == tuple(same)
    assert book.Notebook.current == same[0]
    book.show(same[1])
    book.close()
    assert book.Notebook.open == (same[0], same[2])
    assert book.Notebook.current == same[2]     # the right neighbour
    book.close()
    assert book.Notebook.current == same[0]     # none on the right: the left one
    book.close()
    assert book.Notebook.open == () and book.Notebook.current is None


def test_find_matches_the_open_note_after_another_search(book):
    from meltygui.view.common.list_view import Matches
    book.show(16)
    query = book.entry(book.NOTES[16])          # what Find loads into the search
    found = Matches(book.NOTES, book.listed(book.Notebook.open), query)
    assert 16 in found.where
    assert all(book.entry(book.NOTES[key]) == query for key, _ in found.rows)


def test_marked_variant_lists_the_open_notes(book):
    from meltygui.view.common.list_view import Matches
    marked = load('notebook_marked')
    for at in (2, 16, 6):
        book.show(at)
    label = book.listed(book.Notebook.open)
    assert label is book.listed(book.Notebook.open)     # one label per open set: no refilter per run
    found = Matches(book.NOTES, label, marked.MARK.strip())
    assert sorted(found.where) == [2, 6, 16]
