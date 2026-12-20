"""The code pane beside a list of files and the line the chat would be handed.

    .venv/bin/python code_pane/demo.py

Edits a private copy of examples/coding_workspace_sample (code_pane/.melty/demo, made on the first
run). Click a file to open it, click `beats.py:10` to jump, switch tabs and come back, select
lines or just put the caret in a function: the line under the editor is `context`, what the chat gets.
"""
import shutil
from pathlib import Path

from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button

from code_pane import context, draw_code, open_file

HERE = Path(__file__).resolve().parent
COPY = HERE / '.melty' / 'demo'
if not COPY.exists():
    shutil.copytree(HERE.parent / 'examples' / 'coding_workspace_sample', COPY,
                    ignore=shutil.ignore_patterns('__pycache__'))
FILES = sorted(str(path) for path in COPY.rglob('*') if path.suffix in ('.py', '.md'))
JUMP = (str(COPY / 'tempo' / 'beats.py'), 10)


@save
class CodeDemo:
    code = {}
    split = []


@gui(height=None)
def chip(input_value: dict):
    """What `context` hands the chat: file, lines and the first line of the text."""
    found = context(input_value)
    if found is None:
        imgui.text_disabled('no file')
        return
    head = found.text.split('\n', 1)[0].strip()
    imgui.text(f'{Path(found.path).name}:{found.first}-{found.last}   {head[:80]}')


@gui
def picker(input_value: dict):
    for path in FILES:
        pressed, _ = draw_button(str(Path(path).relative_to(COPY)), key=path)
        if pressed:
            open_file(input_value, path)
    jumped, _ = draw_button(f'{Path(JUMP[0]).name}:{JUMP[1]}', name='jump')
    if jumped:
        open_file(input_value, *JUMP)


def demo():
    code, split = CodeDemo.code, CodeDemo.split
    with columns(('files', 'code'), sizes=split or [220, 880], padding=0) as panes:
        with panes.cell('files'):
            picker(code)
        with panes.cell('code'):
            with rows(('editor', 'chip'), fixed=(None, 30), padding=4) as stack:
                with stack.cell('editor'):
                    draw_code(code)
                with stack.cell('chip'):
                    chip(code)
        split[:] = panes.sizes()


if __name__ == '__main__':
    os_window(name='Code pane', app_id='meltygui-code-pane', width=1100, height=720)(demo)
