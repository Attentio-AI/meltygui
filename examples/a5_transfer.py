"""Frozen A5 transfer. Run via examples/a5.sh with flow, 138 or 169, optionally hosted."""
import atexit
import importlib.util
import json
import os
import runpy
import sys
from contextlib import nullcontext
from pathlib import Path

from meltygui import gui, gui_module, imgui, os_window, style
from meltygui.core.melty import Melty
from meltygui.core.runtime.app import embedded_imports

ROOT = Path(__file__).resolve().parents[1]
CASE = sys.argv[1]
FLOW = CASE == 'flow'
DIAGNOSTIC = 'counted' in sys.argv
EXPLICIT = 'explicit' in sys.argv
HOSTED = DIAGNOSTIC or 'hosted' in sys.argv
STOCK = os.getenv('A5_STOCK') == '1'
ROUTE = 'counted' if DIAGNOSTIC else 'guest' if HOSTED else 'explicit' if EXPLICIT else 'retained'
TITLE = ' / '.join(('Stock' if STOCK else 'A5', CASE, ROUTE))
LOG = []
SOURCE = (ROOT.parent / 'cleanslate/style_flow_demo.py' if FLOW else
          next((ROOT / 'tests/gauntlet/screens').glob(CASE + '_*.py')))
SIZE = (420, 380) if FLOW else json.loads(SOURCE.with_suffix('.json').read_text())['size']
LOOP = '\n\nimport glfw\nwhile True:\n    glfw.wait_events()\n    imgui.new_frame()\n    draw()\n'


def load():
    spec = importlib.util.spec_from_file_location('sample_' + CASE, SOURCE)
    sample = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = sample
    with embedded_imports():
        spec.loader.exec_module(sample)
    return sample


screen = load()
if HOSTED:
    path = Path.cwd() / SOURCE.name
    path.write_text(SOURCE.read_text() + LOOP)
    guest = gui_module(path, background=False, live=False)


def font_handles():
    fonts = Melty.font_mgr
    resources = ROOT / 'meltygui/resources'
    return {'title': fonts.handle(fonts.file(resources / 'dejavu/DejaVuSans-Bold.ttf', 18)),
            'icon': fonts.handle(fonts.file(resources / 'fontawesome-webfont.ttf', 15, (0xf000, 0xf8ff, 0)))}


class Choice:
    mode = 'Plain'


def styles(mode):
    if mode == 'Margin':
        return style(margin=(0, 0, 12, 0)), nullcontext()
    if STOCK or mode in ('Plain', 'Child'):
        return nullcontext(), nullcontext()
    if mode == 'Wrap +12':
        return style(width=None, height=None), style(width=12)
    return style(width=1e8, height=None), style(width=-173 if mode == 'Narrow' else -12)


@gui
def direct(input_value: str):
    if CASE == '169':
        screen.FONT.update(font_handles())
    wrapper = nullcontext()
    if input_value == 'Child' and not STOCK:
        helper = screen.room_card if CASE == '169' else screen.inspector_pane
        wrapper = style(inside={helper: style(width=1e8, height=None)})
    with wrapper:
        screen.draw()


@gui
def parent(input_value: str):
    outer, inner = styles(input_value)
    with outer, inner:
        if FLOW:
            screen.app.__gui_definition__[0]()
        elif HOSTED:
            if CASE == '169':
                guest(name='screen', width=SIZE[0], height=SIZE[1], FONT=font_handles())
            else:
                guest(name='screen', width=SIZE[0], height=SIZE[1])
        else:
            w, h = SIZE
            if EXPLICIT and input_value in ('Narrow', 'Fill -12'):
                w, h = w - (173 if input_value == 'Narrow' else 12), None
            direct(input_value, name='screen', width=w, height=h)


def write():
    Path('observed.json').write_text(json.dumps(LOG, indent=1))


atexit.register(write)


@os_window(name=TITLE, width=max(640, SIZE[0]+48), height=SIZE[1]+176, use_cache=False, app_id='a5-transfer')
def transfer(cache=None):
    for index, mode in enumerate(('Plain', 'Margin', 'Fill -12', 'Narrow', 'Wrap +12', 'Child')):
        imgui.set_cursor_pos((12 + index*101, 42))
        if imgui.button(mode, 94, 32):
            Choice.mode = mode
    parent(Choice.mode, left=12, top=60, width=SIZE[0], height=SIZE[1])
    name = 'draw_card' if FLOW else 'view' if HOSTED else 'direct'
    live = {'mode': Choice.mode, 'clicks': screen.Look.clicks if FLOW else None}
    for node, (_, _, func) in cache.records.items():
        if func.__name__ != name:
            continue
        info = cache.graph.info(node)
        live.update(rect=info['rect'], runs=info.get('executions'))
        if HOSTED:
            module = cache.states[node].app
            live['error'] = module.error
        if CASE == '169':
            faces = module.namespace.get('FONT', {}) if HOSTED else screen.FONT
            live['faces'] = {key: value is not None for key, value in faces.items()}
            state = module.namespace['STATE'] if HOSTED else screen.STATE
            live['power'] = state['rooms'][0]['on']
    if not LOG or live != LOG[-1]:
        LOG.append(live)
    imgui.set_cursor_pos((12, SIZE[1]+108))
    imgui.text_unformatted(f"{TITLE}    {Choice.mode}    {live.get('rect')}")


if DIAGNOSTIC:
    from meltygui.core.runtime.app import run
    counted_children = runpy.run_path(str(ROOT / 'tests/gauntlet/readout.py'))['counted_children']
    with counted_children():
        run()
