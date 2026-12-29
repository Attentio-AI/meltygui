# Where to look

## Code map

Paths in the table are relative to `meltygui/` unless they start with
`native/`. See the [core directory map](../meltygui/core/README.md) for
the frame sequence and [Contributing](../CONTRIBUTING.md) for ownership.

| To work on | Start in |
|---|---|
| A view | `view/common/<thing>_view.py`, then run `stubs.py` |
| `@gui` and `@os_window` | `core/rendering/gui_prototype.py`, `core/rendering/retained_gui_prototype.py`, `native/gui_prototype/src/` |
| Views opened with `os_window=True` | `core/rendering/gui_child_window.py`, `core/rendering/gui_window_prototype.py`, `tests/test_gui_window_prototype.py` |
| Rows, columns and tiles | `core/rendering/gui_layout_prototype.py`, `core/layout/edge_constraints.py`, `view/common/tiles_view.py` |
| `@save` and saved sessions | `core/runtime/app_save.py`, `core/runtime/app_session.py`, `core/conversion/load_save_v2.py` |
| `Source` and `Source.tree` | `model/source_model.py`, `model/source_file_model.py`, `model/tree_model.py`, `native/source/src/` |
| The code editor | `view/common/editor_view.py`, `editor/editor.py`, `editor/keys.py`, `editor/suggest.py`, `model/editor_model.py` |
| Live editing and hotswap | `core/definition_hotswap.py`, `code/hotswap.py`, `core/automation/mcp_hotswap.py` |
| [Choose a value editor](GUI_VIEW_GUIDE.md#how-draw_any-picks-an-editor) | [`default_for`](../meltygui/core/rendering/gui_any.py), [`keyed_as`](../meltygui/core/rendering/keyed.py) |
| [Select or replace a call](GUI_PROTOTYPE.md#follow-a-style-rule) | [`Table.ending`](../meltygui/core/styling/style_table.py), [`Calls.call`, `Context.step`, `Asked.layer`](../meltygui/core/styling/relative_style.py) |
| [Relative styles](GUI_PROTOTYPE.md#from-radius-to-a-pixel) | `core/styling/relative_style.py`, `view/common/style_editor_view.py` |
| [Inspect writeback](SOURCE_BINDINGS.md#from-an-edit-to-its-owner) | `model/source_binding_model.py`, `model/source_expression_model.py`, `model/inspect_fill_model.py` |
| Common style effects | [`meltygui.effects`](../meltygui/effects.py), [effects guide](GUI_STYLING.md#effects) and [pixel tests](../tests/test_style_effect.py) |
| Colour and HDR | `hdr_color.py`, `view/common/color_picker_view.py`, `model/display_model.py`, `core/graphics/wayland_color.py` |
| Tensors and volumes | `core/graphics/tensor_core.py`, `core/graphics/cuda_march_core.py`, `model/tensor_model.py`, `model/cuda_texture_model.py` |
| Textures | `model/texture_model.py`, `view/common/texture_view.py`, `graphics/` |
| [Hub chats](HUB.md) | `model/hub_model.py`, `model/hub_live.py`, `model/hub_edits.py`, `view/common/chat_view.py` |
| Input recording and agent access | `model/input_recording_model.py`, `core/automation/` |
| Windows and platforms | `core/windowing/`, `core/windowing/backends/`, `core/runtime/native_app.py`, `platforms/ios/` |

## Chat symptoms

Match the trigger and run the last column’s test, for example
`tests/run -q tests/test_tiles_view.py -k divider_released_while`.
[Trace a press](DEVELOPMENT.md#trace-a-press) for a missed click.
Use `Toggles.developer_mode = True` for the red double-render marker
or count body runs with diagnostics off.

| Symptom or request | Where to look and what to check | Focused test and `-k` fragment |
| --- | --- | --- |
| My number jumps when the field moves | [`ImGuiInput.deliver`](../meltygui/core/rendering/gui_imgui_input.py) subtracts local press x from current local x. [`number`](../meltygui/view/common/value_view.py) uses `total_dx`. | [Mixer reproducer](GUI_VIEW_GUIDE.md#when-the-field-moves-during-a-drag). Fixed field comparison in [test_gui_event.py](../tests/test_gui_event.py) `drag_has_its_delta` |
| A replacement loses state when removed | [`drawer`](../meltygui/core/styling/relative_style.py) binds the replacement to the original view identity. | [test_style_inside.py](../tests/test_style_inside.py) `state_of_a_thing_is_kept` |
| A rule changes after its view ran | Check [block and decorator timing](GUI_STYLING.md#when-a-live-edit-appears). | [test_style_calls.py](../tests/test_style_calls.py) `rule_of_a_table_above` |
| Entry Points lists won’t scroll in the `gui_module` wrapper | [gui_module.py](../meltygui/core/rendering/gui_module.py) `App.extent` and `Imgui.begin` bound the hosted list to the available room. | [test_gui_module.py](../tests/test_gui_module.py) `hosted_apps_window_is_a_region` |
| Right drag to resize opens a context menu on release in a hosted app | [gui_module.py](../meltygui/core/rendering/gui_module.py) `Imgui.clicked` checks drag distance for both item and window menus. | [test_gui_module.py](../tests/test_gui_module.py) `popups_and_tooltips_keep` |
| A cached control or `melty_window=True` loses its Python call stack | [Live callers](GUI_VIEW_GUIDE.md#live-python-callers), then [RetainedGui](../meltygui/core/rendering/retained_gui_prototype.py) `with_callers` and `_prepare_callers`. | [test_live_callers.py](../tests/test_live_callers.py) `drag_runs_under_live_callers` |
| Nested context menu picks the wrong action | [context_menu_view.py](../meltygui/view/common/context_menu_view.py) `draw_context_menu` passes the row owner to `call` after a submenu pick. | [test_gui_context_menu.py](../tests/test_gui_context_menu.py) `pick_in_a_submenu` |
| `height=None` stops following text after moving a Melty window | [retained.rs](../native/gui_prototype/src/retained.rs) `allocate` skips wrapped axes when saving geometry. | [test_retained_gui_layout.py](../tests/test_retained_gui_layout.py) `wrapping_window_keeps_measuring` |
| Only renaming a view makes it wrap | [retained_gui_prototype.py](../meltygui/core/rendering/retained_gui_prototype.py) `RetainedGui.gui` puts wrapped sizes in `caller_keys` ahead of saved ones. | [test_retained_gui_layout.py](../tests/test_retained_gui_layout.py) `wrapping_axis_is_given` |
| Removing `melty_window=True` leaves a view displaced | [retained_gui_prototype.py](../meltygui/core/rendering/retained_gui_prototype.py) `RetainedGui.gui` checks `left=None` or `top=None`. | [test_retained_gui_layout.py](../tests/test_retained_gui_layout.py) `none_for_left_or_top` |
| `draw_tiles({})` crashes or nested cells lack IDs | [tiles_view.py](../meltygui/view/common/tiles_view.py) `mend` fills in the root split, axes and missing IDs before layout. | [test_tiles_view.py](../tests/test_tiles_view.py) `mend_completes_a_blank_dict` |
| Dragging the Inspect tile’s `id` row looks like a resize and causes a duplicate layout key | [tiles_view.py](../meltygui/view/common/tiles_view.py) `mend` checks IDs across both splits and leaves. | [test_tiles_view.py](../tests/test_tiles_view.py) `mend_replaces_an_id_a_view_edited` |
| `draw_tiles` crashes with one view passed as `views=(main_view)` | [tiles_view.py](../meltygui/view/common/tiles_view.py) `draw_tiles` normalizes one callable before `chosen`. A single view fills the cell. | [test_tiles_view.py](../tests/test_tiles_view.py) `one_view_bare` |
| Red double render box on tile divider release while moving | [retained_gui_prototype.py](../meltygui/core/rendering/retained_gui_prototype.py) `RetainedGui.process_host_input` delays the flush until the last move. | [test_tiles_view.py](../tests/test_tiles_view.py) `divider_released_while` |
| Red double render box editing a nested dict shown twice | [retained_gui_prototype.py](../meltygui/core/rendering/retained_gui_prototype.py) `_propagate` checks for in-place edits. | [test_gui_collection_keys.py](../tests/test_gui_collection_keys.py) `one_dict_in_two_collections` |
| Red double render box on launch at the first `with style(...)` | [relative_style.py](../meltygui/core/styling/relative_style.py) `Styles.refresh` handles views that first opened a style during a draw. | [test_relative_style.py](../tests/test_relative_style.py) `first_push_of_an_app_runs` |
| Scrubbing font size clips nested dict fields | [dict_view.py](../meltygui/view/common/dict_view.py) `_pitch` measures `value_view.box_row` at every depth down to the field. | [test_relative_style.py](../tests/test_relative_style.py) `dict_under_a_rule_that_grows` |
| Wrapped color picker clips the swatch or nits label | [color_picker_view.py](../meltygui/view/common/color_picker_view.py) `draw_color_picker` reserves caption space with `imgui.dummy`. | [test_color_picker_view.py](../tests/test_color_picker_view.py) `wrapping_picker_is_as_high` |
| Comparison ribbons miss an edit or drift on scroll | [diff_view.py](../meltygui/view/common/diff_view.py) maps one shared row to both editors. The caller supplies the same `Alignment` to both editors through `on_scroll`. The overlay reads their returned state and `here` boxes. | [test_diff_view.py](../tests/test_diff_view.py) `ribbons_follow` |
| Right drag over editor text won’t resize, or selection moves the window | [editor_view.py](../meltygui/view/common/editor_view.py) `press` asks for left drags. `draw_editor` sets their reach. | [test_editor_pointer.py](../tests/test_editor_pointer.py) `right_drag_over_the_editor` |
| Text cursor over line numbers instead of a hand | [editor_view.py](../meltygui/view/common/editor_view.py) `margin` sets the gutter cursor and `block` the text cursor. Check for an active drag. | [test_editor_pointer.py](../tests/test_editor_pointer.py) `gutter_shows_a_hand` |
| `draw_any` shows three `Source.tree` rows instead of a color picker | [tree_model.py](../meltygui/model/tree_model.py) `Branch.__getitem__` returns the RGB tuple for `color_picker_view.draw_color`. | [test_source_tree_view.py](../tests/test_source_tree_view.py) `source_color_is_one_row` |
| `Source.tree` edits miss the live class | [source_file_model.py](../meltygui/model/source_file_model.py) `File._tree_edit` passes the assignment to [app_save.py](../meltygui/core/runtime/app_save.py) `_tree_edit`. | [test_app_save.py](../tests/test_app_save.py) `source_tree_rebuilds_the_edited_field` |
| `@save(to_code=True)` raises “has no literal” for an enum member | [app_save.py](../meltygui/core/runtime/app_save.py) `spelled` emits the member name. `Coded.write` checks that it reads back in the class scope. | [test_app_save.py](../tests/test_app_save.py) `enum_member_is_written` |
| Saving a dataclass loses its constructor arguments | [app_save.py](../meltygui/core/runtime/app_save.py) `arguments` matches positional and named fields. `inline` handles changed defaults. | [test_app_save.py](../tests/test_app_save.py) `dataclass_object_is_written` |
| Saving one value rewrites comments or formatting | [app_save.py](../meltygui/core/runtime/app_save.py) `places` selects changed spans. Check `Coded.write` if the value outgrows its line. | [test_app_save.py](../tests/test_app_save.py) `keeps_the_layout_and_the_comments` |

For the intended behavior, see [window collisions](WINDOW_COLLISION_COLUMNS.md),
[the native editor](NATIVE_EDITOR.md), [styling](GUI_STYLING.md) and the [view guide](GUI_VIEW_GUIDE.md). See
[development](DEVELOPMENT.md) for checks.
