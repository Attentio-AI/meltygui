"""MeltyGUI, immediate-mode apps with live code editing and HDR rendering.

Declare the root with @os_window and import views from meltygui.rust.
Heavy rendering imports overlap window creation in core/runtime/app.py.
"""
import os
import sys

# Wayland windows use EGL with either backend. Select PyOpenGL's dispatch before
# importing renderer code, including extensions that use Melty eagerly.
if sys.platform.startswith('linux') and (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('WAYLAND_SOCKET')):
    os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')


from meltygui.core.runtime.app import boot
from meltygui.core.runtime.app import embedded_imports
from meltygui.core.runtime.app import glfw_window
from meltygui.core.runtime.app import run
from meltygui.core.runtime.app import pressed
from meltygui.core.runtime.app import content_size
from meltygui.core.runtime.app import mark
from meltygui.core.runtime.app import persisted
from meltygui.core.runtime.app import after_first_frame
from meltygui.core.runtime.app import checkpoint
from meltygui.core.runtime.app_save import save
from meltygui.core.rendering.gui_size import FILL
from meltygui.core.rendering.gui_size import WRAP
from meltygui.hdr_color import DYNAMIC_PERCEPTUAL
from meltygui.hdr_color import HDR
from meltygui.hdr_color import PERCEPTUAL
from meltygui.hdr_color import SRGB
from meltygui.hdr_color import SRGB_PLUS

# Public views have their own table in meltygui.rust.
_LAZY_EXPORTS = {
    'columns': ('meltygui.core.rendering.gui_layout_prototype', 'columns'),
    'rows': ('meltygui.core.rendering.gui_layout_prototype', 'rows'),
    'tabs': ('meltygui.view.common.tabs_view', 'tabs'),
    'Source': ('meltygui.model.source_model', 'Source'),
    'Hub': ('meltygui.model.hub_model', 'Hub'),
    'Expression': ('meltygui.model.source_expression_model', 'Expression'),
    'derivatives': ('meltygui.model.derivatives_model', 'derivatives'),
    'Adam': ('meltygui.model.source_expression_model', 'Adam'),
    'LiveDict': ('meltygui.model.live_dict_model', 'LiveDict'),
    'gui': ('meltygui.core.rendering.gui_prototype', 'gui'),
    'on_error': ('meltygui.view.common.error_view', 'on_error'),
    'inspect_gui': ('meltygui.view.common.inspect_view', 'inspect_gui'),
    'Failure': ('meltygui.model.error_model', 'Failure'),
    'Frame': ('meltygui.model.error_model', 'Frame'),
    'os_window': ('meltygui.core.rendering.gui_prototype', 'os_window'),
    'context_menu': ('meltygui.core.input.context_menu', 'context_menu'),
    'style': ('meltygui.core.styling.relative_style', 'style'),
    'inspect_layout': ('meltygui.core.styling.layout_inspector', 'inspect_layout'),
    'effect': ('meltygui.core.styling.effect', 'effect'),
    'gui_module': ('meltygui.core.rendering.gui_module', 'gui_module'),
}


def __getattr__(name):
    # A submodule can be in sys.modules before importlib binds it on its parent.
    module = sys.modules.get(f'{__name__}.{name}')
    if module is not None:
        return module
    if name == 'imgui':
        import meltygui_imgui
        return meltygui_imgui
    if name == 'toggles':
        from meltygui.core.runtime.toggles import Toggles
        return Toggles
    if name == 'window_api':
        import meltygui.core.windowing.window_api as window_api
        return window_api
    import importlib
    from meltygui.core.runtime.app import _wait_imports
    spec = _LAZY_EXPORTS.get(name)
    if spec is None and not name.startswith('_'):
        # A submodule or subpackage: `meltygui.rust`, `meltygui.view`. The IDE's list is __init__.pyi (stubs.py).
        path = f'{__name__}.{name}'
        try:
            return importlib.import_module(path)
        except ModuleNotFoundError as error:
            if error.name != path:
                raise
    if spec is None:
        raise AttributeError(name)
    _wait_imports()
    value = getattr(importlib.import_module(spec[0]), spec[1])
    globals()[name] = value
    return value


__all__ = [
    *_LAZY_EXPORTS,
    'boot', 'embedded_imports', 'glfw_window', 'run', 'pressed',
    'content_size', 'mark', 'persisted', 'save', 'after_first_frame', 'checkpoint',
    'toggles', 'window_api', 'imgui', 'rust', 'effects', 'FILL', 'WRAP', 'DYNAMIC_PERCEPTUAL', 'HDR', 'PERCEPTUAL', 'SRGB', 'SRGB_PLUS',
]


def __dir__():
    return sorted(set(globals()) | set(__all__))
