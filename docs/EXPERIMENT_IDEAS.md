# MeltyGUI experiment ideas

A collection of open questions from Hub chats through 17 December 2026.
**Proposed** marks an idea to try. **Explored** points to a prototype or
earlier version and the question it left open. For current behavior see the
[view guide](GUI_VIEW_GUIDE.md) and [design decisions](GUI_REQUIREMENTS.md).

[Identity](#let-the-running-app-point-out-a-missing-key) /
[Live design](#edit-the-running-design) /
[Code](#see-the-program-as-it-runs) /
[Views](#reuse-a-view) /
[Recognition and replay](#recognition-and-replay) /
[Trials](#compare-experiments)

## Let the running app point out a missing key

**Proposed for later.** Write the obvious code first. When the ambiguity
appears, have Melty guide the author to the smallest source edit.

```python
draw_button("Open")
if show_export:
    draw_button("Export")
draw_button("Save")
```

Show Export. Open stays first. The second unnamed button was Save and is
now Export. Could Melty show those two calls side by side
and offer to write `name="export"` on the conditional call? Apply the edit
directly to the source, toggle again and undo it. Leave ordinary calls like
Open alone.

Now reorder two takes both called “Verse”. Could the same interaction find
the loop and offer `key=take_id` on the button? Watch which take keeps its
state after a second reorder. If two fields both look like plausible IDs,
preview which take would keep the state with each choice.

Could [automatic differentiation](GUI_LAYOUT_AD.md) help trace the changes
on screen back to the inputs behind each button? A numeric trace only sees
the [branch that ran](GUI_LAYOUT_AD.md#where-the-local-model-changes).
What can it infer on its own, and where does Melty need to compare
[call order](GUI_PROTOTYPE.md#identity-and-repeated-calls) across two runs
to suggest the right [source edit](NATIVE_EDITOR.md#using-draw_editor)?

## Edit the running design

### Follow a gap back to its source

**Explored.** Right-click the gap between two cards. Drag it and watch
another gap move with it. A third, equally wide gap should stay put. Move
the shared value behind a helper and try again. Can the author see which
uses will change before choosing between a local edit and a shared one?
The [live editing trials](GUI_STYLING_TRIALS.md#live-editing-loop) start
with color and move on to measurements.

### Compare two ways to move the same edge

**Explored.** The [edge inspector](GUI_STYLING.md#inspect-an-edge-derivative)
shows the effect of one input at a time. Pick two inputs that both move a
card’s bottom edge, such as height and reveal fraction. Can you see at
once which edit will also move the next card? Make a prediction, drag and
reverse. Try again at the point where the card starts clipping.

### Bake a style into the view

**Proposed.** Tune the type and spacing in a running inspector, then ask
Melty to write that look back into the original Python. Remove the style.
Does the view still look right at a different width? Try a value shared by
two views and decide whether to edit it once or change only the selected
use. One agent suggested a way to tell the difference between storing a
value and storing a relationship. Set a 16 pt heading to 18 pt, then raise
the surrounding type by 4 pt. Should the heading stay at 18 or grow to 22?

[Editing a view](GUI_REQUIREMENTS.md#local-style-decisions) is a
separate operation from drawing it under a style.

### Choose where one exception lives

**Explored.** Give one button a tint. Compare editing the shared definition,
adding a keyword at the call and writing a comment beside it. The
[legacy parameter system](../meltygui/core/rendering/parameter_core.py)
read overrides such as `# [tint=(0.8, 0.5, 0.1)]`. Which version makes it
easiest to find and remove the exception a week later?

### Keep dragging when a pane runs out of space

**Proposed.** Enlarge a label until its column reaches a limit. Compare
pushing [connected edges](DESIGN.md#how-far-an-edit-travels) out to the
window with deliberately editing the shared minimum in
[Dangerous mode](GUI_STYLING_TRIALS.md#dangerous-mode). Reverse without
releasing. Can you tell which constraint changed and undo just that edit?

### Keep the action within reach

**Explored.** The `meltygui-wrap-trailing` worktree compared copied
measurements with a real wrapped button in `examples/wrap_trailing.py`.
The button learned its width before the field ran, even when shown on
the right. When [writing the view](GUI_VIEW_GUIDE.md#controls-on-one-line),
we prefer to draw Center first and let the pan field fill the rest.

### Reorder controls through a style

**Proposed by Lukas.** Could a relative style reorder elements in the
draw list? Try two unchanged views. One draws Center first. The other
fills the line with the field before drawing Center and clips the button.
Can a style put Center on either side in both views while each Python
function keeps its own call order and return values? Compare changing
paint order with moving the controls along the line.

Lengthen the caption, drag the field, then remove the style. Do clicks,
focus and the current value stay with the intended control throughout?

### Edit the row under the pointer

**Explored.** Let two rows overlap by four pixels. Click the exposed edge,
edit the height in the source, undo, reverse the list and click again.
In `relative-styles-overlap-reversal`, `examples/overlap_reversal.py`
showed how picking the wrong row can edit an unrelated literal.
`examples/overlap_exposed.py` assigns the visible span before the click.
Can that work when a row learns its height only after wrapping its text?

## See the program as it runs

### Put editable code beside the reply that changed it

**Explored.** After an agent edits a style class, show its editable
[properties](NATIVE_EDITOR.md#sourcetree-the-code-as-keys-and-values)
under the reply. Drag one number. Can you see the new literal in the diff
and the result in the running app? Compare that with opening a separate
editor. The starting point is `tile-view/theming_lab.py`, which edits its
own style.

### Open the code that is actually running

**Proposed.** Edit two functions on disk, then hotswap only one. Put the
file beside the running definitions. Can you see which change took effect?
Compare with the launch snapshot. The proposed `Source(thing, at="running")`
is [still unavailable](NATIVE_EDITOR.md#not-there-yet).

### Inspect a live value where it is used

**Explored.** Read a function with `seq_len = 384` visible at each use.
Open a value in a nested Melty window without leaving the line. Compare
with hovering to reveal it. Can several uses refer to the same live object?
The old studio and the [native editor’s inline widgets](NATIVE_EDITOR.md#what-works)
offer two starting points.

### Trace a value by its tint

**Explored.** Give `Toggles.profile_mode` a distinctive tint. Follow it
into `is_profiling = Toggles.profile_mode and not paused`. Try fading the
tint at each assignment and mixing it where two sources meet. How many
steps stay legible? The [native editor](NATIVE_EDITOR.md#known-gaps) colors
uses of a definition. Propagation to derived locals was tried in the older
editor.

### Turn a local tweak into a contribution

**Proposed.** Tune a framework constant in an installed app using
[`@save(to_code=True)`](GUI_VIEW_GUIDE.md#5-state). Can Melty gather just
the chosen edits into a reviewable pull request against the source project
while keeping the local edit immediate?

## Reuse a view

### Drop a value between two entries

**Explored.** Drag a value from one collection to a gap in another.
Compare aiming with the pointer and with the top of the dragged view.
Can one undo put it back exactly? The [earlier drag system](../meltygui/core/input/drag_drop_core.py)
is a reference. Moving definitions between two source trees would also
need [structural edits](NATIVE_EDITOR.md#not-there-yet-1).

### Let an editor work on an unfamiliar type

**Explored.** A caller stores a custom value. The desired editor accepts
a tuple. Compare choosing a conversion explicitly with letting Melty find
a path through known converters. Make one edit and inspect the result back
in the caller. Which paths preserve the original type and untouched fields?
Compare with today’s [view swaps](GUI_STYLING.md#2-swap-a-view-while-keeping-its-state).

### Restyle one path through a plain ImGui app

**Explored.** In `relative-styles/examples/track_mixer.py`, try replacing
`toggle` only when called through `strip`. Keep the original mixer source
unchanged. Does an unrelated use of the same helper keep its own look?
Remove the [call selector](GUI_STYLING.md#2-swap-a-view-while-keeping-its-state)
and check that the current mix survives.

## Recognition and replay

### Recognize a file by its material

**Explored.** Give each folder a tint and a texture. Let its files inherit
some of both while keeping a material of their own. Find the same file
after regrouping the browser. When does the mix become harder to read than
color alone? Start with the [texture comparisons](GUI_STYLING_TRIALS.md#texture-rendering).

### Scrub six dimensions at once

**Proposed.** Use a SpaceMouse to adjust six parameters of an icon in one
gesture. Can you return to a shape you liked as easily as with six sliders?
An agent suggested a second comparison using three HDR color channels and
three material weights.

### Resume reading after reflow

**Explored, agent suggestion.** Enlarge the type halfway through a long
conversation. Compare preserving the scroll offset, the first visible
message and the word under the pointer. How quickly can you resume the
sentence? `relative-styles-subtract/examples/reading_pin.py` tried pinning
a heading.

### Replay an edit after the layout changes

**Explored.** Record a drag on a field. Move the window and collapse the
field’s group. Can cues from undo history guide replay to the right field,
open it and optionally restore both the value and navigation afterward?
Compare the older studio’s approach with [input replay](INPUT_RECORDING.md#known-limits).

## Compare experiments

### See whether guidance transfers

**Explored.** Give fresh authors an unfamiliar row to build. Vary one
worked example or one sentence about keys. Put two instances above a
third control, use their default sizes, then reorder the data. Which
versions work on the first submission? The [widget trials](GUI_WIDGET_WAVE_ONE.md)
and [first results](GUI_WIDGET_FIRST_RUN.md) preserve earlier attempts.

### Compare two prototypes side by side

**Proposed by an agent, deferred.** Pick a question, launch two worktrees
at the same size and try the same gesture. Is a list of scripts enough,
or would a browser with recordings and bookmarks make it easier to return
to a promising version? Start with the [matched callers](GUI_STYLING_REIMPLEMENTATION.md#one-application-repository).

<details>
<summary>Where to find the discussions in Hub</summary>

These are 2026 conversations. Search by topic or use the conversation ID
prefix to find the original context. The suggested trials are sketches.

| Topic | Hub conversation and date |
| --- | --- |
| Missing keys, adjacent controls, hit testing | `01a28449` Gui and style experiments review, Dec 17 |
| Editing inputs, comparing inspectors | `01a27f1e` Relative system today, Dec 16 |
| Several inputs at once | `01a2751c` Margin overrides and rectangle levels, Dec 14 |
| Baking styles into Python | `01a28113` Relative styling Astra assessment, Dec 16 |
| Comment overrides and Dangerous mode | `f509ce49` Input tab, Jul 30 and `01a082c7` Nested windows, Sep 8 |
| Inline properties, materials, reading position | `01a279bb` Relative styling progress documentation review, Dec 15 |
| Running source and live values | `649735a5` Source versions, Nov 17 and `84fdb233` Live frames, Aug 3 |
| Tint propagation | `e36e8e7c` Assignments in the editor, Jul 29 |
| Sharing a local edit | `c4073fd4` Relative font changes at runtime, Dec 9 |
| Moving between collections | `42accb35` Universal dict drag and drop, Jun 10 |
| Conversions and call selectors | `a4c88019` Type converters, Feb 24 and `2d0ad1b2` Relative styling effect plan, Dec 11 |
| SpaceMouse | `01a0a1f7` Design unified app icon SVGs, Sep 14 |
| Replay and restoration | `01a073d8-9722` Orchestrator feature, summer 2026 |
| Widget authorship and an experiment browser | `01a2813f` Opus and fable tokens, Dec 16–17 |

</details>
