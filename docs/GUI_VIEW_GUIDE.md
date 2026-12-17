# Building a view with Melty (`@gui`)

How to write a view, and an app made of views, on the Rust `@gui` runtime.
Read this before writing one. Every rule here was either run on 2026-11-13
(native Wayland, OpenGL) or is taken from the doc it links; "not run here"
marks the second kind.

Start with [the interaction and the Python call](DESIGN.md#start-with-the-interfaces).
Make related calls easy to write from memory. Get the whole interaction
working before refining individual details.

- The worked example [examples/gui_todo.py](../examples/gui_todo.py) shows a small
  app in one file. Read it next to this guide.
- Why the runtime behaves as it does: [GUI_REQUIREMENTS.md](GUI_REQUIREMENTS.md).
  Reference for each feature: [GUI_PROTOTYPE.md](GUI_PROTOTYPE.md).
- A rule you cannot follow because the framework is missing something is a
  framework gap: file it (section 13), do not work around it silently.

## Colors

**Default to HDR and Rec. 2020.** Call `draw_color` or `draw_color_picker`
without `selector=` to keep the full HDR picker. Preserve negative RGB
channels and values above 1.0 in Melty's extended sRGB tuples.
The tuple encoding and the picker gamut are separate. `selector=SRGB`
restricts the available colors. Use it only for an explicitly sRGB-only control.

## Width and height

**`None` wraps contents. `1e8` fills the parent.** Choose each axis independently
on the view call or its `@gui` decorator.

| Size | Width | Height |
| --- | --- | --- |
| Wrap contents | `width=None` | `height=None` |
| Fill remaining parent space | `width=1e8` | `height=1e8` |
| Fixed logical pixels | `width=240` | `height=32` |

Use `width=1e8, height=None` for a full-width row that grows with its contents.
Use `width=None, height=1e8` for a full-height sidebar that fits its contents.
Omitting an axis uses the view's default, normally fill. Explicit `1e8`
overrides a fixed or wrapping default. When writing a view, prefer to put
the filling control [last on its line](#controls-on-one-line).

**Running.** The runtime is in `~/Desktop/meltygui` (merged there on
2026-11-13) and in the worktree it was built in, `~/Desktop/meltygui-rust-editor`.
A project that installs `~/Desktop/meltygui` editable has it. Python 3.12:

```sh
~/Desktop/meltygui/.venv/bin/python examples/gui_todo.py        # from ~/Desktop/meltygui
```

Launch on a reserved agent desktop, never on desk-1 (`/home/lukas/AGENTS.md`).
Keep your run away from the saved state of the real app, which lives in two
places:

- **The session** (the views' state) is under the home: give the run a home
  of its own (`HOME=/tmp/<you>/home XDG_STATE_HOME=/tmp/<you>/home/state ...`).
- **The app's state** (`@save`, section 5) is a pickle beside the module that
  defines the class, and no environment variable moves it: run a copy of the
  app from a temp folder (`cp -r ~/Desktop/<app>/*.py /tmp/<you>/<app>/`,
  then `~/Desktop/meltygui/.venv/bin/python /tmp/<you>/<app>/main.py`). The
  same for an example: copy `gui_todo.py` out of `examples/` first.

## 1. The shape of an app

An app is three kinds of thing:

- **A model that is a value**: a dict, a list, a number, or a small class that
  behaves like one. It holds the data and nothing about drawing. What the app
  keeps between runs is a `@save` class (section 5).
- **Views**: plain functions under `@gui`. A view draws the value it is given
  and returns it, edited or not.
- **A root** under `@os_window` that only composes: it passes parts of the
  model to views and writes back what they return.

### Code and controls

Use [`Source`](NATIVE_EDITOR.md#using-draw_editor) for all code. Create
`source = Source(path)` once. In the code pane call `draw_editor(source)`.
In a property inspector call `draw_any(source)` on that same object.
Source owns file I/O and writes edits as they happen.
A search field can use a string.

To [edit a preset with `draw_any`](DESIGN.md#start-with-the-interfaces),
define its fields on a `@save(to_code=True)` class. Create `dusk = Source(Dusk)`
once and call `draw_any(dusk)` in the inspector. The following
`with style(Dusk):` reads the updated class.
Passing the bare class to `draw_any` displays its read-only representation.

### Tabs

Pass the current selection and the available values. The caller draws the chosen content.

```python
from meltygui import style
from meltygui.rust import draw_tabs

_, state.preset = draw_tabs(state.preset, options=PRESETS)
with style(state.preset):
    preview()
```

Here `PRESETS` maps display names to style classes. A sequence works too.
Use `draw_tabs(path, options=files, label=basename)` to display short names
and keep full paths. A list as the selection enables [multiple selection](GUI_WIDGET_INTERFACES.md#single-and-multiple-selection).
The background marks each selected tab.

### Controls on one line

**Our preferred order inside an `@gui` view** is fixed-width and wrapped
controls first, then the one that fills the remaining width. Each call uses
the space available when it runs. `imgui.same_line()` places the next control
after the previous one. This preference applies only to writing views.
[Styles](GUI_REQUIREMENTS.md#local-style-decisions) must accept other orders
and can choose a different visual arrangement.

For example, draw a wrapped button or a label before a float field.
`draw_float` fills the rest by default. The button measures its own styled
caption and padding, so the row needs no width calculation.

```python
from meltygui import imgui
from meltygui.rust import draw_button, draw_float

center, _ = draw_button("Center", width=None)
imgui.same_line()
edited, pan = draw_float(Mixer.pan)
if center:
    Mixer.pan = 0.0
elif edited:
    Mixer.pan = pan
```

Here `Mixer.pan` is the caller’s float. Clicking Center can also finish
typing in the field. Reading both results lets the caller give Center
priority.

A press can finish typing in another control. Decide how the edits compose. An action that replaces a value takes priority. An action that adjusts it acts on the value the field just committed. When the field reports no edit, keep the caller's value.

For a toolbar of wrapped buttons, each takes only its own width.

```python
from meltygui import imgui, style
from meltygui.rust import draw_button

opened, _ = draw_button("Open", width=None)
imgui.same_line(spacing=5)
with style(background=(0.0, 0.2, 0.2)):
    saved, _ = draw_button("Save", width=None)
```

Give conditional controls stable names and repeated controls stable keys.
Keep the calls here so you can see the order, layout and response together.
Extract a view when a group has a job of its own. A helper that measures
each label and advances a shared coordinate duplicates the layout work.

### The root of the example

```python
@os_window(min_width=320, min_height=200, use_cache=False)
def todo(width=None, height=None, cache=None):
    top, tall = PAD, pitch()                # the toolbar, at the font in force
    added, _ = draw_button('Add', name='add', left=PAD, top=top, width=60.0, height=tall)
    if added:
        Todo.items[str(Todo.next)] = {'title': f'Item {Todo.next}', 'done': False}
        Todo.next += 1
        cache.invalidate(Todo.items)        # changed in place, outside the views that show it
    picked, Todo.filter = dropdown(Todo.filter, name='filter', choices=FILTERS, left=PAD + 68.0, top=top, width=110.0,
                                   height=tall)
    uptime(clock, name='uptime', left=width - 80.0 - PAD, top=top, width=80.0, height=tall)
    top += tall + PAD
    items(Todo.items, name='items', show=Todo.filter, left=0.0, top=top, width=width, height=height - top)
```

No view classes, no controller object, no lookups of a global host, cache or
focus owner from inside a view. What a view needs comes through its
parameters.

Most views are not the app's: a control or a view of a kind of value serves
every app, and is a public view of the library (section 12). The reference for
such a widget is [color_picker_view.py](../meltygui/view/common/color_picker_view.py):
a public view composed of small parts, each with one gesture. The app keeps its
root, its model and what only it needs. The example keeps its controls in its
own file only to show every pattern in one place.

## 2. The contract of a view

1. **Signature.** The first parameter is the view's value, under any name
   (`input_value` by convention), with the type it draws as annotation. A value
   passed by position goes to it, further ones to the next parameters, as in
   Python: `draw_thing(model, 'Title')`. Callers may pass any parameter by
   name, and none has to be passed: one without a default is built by its
   type, or is None without one (section 5). A first parameter the framework
   fills by name (rule 2, and `FILLED` in
   [gui_prototype.py](../meltygui/core/rendering/gui_prototype.py)) is not a
   value: such a view takes none.
2. **Ask the framework by name.** A parameter called `width`, `height`,
   `left`, `top`, `scroll_offset`, `draw_state`, `cache` or `event` is
   filled in by the framework when the caller does not pass it.
3. **Return `(changed, value)`**, or nothing when the view never edits (the
   caller then gets `(False, value)`).
   `changed` must be true exactly when the value differs from the input: it is
   what runs the caller again. Mutate a mutable input in place and return the
   same object; return a new value of the input's own type for an immutable one.
4. **The caller owns the value.** A view shows what its caller passes, like an
   immediate mode widget, whether or not it is cached:

   ```python
   changed, model.name = field(model.name)   # kept: the caller passes it back
   field('fixed')                            # an edit shows for a few frames, then 'fixed' again
   field()                                   # nothing passed: the view keeps its own (section 5)
   ```

## 3. Place and size

### Columns and rows

Choose one layout owner for each set of shared dividers. Use `columns` for
side-by-side panes and `rows` for stacked panes. Give each cell a stable key
and let its child fill the cell. Nest layouts inside `layout.cell(...)` so
Melty can carry a drag through the actual shared edges. Use `draw_tiles`
when the user can split, join or choose the contents of tiles.

**Start with a connected layout.** Put the split where the panes meet.
Here the outer row provides the bounds and each pane owns its content.
The toolbar and pane views are supplied by the app.

```python
from meltygui import columns, os_window, rows


@os_window
def workspace(split: list):
    with rows(("tools", "body"), fixed=(44, None), padding=0) as frame:
        with frame.cell("tools"):
            toolbar()
        with frame.cell("body"):
            with columns(("left", "right"), sizes=split or None, padding=8) as panes:
                with panes.cell("left"):
                    left_pane()
                with panes.cell("right"):
                    right_pane()
                split[:] = panes.sizes()
```

**Check how the layout owner connects to its window.** A retained window
root already owns the window bounds. A view placed directly in a layout cell
inherits that cell's bounds. A separately placed child, even one that looks
full-width inside a scrolling view, needs `anchor()` in its own body before
it declares its layout. An ordinary wrapper between a cell and the layout
owner can break that connection. `draw_tiles` calls `anchor()` itself.

**Where padding goes matters.** For a separately placed owner, `anchor()`
uses the actual bounds on each axis. A far edge flush with the window
follows it. An inset far edge makes the solver hold the span fixed, even
when the child filled all the space its parent offered.

For a full-width comparison inside a scroller, use `padding=0` on the outer
`rows` and put the inset on the inner `columns` or their contents. An outer
8 px inset in this arrangement left the divider stuck near the minimum on
reversal. Another option is to make the layout owner a direct child of
the content cell so it inherits the cell's edges. Padding is fine on
directly connected cells. See [views placed in a window](WINDOW_COLLISION_COLUMNS.md#views-placed-in-a-window).

**A toolbar above two panes.** Prefer a root `rows` layout with a toolbar
cell and a content cell. Declare `columns` inside the content cell or call
the pane owner directly in that cell. If you instead draw a toolbar and
then call `panes(location)` in ordinary flow, the toolbar has only advanced
the cursor. It has created no layout cell. Call `anchor()` inside `panes`
before its `columns` block. The file list and preview can scroll independently.

**One scroll for two profiles.** Place the
comparison inside the scroller and let it own one divider for all the rows.
Here `profile` is the app's view of one side.

```python
from meltygui import columns, gui
from meltygui.core.rendering.gui_layout_prototype import anchor


@gui
def comparison(input_value: dict, split: list):
    anchor()
    with columns(("left", "right"), sizes=split or None, mins=320) as layout:
        for key in ("left", "right"):
            with layout.cell(key):
                profile(input_value[key], key=key)
        split[:] = layout.sizes()
```

`sizes=` seeds a new layout. `layout.sizes()` returns the current spans
and subscribes the owner to the end of a drag that changed them. Keep them
for reopening. `mins=` constrains each cell including both sides of its
padding. Saving the split and connecting the outer edges are separate jobs.

**Test beyond the first limit.** Drag the divider until a neighbor reaches
its minimum, then continue without releasing. A connected full-width layout
can push the window edge. Reverse, scroll, resize the window and reopen.
Check the divider, visible rows and click targets together. A divider that
moves in the middle can still be disconnected at the edge. See
[placed views](WINDOW_COLLISION_COLUMNS.md#views-placed-in-a-window) for
fixed spans, wrapped sizes and immediate roots.

### Placing individual views

- **`left`, `top`, `width`, `height`** on the call place a view in its parent's
  content, in logical pixels. A body draws in its own space, from (0, 0) to
  (`width`, `height`); never add the view's position inside it.
- **[Width and height](#width-and-height) are independent.** Use `None` to wrap contents,
  `1e8` to fill the parent, or a pixel size to fix that dimension.

  ```python
  @gui                              # fills its parent
  @gui(height=30)                   # fills across, 30 high
  @gui(height=None)                 # fills across, as high as its content (a paragraph)
  @gui(width=None, height=24)       # a chip: as wide as its label
  draw_view(value, width=1e8)       # fill, over a width the definition fixes
  ```

  `meltygui.FILL` (1e8) and `meltygui.WRAP` (None) are names for the same
  values: `draw_view(width=meltygui.FILL, height=meltygui.WRAP)`. They need not
  be used; use them where the call reads better with them.
- A value passed on the call applies on every run it is passed. A size the
  view always has goes on the decorator (`@gui(height=30)`).
- **Fill** follows the parent's size. The edge it starts from is `left` /
  `top` where given, else ImGui's flow. A floating window or popup has no
  parent to fill: it is 300 by 100 (`UNSIZED` in `retained_gui_prototype.py`).
- **Wrap** measures what moved ImGui's cursor: widgets, `imgui.dummy`, child
  views. Draw list shapes alone measure nothing, so reserve their space with
  `imgui.dummy(w, h)`. A wrapped width is at most the room a fill would have
  had. Inside a wrapping parent a filling view has nothing to fill and wraps
  too.
- **In the body `width` and `height` are always numbers**: the space the view
  has to draw in, whatever was asked for. Use them directly. On a wrapping
  axis they are the room the view may take, and it then becomes as large as
  what it drew. Where nothing bounds a wrapped height (a scroll view's
  content, a parent that wraps too) `height` is 8192 (`UNBOUNDED` in
  `gui_size.py`), the tallest a view can be: lay out as a scrolling view
  would.
- A body that must know what was asked takes a `canvas` parameter:
  `canvas.width` and `canvas.height` are the values passed (the call's, else
  the definition's): pixels, `1e8` for fill, None for wrap. It is read only.
  `draw_editor` uses it to be as high as its text when wrapped:

  ```python
  def draw_editor(..., width=None, height=None, canvas=None):
      if canvas.height is None:
          height = min(height, rows * line_height)     # past the room it scrolls
  ```
- A `width=0.0` or `height=0.0` in the view's own signature is not a size: it
  only asks for the resolved number.
- A size a caller computed down to nothing (`width=width - left - PAD` at 0)
  is safe: the view is drawn 1 px wide, or with no height, and returns to its
  size when room does (`_fit_size` in `retained_gui_prototype.py`). Only NaN,
  infinity or a width over 8192 raises, naming the view.
- Any number from a million up fills (`FILL_FROM` in `gui_size.py`): no view
  is that large, so a size computed that high by mistake fills its parent
  instead of raising.
- A position that is not given follows ImGui's flow. Give both in a composed
  layout.
- **`left=None` / `top=None` puts that axis in the flow**, each by itself,
  whatever position the view holds. A view that was a window, or was given a
  position once, keeps it while the call passes nothing; passing None is how
  it returns to the flow. `left` / `top` numbers stay what they were: from
  the parent's content corner, not from the flow position.
- **The root** receives `width` and `height`: the space under the window's
  title bar. `top=0` is the first pixel below the bar, so a view that fills the
  rest from `top=T` gets `height=height - T`. No app knows the bar's height.
  ImGui's own flow in the root starts there too. An absolute
  `imgui.set_cursor_pos` in the root is still in window coordinates, as is
  `left` / `top` on a `use_cache=False` view: move the flow instead
  (`imgui.set_cursor_pos((8.0, imgui.get_cursor_pos_y() + 8.0))`), or put the
  ImGui widgets in a view, where (0, 0) is the view's corner.
- **`@os_window` needs no arguments.** The window's title is the function's
  name: name the root for what it shows. Give it a smallest size when the
  layout needs one, `min_width=`, `min_height=`. (Hyprland does not hold a
  window to it: whatever size the compositor gives, the root is handed at
  least 1 by 1.) It opens at 1280 by 800 and the user's size is saved.
  Options, rarely wanted: `name=` a title other than the function's name,
  `app_id=` the folder its session, cache and settings are kept in,
  `width=` / `height=` the size of the first launch. By default the ID is
  the script stem with `_` replaced by `-`. For `main.py` beside a
  `<project>.desktop` launcher matching its folder, it is the project folder
  name. This keeps generated projects' sessions separate.
- **A floating window** is any view called with `melty_window=True`. Its start
  is `initial={'left': 80, 'top': 120, 'width': 300, 'height': 200}`, applied
  once; after that the user's geometry wins and is saved. It has a title
  strip of its own, and its content starts below it.
- **Child windows and popups are movable and resizable by default.** Give
  their start in `initial=` and leave `left` / `top` / `width` / `height` off
  the call: those pin it, for a window that has to stay on its anchor. A popup
  also passes `movable=True, resizable=True`: without them the framework
  declares a popup fixed (section 7).
- **What the call passes decides what the user can resize**, for width and
  height independently:

  | On the call | The window along that axis |
  |---|---|
  | nothing | the user's to resize (a size on the decorator is only where it starts) |
  | a number | fixed at that size |
  | `None` | always as large as its content |

  ```python
  draw_editor(text, melty_window=True, min_width=200, min_height=50)                # resizable
  draw_editor(text, melty_window=True, height=100, min_width=200)                   # 100 high, any width
  draw_editor(text, melty_window=True, height=None, min_width=200, min_height=50)   # as high as its text
  ```

  A fixed or wrapping axis is a span whose minimum and maximum are that one
  size, and nothing else: the collision rules apply to it as to any span at
  its limit (`WINDOW_COLLISION_COLUMNS.md`). A resize drag along it cannot
  change the size, so it carries the opposite edge and the window travels.
  A wrapping window is laid out in its parent's size, so it is never larger
  than that. `min_width` / `min_height` hold for it too. Passing `left` / `top`
  still pins the position. (A window that fills, `1e8`, is not built: it is
  300 by 100 and resizable.)
- A view cannot be larger than 8192 px on a side. Long content is a scroll
  view with many child views (section 8).

## 4. Identity: `name=` and `key=`

Each call site is its own view with its own state. Tell repeated calls apart:

```python
draw_float(size.x, name='x')            # a name where the views differ in meaning
draw_float(size.y, name='y')
for key, item in items.items():
    row(item, key=key)                  # a key for the items of a collection
```

- Name every call that stands under a condition, and key every call in a loop.
  An unnamed call is told apart by its order among the unnamed calls of that
  view in the parent, so a skipped call shifts the ones after it.
- A key is a string, an int, None or a tuple of those, and is stable for the
  item: its dict key, never its index in a filtered list.
- Identity never looks at the view's value.

## 5. State

Two kinds, each with one way to keep it: what a view holds is its parameters,
what the app holds is a `@save` class.

**Let `@gui` build the state object.** A plain class with a zero-argument
constructor goes in the signature after the value. Omit the argument when
calling the view. Each view identity gets its own instance. Changing the
input reuses it.

```python
from meltygui import gui
from meltygui.rust import draw_str


class Directory:
    def __init__(self):
        self.folder = None
        self.query = ""

    def visit(self, folder):
        if folder != self.folder:
            self.folder = folder
            self.query = ""


@gui(no_save=("directory",))
def sidebar(input_value: tuple, directory: Directory):
    folder, _ = input_value
    directory.visit(folder)
    _, directory.query = draw_str(directory.query, name="filter")
    return False, input_value
```

Call `sidebar(location)`. Keep the same sidebar identity while navigating.
A second pane can use `sidebar(other_location, key="other")` for independent
state. A plain `directory: Directory = None` would supply the default
`None` instead of constructing the object. A constructor that needs a
folder or a wake callback would ask for those arguments. Supply them to
a method when needed. Keep a background scan's result local to that scan
so a delayed result cannot replace the current folder's contents.

`no_save` excludes the object from session storage. It still lives across
draws. Use it for disposable caches and running work. Keep anything the app
should remember, such as its last folder, in the app's `@save` class.

**For a simple parameter you replace**, read its value and assign the new
value through `draw_state`. Mutate an injected object's fields directly.

```python
@gui(no_save=('index',))
def options(input_value, choices=(), index=None, width=0.0, height=0.0, draw_state=None, cache=None, event=None):
    ...
    draw_state.index = index            # kept for the next run; writing the same value costs nothing
```

- State is saved with the app's session and restored on the next launch,
  including size, position and scroll. List what must not be saved in
  `no_save=` (a popup's selection, a drag in progress, handles).
- Hover, a held button and the keyboard are not state of yours: `event` holds
  them (`event.is_hovered()`, section 6).
- A value the caller passes wins over the state on every run it is passed.
- **`draw_state` reads every parameter**, whoever supplied it:
  `draw_state.choices` or `draw_state.input_value` gives what the caller
  passed as readily as what the view keeps. The value is the one parameter a
  `return` can write; in every other way it is a parameter like the rest.
- **A passed value is read through, never copied.** `draw_state.input_value`
  goes to the caller's own value, so the state does not keep a model or a
  tensor alive, does not save it, and does not fall back to it once the
  caller passes nothing. It can be read for as long as the view is declared,
  also before its body has run; in an immediate view (`use_cache=False`) only
  while its body runs, and `AttributeError` otherwise. A cached view that is
  gone reads its own value again. A write while a value is passed
  (`draw_state.input_value = x`) is kept underneath: the read still gives the
  caller's, and the write shows once the caller passes nothing. (A passed
  keyword argument is still copied into the state and saved, as of
  2026-11-17.)
- **A parameter nobody passes needs no default.** Its annotation builds it,
  once per view, and it is state from then on, the value like any other
  parameter:

  ```python
  @gui
  def draw_thing(count: int, items: list[str], clock: Clock, note):
      ...         # 0, [], Clock() and None; the same list and the same Clock on every run

  draw_thing(name='thing')
  ```

  - **A view takes what its type builds.** A view that draws a type must
    work from the value that type's constructor gives with no arguments
    (`()`, `[]`, `{}`, `''`, `0`), since that is what it is handed when
    nothing is passed. Where that value is not yet a usable one, the view
    upgrades it and returns the result as an edit (`(True, value)`), so the
    state or the caller keeps the upgraded value: `draw_color_picker()`
    starts from `()` and fills it up to a colour (`whole` in
    [color_picker_view.py](../meltygui/view/common/color_picker_view.py)).
  - A parameter without a type is None. So is one whose type builds nothing:
    `object`, `Any`, `int | None`, an abstract class (`constructor` in
    [gui_prototype.py](../meltygui/core/rendering/gui_prototype.py)).
  - **A type that needs arguments is asked for.** Where `Camera(zoom)` cannot
    be built from nothing, the view shows `draw_function(Camera)` in its own
    place (section 12): the constructor's parameters and a button. What the
    button builds is the view's state, and its body runs from then on. The
    call returns `(False, None)` until then. A caller that passes a `Camera`
    never sees the form.
  - What is built is saved with the session as far as the session can save it
    (numbers, text, lists, dicts, `DictConversion`). Any other object is built
    again at the next launch, or asked for again.
  - A type whose constructor raises fails the call, with a `TypeError` that
    names the view and the parameter.
  - Framework names (rule 2 of section 2) are the framework's to fill, not
    built.

  Worked example: [examples/gui_function.py](../examples/gui_function.py).
- **The view's value is state like any other when nothing is passed**: its
  default at first, or what its type built, then what the view wrote. A returned edit is that write,
  so a view can be prototyped with no model at all and given one later:

  ```python
  @gui
  def count(value: int = 0):
      if imgui.button(f'Count {value}'):
          return True, value + 1          # the same as draw_state.value = value + 1

  count(name='clicks')                            # the view's own count, saved with the session
  changed, Model.clicks = count(Model.clicks)     # later: the app's; the edit is the caller's to keep
  ```

  A value annotated with a `DictConversion` class is injected the same way
  when nothing is passed (`def picker(selection: Selection = None)`). An edit
  to a value the caller passed is the caller's to keep: `draw_state` reads it
  until the caller has answered, and the view does not own or save it. Worked example: [examples/gui_value_name.py](../examples/gui_value_name.py).
- No ad hoc fields on `draw_state`: only declared parameters.
- This is state of one view: its size, its scroll, its selection. What the
  app is about (its documents, its layout, its settings) is the app's.

**The app's state is a `@save` class.** The class is the state: there is no
instance, its attributes are the fields, and the values in its body are what
a first launch starts from.

```python
from meltygui import os_window, save


@save
class Todo:
    items = {'1': {'title': 'Write the guide', 'done': True}}
    filter = 'All'
    next = 2


@os_window
def todo(width=None, height=None, cache=None):
    picked, Todo.filter = dropdown(Todo.filter, name='filter', choices=FILTERS)
    items(Todo.items, name='items', show=Todo.filter)
```

- It is saved when the app closes, in a pickle of its own beside the module
  that defines the class, named after the class: `Todo.pkl` next to
  `gui_todo.py`. One store, one file, next to the code it belongs to.
  `@save('items.pkl')` names the file; an absolute path puts it elsewhere.
  Nothing else to name: no `app_id`, no base class, no call.
- It is read where the class is decorated, so the saved values are there for
  every line below the class. What its values are instances of is defined
  above it.
- The public plain attributes are saved. A name that starts with `_`, a
  method and a property are not. A class in the body is saved with it
  (`Look.Editor.tab_width`).
- A value edited in place is saved as it is: `draw_tiles(Tiles.tree)` edits
  the dict and the layout comes back, sizes included.
- The root passes the parts on, like any model; a view does not reach for
  the class itself.
- A field added later starts from its default; one that is removed is dropped.
  A pickle that does not load is moved aside (`Todo.pkl.broken-<time>`) and
  the app starts from the defaults.
- **`@save(to_code=True)`** keeps the class in its own source instead: on
  close, each value that changed is written over its default in the file.
  For what belongs in the code, such as a window's start size or a font size
  the developer tunes while the app runs. The values are literals (numbers,
  texts, `True`, `False`, `None`, `Enum` members, dataclass objects, lists, tuples, dicts, sets), each assigned
  once at the top of the class. The layout of a
  field is kept: a changed number or text is written where it stands, and
  the line breaks and comments around it stay. New code gets a default
  layout, as does a field in which a list or dict grew past its line:
  numbers and texts share a line, anything
  else has its own, and a dict inside is opened a key a line (`wrap` in
  [tree_model.py](../meltygui/model/tree_model.py); levers `WIDTH`, `TAB`).
  A default that was edited in the file while the app ran is left as it is,
  and stderr says so. An expression in the file (`2 / 3`, `Mode.FAST` inside
  a dict) stays while its own value is unchanged; once it changed, its literal
  replaces it and stderr says so. An `Enum` member is written by its name
  (`Mode.FAST`), which the file has to know: import the class by name
  (`from modes import Mode`), not through its module. A dataclass object is written into its constructor
  call, each argument where the call gives it (`Point(5, y=6)`); one the
  file has no call for is written whole (`Point(x=5, y=6)`).
- This is the one way an app keeps state. `meltygui.persisted(...)` and a
  `DictConversion` held as the app's model are how older apps did it: they
  still work, new code uses neither.

How it works, and its levers: [app_save.py](../meltygui/core/runtime/app_save.py).
(Run on 2026-11-14, each from a copy in a temp folder: the example and
`~/Desktop/tile-view` over a relaunch, and a `to_code` class written back on
close.)

## 6. Input

Use `draw_button` for buttons. This excerpt illustrates how a custom interactive surface subscribes to events.

```python
@gui(cursor=mouse_cursor.HAND)
def swatch(input_value: tuple, width=0.0, height=0.0, event=None):
    pressed = event.left_mouse_down()
    face = HOT if event.is_hovered() else FACE
    ...                                             # draw the box in `face`
    return pressed, input_value
```

How to read `event`:

- **A name that starts with `is_` is a state.** It holds until it changes:
  `is_hovered()`, `is_focused()`, `is_left_mouse_held()`.
- **Every other method says what happened since the view last ran.** It is
  true in the run that follows and false again in the next:
  `left_mouse_down()`, `left_mouse_clicked()`, `mouse_moved()`.
- **The rest are plain attributes**: `x`, `y`, `dx`, `dy`, `total_dx`,
  `total_dy`, `clicks`, `ctrl`, `shift`, `alt`.

| Ask | It says |
| --- | --- |
| `left_mouse_down()` | The left button went down over the view. |
| `left_mouse_up()` | It was released, wherever the pointer is by then. |
| `left_mouse_clicked()` | It was released where it was pressed: a click, told on the release. |
| `left_mouse_double_clicked()` | It went down for the second time in a row, told on that press. `clicks` counts on to 3. |
| `left_mouse_drag()` | The pointer moved with the button held. `x`, `y`: where it is, also outside the view. `dx`, `dy`: how far it went since the last run. `total_dx`, `total_dy`: since the press. |
| `left_mouse_held_outside()` | Once a frame while the button is held and the pointer rests outside the view: a selection dragged past an edge keeps scrolling. |
| `is_left_mouse_held()` | The button is down since a press over the view. |
| `right_mouse_...`, `middle_mouse_...` | The same seven for the other buttons. |
| `is_hovered()` | The pointer is over the view. The view runs when that begins and ends, not for the moves between. |
| `mouse_moved()` | The pointer moved over the view with no button held; `x`, `y` say where. The view runs for every such move: for a list that selects the row under the pointer. |
| `mouse_wheel()`, `mouse_wheel_horizontal()` | Wheel steps no scroll view took, as a number (0.0: none). |
| `scrolled()` | A scroll view under the pointer, this one or one inside it, was scrolled by the wheel. |
| `keys()` | The key presses and repeats in order, as `(key, mods)`, for the view with the keyboard. `key` is a `KEY_` constant of `meltygui.core.windowing.window_constants`. |
| `key_down(key)` | Whether that key is among them. |
| `text()` | What was typed, as one string. |
| `is_focused()`, `focus_gained()`, `focus_lost()` | The view has the keyboard, was given it, lost it. |
| `x`, `y` | The pointer in the view's own coordinates, as of the last button, drag or hover the view was told. |
| `ctrl`, `shift`, `alt` | The modifiers held then. |

The vocabulary and its exact rules are the text of
[event.py](../meltygui/core/input/event.py); who is routed what is
[gui_imgui_input.py](../meltygui/core/rendering/gui_imgui_input.py).

**Asking is subscribing.** There is no list of events beside the body. A view
runs when something its body has asked about happens, and for nothing else:
the swatch above runs for a left press or release and when the pointer enters
or leaves, never for a move inside it or a key.

- **Ask at the top of the body, on every run**: before any `return`, and not
  behind a condition that only input can make true. What was never asked is
  never routed. Keys most of all: a left press gives the keyboard to the view
  under it that had asked for keys before that press, so a field that asks
  only once it is open never gets them (`number` in
  [value_view.py](../meltygui/view/common/value_view.py) asks first, then decides).
- **A view that only paints is `listen=()`**: it runs when its arguments
  change and never for input. A view that has neither `event` nor `listen=()`
  is run by raw pointer samples, which is what an ImGui widget in it needs
  (section 9); give every view of your own one or the other.
- **A view with no `event` pays nothing for the ones that have it.** With no
  view in the app that takes input a frame pays one dictionary truth test.
- The root under `use_cache=False` has no `event`: input belongs to views.
- **`cursor=`** on the decorator sets the pointer's shape over the view
  (`mouse_cursor.HAND`, `TEXT`, `RESIZE_EW` from `meltygui.core.input`).
- **The keyboard** goes to a view by a left press on it, or by
  `cache.focus.take(cache.current)`; a popup that asks for keys takes it while
  it is open (section 7).

**The window's gestures are not yours.** A left drag moves the window the view
is in, a right drag resizes it.

- Asking about the left button takes the left drag away over the whole view,
  so ask only when the view has a left gesture of its own. When that covers
  less than its box say where, on every run:
  `event.reach(left, top, right, bottom)` in the view's coordinates (the chip
  of `draw_bool`). The rest of the box still moves the window.
- A container never asks about a button to catch presses on its rows: the
  rows do.
- Nothing takes the right drag. An action on the right button is
  `event.right_mouse_clicked()`, on its release. A view that asks only about
  the right button leaves the left drag to the window. A menu of options on
  the right click is `@context_menu` (section 7).

**ImGui widgets.** Views that ship in `meltygui/` use none: they draw with
the draw list and take input from `event`, and new views should do the same.
In an app's own view `imgui.button`, `checkbox`, `slider_float`,
`input_text`, `imgui.combo` and ImGui's popups and tooltips are supported,
also when the view is cached (section 9). Not usable yet inside a cached
view: `begin_child` (bug `fb94b9e2eed2`, it can abort the app). A dropdown
is section 7, a scrolling area section 8.

## 7. Popups

A list under a button, a picker, a menu: an ordinary view called with
`popup=<open event>`. Nobody keeps an open flag.

```python
@gui(cursor=mouse_cursor.HAND)
def dropdown(input_value, choices=(), width=0.0, height=0.0, event=None):
    pressed = event.left_mouse_down()
    face = HOT if event.is_hovered() else FACE
    picked, value = options(input_value, name='options', popup=pressed, choices=choices, movable=True, resizable=True,
                            initial={'left': 0.0, 'top': height + 2.0, 'width': width, 'height': len(choices) * pitch()})
    ...                                             # draw the box in `face`, and `value`
    return picked, value
```

- `popup=` takes an event (true on the run of the press), not a flag that
  stays true. `initial=` is in the caller's coordinates.
- A popup is a window like any other: it opens where `initial=` puts it, at
  that size, and then a left drag on its empty space moves it and a right drag
  resizes it; the next opening is where it was left. One that has to stay on
  its anchor passes `left` / `top` (and a size) on every run instead, which
  also keeps it inside the surface; one placed by `initial=` is not moved
  inside.
- The popup view is any `@gui` view. It closes itself after a pick with
  `cache.focus.close()` and returns `(True, choice)` from that run.
- A press outside, Escape and a second press on the anchor close it; the
  framework does that, and keeps it on screen.
- A popup whose body asks for keys (`event.keys()`, `event.key_down(...)`)
  has the keyboard while it is open and gives it back as it closes. One that
  asks for none leaves the keyboard where it is.
- Per opening state is a `no_save` parameter: it is its default again on each
  opening (`index` in the example's `options`).
- **A submenu is a popup the list calls for its selected row**, keyed by the
  row: `options(value, key=text, popup=opened, choices=choice, left=width,
  top=index * line, ...)`. A pick in it comes back as the call's return; when
  another row is selected the call is no longer made and the submenu closes.
  `options` in [choice_view.py](../meltygui/view/common/choice_view.py) is the
  worked example.
- Until `9ed33b19b8e3` is fixed, draw the anchor after the popup call, from the
  value it returned (section 14).

Rules and nesting: [Temporary popups](GUI_PROTOTYPE.md#temporary-popups).

**A context menu** is `@context_menu({label: function})` above `@gui`. Nothing
else is written: no event, no popup call, no open flag.

```python
from meltygui import context_menu, gui, imgui

def delete(input_value, items):         # the note's key, and the dict its list passed it
    del items[input_value]

@context_menu({'Delete': delete, 'Say hello': lambda: print('hello')})
@gui
def note(input_value: str, items: dict = None, width=0.0, height=0.0):
    ...

@context_menu({'Add a note': add})
@gui(scroll=True)
def notes(input_value: dict, width=0.0, height=0.0):
    step = imgui.get_text_line_height() + SPACE     # a note, at the font in force
    for at, key in enumerate(input_value):
        note(key, key=key, items=input_value, left=0.0, top=at * step, width=width, height=step)
```

- A right click shows the options of the view under the pointer, then those of
  each view around it, innermost first, a line between two views' options: a
  note's `Delete`, then the list's `Add a note`. So give each thing that has
  options of its own a view of its own.
- **An option's function is given what it names** of its view's parameters:
  the value (`input_value`, also when the caller passed it), any other
  parameter (`items`), `draw_state`, `cache`. One that takes nothing is just
  called. A name the view does not have keeps the function's default, and is
  an error without one. To reach something of the view around it, pass it
  down as an argument (`items=` above).
- **A dict of options in place of a function is a submenu**, to any depth:
  `{'Delete': delete, 'Move': {'Up': up, 'Down': down}}`. Its row has a
  chevron; the pointer, Right or Enter opens it beside the row, Left closes
  it. Its functions are given what they name like any option's.
- After a pick the option's view and the views around it run again, so an
  option may change the model in place. Keep the dict of options a module
  constant, as written above the view.
- It opens on the release of the button: a right drag still resizes. The
  pointer or the arrows and Enter pick; a press outside or Escape closes it.
- Of a view that uses the right click itself (`event.right_mouse_clicked()`)
  and a view with a menu, the one nearer to the pointer takes the click.
- A view without a menu costs nothing for the ones that have one.
- An immediate view (`use_cache=False`) has no menu, except the root of a
  window: its options are the last section. Its functions get `cache` only.

Worked example: [examples/gui_context_menu.py](../examples/gui_context_menu.py).
How it works: [Context menus](GUI_PROTOTYPE.md#context-menus).

## 8. Lists and scrolling

```python
@gui(scroll=True)
def items(input_value: dict, show='All', width=0.0, height=0.0):
    shown = [key for key, item in input_value.items() if ...]
    changed, step = False, pitch()
    for at, key in enumerate(shown):
        edited, _ = row(input_value[key], key=key, left=0.0, top=at * step, width=width, height=step)
        if edited:
            changed = True
    return changed, input_value
```

- `scroll=True` makes the view a viewport. Its children are placed in content
  coordinates (`top=at * step`). The wheel scrolls it and the offset is saved.
  If the content shrinks, the saved vertical offset stops at the new bottom.
  An explicit `scroll_offset=` stays under the caller's control.
- One child view per thing that changes alone. Measured on the example: a
  scroll runs no body except rows shown for the first time, an added item runs
  the list and the new row, a keystroke runs its row and the list.
- What the viewport's own body draws does not scroll. Scrolling content is
  child views.
- Thousands of rows: declare only the rows near the viewport (read
  `scroll_offset`, and ask `event.scrolled()` so that a scroll runs the view),
  as `draw_collection` does ([dict_view.py](../meltygui/view/common/dict_view.py));
  the frame then does not depend on the size of the data.

## 9. What runs a view

A cached view's body runs when one of these happens, and otherwise its last
output is shown again:

| Cause | Detail |
| --- | --- |
| An argument changed | Numbers, strings and bools compare by value. Every other object compares by identity. |
| A child returned `changed` | The parent runs to receive it and returns it upward. |
| A view returned an edit | Melty checks the caller's value on the next frame. A group can simply return its new selection even when it drew the previous one. |
| Its state was written with another value | `draw_state.name = value`. |
| Something its body asked `event` about happened | Section 6. |
| `cache.invalidate(obj)` | For an object changed in place by code outside the views that show it. |
| `cache.wake(node)` | From any thread (section 11). |
| A drag of its dividers ended | Only for a view that asked a `columns` / `rows` layout for its `sizes()`, and only if the drag left other sizes. |

What follows from the first row:

- **A tuple, list, dict, lambda or bound method built in the caller's body is
  a changed argument on every run.** Keep such arguments as module constants
  or state (`FILTERS` in the example).
- **An object edited in place is not a changed argument.** When a view made
  the edit, its `(True, obj)` return is enough. When other code did (the root
  after a button press, a model's method), call `cache.invalidate(obj)`:

  ```python
  if added:
      Todo.items[key] = {...}
      cache.invalidate(Todo.items)      # `cache` is a parameter of the root
  ```

- Never repair a stale view with `use_cache=False`, `live=True` or a state
  write on every run. Find the missing cause above.
- **A divider drag runs the views it resizes, not the view that declared the
  layout.** A view that keeps the sizes of its cells in its value asks for
  them, `layout.sizes()`, and runs once when the drag ends: `place` in
  [tiles_view.py](../meltygui/view/common/tiles_view.py). Drawing of your own inside
  a cell (anything but child views and nested layouts) makes the layout one
  that is recaptured on every frame of a drag, and its owner runs each time.
- The root in the example is `use_cache=False`: it runs on every frame the
  window draws, so it may read the model directly. That is for the root only.

**ImGui widgets keep their view running.** A cached view that holds an ImGui
item runs when the pointer enters and leaves it, on a press, on every frame
while a button or key is held on an active item or while a text field has the
keyboard, and on the release. It gets no run on the frame after the release;
a view that needs one asks with `cache.wake_next(cache.current)` (not run
here). The mechanism is `ImGuiInput.process` and `finish` in
[gui_imgui_input.py](../meltygui/core/rendering/gui_imgui_input.py).

## 10. Drawing

Draw the view as you normally would. A caller can style a view that knows
nothing about styling. The view can measure styled text and available
space. It should settle with the same inputs and keep drawing, scrolling
and input aligned. See the [design rationale](GUI_STYLING_REVIEW.md#design-direction)
and [working examples](GUI_STYLING.md) for relative properties, selectors,
view swaps and shader effects.

For a look you want to tune, prefer a [style class](GUI_STYLING.md#use-a-class-as-a-live-style).
Keep [`draw_any(dusk)`](#code-and-controls) outside `with style(Dusk):`
so only the preview changes.

```python
FACE = (0.20, 0.24, 0.30)                                            # r, g, b[, a]: a colour is floats
TEXT = (0.92, 0.94, 0.96)

draw_list = imgui.get_window_draw_list()
draw_list.add_rect_filled(0.0, 0.0, width, height, FACE, 5.0)        # x0, y0, x1, y1, colour, radius
draw_list.add_text(PAD, (height - imgui.get_text_line_height()) * 0.5, TEXT, label)
```

- Also: `add_rect(x0, y0, x1, y1, colour, radius, 0, thickness)`,
  `push_clip_rect(x0, y0, x1, y1, True)` / `pop_clip_rect()` around text that
  may overflow, `imgui.calc_text_size(text).x` to measure.
- A view's background is `tint=(r, g, b, a)` on the decorator or the call.
  Use `style(background=(0.1, 0.0, 0.0, -0.5))` to raise red and reduce opacity.
  Use `style(radius=8)` to add eight pixels, or `radius=(8, 8, 0, 0)` to round just the top further.
  See [relative rules](GUI_STYLING.md#write-relative-rules) for nested colours and corners.
- **Draw normally with ImGui.** Flowing text can move the cursor by its
  styled size. Recompute layout from the available space and current content
  so identical inputs yield identical sizes on every frame.
- **A font is relative to the font around it** (`style` from `meltygui`): above a view
  (`@style(...)` over `@gui`) for that view and every view inside it, or around a part
  of a body.

  ```python
  style(font_size=-2)                                       # two points smaller throughout
  style(font_size=lambda parent, delta: parent + delta - 1)  # step down one point per nested fill
  with style(font_size=lambda parent: parent + 2):           # 2 larger than the text around it
      imgui.text('Header')
  imgui.text('Sub heading')
  style(weight=lambda parent, delta: parent + delta + 100)   # the same for the weight, drawn with the nearest face
  ```

  `parent` is the size in force around it, as styled; `delta` is how much larger the
  code wrote this font, 0 unless it pushed one. The rule is asked where a font comes
  into force and on opaque fills. A view or block sets the font for bare text.
  Each nested box steps from the box beneath it, even within a single view.
  A pushed font keeps its written offset on the box. `imgui.text_wrapped`
  uses the room inside the box's margins. Text placed directly with
  `draw_list.add_text` stays at the coordinates you give it and reserves no
  space. Sizes are in points and icons scale with the font.
  Numbers are signed offsets, including the numbers in lists. Only font selection
  limits size to 4 to 96 points and weight to 100 to 900. A
  rule that answers None leaves the font as written. What is no number, list of
  numbers or rule (a string) is a `TypeError`.
- **The typeface is relative too, and text sits on stops** that are written once:

  ```python
  # set once, at the root: the stops, heading end first
  @style(font=['Playfair', 'DejaVu Sans', 'JetBrains Mono'],
         font_size=[14, 4, -2, -5],
         weight=[300, 200, 0])
  @os_window
  def app(): ...

  # Nested fills step through the same lists. The last stop holds.

  with style(level=lambda parent: parent - 1):     # one stop toward the header from the text around it
      imgui.text('Header')
  with style(level=lambda: 0):                             # the header stop, wherever this is
      imgui.text('Title')
  style(level=lambda parent: parent + 0.5)         # half a stop per view instead of one
  style(font='JetBrains Mono')                     # a family alone, without stops
  ```

  A list for `font`, `font_size` or `weight` is its stops. The lists can differ in length,
  and a shorter one holds its last value. One given as a number or a rule stays
  independent of the level. `level` is the place on the stops, relative as `font_size` is:
  a number shifts the place and a rule returns a place. Without it each view
  advances one stop for layout. For drawing, a child on a fill takes that fill's
  place. Its own opaque fills advance from there. A block or a pushed font keeps the place.
  Place 0 is where the stops are written: the decorated view's own text, or a block's
  own text. Between two stops
  size and weight blend (`level=1.5` is halfway) and the typeface switches at the
  midpoint; the place is held within the stops. A face is a name: looked up in the
  shipped fonts (`'DejaVu Sans'`, `'JetBrains Mono'`), then as a file path, then in the
  system's fonts, and baked on first use, with nothing to register. A face rule sees
  the family around it. The worked example is
  [style_level_demo.py](../../cleanslate/style_level_demo.py).
- Icons are Font Awesome glyphs written as literals in f-strings.
- Colours and sizes are constants at the top of the file, each with a comment
  saying what it changes. A family of views that should follow a tint builds
  its colours from it (`look` in [value_view.py](../meltygui/view/common/value_view.py)).

## 11. Threads and slow work

Nothing slow in a body: the budget is 8.33 ms for the whole frame. Work goes
to a thread that writes plain fields and then runs the view that shows them:

```python
@gui(listen=(), no_save=('started',))
def uptime(input_value: Clock, started=False, draw_state=None, cache=None):
    if not started:
        node = cache.current
        input_value.start(lambda: cache.wake(node))     # the thread calls this after each result
        draw_state.started = True
```

- `cache.wake(node)` is the only thing a thread may call on `cache`.
- A model read by several views wakes its readers itself with `Readers`
  ([GUI_PROTOTYPE.md](GUI_PROTOTYPE.md#results-from-other-threads); not run
  here).
- What a feature starts (a thread, a process) it also stops, at its own
  action and at exit.
- **A GPU resource is owned by the view that draws it.** Declare a parameter
  typed with a small class that holds it (`picture: Picture`, built once per
  view, section 5), list it in `no_save=`, and end it with
  `cache.on_retire(cache.current, picture.close)`: the callback runs on the
  render thread when the view is retired or the window closes. `field` in
  [color_picker_view.py](../meltygui/view/common/color_picker_view.py) keeps an fp16
  texture this way and bakes it again only when its hue changes.

## 12. Public views: publish what you build, use what exists

Most views are public. Unless a view only makes sense inside one app, it is
part of the library, and every app gets it from one namespace:

```python
import meltygui

changed, model.gain = meltygui.rust.draw_float(model.gain, name='gain', left=8.0, top=8.0, width=160.0)
```

- **Name**: `draw_<thing>` (`draw_bool`, `draw_collection`). A helper view
  that only serves one public view keeps a short plain name in that view's
  file (`branch` and `end` in [dict_view.py](../meltygui/view/common/dict_view.py)).
- **Home**: [meltygui/view/common/](../meltygui/view/common/), as
  `common/<thing>_view.py`. The default views (`@is_default_for` above
  `@gui`, what `draw_any` draws a value with) and the common widgets are all
  in that one folder.
- **Publish**: run `.venv/bin/python stubs.py`. It finds every module-level
  `@gui` function named `draw_<thing>`, rewrites `VIEWS` in
  [rust.py](../meltygui/rust.py) and the stubs the IDE completes from.
  Nothing is imported until the name is first used.
- **Parameter hints**: `meltygui/rust.pyi` declares each view as a caller
  sees it: its own parameters (every one optional, with the default the
  source gives), then the names any `@gui` call takes for the framework
  (`name`, `key`, `left`, `top`, `width`, `height`, the four `min_` / `max_`
  sizes, `initial`, `popup`, `melty_window`, `movable`, `resizable`, `scroll`,
  `scroll_offset`, `content_offset`, `tint`, `return_extras`). That list is
  `FRAMEWORK` in `stubs.py`; `draw_state`, `cache`, `event`, `canvas` and
  the like are for the body and are left out. Run `stubs.py` again after
  changing a view's signature or docstring (`tests/test_stubs.py` fails
  until then).
- **Use**: an app writes `meltygui.rust.draw_thing(...)` or
  `from meltygui.rust import draw_thing`. Library code imports the defining
  module.
- **A view's file imports through the package** (`from meltygui.view.common.value_view
  import look`), never a neighbour by its bare file name (`from look import
  PAD`). A bare import only resolves when the script's own folder is on the
  path, so nobody else can import the view.

What is there already:

| Need | Use |
| --- | --- |
| A bool, number or line of text to edit | `draw_bool`, `draw_int`, `draw_float`, `draw_str` from `meltygui.rust` |
| Any value, nested dicts and lists, dataclasses | `meltygui.rust.draw_any(value, name=...)`; a view of your own for a type, a key name or a shape is `@is_default_for(...)` above `@gui` |
| Code or long text | `draw_editor(Source(path))`, from `meltygui.rust` ([NATIVE_EDITOR.md](NATIVE_EDITOR.md#using-draw_editor)) |
| Editable properties, settings or code as a tree | `draw_any(source)` for the file, `draw_any(source["Knobs"])` for one branch after loading ([example](../examples/gui_editor_tree.py)) |
| A button | [Toolbar example](#code-and-controls) with `pressed, _ = draw_button('Run', width=None)` |
| A function to call with arguments the user edits | `ran, _ = draw_function(fit, name='fit')` from `meltygui.rust`: its parameters as values (`draw_any` of a dict the view keeps, each starting at its default or what its type builds) and a button that calls it, in that run, so only for a call that returns at once. `ran` is true in the run of a call that returned; what it returned is the view's `result` (`ran, _, state = draw_function(fit, return_extras=True)`, then `state.result`); an exception appears in a floating window. A class is called the same way and builds an instance ([function_view.py](../meltygui/view/common/function_view.py)) |
| A row of choices | [`draw_tabs(value, options=items)`](#tabs) from `meltygui.rust` |
| One of a few choices | `draw_dropdown(value, choices=CHOICES)` from `meltygui.rust`. `CHOICES` is a sequence of the choices (`label=` names those that are not text) or a dict `{label: choice}`; in a dict a value that is a dict is a submenu, to any depth, and the value is the leaf picked ([choice_view.py](../meltygui/view/common/choice_view.py)) |
| Tiles the user splits and joins from their corners, as in Blender | `draw_tiles(tree, name='tiles', views=VIEWS, width=width, height=height)` from `meltygui.rust`; `VIEWS` is a module tuple of `@gui` views of a tile's dict, and each tile picks one from a dropdown in its head; the tree is plain dicts and may start as `{}` or bare nested `{'cells': [{}, {}]}` (ids, axes and sizes are filled in); a divider drag runs only the resized tiles, and `draw_tiles` once at its end to write the sizes; no cell goes around it: where it ends on the window's edge a divider pushed against that edge resizes the window, and given a `width` / `height` elsewhere it keeps them and the push moves the window's left / top edge; `width=None` / `height=None` wraps it to its tiles' minimums ([tiles_view.py](../meltygui/view/common/tiles_view.py)) |
| A member of an `Enum` | `changed, mode = draw_enum(mode, name='mode', width=240.0)` from `meltygui.rust`, and what `draw_any` draws one with: the members side by side, the current one lit, a press picks. `IntEnum` and `StrEnum` stay what they are; a `Flag` holds several, each flipped by a press; members that do not fit the width are a dropdown; `width=None` is as wide as the row ([enum_view.py](../meltygui/view/common/enum_view.py)) |
| A colour to edit | `changed, tint = draw_color(tint, name='tint', width=60.0)` from `meltygui.rust`: a chip, and a press opens the picker under it. `draw_color_picker(tint, ...)` is the picker by itself, sized like any view: its field keeps its shape and is as large as a size that was given lets it be; a height that wraps (`height=None`) is the picker's fixed least, a width that wraps is as wide as the colours of the hue (`extent(len(tint))` of its file is the size for a popup). A colour is an extended sRGB `(r, g, b)` or `(r, g, b, a)`, tuple or list: the picker covers Rec. 2020 and, above white, up to `headroom=` times white (32, five stops); `hardware_max=` and `sdr_white_max=` tell it, in nits, the panel's peak (nothing brighter is drawn) and SDR white at full brightness (where the display does not say); `selector=` picks its field: `meltygui.HDR` (the default, one Rec. 2020 square under the HDR band), `meltygui.SRGB_PLUS` (the sRGB square with Rec. 2020 beside and HDR above) `meltygui.SRGB` (the sRGB square alone) `meltygui.PERCEPTUAL` (Oklch: lightness up, chroma across, the field shaped like the hue's gamut) or, as an experiment, `meltygui.DYNAMIC_PERCEPTUAL` (the same in JzCzhz from the nits the panel emits, so the shape follows the desktop's brightness) ([color_picker_view.py](../meltygui/view/common/color_picker_view.py), [examples/gui_color.py](../examples/gui_color.py)) |
| A texture behind a view's content | `draw_texture('grid', name='back', left=0.0, top=0.0, scale=24.0)` from `meltygui.rust`, called first in the body: a pattern tiled over the view. The kinds are 'points', 'lines', 'grid', 'triangles', 'quads' and 'noise'; each takes `color=`, `scale=` (pixels from one mark to the next), `size=` (pixels across a point or a line) and `angle=` (degrees), and `tint=` gives it a fill. It takes no input, and bakes only when the kind, scale or size changes ([texture_view.py](../meltygui/view/common/texture_view.py)) |
| A popup of your own, a picker | Section 7; [examples/gui_popups.py](../examples/gui_popups.py) |
| A right click menu on a view | `@context_menu({label: function})` from `meltygui`, above `@gui` (section 7) |
| A whole standalone ImGui app as one view | `gui_module('app.py')` ([gui_module.py](../meltygui/core/rendering/gui_module.py)) |

## 13. Style and finishing

- Beautiful, concise, fast, self explanatory. One clean term per name.
- **Not terse.** Concise means no wasted code, not the fewest characters. One
  step per line, each with a name that says what it is. No `^=` or `!=` used
  as logic on booleans, no chained conditional expressions, no several
  assignments packed into one tuple line, no conditional expression used as a
  statement. Write `if pressed: on = not on`, not `on = value != flipped`.
- **Floats are written `0.0`, `8.0`, `0.5`**, never `0.`, `8.` or `.5`.
- **No trailing commas** after the last argument or element.
- A module docstring that says what the file is, how to run it and where its
  parts are. Constants at the top as the levers. Comments say how to change
  the code, not what the next line does.
- No U+00B7 in UI text or comments.
- One file per feature; a second file when a second user appears.
- A framework gap goes to the bug tracker (project `meltygui`) with steps and
  the code that shows it. Say so in your report.

**Check it before reporting.** Run the app on a reserved agent desktop with
a home of its own (Running, at the top), and look at screenshots:

1. It draws, and fills the window to the bottom edge.
2. Every control does its job, and what it shows afterwards is the new value.
3. Idle costs nothing: with a `print` at the top of each body, no view runs
   while nothing happens, and an edit runs only the views it concerns.
4. A left drag on empty space of the view moves the window it is in. An OS
   window whose root has no `columns` / `rows` layout only moves by its title
   bar for now (bug `78d4ccd04ec6`), so test this with the view in a floating
   window (`melty_window=True`): drag its empty space and compare two
   screenshots.
5. Close it and start it again: state that should persist did.
6. A public view imports from anywhere: from another folder,
   `python -c "from meltygui.rust import draw_thing"` succeeds.

Report what you saw in the screenshots, which backend it ran on, and what you
did not check.

## 14. Known traps

| Trap | Until fixed |
| --- | --- |
| `begin_child` in a cached view (`fb94b9e2eed2`) | `scroll=True` |
| The view that opened a popup is not run again with the pick (`9ed33b19b8e3`) | Draw after the popup call, from its return |
| A pick in a popup opened from a popup (a submenu) runs the outer popup and its caller twice in that frame (`1bd0b2d648ed`) | The value is right. With `Toggles.developer_mode = True` the double render mark shows for a second. |
| A left drag on an OS window's body does not move it unless the root holds a `columns` / `rows` layout (`78d4ccd04ec6`) | Drag the title bar |
| A view larger than 8192 px raises (`c3b99fd82886`) | Child views in a scroll view |
| The wheel carries no modifiers and a scroll view takes it first (`c1cc6c3481b5`) | No Ctrl+wheel zoom yet |
| Bad input or a Python exception during rendering | Show the error in a local floating view with `melty_window=True` so it takes no layout space. Continue drawing wherever possible. A bad style property leaves the other properties and the contents of the block intact. |
| In a venv Hub built (uv's Python has no `os.memfd_create`) no pointer shape can be set, and the app can exit when the pointer comes back into the window after leaving over a `cursor=` view (`a6e9307b63b6`) | Keep `cursor=`; test with `~/Desktop/meltygui/.venv/bin/python` |
