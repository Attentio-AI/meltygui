# Compare two views

Run `.venv/bin/python examples/diff_pair.py`. Type or wheel
on either side. Change sides in a green insertion or red deletion and scroll
back. The shorter side pauses until both have reached the same line.

```python
from meltygui.rust import draw_diff

# In a @gui body, with two Source objects
draw_diff(before, after)
```

Edits write through to the underlying Source, including edits to files.
Historical revisions stay read-only. The returned pair describes the first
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

For an example that replaces the ribbons, run `.venv/bin/python examples/diff_actions.py`.
Click **Use >** to copy just that change from left to right. Both documents live in
memory. Restart the example to return to the original pair.

## Use another producer

Run `.venv/bin/python examples/point_pair.py`. Drag either cloud to orbit,
hover a point to trace its partner and double-click to reset. The orange
trails show the displacement between projections. Each cloud stores the
coordinates it already computed in a typed `points: dict` with
`no_save=('points',)`. The overlay joins them by sample ID.

```python
from meltygui import columns, gui


@gui
def draw_pair(before: dict, after: dict):
    left, right = columns(("before", "after"), padding=0)
    with left:
        _, _, a = draw_cloud(before, return_extras=True)
    with right:
        _, _, b = draw_cloud(after, return_extras=True)
    draw_motion(a, b, left=0., top=0.)
```

In a retained @gui body, `cache.watch(a)` returns that exact call's
`(x, y, width, height)` in the reader's coordinates or None if unavailable.
Read ordinary parameters on `a`, including `a.input_value` and `a.points`.
The reader follows reruns, relative movement, size and scroll changes
until its next run. Keep reads acyclic within one native window. Use
`@gui(listen=(), through=True)` to let input reach views beneath the
overlay. Its child controls still receive events.

For linked scrolling use `cache.watch(a, scroll=move)`. The nearest wheel or
scroll listener gets first chance. Its callback receives the vertical delta
in pixels before the editors choose visible blocks. Set both offsets with
`Pane.scroll_to(y)` and return True to consume the movement.

A change of source version or displayed row count triggers matching.
Large comparisons run on the shared worker pool. During a new comparison,
both editors remain usable and stale markers disappear. A later edit
supersedes an older result. Ordered unique matches take a linear pass.
For large repetitive inputs the matcher can group adjacent edits together.
