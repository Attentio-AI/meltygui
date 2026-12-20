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
    'draw_bool': 'meltygui.view.common.value_view',
    'draw_button': 'meltygui.view.common.button_view',
    'draw_collection': 'meltygui.view.common.dict_view',
    'draw_color': 'meltygui.view.common.color_picker_view',
    'draw_color_picker': 'meltygui.view.common.color_picker_view',
    'draw_context_menu': 'meltygui.view.common.context_menu_view',
    'draw_documents': 'meltygui.view.common.documents_view',
    'draw_dropdown': 'meltygui.view.common.choice_view',
    'draw_editor': 'meltygui.view.common.editor_view',
    'draw_enum': 'meltygui.view.common.enum_view',
    'draw_finder': 'meltygui.view.common.finder_view',
    'draw_float': 'meltygui.view.common.value_view',
    'draw_function': 'meltygui.view.common.function_view',
    'draw_int': 'meltygui.view.common.value_view',
    'draw_job': 'meltygui.view.common.job_view',
    'draw_list': 'meltygui.view.common.list_view',
    'draw_log': 'meltygui.view.common.log_view',
    'draw_none': 'meltygui.view.common.value_view',
    'draw_pager': 'meltygui.view.common.pager_view',
    'draw_progress': 'meltygui.view.common.progress_view',
    'draw_queue': 'meltygui.view.common.queue_view',
    'draw_search_box': 'meltygui.view.common.search_box_view',
    'draw_stepper': 'meltygui.view.common.stepper_view',
    'draw_str': 'meltygui.view.common.value_view',
    'draw_switcher': 'meltygui.view.common.switcher_view',
    'draw_tab': 'meltygui.view.common.tabs_view',
    'draw_tabs': 'meltygui.view.common.tabs_view',
    'draw_text': 'meltygui.view.common.text_view',
    'draw_texture': 'meltygui.view.common.texture_view',
    'draw_tiles': 'meltygui.view.common.tiles_view',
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
