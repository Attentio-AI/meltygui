"""Links as a style: relationships between things already on screen.

    .venv/bin/python examples/links_style.py

Four scenes of ordinary views, and one `with style(link=...)` around the scene.
Pick the scene on the left of the bar and what the style says on the right:

    no style    nothing is passed: a part under the pointer is joined to the other places that show it
    same        style(link=links.same): the same, and a view that tells nothing of its parts is joined whole
    always      style(link=links.same(show='always')): every part in sight is joined
    compare     style(link=links.diff): views of different things are compared
    off         style(link=False): nothing here is joined

Source      draw_editor(source) beside draw_any(source). Hover a literal or a control, drag a number,
            close a branch, fold a function, scroll either side.
Diff        two draw_editor views on two files. Scroll one side, type in either, drag the divider.
Values      plain dicts in draw_any: the same dict twice, and a changed copy.
Own view    a view of this file's own beside draw_any of the same dict. `meters` tells where its
            bars are in a few lines (`links.Places`); `summary` tells nothing and is joined whole.

Without any code: a middle click on a thing follows its link (an end that is out of sight is
brought into sight, else the link is pinned; again lets it go), a middle drag from one view to
another joins the two views (again: parts them).
The files edited are disposable copies in a temp folder. The bar's choices are kept in
.essential/links/desk.pkl.
"""
import shutil
import tempfile
from pathlib import Path

from meltygui import Source, columns, gui, imgui, links, os_window, rows, save, style
from meltygui.rust import draw_any, draw_editor, draw_tabs

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / '.essential' / 'links'
LAB.mkdir(parents=True, exist_ok=True)

# --- the things shown: disposable files and plain values ---
sample = Path(__file__).with_name('gui_editor_sample.py')
folder = Path(tempfile.mkdtemp(prefix='melty-links-'))
shutil.copyfile(sample, folder / 'sample.py')
shutil.copyfile(sample, folder / 'before.py')
text = sample.read_text()
text = text.replace('SCALE = 1.5', 'SCALE = 2.0').replace('amount=0.25', 'amount=0.5')
text = text.replace("    name: str = 'sunset'\n", "    name: str = 'sunset'\n    gamma: float = 2.2\n")
text = text.replace('def area(radius):\n    return math.pi * radius ** 2\n\n\n', '')
text = text.replace('def join(parts', 'def lerp(low, high, amount):\n    """Added on the right."""\n'
                    '    return low + (high - low) * amount\n\n\ndef join(parts')
text = text.replace('area(row + column)', '(row + column)')
(folder / 'after.py').write_text(text)
source, before, after = Source(folder / 'sample.py'), Source(folder / 'before.py'), Source(folder / 'after.py')

camera = {'Exposure': 0.5, 'Aperture': 2.8, 'Tracking': True, 'Shutter': 120,
          'Lens': {'Focal': 35, 'Stabilized': False, 'Maker': 'Zeiss'}, 'Tags': ['wide', 'night']}
draft = {'Exposure': 0.8, 'Aperture': 2.8, 'Shutter': 120,
         'Lens': {'Focal': 50, 'Stabilized': False, 'Coating': 'multi'}, 'Tags': ['wide', 'dusk'], 'ISO': 400}

MODES = {'no style': None, 'same': links.same, 'always': links.same(show='always'), 'compare': links.diff,
         'off': links.none}
BAR, TEXT, DIM = (0.20, 0.42, 0.72), (0.90, 0.93, 0.97), (0.55, 0.60, 0.68)
LINE = 30.          # height of one bar of `meters`


@save(LAB / 'desk.pkl')
class Desk:
    scene = 'Source'
    modes = {'Source': 'no style', 'Diff': 'compare', 'Values': 'compare', 'Own view': 'same'}
    splits = {}


def numbers(value):
    return [(key, item) for key, item in value.items() if isinstance(item, (int, float)) and not isinstance(item, bool)]


@gui(listen=())
def meters(input_value: dict, width=0., height=0., cache=None):
    """A view of the app's own: the numbers of a dict as bars. The last statement is all it adds
    to be joined bar by bar: where the bar of a key is, and which key is at a point."""
    draw_list = imgui.get_window_draw_list()
    bars = numbers(input_value)
    peak = max([abs(item) for _, item in bars] or [1.]) or 1.
    for at, (key, item) in enumerate(bars):
        y = 8. + at * LINE
        draw_list.add_rect_filled(8., y, 8. + (width - 16.) * abs(item) / peak, y + LINE - 6., BAR, 4.)
        draw_list.add_text(16., y + 4., TEXT, f'{key}  {item}')
    keys = [key for key, _ in bars]
    cache.links.put(cache.current, links.Places(
        input_value,
        where=lambda path: (8., 8. + keys.index(path[0]) * LINE, width - 8., 2. + (keys.index(path[0]) + 1) * LINE, True)
        if len(path) == 1 and path[0] in keys else None,
        at=lambda x, y: (keys[int((y - 8.) // LINE)],) if 8. <= y < 8. + len(keys) * LINE else None))


@gui(listen=())
def summary(input_value: dict, width=0., height=0.):
    """A view that tells nothing of its parts: it is joined whole to the other views of its dict."""
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(8., 8., width - 8., height - 8., (0.07, 0.09, 0.12), 6.)
    draw_list.add_text(20., 18., TEXT, f'{len(input_value)} settings')
    draw_list.add_text(20., 42., DIM, ', '.join(map(str, input_value))[:int(max(width - 40., 0.) // 7)])


def panes(names, draw):
    """The scene's panes side by side, their sizes kept by scene."""
    key = Desk.scene
    with columns(names, key=key, sizes=Desk.splits.get(key) or None) as cells:
        for name in names:
            with cells.cell(name):
                draw(name)
        sizes = cells.sizes()
        if Desk.splits.get(key) != sizes:
            Desk.splits = {**Desk.splits, key: sizes}


def scene_source():
    panes(('code', 'properties'), lambda name: draw_editor(source) if name == 'code' else draw_any(source))


def scene_diff():
    panes(('before', 'after'), lambda name: draw_editor(before if name == 'before' else after, name=name))


def scene_values():
    values = {'camera': camera, 'camera again': camera, 'draft': draft}
    panes(tuple(values), lambda name: draw_any(values[name], name=name, expand=2))


def scene_own():
    def draw(name):
        if name == 'meters':
            meters(camera)
        elif name == 'summary':
            summary(camera)
        else:
            draw_any(camera, name='camera', expand=2)
    panes(('meters', 'camera', 'summary'), draw)


SCENES = {'Source': scene_source, 'Diff': scene_diff, 'Values': scene_values, 'Own view': scene_own}
SCENE_TABS, MODE_TABS = tuple(SCENES), tuple(MODES)      # one object each: a new tuple every run would run the tabs again


@os_window(name='Links as a style', app_id='meltygui-links-style', width=1500, height=900)
def app():
    with rows(('bar', 'scene'), fixed=(40, None), padding=0) as frame:
        with frame.cell('bar'):
            with columns(('scenes', 'modes', 'room'), key='bar', fixed=(400, 480, None)) as bar:
                with bar.cell('scenes'):
                    _, Desk.scene = draw_tabs(Desk.scene, options=SCENE_TABS, name='scene')
                with bar.cell('modes'):
                    picked, mode = draw_tabs(Desk.modes[Desk.scene], options=MODE_TABS, name='mode')
                    if picked:
                        Desk.modes = {**Desk.modes, Desk.scene: mode}
        with frame.cell('scene'):
            look = MODES[Desk.modes[Desk.scene]]
            if look is None:
                SCENES[Desk.scene]()
            else:
                with style(link=look):
                    SCENES[Desk.scene]()
