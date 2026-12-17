"""Pick the right file when two share a title: tabs, radio buttons and the dropdown, one call.

    .venv/bin/python examples/choice_value.py

Select the second `main.py` in any row: every row and the editor follow it. Shift-click the
Compare tabs to add or remove files; a plain click replaces them.
"""
from os.path import basename, dirname, join

from meltygui import Source, imgui, os_window, save
from meltygui.rust import draw_dropdown, draw_editor, draw_radio, draw_tabs

HERE = join(dirname(__file__), 'choice_value_files')
PATHS = tuple(join(HERE, name) for name in ('src/main.py', 'tests/main.py', 'README.md'))


@save
class Choice:
    path = PATHS[0]
    compare = [PATHS[0]]  # noqa: RUF012 - @save keeps this list on the class.


def choice_value():
    _, Choice.path = draw_tabs(Choice.path, options=PATHS, label=basename, name='tabs')
    _, Choice.path = draw_radio(Choice.path, options=PATHS, label=basename, horizontal=True, name='radio')
    _, Choice.path = draw_dropdown(Choice.path, PATHS, label=basename, width=220.0, name='dropdown')
    imgui.text(Choice.path[len(HERE) + 1:])
    imgui.dummy(0.0, 8.0)
    imgui.text('Compare')
    _, Choice.compare = draw_tabs(Choice.compare, options=PATHS, label=basename, name='compare')
    imgui.text('   '.join(path[len(HERE) + 1:] for path in Choice.compare) or 'nothing')
    imgui.dummy(0.0, 8.0)
    draw_editor(Source(Choice.path), name='editor', key=Choice.path, width=1e8, height=1e8)


if __name__ == '__main__':
    os_window(choice_value)
