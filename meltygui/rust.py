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
    'draw_any_nested': 'meltygui.view.common.any_nested_view',
    'is_default_for': 'meltygui.core.rendering.gui_any',
    'Shaped': 'meltygui.core.rendering.shaped',
    'Keyed': 'meltygui.core.rendering.keyed',
    'keyed_as': 'meltygui.core.rendering.keyed',
    'derivatives': 'meltygui.model.derivatives_model',
}

# stubs.py writes the lines down to `# end`
VIEWS = {
    'draw_bool': 'meltygui.view.common.value_view',
    'draw_button': 'meltygui.view.common.button_view',
    'draw_chat': 'meltygui.view.common.chat_view',
    'draw_class': 'meltygui.view.common.class_view',
    'draw_collection': 'meltygui.view.common.dict_view',
    'draw_color': 'meltygui.view.common.color_picker_view',
    'draw_color_picker': 'meltygui.view.common.color_picker_view',
    'draw_context_menu': 'meltygui.view.common.context_menu_view',
    'draw_diff': 'meltygui.view.common.diff_view',
    'draw_dropdown': 'meltygui.view.common.choice_view',
    'draw_editor': 'meltygui.view.common.editor_view',
    'draw_enum': 'meltygui.view.common.enum_view',
    'draw_error': 'meltygui.view.common.error_view',
    'draw_file_browser': 'meltygui.view.common.file_browser_view',
    'draw_float': 'meltygui.view.common.value_view',
    'draw_frame': 'meltygui.view.common.frame_view',
    'draw_function': 'meltygui.view.common.function_view',
    'draw_function_locals': 'meltygui.view.common.function_locals_view',
    'draw_history': 'meltygui.view.common.history_view',
    'draw_inspect': 'meltygui.view.common.inspect_view',
    'draw_int': 'meltygui.view.common.value_view',
    'draw_none': 'meltygui.view.common.value_view',
    'draw_str': 'meltygui.view.common.value_view',
    'draw_tab': 'meltygui.view.common.tabs_view',
    'draw_tabs': 'meltygui.view.common.tabs_view',
    'draw_texture': 'meltygui.view.common.texture_view',
    'draw_tiles': 'meltygui.view.common.tiles_view',
    'draw_value': 'meltygui.view.common.value_view',
    'style_editor': 'meltygui.view.common.style_editor_view',
}
# end

EXPORTS = CORE | VIEWS

# [tint=(0.82, 0.273, 0.336, 1.0)]
def __getattr__(name):
    module = EXPORTS.get(name)
    if module is None:
        raise AttributeError(f'meltygui.rust has no {name!r}')
    value = globals()[name] = getattr(importlib.import_module(module), name)
    return value


def __dir__():
    return sorted(EXPORTS)
