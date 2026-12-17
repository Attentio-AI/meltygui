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

## Wrapping, type size, scrolling and layers (checked on this build)

| Call | Notes |
|---|---|
| `imgui.calc_text_size(text, wrap_width=w)` | the size of the text wrapped at `w`: `.y` grows by one line height per line. Without `wrap_width` it is one line |
| `imgui.push_text_wrap_pos(x)` / `pop_text_wrap_pos()` | `x` in window coordinates; `0.0` wraps at the region's right edge. `text_wrapped` does that for one text |
| `imgui.set_window_font_scale(s)` | scales all text of the current window from here on, and of child windows begun while it is set. At 1.5 a line is 19.5 px and a framed control 25.5. `calc_text_size`, `get_text_line_height()`, `get_font_size()` and `get_frame_height()` follow it. Set it back to 1.0 when done |
| `imgui.get_scroll_y()`, `set_scroll_y(y)`, `get_scroll_max_y()` | of the current child window. Its vertical bar shows only while the content is taller than it, and takes `imgui.get_style().scrollbar_size` (14 px) off `get_content_region_available().x`, from the frame after the content changed |
| `imgui.get_item_rect_size()` after `end_group()` | the size of everything the group held: what a screen can keep in STATE for its next frame |
| `imgui.get_foreground_draw_list()` | paints above every window, in screen coordinates, and takes no room |

A pop up is a small window of its own above the page. The checker moves no pointer, so place it yourself:

```python
imgui.button("Sort by: Name", 160, 0)
x, bottom = imgui.get_item_rect_min().x, imgui.get_item_rect_max().y
if STATE["open"] == "sort":
    if not imgui.is_popup_open("sort_menu"):
        imgui.open_popup("sort_menu")
    imgui.set_next_window_position(x, bottom + 2)        # anchored under its button
    if imgui.begin_popup("sort_menu"):
        for label in ("Name", "Date", "Size"):
            imgui.selectable(label, label == "Name")
        imgui.end_popup()
```

## An application's own windows (checked on this build)

This is Dear ImGui 1.82 without docking. A screen that keeps its application's windows calls these inside `draw()`:

| Call | Notes |
|---|---|
| `imgui.begin(name, closable=False, flags=0)` | unpacks as `(expanded, opened)`, also has `.expanded` and `.opened`, and works as `with imgui.begin(...):`. Otherwise always pair it with `imgui.end()` |
| `imgui.set_next_window_position(x, y, condition)`, `set_next_window_size(w, h, condition)` | before `begin`. Conditions: `imgui.ALWAYS`, `imgui.ONCE`, `imgui.FIRST_USE_EVER`, `imgui.APPEARING` |
| `imgui.set_window_position_labeled(name, x, y, condition)`, `imgui.set_window_size_named(name, w, h, condition)` | place a window by its name from anywhere, from the frame after it first opened |
| `imgui.begin_main_menu_bar()`, `begin_menu(label, enabled)`, `menu_item(label, shortcut, selected, enabled)` | a bar across the top of the display. A menu opens only under a pointer, which the checker has not got |
| `imgui.get_io().display_size`, `imgui.get_main_viewport()` | the display is `SIZE` |
| `imgui.get_time()`, `imgui.get_io().framerate`, `delta_time` | differ from run to run: a screen uses a fixed value or an entry of STATE in their place |
| `imgui.show_demo_window()`, `show_metrics_window()` | not for a screen: nothing of them is Python |

No saved layout is read or written: a window with no place given opens at 60, 60 and fits its content once.

## Typefaces and pictures (checked on this build)

A screen names what it wants beside STATE, and the program that runs it loads them before the first frame and
fills two dicts the screen declares empty:

```python
FONTS = {"title": ("serif-bold", 26), "body": ("sans", 15), "code": ("mono", 13), "icon": ("icons", 15)}
FONT = {}           # filled for you: name -> font. A face the machine lacks is left out
IMAGES = {"cover": (320, 200), "avatar": (96, 96)}       # name -> (width, height) of the picture, in pixels
IMAGE = {}          # filled for you: name -> texture id


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def texture(name):  # 0 where no pictures were loaded: the picture's box stays, empty
    return IMAGE.get(name, 0)
```

Some programs load neither, and the screen must still draw there (text in the default font, empty picture
boxes): always go through `FONT.get` and `IMAGE.get`, never `FONT[name]`. The checker tries that too.

Faces: `sans`, `sans-bold`, `sans-light`, `sans-italic`, `sans-condensed`, `sans-condensed-bold`, `serif`,
`serif-bold`, `serif-italic`, `serif-bold-italic`, `mono`, `mono-bold`, `mono-light`, `mono-thin`,
`mono-extrabold`, `icons`. A font is one face at one pixel size: declare a face twice for two sizes. A third
value loads more than Latin: `("sans", 15, "cyrillic")`, `"greek"`, or `"symbols"` (arrows, maths, box shapes).
While a font is pushed, `calc_text_size`, `get_text_line_height()` and `get_font_size()` are that font's. Text of
two sizes on one line sits on one baseline when each run is moved down by the difference of the font sizes
times 0.8. The draw list's `add_text` uses the font pushed when it is called.

`icons` holds pictograms at private code points, written as `""`: home f015, search f002, user f007,
cog f013, star f005, heart f004, envelope f0e0, bell f0f3, folder f07b, file f15b, play f04b, pause f04c,
stop f04d, check f00c, times f00d, plus f067, minus f068, trash f1f8, download f019, upload f093,
calendar f073, camera f030, music f001, picture f03e, comment f075, lock f023, bars f0c9, chevron-right f054,
chevron-down f078, arrow-left f060, arrow-right f061, arrow-up f062, arrow-down f063, clock f017,
map-marker f041, cart f07a, bolt f0e7, cloud f0c2, caret-up f0d8, caret-down f0d7, circle f111, square f0c8,
tag f02b, flag f024, book f02d, save f0c7, refresh f021, eye f06e, link f0c1.

Pictures: each name in `IMAGES` is a small landscape of its own colours, of the size you give.

| Call | Notes |
|---|---|
| `imgui.image(texture, w, h, uv0=(0, 0), uv1=(1, 1), tint_color=(1, 1, 1, 1), border_color=(0, 0, 0, 0))` | an item of `w` x `h`. `uv0` and `uv1` pick the part of the picture shown, as fractions: `(0.25, 0), (0.75, 1)` is its middle half |
| `imgui.image_button(texture, w, h, uv0, uv1, tint_color, border_color, frame_padding)` | returns `clicked`; the item is larger than `w` x `h` by the frame padding. Give each one its own `push_id` |
| `draw_list.add_image(texture, (x0, y0), (x1, y1), (u0, v0), (u1, v1), col)` | painted, takes no room. `col` is a packed colour: `imgui.get_color_u32_rgba(1, 1, 1, 1)` leaves the picture as it is |
| `draw_list.add_image_rounded(texture, (x0, y0), (x1, y1), (u0, v0), (u1, v1), col, rounding, flags)` | `flags`: `imgui.DRAW_ROUND_CORNERS_TOP`, `_BOTTOM`, `_LEFT`, `_RIGHT`, `_ALL` |

## More of the draw list (checked on this build)

Colours here are packed: `imgui.get_color_u32_rgba(r, g, b, a)`.

`add_bezier_cubic(x0, y0, cx0, cy0, cx1, cy1, x1, y1, col, thickness)`, `add_bezier_quadratic(x0, y0, cx, cy, x1, y1, col, thickness)`,
`add_polyline([(x, y), ...], col, flags, thickness)`, `add_triangle_filled(x0, y0, x1, y1, x2, y2, col)`,
`add_quad_filled(x0, y0, x1, y1, x2, y2, x3, y3, col)`, `add_ngon_filled(cx, cy, radius, col, sides)`,
`add_ngon(cx, cy, radius, col, sides, thickness)`,
`add_rect_filled_multicolor(x0, y0, x1, y1, col_top_left, col_top_right, col_bottom_right, col_bottom_left)`,
`add_rect_filled(x0, y0, x1, y1, col, rounding, flags)` with the `DRAW_ROUND_CORNERS_` flags for some corners only.
A path: `path_clear()`, then `path_line_to(x, y)` and `path_arc_to(cx, cy, radius, angle_from, angle_to, segments)`
(radians, clockwise from the right), then `path_stroke(col, flags, thickness)` or `path_fill_convex(col)`. A pie
slice is `path_line_to` its centre, `path_arc_to`, `path_fill_convex`.

## Bars, tables and rarer controls (checked on this build)

| Call | Returns and notes |
|---|---|
| `imgui.begin_child(id, w, h, border, imgui.WINDOW_MENU_BAR)`, then `imgui.begin_menu_bar()` | an object with `.opened`; when true draw the menus and call `end_menu_bar()` |
| `imgui.begin_menu(label)` | `.opened` is true only while a pointer holds it open, never under the checker. Call `end_menu()` when it is |
| `imgui.menu_item(label, shortcut, selected, enabled)` | `(clicked, selected)` |
| `imgui.small_button(label)`, `imgui.arrow_button(id, imgui.DIRECTION_RIGHT)` | `clicked`. Also `DIRECTION_LEFT`, `_UP`, `_DOWN` |
| `imgui.tab_item_button(label, imgui.TAB_ITEM_TRAILING)` | a button at the end of a tab bar; `clicked` |
| `imgui.table_setup_scroll_freeze(columns, rows)` | after `begin_table(id, n, flags, (width, height))` with `TABLE_SCROLL_X \| TABLE_SCROLL_Y`, before the columns |
| `imgui.table_setup_column(label, imgui.TABLE_COLUMN_WIDTH_FIXED, width)` or `(label, imgui.TABLE_COLUMN_WIDTH_STRETCH, weight)` | |
| `imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_CELL_BG, col)` | the current cell; `_ROW_BG0` the current row. `col` packed |
| `imgui.v_slider_float(id, w, h, value, lo, hi)`, `v_slider_int` | `(changed, value)` |
| `imgui.drag_float(label, value)`, `drag_float2(label, a, b)`, `drag_float3(label, a, b, c)` | `(changed, value)` or `(changed, (a, b))` |
| `imgui.color_edit3(label, r, g, b)`, `color_edit4(label, r, g, b, a)` | `(changed, (r, g, b))`; `imgui.color_button(id, r, g, b, a, 0, w, h)` returns `clicked` |
| `imgui.plot_lines(label, array.array('f', values), graph_size=(w, h))`, `plot_histogram` | nothing; the values must be an `array.array('f', ...)` |
| `imgui.listbox(label, current, items, height_in_items)` | `(changed, current)` |
| `imgui.input_text_multiline(label, value, buffer_length, w, h)`, `input_text_with_hint(label, hint, value, buffer_length)` | `(changed, value)` |
| `imgui.label_text(label, text)`, `imgui.bullet()`, `imgui.new_line()`, `imgui.slider_angle(label, radians)` | `slider_angle` returns `(changed, radians)` |
| `imgui.tree_node(label, imgui.TREE_NODE_LEAF \| imgui.TREE_NODE_BULLET)` | also `_FRAMED`, `_SPAN_FULL_WIDTH`, `_DEFAULT_OPEN`. A leaf still needs `tree_pop()` when it returns true |
| `imgui.push_style_var(imgui.STYLE_FRAME_ROUNDING, 6.0)` | also `STYLE_CHILD_ROUNDING`, `STYLE_FRAME_BORDERSIZE`, `STYLE_CHILD_BORDERSIZE`, `STYLE_ALPHA`, `STYLE_GRAB_MIN_SIZE`, `STYLE_SCROLLBAR_SIZE` (numbers), `STYLE_BUTTON_TEXT_ALIGN`, `STYLE_SELECTABLE_TEXT_ALIGN`, `STYLE_ITEM_INNER_SPACING` (pairs) |

A tooltip is placed the same way: `imgui.set_next_window_position(x, y)`, then `imgui.begin_tooltip()`, its
content, `imgui.end_tooltip()`. Nothing is ever hovered while the checker runs: do not make the layout depend on
`is_item_hovered()`.
