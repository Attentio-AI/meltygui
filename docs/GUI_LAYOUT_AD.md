# Automatic differentiation for relative layout

**15 December 2026 | Implementation and worked examples**

**Use the Jacobian to explore edits.** Start with a visible result and
ask which source values can change it. The [live editing loop](GUI_STYLING_TRIALS.md#live-editing-loop)
connects that question to a right-click edit and the forward update from
code. The examples below describe today's layout measurements.

When a conversation opens halfway, why does a taller card push the next
row by only half as much? Which measurement could add a gap without
stretching the card? These are the forward and inverse questions behind
MeltyGUI's layout experiments.

The visual hierarchy suggests **which things belong together**. Automatic
differentiation (AD) measures **what pushes what** along a recorded drawing
path. A style chooses the desired change. Placement tries to realize it
within the space available. An accurate derivative cannot decide whether
12 px of whitespace is a deliberate gap, centering slack or extra hit area.

- [Follow one row through the recorder](#one-half-open-chat)
- [Read and reduce the Jacobian](#which-measurements-are-independent)
- [Turn a style request into a placement](#from-a-request-to-a-placement)
- [Run the examples and checks](DEVELOPMENT.md#checking-layout-derivatives)
- [See the current limits and next experiments](GUI_STYLING_EXPERIMENTS.md)

## One half-open chat

[The first example](../examples/layout_derivatives.py) isolates an Entry
Points pattern. The parent paints a panel before the row runs. An invisible
button reserves the visible part. A full-height card is drawn under a clip.
The next row starts after the allocation and ImGui's spacing.

For this experiment the cursor starts at zero and ImGui adds 4 px of
vertical item spacing. The panel extends 10 px below the shown portion.
The following is arithmetic from the example, with coordinates relative
to the initial cursor.

```python
shared, part, reserve, paint = 80, 0.5, 0, 0
shown = (shared + 8) * part
panel_bottom = shown + 10
allocation = max(1, shown + reserve)
card_bottom = shared + paint
next_y = allocation + 4
```

`shared` is the height used by both measurement and drawing. `part` is the
opening fraction. `reserve` and `paint` are independent offsets added for
the experiment. At `shared=80`, `part=0.5` and zero offsets, the panel
ends at 54, the button at 44, the drawn card at 80 and the next cursor at
48. The application clips the card at 44. The recorder can see its full
bounds even though only the top is visible.

### From measurements to edges

The table is a small **Jacobian**. Each column asks what happens if one
input increases, holding the others fixed. Each row reads one output.
Rates are pixels per input unit. For `part`, one unit is the whole interval
from closed to open.

| Output | shared | part | reserve | paint |
| --- | ---: | ---: | ---: | ---: |
| Panel bottom | 0.5 | 88 | 0 | 0 |
| Card bottom | 1 | 0 | 0 | 1 |
| Next cursor Y | 0.5 | 88 | 1 | 0 |

So increasing the shared height by 8 px moves those edges by **4, 8, 4**
at half reveal. Increasing only `reserve` by 8 moves them by **0, 0, 8**.
That second change would leave the panel behind. Increasing only `paint`
gives **0, 8, 0**. The hierarchy and starting picture are the same in all
three cases. The effect of an edit depends on where it enters the arithmetic.

The example's four seeds are diagnostic controls. A style request for
spacing does not grant permission to change the open fraction or the
application's data. For example, the first and second columns can both
explain panel growth. The second also changes the reveal. The correct
choice of eligible inputs comes before solving.

### A rate and a finite edit

The recorder propagates a direction through the calculation. For a product
`shown = (shared + 8) * part`, the rule is
`dshown = part * dshared + (shared + 8) * dpart`. On a smooth path the
result for all outputs is the Jacobian times that direction, often written
`Jv`. A single direction can combine several inputs.

Try increasing height by 8 while opening from 0.5 to 0.75. The local rate
predicts a 26 px panel change, from `0.5 * 8 + 88 * 0.25`. Replaying the
actual values gives **28 px**, from `96 * 0.75 - 88 * 0.5`. The missing
2 px is the product of the two changes. Even with no branch switch, a
local slope is insufficient to approve a finite placement.

The following complete check runs from the MeltyGUI root with the
[development binding](DEVELOPMENT.md#the-imgui-binding). It submits the
row once. The measurements after closing the capture use only its tape.

```python
from runpy import run_path

demo = run_path("examples/layout_derivatives.py")
imgui = demo["imgui"]
ctx = imgui.create_context()
io = imgui.get_io()
io.ini_file_name = None
io.display_size = (640, 480)
io.fonts.get_tex_data_as_rgba32()
imgui.new_frame()
imgui.begin("Layout")
capture = imgui.DrawCapture("panel")
try:
    capture.begin_view(280, 240, 0, 0, b"panel")
    try:
        tape = demo["record"](0.5)
    finally:
        capture.end_view(True)
finally:
    capture.close()
    imgui.end()
    imgui.render()
    imgui.destroy_context(ctx)


def edges(records):
    panel, card = (r for r in records if r.kind == "fill")
    return panel.values[3], card.values[3], records[-1].values[1]


before = edges(tape.records)
direction = edges(tape.forward(shared=8, part=0.25))
after = edges(tape.at(shared=88, part=0.75).records)
assert direction == (26, 8, 26)
assert tuple(b - a for a, b in zip(before, after)) == (28, 8, 28)
```

`forward` takes signed weights. Omitted weights are zero. `at` takes
absolute values for the named seeds. Omitted values stay as recorded.
Every replay starts at the recording. For the next local slope, query
`tape.at(shared=88, part=0.75).forward(shared=1)`.

## What the recorder keeps

A tape is a list of operations and observations from one submission.
There are three distinct kinds of work.

1. **Discover inputs.** [Rust Source](../native/source/src/layout.rs)
   returns byte ranges for statements, calls and reads. The
   [Python tracer](../meltygui/core/styling/layout_trace.py) walks
   backwards from geometry arguments and decisions to the definitions
   that feed them. It prepares tracing and placement functions. Automatic
   tracing accepts a restricted set of calls in plain drawing bodies.
   Manual [Recorder seeds](GUI_STYLING.md#trace-a-layout-measurement-experimentally)
   bypass this discovery step.
2. **Record values and dependencies.** The binding's `layout.py` carries
   the numeric value and a node reference in `_Scalar`. Supported
   operations on these scalars build nodes. The ImGui hooks in `layout.h`
   track cursor, line height, available space, items, groups, children and
   selected paint. A record includes kind, window, scope, optional visual
   leaf and coordinates. Box components are left, top, right, bottom.
   A record index belongs to this submission only.
3. **Evaluate forward.** `Tape::forward` propagates a finite change from
   the recorded value and a directional rate at the requested point.
   For `sweep`, a backward walk first identifies dependencies of the
   requested edges. Derivatives then flow from inputs to outputs. Both
   backward walks select relevant work. Neither computes gradients by
   reverse-mode AD. Querying the tape does not rerun event handling.

In the tape, linear nodes combine changes with fixed coefficients.
Products and quotients use both operands at the replay point. Division
by zero loses the prediction. A guard records the ordering of a comparison.
A lost conversion can preserve a direction that leaves its input unchanged.
These distinctions keep a loss on one path from automatically invalidating
every observation that preceded it.

The binding files live under `../meltygui-imgui/meltygui_imgui/` in the
development checkout. The [inspector](GUI_STYLING.md#inspect-an-edge-derivative)
shows one selected direction. A selection can move several related reads
together. It does not prove those reads are the only way to move that edge.

### What a zero means

| Result | Interpretation | Example |
| --- | --- | --- |
| Positive or negative rate | Motion in the selected direction at this configuration | A centered box growing by 1 moves its left edge −0.5 and right edge +0.5. |
| Known zero | Stationary for this query and configuration | At `part=0.005`, the button is clamped to 1. More shared height initially moves the panel at 0.005 and the cursor at zero. |
| Unknown component (`None`) | The tape cannot certify that response | An opaque conversion, invalid guard or untracked dimension can lose the dependency. |
| No curve in a requested sweep | The requested pair was zero at every sampled point | The gap from the button bottom to the cursor stays constant in the row example. |
| Never queried | No evidence | [`Rates`](../meltygui/core/styling/layout_relations.py) distinguishes missing inputs from omitted zero curves. |

Ordinary numbers without a seed act as constants. A missing dependency
can therefore yield a **false zero**. An empty `tape.losses` cannot certify
coverage. Compare predictions to independently submitted variants.

### Where the local model changes

- **A maximum.** Two side-by-side items have heights 96 and 40. The group
  height follows the first. At 24 and 40 it follows the second. At 40 and
  40 the directional result is `max(da, db)`. Growing either alone by one
  grows the group by one. Growing both by one also gives one. Adding the two
  individual responses would give two. Query the joint direction at a tie.
- **A clamp.** The row's allocation changes regime at `part=1/88` when
  `shared=80` and `reserve=0`. At equality, increasing shared height
  can move the cursor and decreasing it cannot. Test both signs.
- **A Python branch.** A recorded maximum keeps both operands. A Python
  `if` only submits one branch. `boundaries()` exposes signed operand
  differences and rates for recorded decisions. Crossing a comparison
  can invalidate later observations. A new submission is needed to see
  what the other path draws. Untracked conditions can escape this check.
- **Pixels and later frames.** Native `Snap` uses truncation for finite
  child-size replay and passes the slope through. `Narrow` reproduces
  float rounding while retaining the slope. Treat the rate as guidance
  here. Wrapping, changed item counts, a new scrollbar or a changed clip
  may require a new recording. The recorder guards some earlier room reads
  against scrollbar changes. It does not simulate arbitrary subsequent frames.

## Which measurements are independent?

Start with a question about a **relationship**. For a box use
`right - left` for width and `(left + right) / 2` for center. For rows
use `next.top - previous.bottom` for the vertical gap. A translation
changes absolute edges and leaves the gap unchanged. Include an absolute
edge as well when an anchor matters. Choose endpoints from the same
coordinate system and identify their owners before interpreting a rate.

### When two inputs look identical

Suppose the app reserves `48 + padding + margin` for a row. Observing
only the next cursor gives the response row `[1, 1]`. Asking for 6 more
pixels leaves infinitely many answers. Adding 6 to padding, adding 6 to
margin, or adding 3 to each all fit. Even perfect arithmetic cannot tell
us which value to change. The two input changes `[1, -1]` cancel exactly.

Now suppose the title also starts at `row_top + padding`. Measure its
inset relative to the row top, so movement of the entire row cancels.

| Observed change | Per unit of padding | Per unit of margin | Desired change |
| --- | ---: | ---: | ---: |
| Row advance | 1 | 1 | +6 |
| Title inset | 1 | 0 | 0 |

The second observation makes the columns independent. Preserving the inset
requires zero padding change, leaving +6 for margin. If only padding can
be edited, this request has no exact solution with those constraints.
If the inset response is unknown, there is insufficient evidence to
claim that it stays fixed. The current solver can decline either request.

**Approximation to try.** With only padding editable, compare the current
rejection with moving padding by 6 px. The row advances the full 6 px
and the title also moves 6 px within the row. An equal-weight least-squares
compromise would move both by 3 px. Let the developer explore the difference,
change which relationship matters and reverse the edit. If the response is
unknown, offer the known source directly and observe the result. A slope
alone cannot tell us which source the developer wants to write.

This is an illustrative system. The style author's two shares of a
[shared gap](GUI_STYLING_REVIEW.md#shared-space-and-visual-ownership)
can be meaningful even if layout has only one independent way to change
their sum. The number of adjustable measurements need not equal the
number of values exposed to a style.

### Exploring other configurations

The [basis example](../examples/layout_basis.py) demonstrates three
different reasons for seeing fewer independent directions than inputs.

| Case | What the recording establishes |
| --- | --- |
| `height = padding + margin + 48` | Both inputs produce the same column for height. The response has rank one. No observation here distinguishes the author's purpose for either value. |
| Wrapping group | At 96 and 40, height alone has one active input. At 39.84 and 40 the other controls it. Stacking both observations gives rank two. The decision difference `a - b` already exposes a second direction at the first point. |
| Hidden label | `width - icon > threshold` is false at 80, 12, 100. There is no drawn item. The decision has rank one and predicts a switch at 112. Exploration reports 112.1 for recapture without executing the hidden branch. |

[`probe.explore`](../meltygui/core/styling/layout_basis.py) samples the
recording, bounded low and high configurations and points just beyond
predicted switches. A signed distance `g` with rate `s` suggests a crossing
after `-g/s` units if the direction reaches it. Bounds choose what to vary.
Other discovered inputs still have columns. The default budget is 12
accepted configurations. Joint and nonlinear switches can be missed.

The report keeps two cumulative estimates. `geometry` uses observed edge
differences. `basis` also includes decision boundaries. Each input is
queried in both directions. Rows with unknown or asymmetric responses are
counted and excluded from the linear estimate. QR decomposition compresses
the growing matrix into its triangular factor. After column normalization,
the estimated rank is the number of singular values greater than
`1e-8` times the largest singular value. Pivoted
QR chooses representative input names, favoring more local effects on ties.
The representatives describe the measured response over these samples. The
original inputs remain available. This exploration is an opt-in diagnostic.

## From a request to a placement

### Link the right uses

In [layout_calls.py](../examples/layout_calls.py) one helper supplies
height during both the panel sum and the row draw. A and B are open by
1 and 0.5 respectively. Zoom is 1.25. A keyed offset of 8 before zoom
produces the following changes in pixels.

| Source adjusted | Panel bottom | A height | B height | Final cursor |
| --- | ---: | ---: | ---: | ---: |
| Only A's helper | 10 | 10 | 0 | 10 |
| Only B's helper | 5 | 0 | 10 | 5 |
| Shared height field | 15 | 10 | 10 | 15 |

The explicit `per_item` selector pairs the two calls by key. In visual
plans, [`Measurements`](../meltygui/core/styling/layout_relations.py)
uses reachable objects and measurement sites to join uses. One direction
can supply weights to several tape seeds. A live offset acts at matching
sites for that owner, leaving the shared setting alone. Equal numbers
do not identify a source. Repeated indistinguishable uses can make an
independent edit impossible even when a mathematical solution exists.

### Solve only the requested edges

[layout_inverse.py](../examples/layout_inverse.py) uses fully open rows.
A 15 px trailing gap needs a row-local `Look.gap` adjustment of 12 before
zoom. Growing the card by 10 px needs an offset of 8 at `tall`. In the
[half-open test](../tests/test_layout_inverse.py), adding **8 visible px**
to the allocation requires `8 / (1.25 × 0.5) = 12.8` source units. Asking
for 8 source units instead adds 5 visible px. Which behavior a margin
should have during reveal is a design question. Dividing by the opening
fraction becomes ill-conditioned near zero and cannot work at zero.

1. [`Elements.face`](../meltygui/core/styling/layout_relations.py) joins
   the target to a painted or implied group in its window. Allocation may
   end before full paint. Neither a hit rectangle nor the allocation gives
   the clip. The [explicit solver](../meltygui/core/styling/layout_inverse.py)
   can request space around implied text where a neighbour or enclosing
   edge supplies a reference. It rejects resizing an implied face.
2. `_goal` selects edge differences and anchors to move or protect.
   `Visual._project` finds eligible directions. On smooth segments, the
   local problem is `J × offsets ≈ requested edge changes`. Rows specify
   observations, columns specify permissible edits. A zero target can
   protect an unrelated edge. Unknown responses cannot prove protection.
3. `Fit` drops unusable or inactive columns and tries shared sources first.
   `_solve` adds a column aligned with the remaining error, then uses QR
   and least squares on the selected columns. This is distinct from the
   exploratory rank calculation. A sparse candidate is one possible means
   of moving the requested edges.
4. `Fit.place` replays the combined finite adjustments. It checks the
   closing cursor and selected differences against expectations with an
   absolute tolerance of 0.001 px. Insufficient evidence or a failed fit
   can return `None`. A successful prediction covers those observations.
   Compare the actual placed draw, clips, hits and scroll limits separately.

### Keep the available space honest

Two flexible columns flank a fixed Dock. Adding a gap to either side within
a fixed width leaves less width for the columns. [`Budget.motion`](../meltygui/core/styling/layout_axes.py)
uses the local slope for the fit and replays the original distribution at
the remaining span for verification. A minimum can hand the remaining change
to the other column. Check the partition before adding signed gaps so
intentional overlap remains possible. See the [worked Dock example](GUI_STYLING.md#anchoring-and-shared-space).

### Which path actually ran?

| Path | Use of measurements |
| --- | --- |
| Explicit `prepare(..., visual=True)` and `probe.solve` | Choose one target and changes in width, height or trailing space. Submit `plan.place` on a later draw with compatible inputs. |
| [Retained margin](../meltygui/core/styling/layout_style.py) | Eligible bodies record once. A single flow can use repeated sources, stride gains and a separate panel total. Joint sequences use `Fit`. A recording-frame commit can update the capture directly. Reuse checks are incomplete. |
| [Hosted or direct child](../meltygui/core/styling/layout_children.py) | Recognize particular row, sum and partition calculations. For a recognized partition, record the span and replay with room deducted for gaps. A row can instead use native cursor adjustment. |
| Native margin behavior | Covers unsupported cases and can produce visible changes without an accepted measured placement. |

A tape query does not execute the application. Recording and applying a
placement each involve a real submission when used on their respective
frames. The live path avoids speculative second executions of the view.
The [runtime map](GUI_PROTOTYPE.md#relative-layout) explains eligibility,
what the final placement flag means and why a redraw can reuse a stale tape.

## What the queries cost

A local CPU run of the binding's `tests/benchmark_layout.py` submitted
512 invisible buttons and fills with one shared height seed. These
medians exclude four warmup iterations and use the remaining 30.
The host was a Ryzen 9 7950X running Linux and CPython 3.12.3.

| Operation | Median ms | Work included |
| --- | ---: | --- |
| Ordinary submission | 0.212 | Draw and capture the rows |
| Recorded submission | 1.004 | Draw, capture and record the rows |
| One direction | 0.453 | Return rates for all records |
| One finite replay | 0.484 | Return all predicted records |
| Five-point sweep | 0.066 | Query only the last fill's height at five configurations |

The first two rows are alternative submissions. The last three are separate
queries on the same recording. The sweep returns far less data. The times
do not include discovering source inputs, fitting a placement, the UI's
other frame costs or GPU presentation. A list of 512 items in one capture
is a different workload from 512 retained views. For an interactive edit,
measure how often a recording is rebuilt and how much of it is queried.

## How to interpret a failure

| Observation | Investigate first |
| --- | --- |
| No target edge or wrong members | Grouping, source-to-paint identity, allocation and objective construction |
| Target exists but there is no usable input | Tracing coverage, lost arithmetic, ambiguous owners or an equivalent source |
| Local slope disagrees with a real step | Compare finite replay, smaller steps, opposite signs, snapping and guards |
| Replay matches the request but a fresh placement differs | Site matching, stale data, item order, unrecorded reads and branch changes |
| Recorded edges agree but pixels or clicks differ | Clip, paint order, scroll range, input routing and frame scheduling |

The [current measurements and proposed experiments](GUI_STYLING_EXPERIMENTS.md)
separate these outcomes. Judge a better measurement by the edit it makes
possible or easier to control. An exact fit can fail while a useful
[approximation](#when-two-inputs-look-identical) still moves the layout.
Reconstructing every possible execution of the application is unnecessary.
