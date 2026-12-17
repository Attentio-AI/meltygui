"""A temporarily missing saved class must recover after a placeholder was saved."""
import sys
from types import ModuleType

from meltygui.core.conversion.load_save_v2 import dumps, loads
from meltygui.core.conversion.missing_saved_class import missing_saved_class


def test_saved_missing_class_still_restores_instances(monkeypatch):
    module = ModuleType('recovered_tile_model')
    monkeypatch.setitem(sys.modules, module.__name__, module)
    placeholder = missing_saved_class('recovered_tile_model.Model')
    value = placeholder()
    value.content = 'preserved'
    saved = dumps(value)
    exec('from meltygui.core.conversion.dict_conversion import DictConversion\nclass Model(DictConversion):\n    pass\n', module.__dict__)
    restored = loads(saved)
    assert isinstance(restored, module.Model)
    assert restored.content == 'preserved'
