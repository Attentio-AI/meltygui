"""Run demo() with live values, step through its lines or split the editor.

    .venv/bin/python tools/editor/gui_editor.py [file.py]

The editor works on a scratch copy. Run executes the current text.
"""
import importlib.util
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from meltygui import Source, columns, imgui, os_window
from meltygui.editor.inline import inline
from meltygui.rust import draw_editor
from meltygui.state.editor_state import EditorState

sample = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('gui_editor_sample.py')
scratch = TemporaryDirectory(prefix='melty-editor-')
PATH = Path(scratch.name) / sample.name


class Model:
    """What the app owns: the text and the caller side of each feature."""
    def __init__(self):
        self.source = Source(PATH)
        self.source.text = Source(sample).text
        self.state = EditorState()      # the caller's handle on the editor: `state.pane`
        self.second = EditorState()     # the second pane on the same source (Split)
        self.split = False
        self.breakpoints = {}      # {source site key: {'enabled': True}}, toggled by gutter clicks
        self.paused = None
        self.live = None
        self.search = ''
        self.read_only = False
        self.ghost = False
        self.status = ''

    def run(self):
        """Run `demo` from the current text and keep its live values."""
        from meltygui.code import live_view
        from meltygui.code.live_instrument import run_instrumented
        try:
            spec = importlib.util.spec_from_file_location('editor_sample', PATH)
            module = importlib.util.module_from_spec(spec)
            sys.modules['editor_sample'] = module
            code = compile(self.source.text, str(PATH), 'exec')
            exec(code, module.__dict__)  # noqa: S102 - Run executes the buffer on request.
            live_view.ACCUMULATE_UNWATCHED = True
            self.status = f'demo() returned {run_instrumented(module.demo)!r}'
            self.live = module.demo
        except Exception as error:  # noqa: BLE001 - Keep the editor open on a demo failure.
            self.status = f'{type(error).__name__}: {error}'

    def step(self):
        """Stand in for a debugger: pause on the next line of `demo`."""
        lines = self.source.text.split('\n')
        head = next((at for at, line in enumerate(lines) if line.startswith('def demo')), None)
        if head is None:
            return
        last = next((at for at in range(head + 1, len(lines)) if lines[at][:1] not in (' ', '')), len(lines)) - 1
        at = head + 2 if self.paused is None else self.paused
        at += 1
        self.paused = at if at <= last else None


model = Model()


@inline(bool)
def lamp(input_value, width=0., height=0.):
    """Live booleans show as a lamp: one small function adds an inline widget."""
    dl = imgui.get_window_draw_list()
    color = (.35, .85, .45) if input_value else (.85, .35, .35)
    dl.add_circle_filled(height * .5, height * .5, height * .3, color)
    dl.add_text(height, 2, color, 'on' if input_value else 'off')


@os_window(name='Native code editor', app_id='meltygui-gui-editor', width=1100, height=820)
def app():
    imgui.set_cursor_pos((8., imgui.get_cursor_pos_y() + 10.))
    if imgui.button('Run demo()'):
        model.run()
    imgui.same_line()
    if imgui.button('Step'):
        model.step()
    imgui.same_line()
    _, model.read_only = imgui.checkbox('Read only', model.read_only)
    imgui.same_line()
    _, model.ghost = imgui.checkbox('Ghost', model.ghost)
    imgui.same_line()
    _, model.split = imgui.checkbox('Split', model.split)
    imgui.same_line()
    imgui.push_item_width(160)
    _, model.search = imgui.input_text('Search', model.search, 64)
    imgui.pop_item_width()
    imgui.same_line()
    pane = model.state.pane
    if imgui.button('<') and pane is not None:
        pane.find(-1)
    imgui.same_line()
    if imgui.button('>') and pane is not None:
        pane.find(1)
    imgui.same_line()
    found = pane.search if pane is not None and model.search else None
    imgui.text(f'{found.index} of {found.count}  ' if found is not None else '')
    if model.status:
        imgui.text_wrapped(model.status)
    panes = columns(2 if model.split else 1)
    with panes[0]:
        draw_editor(model.source, name='source', state=model.state, editable=not model.read_only,
                    search=model.search, live=model.live, breakpoints=model.breakpoints,
                    paused=model.paused, ghost='  # Tab accepts this ghost text' if model.ghost else '')
    if model.split:
        with panes[1]:
            draw_editor(model.source, name='second', state=model.second, editable=not model.read_only,
                        breakpoints=model.breakpoints)
