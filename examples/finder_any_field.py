"""The finder of finder.py, searching every field of a record: 'ada team 8' finds the Ada Lovelaces of team 8.

    .venv/bin/python examples/finder_any_field.py

What I wished for after using finder.py: 250 people share a name, and the only other thing to type was
the ID. The rows still show the name; the search reads `words(record)` instead. No new parameter: the
finder takes its `Matches` from the caller, and `Fields` changes what it searches. Compare with finder.py,
which stays as it was.
"""
from meltygui import os_window, rows, save
from meltygui.rust import draw_finder, draw_text
from meltygui.view.common.list_view import Matches

from finder import PEOPLE, name


def words(person):
    """What the search reads of a record. Lever: add or drop fields here."""
    return f"{person['name']} team {person['team']}"


class Fields(Matches):
    """Matches that search `words(record)` and the ID, each word of the query the start of one of theirs."""

    def find(self, options, label, query):
        if options is not self.options or label is not self.label or len(options) != self.size:
            super().find(options, label, '')
            self.texts = [(key, f' {words(record)} {key} '.lower()) for key, record in options.items()]
            self.query = None
        if query == self.query:
            return self.found
        # Each word of the query starts a word of the record. Lever: drop the leading space to match inside words.
        parts = [f' {part}' for part in query.lower().split()]
        self.found = [key for key, text in self.texts if all(part in text for part in parts)]
        self.query = query
        return self.found


fields = Fields()


@save
class Chosen:
    id = None


def finder_any_field():
    with rows(('find', 'picked'), fixed=(None, 40), padding=8) as frame:
        with frame.cell('find'):
            picked, Chosen.id = draw_finder(Chosen.id, options=PEOPLE, label=name, matches=fields, name='people')
        with frame.cell('picked'):
            person = PEOPLE.get(Chosen.id)
            if person is None:
                draw_text('Nothing selected', name='picked')
            else:
                draw_text(f"{person['name']}, team {person['team']}, ID {Chosen.id}", name='picked')


if __name__ == '__main__':
    os_window(min_width=320, min_height=240)(finder_any_field)
