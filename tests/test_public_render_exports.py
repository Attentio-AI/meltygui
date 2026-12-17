"""Public discovery should be cheap even before the first window opens."""
import subprocess
import sys


def test_submodule_lookup_during_import(monkeypatch):
    import types
    import meltygui
    module = types.ModuleType('meltygui.pending_import')
    monkeypatch.setitem(sys.modules, module.__name__, module)
    assert meltygui.pending_import is module


def test_public_lookup_is_lazy_and_preserves_function_identity():
    result = subprocess.run([sys.executable, '-c', '''
import sys
import meltygui
from meltygui import rust
assert 'render_func' not in dir(meltygui)
assert 'gui' in meltygui.__all__
assert 'draw_bool' in dir(rust)
assert 'meltygui.view.common.value_view' not in sys.modules
from meltygui.rust import draw_bool
from meltygui.view.common.value_view import draw_bool as original
assert draw_bool is original is rust.draw_bool
assert not hasattr(rust, 'this_view_does_not_exist')
'''], capture_output=True, text=True, close_fds=False)
    assert result.returncode == 0, result.stdout + result.stderr
