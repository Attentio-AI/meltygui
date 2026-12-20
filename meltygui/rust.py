"""`meltygui.rust`: the public names of the `@gui` draw functions.

    from meltygui.rust import draw_any, is_default_for, Shaped

    changed, settings = draw_any(settings, name='settings', width=420, height=600)

Each name is loaded from the module that owns it when it is first asked for, so importing this
module loads nothing. A module-level `@gui` function named `draw_<thing>` is published by running
`stubs.py` (repository root), which rewrites `VIEWS` and the stub the IDE completes from, rust.pyi.
What is not a view goes in `CORE` by hand.
"""
import importlib

# name -> the module that defines it
CORE = {
    'draw_any': 'meltygui.core.rendering.gui_any',
    'is_default_for': 'meltygui.core.rendering.gui_any',
    'Shaped': 'meltygui.core.rendering.shaped',
    'Keyed': 'meltygui.core.rendering.keyed',
    'keyed_as': 'meltygui.core.rendering.keyed',
}

# stubs.py writes the lines down to `# end`
VIEWS = {
    'draw_axis': 'meltygui.view.common.axis_view',
    'draw_bool': 'meltygui.view.common.value_view',
    'draw_brush': 'meltygui.view.common.brush_view',
    'draw_button': 'meltygui.view.common.button_view',
    'draw_check': 'meltygui.view.common.checklist_view',
    'draw_check_end': 'meltygui.view.common.checklist_view',
    'draw_checklist': 'meltygui.view.common.checklist_view',
    'draw_chip': 'meltygui.view.common.chips_view',
    'draw_chips': 'meltygui.view.common.chips_view',
    'draw_collection': 'meltygui.view.common.dict_view',
    'draw_color': 'meltygui.view.common.color_picker_view',
    'draw_color_picker': 'meltygui.view.common.color_picker_view',
    'draw_context_menu': 'meltygui.view.common.context_menu_view',
    'draw_dropdown': 'meltygui.view.common.choice_view',
    'draw_editor': 'meltygui.view.common.editor_view',
    'draw_enum': 'meltygui.view.common.enum_view',
    'draw_float': 'meltygui.view.common.value_view',
    'draw_function': 'meltygui.view.common.function_view',
    'draw_int': 'meltygui.view.common.value_view',
    'draw_lines': 'meltygui.view.common.lines_view',
    'draw_marks': 'meltygui.view.common.marks_view',
    'draw_none': 'meltygui.view.common.value_view',
    'draw_range': 'meltygui.view.common.range_view',
    'draw_readout': 'meltygui.view.common.readout_view',
    'draw_run_picker': 'meltygui.view.common.run_picker_view',
    'draw_str': 'meltygui.view.common.value_view',
    'draw_tab': 'meltygui.view.common.tabs_view',
    'draw_tabs': 'meltygui.view.common.tabs_view',
    'draw_texture': 'meltygui.view.common.texture_view',
    'draw_tiles': 'meltygui.view.common.tiles_view',
    'draw_trace': 'meltygui.view.common.trace_view',
    'draw_value': 'meltygui.view.common.value_view',
    'style_editor': 'meltygui.view.common.style_editor_view',
}
# end

EXPORTS = CORE | VIEWS


def __getattr__(name):
    module = EXPORTS.get(name)
    if module is None:
        raise AttributeError(f'meltygui.rust has no {name!r}')
    value = globals()[name] = getattr(importlib.import_module(module), name)
    return value


def __dir__():
    return sorted(EXPORTS)
