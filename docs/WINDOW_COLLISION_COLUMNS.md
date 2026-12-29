# Windows, panes and shared edges

These are the intended behaviors for desktop `@gui`. The newest explicit
decision governs when a historical report, implementation or test differs.
For the calling code see [Columns and rows](GUI_VIEW_GUIDE.md#columns-and-rows).

## Gestures

| Gesture | Result |
| --- | --- |
| Left drag on unclaimed space | Move the containing window from the first movement, including over nested backgrounds |
| Left drag on a divider | Move the divider and propagate constraints |
| Right press and drag | Resize using the edge selected on each axis at the press |
| Double right, holding and dragging the second press | Resize toward top and left from anywhere |
| Right release without a drag | Open the applicable context menu |

Choose the local column for horizontal motion and the local row for
vertical motion. If one axis lacks a layout cell, use the enclosing Melty
window, then the native window. A press within
`min(400 px, 30% of the cell span)` of the left or top selects that near
edge. Otherwise select the right or bottom. Keep the choice for the
gesture. See `BAND` and `BAND_SHARE` in [layout](../meltygui/core/rendering/gui_layout_prototype.py)
and the [native title bar](../meltygui/core/windowing/titlebar.py).

Keep resizing through changes to rows and columns. On each axis, follow
the pressed edge while it survives. If it disappears, continue from the
same side of the nearest surviving enclosing pane or window. Count only
new pointer travel from the transition. A newly appearing divider under
the pointer cannot take over the gesture.

**2026-12-29** — Keep a pressed split when its row leaves a scroll
viewport mid-drag. The row remains clipped, and its divider still
follows the hand. On release, settle the last movement before dropping
the hidden row. This supersedes treating a clipped row omitted by a
virtual list as a removed split.

A control owns a left drag only over its own interactive region. For
example, the editor selects text over its lines and leaves empty space
below them available for movement. Keep right-drag resizing over controls.
Preserve pointer capture and stable hover during resize. A fixed popover
must not hand a drag to the native background.

An [expanding control](GUI_VIEW_GUIDE.md#drag-past-the-edge-of-a-control)
owns its left drag too. Measure overflow on both axes from the box at
press. Use space below a scrolling collection before pushing its bottom.
Pass the remaining travel to the enclosing pane edges in the existing
resize path. Report only the growth they grant. Keep the value under
the pointer as the near edges move and keep that mapping on release.

## Connected edges

Column width is right minus left. Row height is bottom minus top. The
same rules apply to both axes. Distinguish a starting size, a fixed
span, a minimum and a maximum.

| Starting edges | Drag | Result |
| --- | --- | --- |
| 100–200, minimum 60 | Right to 170, then 150 | Left stays 100, then moves to 90. Compression pushes. |
| 100–200, maximum 120 | Right to 210, then 240 | Left stays 100, then moves to 120. Expansion pulls. |

Neighbors consume slack before passing on a push or pull. An uncapped
span can grow without pulling its far edge. The two sides of a divider
can hit opposite limits at once. Follow real shared boundaries through
nested layouts and frames. Aligned pixels or incidental contact alone
create no shared constraint. Editing a shared minimum takes separate intent.

A window's minimum is the larger of its declared minimum and the
compressed extent of its current layouts. Recompute it downwards too,
for instance after joining away a tile. A frame's own cell keeps its
declared minimum. Retire dependent layouts when their owning edges
disappear. Skipping a cached body alone does not retire the layout.

## Views placed in a window

- **Fill.** A split that fills its containing pane shares the pane's
  edges, including through ordinary views and scroll areas. Preserve
  padding. When a cell reaches its minimum, the next pane in that
  direction takes the push. Only after the neighbors run out of room
  does the corresponding window edge move. With no containing pane,
  a flush far edge shares the window edge.
- **Fixed.** A placed view keeps its gap to the near edge and its span.
  For a 400 px layout starting at 100 px, pushing its right edge by 20
  carries its left edge and the window's near edge by 20. No extra margin
  is required to qualify.
- **Wrap.** A wrapped tile layout takes the compressed span of its cells
  and treats that as fixed. Recalculate from the constraints on a split,
  join or change of minimum. The other axis has its own rule.
- **Connections.** A retained root fills its surface. Direct cell children
  inherit bounds. Rows and columns automatically anchor a separately
  placed owner to its containing window. An immediate root
  (`@os_window(use_cache=False)`) currently ties a top-level layout only
  on axes it fills from near to far. Elsewhere its divider can stop early.

Across ordinary views and nested windows compare coordinates in one
space, including scroll, content origins and chrome. Apply parent motion
exactly once. A split placed inside a moving pane keeps its local
position even when its body stays cached. Hit its dividers at their new
positions and use the current gap to the window for the next drag.
A carried child needs the same boundary checks as a
directly dragged one. Keep cached geometry reads constant-time. Invalidate
on actual changes, including a parent changing later in the same frame.
Avoid a walk to the root for every hit test.

## Window-to-window collisions: native containment only

Independent windows can overlap. Dragging one across another does not
push it away. A Melty child can extend beyond a Melty parent. The native
content rectangle bounds the contained layout. When that rectangle shrinks,
shift and compress contained windows as their limits allow. Preserve
individual edge order, including an overlap such as
`A.top < B.top < A.bottom < B.bottom`. Do not turn it into a stack.

Propagate first to movable outer edges. If all minima still cannot fit,
keep the gesture reversible. Overlap or clipping can be useful. The
choice remains open. Preserve access to the controls, avoid negative
spans and leave the author's constraints intact.

## Display and backend limits

Movement stops at the display top. It can leave a window partly offscreen
on the other sides. Resize meets all four display edges.

For a downward resize the active bottom can push the native bottom until
it meets the display. Continued expansion then moves the **active** top
upwards. The native top moves only on contact or another real constraint.
Stop at the other display wall. Apply the same rule in each direction.
Only the active span switches edges.

Use the backend's real ability to adjust both position and size. An
observed position alone is insufficient. On a fixed native surface,
continue local constraints and reversal inside the observed bounds.
Do not queue speculative resizes. Refresh bounds when the OS changes
them even when there is no custom title bar.

If adjustment becomes unavailable mid-drag, discard pending solver
requests and unapplied child compensation. Preserve explicit application
requests. Resume with fresh native gesture state. Account for decoration
insets and compositor corrections. Keep confirmed limits across releases
until the work area or surface changes or an accepted move disproves
them. A delayed clamp is not a new pointer movement. See
[os_frame.py](../meltygui/core/windowing/os_frame.py).

## Sticky reversal

Reverse without releasing. Restore displaced panes, pushed or pulled
neighbors, frames and opposite-edge expansion. A stationary pointer
must not accumulate motion. Compare the original, furthest and returning
geometry before release. Check the first frame after release as well.

**2026-12-29** — A surviving divider keeps its press and the positions of
its neighbors when another split changes. Only a change of target starts
counting travel anew. This extends the December 28 resize decisions and
supersedes resetting the gesture on every change to the constraints.
Apply the same rule to left and right drags, native frame drags and
custom dividers. Each `layout.move(i, delta)` is relative to the current
divider. `layout.finish()` saves changed sizes and wakes readers just
like a release.

On a change to the layout, place enclosing edges before their contents.
A divider returning to the same view, split and ordered panes recovers
its position from the press as far as the current limits permit. A new
divider keeps its starting position. Neither takes over the pointer.

A push can become a pull through a fixed or capped span, and vice versa.
Limit travel by the least slack to any wall through all such connections.
On a fixed surface the root stays flush even when the pressed divider
is several levels deep.

During a live resize keep the active recipient and its ancestors responsive.
Where cached tile pixels are replayed, preserve scale, clip to the new
tile, align controls and scrollbars, and redraw when input, renderer,
content or topology changes. Restore live content on release.

**2026-12-24** — For `draw_tiles`, prefer a simple way to reuse the
layout during a live resize drag. When the drag ends, the visible panes,
hit areas and sizes in the tile tree must agree, even after a full
reversal. This extends the [December 22 tile decision](GUI_REQUIREMENTS.md#what-belongs-in-a-view).

## What to exercise

Try nested columns in rows and rows in columns, moves carried by a
parent, native contraction around overlapping children and each display
wall. Repeat on Wayland and GLFW where supported. Include loss of native
adjustment. Test both direct and scrolled placements. For jitter compare
the hand, requested edges, observed native bounds and submitted frame
on the same timeline. Start with [layout tests](../tests/test_gui_collision_layout.py),
[edge guards](../tests/test_edge_motion_guard.py) and [tiles](../tests/test_tiles_view.py).
