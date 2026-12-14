# The ImGui binding, in short

`import meltygui_imgui as imgui` is Dear ImGui through a pyimgui-style binding. Every signature is in the
`core.pyi` that `TASK.md` names: grep it (`grep -n "def begin_table" .../core.pyi`) instead of guessing. The
default font is 13 px tall and about 7 px per character; a text line with spacing is 17 px, a framed control
(button, input) 19 px. Default spacing between items is 8 x 4, window padding 8 x 8.

Call ImGui only inside `draw()`, never while the module is imported.

## What calls return (checked on this build)

| Call | Returns |
|---|---|
| `imgui.button(label, width=0, height=0)` | `clicked` |
| `imgui.checkbox(label, state)` | `(clicked, state)` |
| `imgui.radio_button(label, active)` | `clicked` |
| `imgui.input_text(label, value, buffer_length)` | `(changed, value)` |
| `imgui.input_int(label, value)`, `imgui.input_float(label, value)` | `(changed, value)` |
| `imgui.slider_float(label, value, lo, hi)`, `imgui.slider_int(...)` | `(changed, value)` |
| `imgui.combo(label, current, items)` | `(clicked, current)` |
| `imgui.selectable(label, selected)` | `(clicked, selected)` |
| `imgui.collapsing_header(text, None, flags)` | `(expanded, visible)` |
| `imgui.tree_node(text, flags)` | `opened`; call `imgui.tree_pop()` when it is true |
| `imgui.calc_text_size(text)`, `get_cursor_screen_pos()`, `get_content_region_available()` | a `Vec2`: `.x`, `.y`, or unpack it |
| `imgui.begin_child(label, width, height, border)` | use `with imgui.begin_child(...):` or pair it with `end_child()` |
| `imgui.begin_group()` | `with imgui.begin_group():` or pair it with `end_group()` |
| `imgui.begin_table(label, columns, flags)` | truthy when open; then `table_setup_column`, `table_headers_row`, `table_next_row`, `table_next_column`, and `end_table()` |
| `imgui.begin_tab_bar(id)` / `imgui.begin_tab_item(label)` | objects with `.opened` / `.selected`; end each one that is true |

A collapsing header or tree node keeps its open state inside ImGui. To have STATE own it:

```python
imgui.set_next_item_open(STATE["details_open"])
STATE["details_open"], _ = imgui.collapsing_header("Details", None)
```

## Layout calls

`same_line(position=0, spacing=-1)`, `separator()`, `spacing()`, `dummy(w, h)`, `indent(w)` / `unindent(w)`,
`columns(n, id, border)` with `next_column()` (end with `columns(1)`), `set_next_item_width(w)`, `push_item_width(w)`,
`text`, `text_wrapped`, `text_colored(text, r, g, b, a)`, `text_disabled`, `bullet_text`, `push_text_wrap_pos(x)`,
`progress_bar(fraction, (w, h), overlay)`, `invisible_button(id, w, h)`, `push_id(str)` / `pop_id()`,
`push_style_var(imgui.STYLE_ITEM_SPACING, (x, y))` / `pop_style_var()`,
`push_style_color(imgui.COLOR_TEXT, r, g, b, a)` / `pop_style_color()`,
`get_cursor_pos()` / `set_cursor_pos((x, y))` (window coordinates), `get_cursor_screen_pos()` / `set_cursor_screen_pos((x, y))`,
`get_item_rect_min()` / `get_item_rect_max()` (the last item's box), `get_text_line_height()`, `get_frame_height()`, `get_style()`.

## Painting

`draw_list = imgui.get_window_draw_list()`, coordinates are screen coordinates (start from `get_cursor_screen_pos()`).

`add_rect_filled(x0, y0, x1, y1, col, rounding=0)`, `add_rect(x0, y0, x1, y1, col, rounding=0, flags=0, thickness=1)`,
`add_text(x, y, col, text)`, `add_line(x0, y0, x1, y1, col, thickness=1)`, `add_circle(cx, cy, r, col, segments, thickness)`,
`add_circle_filled(cx, cy, r, col, segments)`, `add_triangle_filled(x0, y0, x1, y1, x2, y2, col)`,
`push_clip_rect(x0, y0, x1, y1, True)` / `pop_clip_rect()`,
`channels_split(2)` / `channels_set_current(i)` / `channels_merge()` (draw a background after its content, behind it).

A colour is an `(r, g, b, a)` tuple of floats from 0 to 1.

Painting takes no room in the layout: reserve it with `dummy` or `invisible_button`. There are no images: draw a
picture or icon as a coloured box or a simple shape.

## More calls (checked on this build)

| Call | Notes |
|---|---|
| `imgui.begin_tab_item(label, None, imgui.TAB_ITEM_SET_SELECTED)` | pass the flag on the tab STATE names, 0 on the others; `.selected` says whose body to draw |
| `imgui.set_next_item_open(flag)` then `tree_node` / `collapsing_header` | STATE owns the open state |
| `imgui.columns(n, id, border)`, `set_column_width(i, w)`, `get_column_width(i)`, `set_column_offset(i, x)`, `next_column()` | end with `columns(1)` |
| `imgui.get_scroll_y()`, `set_scroll_y(y)`, `get_scroll_max_y()` | of the current (child) window |
| `imgui.push_style_var(imgui.STYLE_X, value)` | `STYLE_ITEM_SPACING`, `STYLE_FRAME_PADDING`, `STYLE_CELL_PADDING`, `STYLE_WINDOW_PADDING` take `(x, y)`; `STYLE_INDENT_SPACING` a number |
| `imgui.push_item_width(w)` / `pop_item_width()`, `set_next_item_width(w)` | width of the next framed controls |
| `imgui.is_item_active()`, `imgui.get_io().mouse_delta` | a drag: the item is held, the pointer moved by that much this frame |
| `draw_list.push_clip_rect(x0, y0, x1, y1, True)` / `pop_clip_rect()` | what is drawn between them shows only inside the box |
| `imgui.is_item_visible()`, `get_window_width()`, `get_window_height()`, `get_item_rect_size()` | |
