"""A2 trial callers. Unmodified screen modules in a retained view."""
import importlib.util
from pathlib import Path

from meltygui import gui, style
from meltygui.core.melty import Melty

ROOT = Path(__file__).resolve().parents[2]
FACES = ['DejaVu Sans', 'JetBrains Mono', 'DejaVu Serif', 'Inter']


def load(number):
    path = next((ROOT / 'tests/gauntlet/screens').glob(f'{number}_*.py'))
    spec = importlib.util.spec_from_file_location(f'case_{number}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def equip(module):
    manager = Melty.font_mgr
    for key, (face, points, *_) in getattr(module, 'FONTS', {}).items():
        file = {'sans-bold': 'dejavu/DejaVuSans-Bold.ttf', 'icons': 'fontawesome-webfont.ttf'}.get(face)
        if file:
            ranges = (0xf000, 0xf8ff, 0) if face == 'icons' else None
            identifier = manager.file(ROOT/'meltygui/resources'/file, points, ranges)
            module.FONT[key] = manager.handle(identifier)


def stops(k):
    return [18 * (k**i - 1) for i in range(4)]


@gui
def screen(input_value: object):
    input_value()


def submit(draw, size, offsets, face, **position):
    if offsets is None:
        return screen(draw, width=size[0], height=size[1], **position)
    with style(font_size=offsets, font=[face] * 4):
        return screen(draw, width=size[0], height=size[1], **position)
