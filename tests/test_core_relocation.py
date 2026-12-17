"""Core moves preserve saved state and editable source addresses."""
import importlib
import io
from pathlib import Path


def test_saved_core_classes_keep_identity():
    from meltygui.core.conversion.dict_conversion import DictConversion
    from meltygui.core.conversion.load_save_v2 import LSDUnpickler
    from meltygui.core.module_names import canonical_name

    for old, name, expected in (
        ('meltygui.state.dict_conversion', 'DictConversion', DictConversion),
    ):
        saved = f'c{old}\n{name}\n.'.encode()
        assert LSDUnpickler(io.BytesIO(saved)).load() is expected
        assert canonical_name(old + '.' + name) == expected.__module__ + '.' + name


def test_source_editing_follows_core_definitions():
    import inspect
    from meltygui.code import locate
    from meltygui.core.melty import Melty
    from meltygui.core.windowing.surface import Surface

    for value in (Melty, Surface):
        module = importlib.import_module(value.__module__)
        path = Path(inspect.getsourcefile(value))
        assert path == Path(module.__file__)
        assert 'core' in path.parent.parts
        assert locate.module_for_file(path) is module
        assert f'class {value.__name__}' in path.read_text()


def test_source_navigation_resolves_only_current_import_paths(tmp_path):
    import os
    import meltygui
    from meltygui.model.roster_model import Roster

    root = Path(meltygui.__file__).resolve().parents[1]
    folder = Path(os.path.realpath(tmp_path))
    probe = folder / 'probe.py'
    probe.write_text('from meltygui.debug.mode import Mode\n'
                     'from meltygui.rendering.core_render import render_func\n'
                     'from meltygui.views.columns import ColumnLayout\n'
                     'from meltygui.core.melty import Melty\n'
                     'from meltygui.core.windowing.surface import Surface\n'
                     'from meltygui.core.rendering.gui_window_prototype import draw_gui_surface\n')
    roster = Roster(folder, paths=[str(probe)], roots=[str(folder), str(root)])
    try:
        roster.settle()
        for old in ('Mode', 'render_func', 'ColumnLayout'):
            assert roster.resolve(str(probe), old, guess=False) is None, old
        for name, module in (('Melty', 'meltygui.core.melty'), ('Surface', 'meltygui.core.windowing.surface'),
                             ('draw_gui_surface', 'meltygui.core.rendering.gui_window_prototype')):
            found = roster.resolve(str(probe), name, guess=False)
            assert found is not None and found[:2] == (str(root / (module.replace('.', '/') + '.py')), name), found
    finally:
        roster.close()
