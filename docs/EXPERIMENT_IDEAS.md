# Experiments and open questions

Explore in a separate worktree with local state. Keep the original
comparison runnable. [Decisions](GUI_REQUIREMENTS.md) and [current calls](GUI_VIEW_GUIDE.md)
live separately. These ideas carry no implementation requirement.

## See the answer beside the symbol

Start with an ordinary PyTorch expression. Which minimum set of views
would let you explore how the result changes with respect to a parameter?
Try a slice, a derivative and the original side by side. What would you
want to adjust without leaving the result? Keep the
[tensor on its own GPU](TENSOR_RENDERING_REQUIREMENTS.md).

## Edit a running design

[Inspect path discovery](INSPECT_PATH_DISCOVERY.md) compares eight ways to
follow a drawing through branches and loops. It includes an independent
check of a projected point's derivative and the cost of inspecting a waveform.

- **Change one fill through a shared rule.** The [three-fill experiment](../tests/test_inspect_fill.py)
  passes three resolved colors to the tuple solver. One target changes
  and two stay at their initial values. A separate RGB gain on each of
  `parent` and `delta`, plus an RGB offset, worked for these samples.
  With only the shared offset, each level adds it again. Moving the
  outer red channel by 0.03 moves the next two by 0.06 and 0.09.
  [Inspect](SOURCE_BINDINGS.md#inspecting-a-styled-fill)
  now gathers the other uses, including later drawings. What should the
  picker show when the written rule couples two colors inseparably?
- **Explore the [result slider](DESIGN.md#edit-a-result-through-a-chosen-input).**
  Start with the calculation alone. Which inputs affect the width?
  Where would an edit to each one go? Try several gains and check the
  width and slope without changing the drawing. Then drag from 100 to
  120 to 140 pixels and back through each input in turn.
- **Find the way back.** With `width = 400 * gain ** 2`, start at
  `gain = -0.5`, drag to zero width and reverse. Both signs can give
  the requested width, and the slope at zero vanishes. What keeps the
  gesture reversible? What should the inspector show when a clamp or an
  unsupported operation prevents an exact answer?
- **Open the inspection menu.** Right-click each of the [two equal
  bars](DESIGN.md#inspect-a-drawing-while-it-runs) in turn. Break where
  the drawing requests the menu. Can you see the corresponding call
  in `mixer` and the live locals in `bar` each time? This isolates the
  opening gesture from input discovery, differentiation and editing.
- **Drag inside the live call.** Use [Live callers](../tools/inspection/live_callers.py)
  to compare [`cache.with_callers()`](GUI_VIEW_GUIDE.md#live-python-callers)
  with independent execution through `melty_window=True`. Look for the new width
  on the next frame, even if the pointer has stopped. Compare a visible
  change with an edit that rounds to the same pixel. Which bodies ran,
  and which drawings could be reused?
- **Follow a gap.** Two gaps depend on one literal, a third looks the
  same by coincidence. Can a person see the affected uses before a
  local or shared edit, then undo it? Compare two ways to move an edge.
  Keep a shared constraint edit a separate gesture.
- **Bake a style into a view.** Remove the style after the edit. Which
  relationships should survive the next parent change? Compare a local
  exception with a change to the shared definition.
- **Move past a minimum.** Enlarge a label through a pane limit and
  reverse mid-drag. Compare connected edges with deliberate adjustments
  to the constraint. Can a style reorder controls while preserving the
  original Python execution and return values?
- **Pick through overlap.** Remove and reverse rows overlapping by 4 px,
  then click the same pixel. Does the visible row receive the edit in
  ordinary and hosted views? See the overlap comparison below.

### Measurements and their limits

A trace follows the executed branch. A derivative describes small
changes near that state. A clamp, a wrap or a different branch can
change the relationship. A zero derivative does not prove independence.
Probe both directions and compare against an actual finite edit.
Check paint, clips, input, the following sibling and scroll extent.

Run `.venv/bin/python tools/layout/probe.py inverse` to try a 15 px
change at 1.25× zoom. The [probe](../tools/layout/probe.py) should find
a 12-unit change. Verify the result in the layout before treating it
as an edit. See the [current runtime](GUI_PROTOTYPE.md#relative-layout).

| Mode | Question |
| --- | --- |
| `derivatives` | Which edges move when an opening changes? |
| `basis` | Which measurements remain independent after reflow? |
| `calls` | Can an edit reach a value across a helper call? |
| `inverse` | Which source change produces the requested edge movement? |

## More questions from earlier trials

- Can a running app show which conditional call needs a name, or which
  loop needs a key? Try comparing call order before and after a reorder.
  Can an author preview a source edit, apply it and undo it?
- Could editable properties live next to the reply that changed them?
  How would the editor distinguish the code executing now from the disk
  and launch versions? Could a tint or inline value follow a symbol to
  every use? Can a local tweak become a shareable change?
- What is the smallest adapter for editing an unfamiliar type? Can a
  value move between collections? Can a selector replace just one path
  in a plain ImGui app?
- Can procedural materials mix continuously like channels of a color?
  Could a file be recognizable by its material? What would a six-axis
  controller add to scrubbing several parameters?
- After reflow, can someone resume reading at the same word? Could
  [input replay](INPUT_RECORDING.md) find an edit by its meaning after
  the layout changes?

## Continuing an experiment

These paths are local to Lukas's Desktop. Check which framework and
binding each interpreter loads. Keep writable data isolated.

- **Relative styles.** Use the same standalone scripts from
  `~/Desktop/relative-styles/examples` with each matching framework and
  ImGui binding. In `meltygui-style-rebuild-independent-essential` run
  `.venv/bin/python examples/style_compare.py`. Compare **Layered** on
  **Cards** with and without the base. Entry Points can launch real
  tasks and shares preferences. Use the sample scenes for isolated work.
  The overlap case is `relative-styles-overlap-reversal/examples/overlap_reversal.py`.
  Earlier evidence lives in `melty-style-results/overlap-reversal`.
- **Widgets.** In `meltygui-widgets-a` and `meltygui-widgets-b` try
  `.venv/bin/python examples/notebook.py`. Search for `tide`, open two
  notes and find the first again after filtering. Keep each kit's
  matching dependencies. Prior briefs are in `melty-widget-waves`.
  Try plain list calls and item renderers before settling the list API.
  Compare current controls in the [widget playground](../tools/widget_playground.py).
- **Guidance.** Give independent authors the same everyday task.
  Preserve their first attempts without coaching. Vary one example
  between runs. Check repeated labels, reordered data, two instances,
  a saved edit and one new property. Record both unexpected successes
  and the first place the author lost control. Compare before adopting.
