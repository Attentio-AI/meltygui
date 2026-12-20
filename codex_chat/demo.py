"""The chat beside an editor on a private copy of the sample project.

    .venv/bin/python codex_chat/demo.py

Lines 4-6 of beats.py are attached. Ask "what does this do?", click a `tempo/beats.py:11` in the
reply, press Diff and Apply on its code block and Revert again. Try "write tests", "add docstrings".
For a test run: ask "rename beat_ms to beat_length", Apply, press Run tests, ask "why does it fail?",
Revert and run again. The thread, the draft and the copy live in codex_chat/.melty/.
"""
import os
import shutil

from meltygui import Source, columns, os_window, run, save
from meltygui.rust import draw_editor

from codex_chat import Attached, draw_chat, replace_lines

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, '..', 'examples', 'coding_workspace_sample')
PRIVATE = os.path.join(HERE, '.melty', 'sample')
FIRST, LAST = 4, 6                      # the attached lines of beats.py


@save(os.path.join(HERE, '.melty', 'Demo.pkl'))
class Demo:
    thread = []
    split = []
    path = ''                           # the file in the editor


class Desk:
    """The demo's stand-in for code_pane: one file open, a fixed selection on it."""

    def __init__(self):
        if not os.path.isdir(PRIVATE):
            shutil.copytree(SAMPLE, PRIVATE, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
        self.beats = os.path.join(PRIVATE, 'tempo', 'beats.py')
        if not Demo.path or not os.path.isfile(Demo.path):
            Demo.path = self.beats
        self.context = None             # the same object while the lines are the same
        self.jump = None                # (path, line) to show once its file is in the editor

    def selection(self):
        file = Source(self.beats).file
        file.ready()
        if not file.loaded:
            return self.context
        text = '\n'.join(file.text.split('\n')[FIRST - 1:LAST])
        if self.context is None or self.context.text != text:
            self.context = Attached(self.beats, FIRST, LAST, text)
        return self.context

    def open(self, path, line):
        Demo.path = path
        self.jump = path, line
        Source(path).file.jump(line)

    def apply(self, context, text):
        global LAST
        old = replace_lines(Source(context.path).file, context.first, context.last, text)
        if context.path == self.beats and context.first == FIRST:
            LAST = FIRST + text.rstrip('\n').count('\n')
        return old


desk = Desk()


@os_window(width=1180, height=760)
def codex_chat_demo():
    file = Source(Demo.path).file
    with columns(('code', 'chat'), sizes=Demo.split or None, padding=6) as panes:
        with panes.cell('code'):
            draw_editor(file, name='code')
            if desk.jump is not None and desk.jump[0] == Demo.path:
                file.jump(desk.jump[1])
                desk.jump = None
        with panes.cell('chat'):
            _, Demo.thread = draw_chat(Demo.thread, context=desk.selection(), on_open=desk.open,
                                       on_apply=desk.apply, root=PRIVATE, name='chat')
        Demo.split[:] = panes.sizes()


if __name__ == '__main__':
    run()
