"""Session saves do not import PyTorch just to classify ordinary values."""
import builtins
import sys
from types import ModuleType, SimpleNamespace

from meltygui.core.conversion import load_save_v2
from meltygui.core.runtime.app_session import AppSession


def test_save_without_torch_and_detect_it_when_loaded_later(monkeypatch):
    monkeypatch.delitem(sys.modules, 'torch', raising=False)
    monkeypatch.setattr(load_save_v2._torch_types, '_cache', False, raising=False)
    original_import = builtins.__import__
    attempted = []

    def track_import(name, *args, **kwargs):
        if name == 'torch':
            attempted.append(name)
            raise ImportError('torch is not loaded')
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', track_import)
    session = AppSession()
    assert load_save_v2._torch_types() is None
    assert isinstance(load_save_v2.loads(load_save_v2.dumps(session), run_on_load=False), AppSession)
    assert attempted == []

    class Tensor:
        pass

    class Module:
        pass

    class Model(Module):
        pass

    torch = ModuleType('torch')
    torch.Tensor = Tensor
    torch.nn = SimpleNamespace(Module=Module)
    monkeypatch.setitem(sys.modules, 'torch', torch)
    assert load_save_v2._torch_types() == (Tensor, Module)
    assert load_save_v2._is_external(Model())
