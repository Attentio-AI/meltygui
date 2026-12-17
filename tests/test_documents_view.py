"""`draw_documents` (view/common/documents_view.py): a tab press picks a note, a long note draws
only the paragraphs in view, and each note keeps its own scroll."""
import pytest

from editor_host import Host
from meltygui.view.common import documents_view
from meltygui.view.common.documents_view import draw_documents
from meltygui.view.common.choice_view import entries
from meltygui.view.common.tabs_view import spans
from meltygui.view.common.text_view import draw_text

NOTES = ('a', 'b')
TEXTS = {'a': 'Short note.', 'b': '\n'.join(f'Paragraph {at} of a long note.' for at in range(5000))}


def title(note):
    return f'Note {note.upper()}'


def read(note):
    return TEXTS[note]


def app(input_value=None):
    return draw_documents(input_value, name='docs', options=NOTES, label=title, content=read,
                          left=0.0, top=0.0, width=400.0, height=300.0)


@pytest.fixture
def host():
    made = Host(app, input_value=None)
    yield made
    made.close()


@pytest.fixture
def drawn(monkeypatch):
    """The paragraphs the page declared in its last run."""
    seen = []

    def spy(text, **place):
        if not seen or place['key'] != seen[-1][0] + 1:
            seen.clear()
        seen.append((place['key'], text))
        return draw_text(text, **place)
    monkeypatch.setattr(documents_view, 'draw_text', spy)
    return seen


def test_first_run_selects_the_first_note(host):
    assert host.result == (True, 'a')
    assert host.frame() == (False, 'a')


def test_a_tab_press_picks_a_long_note_that_scrolls_and_keeps_its_place(drawn, host):
    tabs = spans(entries(NOTES, title), 400.0)
    host.click(tabs[1][0] + 5.0, 8.0)
    assert host.frame()[1] == 'b' and drawn[0][1] == 'Paragraph 0 of a long note.'
    assert len(drawn) < 30                          # of 5000 paragraphs
    for _ in range(5):
        host.frame((200.0, 150.0), wheel=-20.0)
    host.frame()
    first = drawn[0][0]
    assert first > 20 and len(drawn) < 30, 'the wheel brought later paragraphs into view'
    host.click(tabs[0][0] + 5.0, 8.0)
    assert drawn[0][1] == 'Short note.'
    host.click(tabs[1][0] + 5.0, 8.0)
    host.frame()
    assert drawn[0][0] == first, 'back on the long note, at the paragraph it was read to'
