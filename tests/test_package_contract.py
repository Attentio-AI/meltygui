"""Contracts for the independently installable public package."""
import io
from pathlib import Path
import meltygui
from meltygui.core.conversion.load_save_v2 import LSDUnpickler
from meltygui.core.module_names import canonical_name
from meltygui.core.runtime.app_session import AppSession


def test_public_legacy_class_reference():
    assert LSDUnpickler(io.BytesIO(b'csrc.lsd.gl_gui.app_session\nAppSession\n.')).load() is AppSession
    assert canonical_name('numpy.ndarray') == 'numpy.ndarray'


def test_packaged_runtime_assets():
    root = Path(meltygui.__file__).parent
    for path in ('png_unfilter.c', 'resources/dejavu/DejaVuSans.ttf',
                 'resources/dejavu/LICENSE.txt', 'resources/JetBrainsMono-Regular.ttf',
                 'resources/fontawesome-webfont.ttf',
                 'core/module_map.json',
                 'core/windowing/backends/protocols/xdg-shell.xml',
                 'core/windowing/backends/protocols/xdg-decoration-unstable-v1.xml',
                 'core/windowing/backends/PYIMGUI_LICENSE'):
        assert (root / path).is_file(), path

    from meltygui.core.runtime.paths import PACKAGE_ROOT
    from meltygui.core.styling.fonts import _DEJAVU_SANS
    assert PACKAGE_ROOT == root
    assert Path(_DEJAVU_SANS).is_file()


def test_native_namespace():
    from meltygui.core.rendering import _gui_native
    from meltygui.model import _source_native

    assert meltygui.imgui.__name__ == 'meltygui_imgui'
    for module in (_gui_native, _source_native):
        assert Path(module.__file__).resolve().is_relative_to(Path(meltygui.__file__).resolve().parent)


def test_moved_core_classes_restore_from_saved_names():
    from meltygui.core.conversion.dict_conversion import DictConversion

    for module, name, expected in (
        ('meltygui.core.dict_conversion', 'DictConversion', DictConversion),
        ('lsd.gl_gui.model.dict_conversion', 'DictConversion', DictConversion),
    ):
        saved_global = f'c{module}\n{name}\n.'.encode()
        assert LSDUnpickler(io.BytesIO(saved_global)).load() is expected
    historical = b'csrc.lsd.gl_gui.model.dict_conversion\nDictConversion\n.'
    assert LSDUnpickler(io.BytesIO(historical)).load() is DictConversion
