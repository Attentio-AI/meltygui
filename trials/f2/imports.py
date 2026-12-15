"""What this slot loads, asked from outside the repository: `cd /tmp && <python> <this file>`."""
import sys
import meltygui
import meltygui_imgui.core
import melty_meta
from meltygui.core.rendering import _gui_native
from meltygui.model import _source_native

print('python      ', sys.executable)
print('meltygui    ', meltygui.__file__)
print('binding     ', meltygui_imgui.core.__file__)
print('_gui_native ', _gui_native.__file__)
print('_source_nat ', _source_native.__file__)
print('melty_meta  ', melty_meta.__file__)
print('fit hook    ', hasattr(meltygui_imgui.core, 'style_fit'))
