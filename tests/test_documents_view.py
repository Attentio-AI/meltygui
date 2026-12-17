"""`draw_documents` (view/common/documents_view.py): a tab press picks another note; its text is shown."""
from editor_host import Host
from meltygui.view.common.documents_view import draw_documents
from meltygui.view.common.tabs_view import edges

NOTES = {'a': ('Alpha', 'first note'), 'b': ('Beta', '\n'.join(f'line {at}' for at in range(50_000)))}
IDS = tuple(NOTES)
LEFT, TOP = 10.0, 10.0


def title(id):
    return NOTES[id][0]


def text(id):
    asked.append(id)
    return NOTES[id][1]


asked = []


def app(input_value=None, options=IDS):
    return draw_documents(input_value, name='docs', options=options, label=title, content=text,
                          left=LEFT, top=TOP, width=400.0, height=300.0)


def test_a_tab_press_picks_its_note_and_shows_its_text():
    host = Host(app, input_value=None)
    try:
        assert host.result == (True, 'a')            # no value: the first note, said once
        host.arguments['input_value'] = 'a'
        host.frame()
        assert host.result == (False, 'a') and asked[-1] == 'a'
        lines = edges([title(id) for id in IDS], 400.0)
        x = LEFT + (lines[1] + lines[2]) * 0.5
        host.frame((x, TOP + 5.0), True)
        assert host.result == (True, 'b')
        assert asked[-1] == 'b'                      # the long note's text went to the reader
        host.frame((x, TOP + 5.0), False)
    finally:
        host.close()


def test_no_notes_draws_only_the_strip():
    host = Host(app, input_value=None, options=())
    try:
        assert host.result == (False, None)
    finally:
        host.close()
