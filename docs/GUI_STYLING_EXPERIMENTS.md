# Relative layout experiments

**15 December 2026 | Current baseline and proposed research**

Start with the [live editing loop](GUI_STYLING_TRIALS.md#live-editing-loop).
Use these diagnostics to find where control is lost. When an exact fit fails,
try an approximate transformation and compare the visible responses. Push
past the first awkward layout. Check that you can still drag, reverse, edit
the source and see the result.

The [decisions](GUI_REQUIREMENTS.md#local-style-decisions) describe the
goal. The [design review](GUI_STYLING_REVIEW.md#next-milestone) describes
the complete experience. This page proposes a way to test it. The order,
diagnostics and alternative implementations below are experiments. They
add no public parameters or requirements for views.

The [experiment priorities](GUI_STYLING_TRIALS.md#experiment-priorities)
rank the live comparisons. The numbered sequence here helps diagnose a
specific loss of control. For instance, if a gap survives a refactor
visually but you can no longer edit it, start with [source discovery](#3-can-we-measure-and-change-one-gap).

## Where we are

| Question | Demonstrated | Still missing |
| --- | --- | --- |
| Can we find useful visual groups? | Repetition, alignment, containment and gaps identify groups even in text. Some borderline breaks stay stable. | Rigid motion can create a new split. Identities in offline sequences are supplied. |
| Can we measure what pushes what? | One recorded submission exposes signed edge movement, shared inputs, clamps and selected decisions. | Many real dependencies are unknown. Some stationary predictions are wrong. Dynamic branches, clipping and generic widget text leave gaps. |
| Can we put a change back into the layout? | Focused examples move one row, grow a prepainted panel and redistribute width around a fixed Dock. | A reusable input may have several owners or none. Losing one placement can also drop an unrelated adjustment. |
| Does it work through ordinary `style`? | Native margins, retained measurement and recognized hosted rows and partitions all exist. | The hosted audit registered measured placement only on its positive control. Neutral margins can change wrapping. The general recorder does not run on every body. |
| Can we compose designs? | Numeric offsets, lists and individual rules work today. | Authored gaps still need to be measured for rules to scale them. |
| Will it hold up during interaction? | Many visible controls kept their hits and many styles reversed exactly. | Intermediate errors, stale clips, inaccessible rows, scrollbar cycles and first-application lag. Hardware latency and cost under live edits remain open. |

### Three separate readouts

A fresh run of [readout.py](../tests/gauntlet/readout.py) used the same
192 unique screen definitions in each mode. The positive solver control
is separate. These are offline ImGui measurements. The [hosted audit](GUI_STYLING_EVIDENCE.md#the-192-screen-audit)
uses a different host, entry point and denominator.

| Mode | What was varied | Result |
| --- | --- | --- |
| `recorder` | One positive submitted item dimension at a time, +1 px | 180 screens yielded counts, 12 failed. Of 265,187 moving coordinates, 261,254 were unknown. Eight comparisons gave a wrong value. |
| `finder` | Reachable numeric sources discovered from `draw` | 84 clean traces, 902 candidate inputs. 292 inaccessible externally, 583 with unknowns, 18 fully matched, 2 wrong on Inspector, 7 changed the submitted sequence. |
| `solver` | Explicit size or trailing gap requests for sampled text and fills | 81 clean traces, 35 with adjustable uses, 17 with requests. No verified placement in 486 requests. The control placed 12 of 36 as predicted. |

The recorder's **98.5% unknown share among moving coordinates** counts
edges repeatedly as different inputs change. One change near the top of
a long list can move thousands of coordinates. Keep screen counts and
source families alongside edge counts. A detected unknown is different
from a confidently wrong zero. The finder also needs a separate category
for a changed sequence because a valid prefix can precede a new branch.

The earlier [170-screen investigation](GUI_STYLING_REVIEW.md#drawing-and-placement)
classified 202 of the 486 requests as lacking an objective and 275 as
lacking a usable direction. Nine reached numerical fitting. The fresh run
reproduces the total. It did not count those internal stages again. None of the 183
comparable hosted screens reported measured placement on the sampled
final submissions. That flag observes the [hosted route](GUI_PROTOTYPE.md#relative-layout).
It cannot answer how well the general fit works given good equations.

[Run the checks](DEVELOPMENT.md#checking-layout-derivatives) to compare
a new build against this baseline. Hub → Files contains
`Relative-layout-AD-2026-12-15.zip` with the three raw readouts and the
signed width comparison below.

### What already works as a control

- [One row](GUI_LAYOUT_AD.md#one-half-open-chat) distinguishes painted
  height, reserved space and parent extent. The [derivative tests](../tests/test_layout_derivatives.py)
  compare a tape with real submissions at different heights and fractions.
- [Shared helpers](GUI_LAYOUT_AD.md#link-the-right-uses) distinguish an
  edit to B from a shared edit affecting A and B. [Inverse cases](../tests/test_layout_inverse.py)
  test ordering, ambiguous owners, gaps, clipping and verification on redraw.
- [Both axes](../tests/test_layout_axes.py) include fixed budgets,
  minimum widths and a joint guard after the final draw. [Margin cases](../tests/test_layout_styles.py)
  include hosted controls with measured rows, signed overlap and clicks.
- In the earlier [Entry Points experiment](GUI_STYLING_REVIEW.md#what-works-today),
  six combinations worked on a 792 px synthetic setup. This gives us a
  useful comparison when the same request fails in an unmodified app.

## Proposed sequence

Start by looking at the layouts. Pick a design change, such as giving
conversations more room while keeping each timestamp close to its message.
Try to express it with one style and drag the value in both directions.
Watch the intermediate frames. Try the same style on another layout and
note any extra rules or knowledge of the drawing code you needed. Use the
checks below to investigate where the result surprised you.

Use a single drawing routine in a retained view and a frame-loop guest,
plus an unmodified Entry Points interaction. Keep each path's own plain
baseline. Use the controls below to isolate discrepancies in measurement and placement.

### 1. Can we trust the measurement?

**Already reproduced.** A follow-up increased and decreased each
of the four problem widths by 1 px. The following coordinates moved by
the signed step in real submissions. Both the directional query and the
finite tape replay predicted zero change in both directions. Record kinds
and the affected scope IDs agreed. Record indices are zero-based for this
recording only.

| Screen | Recorder seed | Base px | Affected records |
| --- | --- | ---: | --- |
| [162 Mixer](../tests/gauntlet/screens/162_mixer_controls.py) | `begin_child26.w` | 300 | Child 118 and group 119, right edge |
| [163 Inspector](../tests/gauntlet/screens/163_inspector_controls.py) | `begin_child0.w` | 380 | Items 24 and 30, left edge |
| [164 Colour grading](../tests/gauntlet/screens/164_colour_grading_controls.py) | `begin_child0.w` | 250 | Child 13 and group 14, right edge |
| [191 Debugger](../tests/gauntlet/screens/191_chips_z80_debugger_ported.py) | `begin_child2.w` | 72 | Child 162 and group 163, right edge |

**Next experiment.** Start on 163. Vary the submitted width, `STATE["panel_width"]` and
`LABEL_WIDTH` independently. Locate the first disagreement in the chain
from child allocation through available room, widget layout and the next
cursor. On the other three, check the child before counting its enclosing
group as a second cause. Reduce one example per distinct mechanism.

**Control and decision.** A rigid translation must keep a measured gap
constant. A deliberately opaque size should be unknown. A width known to
move an edge should predict its signed movement. If replay agrees but the
slope fails only at a switch, inspect rounding and one-sided derivatives.
If both fail, trace where the dependency was lost before changing the
numerical solver. Report known-correct, unknown and wrong separately so
dropping useful measurements cannot masquerade as improvement.

### 2. Which relationships survive a harmless edit?

Compare the identical submission, a rigid translation, a one-label edit,
undo, then a genuine merge. Use the [four-row witness and invoice controls](GUI_STYLING_EVIDENCE.md#history-and-grouping)
and the [small-gap test](../tests/test_visual_hierarchy.py).
Compare current memory, no memory and a candidate that remembers a split
at the relevant axis and level. Keep the same geometry and IDs across
alternatives. Repeat with real capture identities and a reorder.

Measure group changes among untouched items, changes of style stop and
the actual displaced pixels. A candidate should preserve the ambiguous
break, permit a real merge and avoid motion from translation alone.
If groups agree while the drawing changes, trace margin participation,
clips and placement before refining grouping again.

### 3. Can we measure and change one gap?

Start with the three cards in [layout_inverse.py](../examples/layout_inverse.py).
Keep the target and request fixed. Replace an explicit input with automatic
discovery, move the total into a helper, reverse only the measuring loop,
then try ordinary wrapped text and a child window. Change one thing per run.
Add [Chats 29](../tests/gauntlet/screens/29_chats.py) and
[Form 59](../tests/gauntlet/screens/59_form.py) as independent cases.

For each request, record the first stage without supporting evidence.

1. Is the target associated with the intended group and neighbour?
2. Can we state the desired change and which edges must stay fixed?
3. Which source uses belong to that item and affect the measured gap?
4. Do the eligible directions span the request without disturbing protected edges?
5. Does finite replay still meet the target, including the closing cursor?
6. Does actual placement reproduce it on first draw, after reuse and on a fresh draw?

Supply a known target or known source in a diagnostic copy, one at a time.
If only the known source works, investigate input discovery. If geometry
cannot distinguish two sources, vary a second configuration or
[observe a second edge](GUI_LAYOUT_AD.md#when-two-inputs-look-identical). If no eligible measurement changes the gap, record that limit.
Only when usable columns reach fitting does a comparison of fit algorithms
answer the question. For an infeasible request, compare a partial fit and
direct editing of a contributing value with the exact-only baseline.
For an unknown dependency, keep known inputs available and distinguish
observed motion from a prediction. Record the control that remains.

### 4. How do sibling contributions combine?

For a 12 px gap, give each facing side a 6 px contribution. Add 4 px
to one side. Check that the resulting gap is 16 px and the other side
still contributes 6 px.

Track the requested contribution, the combined gap and the physical
advance separately. If doubling one side moves two different cursors,
investigate ownership. If both contributions are right but no room
exists, the remaining question is constraint policy. Keep ambiguous
parent insets separate from sibling gaps.

### 5. What happens at a boundary?

- **Partial reveal.** Sweep 0, 0.001, 0.005, 1/88, 0.125, 0.5 and 1 in
  both directions on the 80 px row. Compare a fixed visible 10 px margin
  with one scaled by the opening fraction. At 0.1% the latter requests
  0.01 px before clipping or rounding. Subtract the plain movement at
  the same fraction. Compare panel, allocation, paint, clip and following
  cursor. Repeat on Entry Points using its own clamp and zoom. Neither
  reveal policy has been adopted.
- **Tight room.** Sweep 303 → 302 → 303 on the retained board and
  206 → 207 → 206 on the equivalent forms. Compare current fallback
  against preserving independently feasible changes. Log which axis or
  constraint failed and whether an unrelated gap jumped. Deliberate
  negative overlap is valid. Check the frontmost hit.
- **A limit inside a larger layout.** For the [`draw_tiles` comparison](GUI_STYLING_TRIALS.md#how-far-can-one-style-edit-travel),
  check which edge moves next when a neighbor reaches its minimum.
  Compare the [local Jacobian](GUI_LAYOUT_AD.md#where-the-local-model-changes)
  on either side of contact with actual motion in both directions.
  The neighbor’s width can stop changing while its far edge keeps moving.
  Where an exact fit still fails, try a reversible approximation.
- **Does the drag change the constraint?** In [Dangerous mode](GUI_STYLING_TRIALS.md#dangerous-mode),
  compare the requested width, both edge positions and the two source
  values. For `max(width, minimum)` at equality, decreasing either input
  alone leaves the result unchanged. Decreasing both by one moves the
  result by one. Test that [joint direction](GUI_LAYOUT_AD.md#where-the-local-model-changes)
  before declaring the handle unresponsive. Trace the writable sources
  separately. If one fixed value supplies both bounds, count one write.
- **Reuse.** Toggle the Boolean in the three-card case, insert an item,
  reverse the list and change a font across a branch. Compare cached
  placement, a fresh recording and plain drawing at each step. Study 21's
  168 versus 186 px difference is a sensitive control.
- **Feedback and scrolling.** Replay 123 at 520 → 521 → 520 and 160
  with both scrollbar controls. Compare 139 with plain ImGui. Wheel 106
  to the balance row before and after growth. Use [the study notes](GUI_STYLING_EVIDENCE.md#interaction-and-time)
  to separate intended breaks from stale clips, host errors and cycles.

### 6. Does it generalize at interactive speed?

Run matched comparisons on the five [implementation families](GUI_STYLING_EVIDENCE.md#equivalent-starting-layouts).
First vary the plain width and content to expose genuinely different
constraints. Compare the additional motion from styling. Use the 22 real
ports as a separate cohort and report hosting failures. They have already
been examined, so reserve an unseen family for a later independent check.

Show reviewers the actual plain and styled renders at the same dimensions.
Ask separately what must remain attached, what may reflow and what visibly
failed. The [first paired review](GUI_STYLING_EVIDENCE.md#what-the-visual-reviewers-agreed-on)
only gathered predictions. Combine it with pointer, keyboard and scroll
checks. Avoid scoring a screen solely by whether its buffers changed.

In a normally scheduled window, measure first use, warm edits, reorder,
branch change and return to idle separately. Count body executions,
recordings, replays and allocations. Time input to presentation and
report median and tail latency on target hardware. At 120 fps the whole
frame has about 8.33 ms. Do not charge each stage an independent frame
budget. See [the earlier timings](GUI_STYLING_REVIEW.md#frame-cost).

## What to save from an experiment

Record screen and variant, route, viewport, font setup, scroll and data
state, requested values, active constraints, direction and finite prediction,
observed edges, clip and hit results, fallback reason if known, frame
sequence and cost. Include one passing comparison and the smallest failing
case. Label unobserved quantities as unknown. State which decision the
result can change. Keep host failures separate from disabled features,
unreachable measurements and incorrect predictions.
