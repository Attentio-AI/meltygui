# Compare two views

Run `.venv/bin/python tools/editor/linked_scroll.py`. Type or wheel
on either side. Change sides in a green insertion or red deletion and scroll
back. The shorter side pauses until both have reached the same line.

```python
from meltygui.rust import draw_diff

# In a @gui body, with two Source objects
draw_diff(before, after)
```

Edits write through to the underlying Source, including edits to files.
Use `Source(path)` for a file. Both editors compare whole files when given
scopes such as `Source(f)`. Historical revisions stay read-only. The returned pair describes the first
Source. Both documents can change in place.

Pass `mark=your_function` to choose how changes appear. The overlay calls it once
for each visible `insert`, `delete` or `replace`. Each span has its Source, zero-based half-open
line range `first:stop`, editor box `(x, y, w, h)` and displayed `top` and
`bottom`. A missing range has zero height. A marker can call any @gui view.

```python
def mark(kind, old, new):
    from meltygui.view.common.diff_view import draw_ribbon
    from meltygui.rust import draw_button
    draw_ribbon(kind, old, new)
    x = (old.box[0] + old.box[2] + new.box[0]) / 2
    y = (old.top + new.top) / 2
    delta = (new.stop - new.first) - (old.stop - old.first)
    hit, _ = draw_button(f'{delta:+}', key=(old.first, new.first),
                         left=x-22, top=y, width=44, height=24)
    if hit:
        print(kind, old.first, new.first)
```

To copy one change from left to right, replace the print inside
`if hit:` with an edit of the destination document.

```python
before = old.source.text.split("\n")
after = new.source.text.split("\n")
after[new.first:new.stop] = before[old.first:old.stop]
new.source.put("\n".join(after))
```

## Use another producer

Run `.venv/bin/python examples/point_pair.py`. Drag either cloud to orbit,
hover a point to trace its partner and double-click to reset. The orange
trails show the displacement between projections. Each cloud stores the
coordinates it already computed in a typed `points: dict` with
`no_save=('points',)`. The overlay joins them by sample ID.

```python
from meltygui import columns, gui, imgui


@gui
def draw_pair(before: dict, after: dict):
    left, right = columns(("before", "after"), mins=180, padding=0)
    with left:
        _, _, a = draw_cloud(before, return_extras=True)
    with right:
        _, _, b = draw_cloud(after, return_extras=True)
    draw_motion(a, b, left=0., top=0.)
```

Click a sample to pin its link, then drag a cloud or the divider. Click
the sample again to unpin it. For a simpler overlay that only follows
the hovered sample, use the first two coordinates of each point.

```python
@gui(listen=(), through=True)
def draw_links(a, b):
    left, right = a.here, b.here
    key = a.nearest
    if left is None or right is None or key is None:
        return
    if key in a.points and key in b.points:
        start = left(*a.points[key][:2])
        end = right(*b.points[key][:2])
        imgui.get_window_draw_list().add_line(*start, *end, (.35, 1.25, .95, 1.), 2.)
```

`return_extras=True` returns the call's state itself. In another retained
body in the same native window, `a.here` gives its box in the reader's
coordinates or `None` when unavailable. Unpack it as `x, y, width, height`,
read those attributes, or call `a.here(x, y)` to translate a local point.
The box follows relative movement, ancestor scrolling and size on replay.
`a.left` and `a.top` keep their original meaning. If a view already has a
field named `here`, that field wins.

The reader follows just the fields it reads on each run, including
`a.get('nearest')`. Numbers, booleans, strings, None and short flat tuples
of those values compare by value. For other objects a producer rerun wakes
the reader, so a dict like `points` can change in place. Keep dependencies
acyclic. A through overlay passes input to the views beneath it and its
child controls still receive events.

## Linked scrolling

Run `.venv/bin/python tools/editor/linked_scroll.py` to try linked scrolling.
The caller supplies a handler to each view that shares the comparison's
position. The editor and the overview need no wheel handling of their own.

```python
# Inside the two layout cells
_, _, a = draw_editor(before, on_scroll=alignment, return_extras=True)
_, _, b = draw_editor(after, on_scroll=alignment, return_extras=True)
```

The handler receives vertical pixels, positive down. The diff's `Alignment`
advances the shared row and calls `Pane.scroll_to(y)` on both sides before
the editors choose visible blocks. Returning True takes the gesture. False
leaves normal scrolling available, including the parent at a boundary.

The handler belongs to this call only. Omit it to use the decorator default.
Pass None to remove it. A nested viewport gets a turn before an enclosing viewport.
For instance, in [Panes and tiles](../examples/panes.py), attach the
wheel to just one scope with `scope(on_scroll=adjust)`. The other scope
follows the same signal without taking the gesture.

```python
def adjust(dy):
    Signal.values["Gain"] -= dy / 800
    return True
```

A change of source version or displayed row count triggers matching.
Large comparisons run on the shared worker pool. During a new comparison,
both editors remain usable and stale markers disappear. A later edit
supersedes an older result. Ordered unique matches take a linear pass.
For large repetitive inputs the matcher can group adjacent edits together.
