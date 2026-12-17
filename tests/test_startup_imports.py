"""Keep GL and the old editing stack out of the initial @gui import graph.
"""
import subprocess
import sys

RENDER_LIBRARIES = ('numpy', 'OpenGL.GL', 'PIL', 'pygments')
CODE_STACK = ('libcst', 'meltygui.code.libcst_conversion', 'meltygui.code.chain_converters',
              'meltygui.code.new_codecs', 'meltygui.code.new_converters', 'meltygui.editor.text_editor',
              'meltygui.view.code_view')
# The GL side of the runtime: imported by the boot thread, never by a view.
GL_MODULES = ('meltygui.core.cache.tile_cache', 'meltygui.core.windowing.surface',
              'meltygui.core.graphics.gl_state', 'meltygui.model.texture_model')


def imported_after(*statements):
    """The modules a fresh interpreter has loaded after running `statements`."""
    code = '\n'.join(statements) + '\nimport sys\nprint("\\n".join(sorted(sys.modules)))'
    result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True)
    return set(result.stdout.split())


def test_implicit_app_loop_preserves_debugger_monitoring():
    result = subprocess.run([sys.executable, '-c', '''
import sys
from meltygui.core.runtime import app
hits = []
def render():
    value = 1
    return value
app.run = render
sys.monitoring.use_tool_id(5, 'test-app-breakpoints')
sys.monitoring.register_callback(5, sys.monitoring.events.LINE,
                                lambda code, line: hits.append(line))
sys.monitoring.set_local_events(5, render.__code__, sys.monitoring.events.LINE)
try:
    exec("from meltygui.core.runtime.app import _hook_main_return\\n_hook_main_return()\\n",
         {'__name__': '__main__'})
    assert len(hits) == 2, hits
    assert sys.gettrace() is None
finally:
    sys.monitoring.free_tool_id(5)
'''], capture_output=True, text=True, close_fds=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_package_and_render_graph_stay_light():
    loaded = imported_after('from meltygui import gui, os_window, save',
                            'from meltygui.rust import draw_any, draw_button, draw_str')
    assert not loaded & set(RENDER_LIBRARIES), loaded & set(RENDER_LIBRARIES)
    assert not loaded & set(CODE_STACK), loaded & set(CODE_STACK)
    assert not loaded & set(GL_MODULES), loaded & set(GL_MODULES)


def test_import_thread_covers_the_first_frame():
    loaded = imported_after('from meltygui.core.runtime import app',
                            'app._run_imports()',
                            'assert app._state["import_error"] is None, app._state["import_error"]')
    assert {'OpenGL.GL', 'meltygui.core.windowing.surface'} <= loaded
    assert not loaded & set(CODE_STACK)
    assert 'meltygui.core.core_render' not in loaded
