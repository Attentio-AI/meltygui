"""Which bodies run twice in a frame when `Solo` is picked: stock against this worktree, without and with a registered view."""
import importlib.util, sys, tempfile
from collections import Counter
from pathlib import Path
tests, registered = sys.argv[1], sys.argv[2] == 'registered'
sys.path.insert(0, tests)
APP = '''from meltygui import context_menu, gui, imgui
from meltygui.rust import draw_any, draw_button
RUNS = []
class Playback:
    solo = ""
class Mix:
    gain = 36.0
def solo(input_value):
    Playback.solo = input_value
@gui(width=None, height=None)
def draw_inputs(input_value: dict):
    RUNS.append('draw_inputs')
    return draw_any(input_value, expand=1, width=None, height=None)
@context_menu({"Solo": solo})
@gui(height=50)
def channel(input_value: str, level: float = 0.0, width=0.0):
    RUNS.append('channel ' + input_value)
    return False, input_value
@context_menu({"Listen to all": lambda: None})
@gui(height=None)
def channels(input_value: str):
    RUNS.append('channels')
    channel("Keys", level=Mix.gain)
    channel("Lead", level=Mix.gain * 1.5)
    return False, input_value
@gui(width=520, height=380)
def mixer(input_value=None):
    RUNS.append('mixer')
    channels("Channels")
    imgui.text(Playback.solo or "All")
'''
path = Path(tempfile.mkdtemp()) / 'solo_app.py'
path.write_text(APP)
spec = importlib.util.spec_from_file_location('solo_app', path)
app = sys.modules['solo_app'] = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)
from editor_host import Host
from meltygui.core.input import context_menu as menus
from meltygui.view.common.context_menu_view import draw_context_menu
import meltygui
print('package', meltygui.__file__)
if registered:
    menus.INSPECT = app.draw_inputs; menus.WATCH = True
box = []
def root():
    app.mixer()
    if box and box[0].cache.imgui_input.menu is not None:
        menus.show(box[0].cache, 0)
host = Host(root); box.append(host); host.frame(); cache = host.cache
doubles = []
def frame(*a, **k):
    app.RUNS.clear(); host.frame(*a, **k)
    twice = {name: n for name, n in Counter(app.RUNS).items() if n > 1}
    if twice: doubles.append(twice)
body = app.channel.__gui_definition__[0]
lead = [n for n, r in cache.records.items() if r[2] is body][1]
x, y = cache.position(lead); at = (x + 30, y + 20)
frame(at); host.io.mouse_down[1] = True; frame(at); host.io.mouse_down[1] = False; frame(at); frame(at); frame(at)
print('doubles while opening', doubles); doubles.clear()
menu = [n for n, r in cache.records.items() if r[2] is draw_context_menu.__gui_definition__[0]][0]
mx, my = cache.position(menu); high = cache.graph.rect(menu)[3]
opened = cache.imgui_input.menu
from meltygui.view.common.context_menu_view import rows, GAP
found, below = rows(opened.sections)
pick = (mx + 10, my + high - below + 5)
frame(pick); frame(pick, True); frame(pick, False); frame(pick); frame(pick)
print('solo', app.Playback.solo, 'doubles while picking', doubles)
host.close()
