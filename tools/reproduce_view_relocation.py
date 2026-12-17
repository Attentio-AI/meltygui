"""A view and its state class move to another module: the live identities survive the hotswap.

    .venv/bin/python tools/reproduce_view_relocation.py

The original module is swapped to a text that only re-exports the two definitions from the
destination (`code/hotswap.py`, the route the MCP `hotswap` tool takes). Afterwards both modules hold
the first class and the first `@gui` wrapper, and an instance made before the move keeps its value.
"""
import sys
import tempfile
import types
from pathlib import Path

from meltygui.code.hotswap import _recompile_module, stamp_module_baseline

source = '''from meltygui import gui
class FeatureState:
    def __init__(self):
        self.value = "initial"
@gui
def draw_relocation_probe(input_value: str, state: FeatureState):
    return False, input_value
'''

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        modules = []
        for name in ('relocation_original', 'relocation_destination'):
            path = Path(directory) / (name + '.py')
            path.write_text(source)
            module = types.ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            exec(compile(source, str(path), 'exec'), module.__dict__)
            modules.append(module)
        original, destination = modules
        state_type = original.FeatureState
        state = state_type()
        state.value = 'live value'
        view = original.draw_relocation_probe
        stamp_module_baseline(original, source)
        relocated = 'from relocation_destination import FeatureState, draw_relocation_probe\n'
        error = _recompile_module(original, relocated, original.__file__)
        assert error is None, error
        print('Original state class preserved:', original.FeatureState is state_type)
        print('Destination state class is the live class:', destination.FeatureState is state_type)
        print('Original view preserved:', original.draw_relocation_probe is view)
        print('Destination view is the live view:', destination.draw_relocation_probe is view)
        print('Existing instance value:', state.value)
        assert destination.FeatureState is state_type, 'Destination export is a second class identity'
        assert destination.draw_relocation_probe is view, 'Destination export is a second view identity'
