"""Links between views, and the layout they share.

    .venv/bin/python examples/links_shared_layout.py

Every pane here is an existing view called as it always was: `draw_editor(source)`, `draw_any(source)`,
`draw_any(a_dict)`, and a small form written the ordinary way. The ribbons, the scrolling to an end
that is out of sight and the knot that zips two views are the framework's
(meltygui/core/rendering/gui_links.py). The only lines of this file that are about links are the two
`link(before, after)`, which say that two things are versions of each other.

- Code: one Source as text and as properties. Point at a literal or at a control. Rest on one whose
  other end is out of sight and that view scrolls to it. Click the knot at the foot of the divider:
  the rows take the height of their lines, and the two panes scroll as one. Click it again to let go.
- Diff: two editors on two files. Ribbons join what changed. Type on either side. Zip them with the knot.
- Settings: two dicts that are versions of each other. The keys they share are joined; a changed value is amber.
- Form: a plain view of three controls, in another order and under other names than the code.
  `draw_float(input_value['SCALE'])` is all that says what a control shows.

Everything is edited in a temp folder: the sample files are copied there at launch.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, gui, imgui, link, os_window, rows
from meltygui.rust import draw_any, draw_bool, draw_editor, draw_float, draw_int, draw_tabs

TABS = ('Code', 'Diff', 'Settings', 'Form')
sample = Path(__file__).with_name('gui_editor_sample.py')
scratch = Path(tempfile.mkdtemp(prefix='melty-links-'))
shutil.copyfile(sample, scratch / sample.name)
source = Source(scratch / sample.name)

# A second version of the sample: two values changed, a function added, another removed.
text = sample.read_text()
text = text.replace('STEPS = 12', 'STEPS = 24').replace('amount=0.25', 'amount=0.5')
text = text.replace("def area(radius):\n    return math.pi * radius ** 2\n",
                    "def area(radius):\n    return math.pi * radius ** 2\n\n\n"
                    "def ring(inner, outer):\n    \"\"\"The area between two circles.\"\"\"\n    return area(outer) - area(inner)\n")
head, _, tail = text.partition('def join(')
text = head + tail.partition('def broken(')[1] + tail.partition('def broken(')[2]
(scratch / 'before.py').write_text(sample.read_text())
(scratch / 'after.py').write_text(text)
before, after = Source(scratch / 'before.py'), Source(scratch / 'after.py')
link(before, after)

defaults = {
    'camera': {'fov': 50.0, 'near': 0.1, 'far': 500.0, 'orbit': True},
    'light': {'color': (1.0, 0.92, 0.8), 'power': 3.0, 'shadows': True},
    'grid': {'size': 24, 'color': (0.2, 0.3, 0.4), 'snap': False},
    'title': 'Untitled', 'samples': 64,
}
tuned = {
    'camera': {'fov': 35.0, 'near': 0.1, 'far': 500.0, 'orbit': False},
    'light': {'color': (0.6, 0.75, 1.0), 'power': 3.0, 'shadows': True},
    'grid': {'size': 24, 'color': (0.2, 0.3, 0.4), 'snap': True},
    'title': 'Night shot', 'samples': 256,
}
link(defaults, tuned)


@gui
def form(input_value: Source):
    """Three values of the code under names of its own, in another order."""
    if 'SCALE' not in input_value:
        return False, input_value          # the first frame: the code is not read yet
    imgui.text('Switched on')
    switched, input_value['ENABLED'] = draw_bool(input_value['ENABLED'], height=None)
    imgui.text('How many')
    counted, input_value['STEPS'] = draw_int(input_value['STEPS'], height=None)
    imgui.text('How large')
    sized, input_value['SCALE'] = draw_float(input_value['SCALE'], height=None)
    return switched or counted or sized, input_value


@os_window(name='Links and the layout they share', app_id='meltygui-links-shared-layout', width=1500, height=900)
def app(tab: str, code: list, diff: list, settings: list, fields: list, draw_state=None):
    with rows(('tabs', 'body'), fixed=(40, None), padding=0) as frame:
        with frame.cell('tabs'):
            picked, tab = draw_tabs(tab or TABS[0], options=TABS, height=32)
            if picked:
                draw_state.tab = tab
        with frame.cell('body'):
            if tab == 'Code':
                with columns(('text', 'properties'), sizes=code or (860, None), key='code') as panes:
                    with panes.cell('text'):
                        draw_editor(source, name='code')
                    with panes.cell('properties'):
                        draw_any(source, name='properties', expand=2)
                    code[:] = panes.sizes()
            elif tab == 'Diff':
                with columns(('before', 'after'), sizes=diff or None, key='diff') as panes:
                    with panes.cell('before'):
                        draw_editor(before, name='before')
                    with panes.cell('after'):
                        draw_editor(after, name='after')
                    diff[:] = panes.sizes()
            elif tab == 'Form':
                with columns(('text', 'form'), sizes=fields or (980, None), key='form') as panes:
                    with panes.cell('text'):
                        draw_editor(source, name='text')
                    with panes.cell('form'):
                        form(source)
                    fields[:] = panes.sizes()
            else:
                with columns(('defaults', 'tuned'), sizes=settings or None, key='settings') as panes:
                    with panes.cell('defaults'):
                        draw_any(defaults, name='defaults', expand=2)
                    with panes.cell('tuned'):
                        draw_any(tuned, name='tuned', expand=2)
                    settings[:] = panes.sizes()
