# MeltyGUI documentation wishlist

29 December 2026

I want to open the docs with a question like **“How can I change one control in
an app I didn’t write?”** and leave with a working call. If the call falls short,
I want to know where Melty made the decision and how to reproduce the gap.

**I’d start with three edits.** Show how to style an imported app, follow
one selector through the runtime, then use the mixer to explain what happens
when the control under the pointer moves during a drag.

These are proposals for the documentation. The [view guide](GUI_VIEW_GUIDE.md)
and [style guide](GUI_STYLING.md) describe current calls. The
[decisions](GUI_REQUIREMENTS.md) record intent. Conditional `visible=` rules
and the drag-and-drop APIs from the trials are experimental.

## First pass — make existing capabilities easy to find

### 1. Change an imported app from the outside

- [ ] Put a short entry beside [Public views](GUI_VIEW_GUIDE.md#public-views)
  and link it from [Find what you need](../README.md#find-what-you-need).
  Include the calls in the entry itself. A reader searching for
  “change one control” or “replace a renderer” should find `style(inside=...)`
  and `view=` even if they never think to search for “styling”.
- [ ] In [Select calls](GUI_STYLING.md#select-calls), show a complete second
  file that imports an existing app. Start with one property, narrow it to
  one path, then swap the renderer with `view=`. Show how to remove the rule.
  Include the command to run the second file and the visible result of each edit.
- [ ] Use a real app for the first example. In the [to-do list](../examples/gui_todo.py),
  let the first task’s checkbox change the filter’s appearance. Keep the selected
  filter and the other controls working. Show the same condition driving a
  second property.

**Why start here?** The existing `inside` function can already change a table
as the app runs. In an offscreen check, a replacement that drew nothing and
returned the supplied value hid and restored the filter in the unmodified
to-do app. That experiment also left a gap in a collection and misplaced a
sibling after `same_line()`. A useful example shows where the technique stops.

### 2. Follow one style rule all the way to the call

- [ ] Add a short annotated trace to the [runtime guide](GUI_PROTOTYPE.md#relative-layout).
  Begin with the [tab selector](GUI_STYLING.md#select-calls),
  `style(inside={(draw_tabs, draw_tab): style(radius=4)})`. Follow one tab
  through the table below, then try an unrelated button.

| Question | Where to look | What to show |
| --- | --- | --- |
| Which call did I select? | [`Table.ending`, `Table.within`, `rank`](../meltygui/core/styling/style_table.py) | Two controls with the same caption under different parents. Match one by path. |
| Which properties win? | [`Context.step`, `joined`](../meltygui/core/styling/relative_style.py) | Two matching rows set different properties. Add a conflict on just one property. |
| Who chooses the renderer? | [`Calls.call`, `stepped`, `drawer`](../meltygui/core/styling/relative_style.py) | Follow the original call, a replacement, and the return to the original. Track the value and identity. |
| When does a changed rule take effect? | [`Asked.layer`, `Styles.refresh`](../meltygui/core/styling/relative_style.py) | Compare a live block, a decorator and a cached child running alone. Show what wakes an idle window. |
| Who owns the label, space and hit area? | [`Rows`, `_draw_rows`](../meltygui/view/common/dict_view.py) and [`KeyPath`](../meltygui/core/rendering/keyed.py) | Follow a nested field from row measurement through label painting to its editor. |

In the first 18 implementation runs, all five agents that added visibility
through styling had received the style dispatch and live table code before
their first production edit. None of the other 13 had. That makes these
symbols good candidates for the [code map](repo-map.md#code-map). The order
of reads alone cannot tell us why an agent chose a design.

### 3. Show what happens when the gesture changes the layout

- [ ] Extend the [opening mixer](GUI_VIEW_GUIDE.md#write-a-view) with two
  versions. In one, an Expert switch controls whether Reset appears. In the
  other, Reset appears whenever gain is nonzero. Use an ordinary Python
  condition to demonstrate what works today.
- [ ] Start at zero. Drag gain until Reset appears, keep dragging, then
  return to the press point before releasing. Show the pointer position,
  the field’s origin and the resulting gain at each step. Explain the
  difference between a local hit position and distance traveled on the
  window surface.
- [ ] Add “my number jumps when the field moves” to
  [Chat symptoms](repo-map.md#chat-symptoms), with a link to
  [`ImGuiInput.deliver`](../meltygui/core/rendering/gui_imgui_input.py).
  Verify the current behavior before describing a fix as available.

The two versions differ by one condition. All five style prototypes passed
the independent-switch case. Only one returned to zero when the field moved
during the drag. The example exposed a problem that also occurred with a
plain Python `if`.

## Second pass — explain the decisions behind styling

- [ ] **Follow one property through the engine.** Use `radius` to show
  what happens to a number, a callable and a list of stops. Trace
  [`_radius` and `paint_layers`](../meltygui/core/styling/relative_style.py)
  into `Style::fold` in the [native binding](DEVELOPMENT.md#the-imgui-binding)
  and finish at a painted corner. Compare that path with the Python
  `fold` used for spacing. Which parts can a new property reuse?
- [ ] **Work through two layers numerically.** Build on
  [relative rules](GUI_STYLING.md#write-relative-rules). Start with a parent
  at 0.20 and a child at 0.25. Move the parent to 0.30, keep the 0.05
  difference, then change that difference in a second layer. Show what
  happens after removing each layer. Repeat with a heading and caption.
- [ ] **Show how far one edit travels.** Pair
  [scope](GUI_STYLING.md#choose-a-scope) with
  [connected edges](WINDOW_COLLISION_COLUMNS.md#connected-edges).
  Show one lambda changing many nested surfaces using just `parent` and
  `delta`. Then show a label moving a pane edge. Explain which relationships
  carry the change and when editing a shared constraint is a separate choice.
- [ ] **Draw the spacing arithmetic.** In
  [Levels and margins](GUI_STYLING.md#levels-and-margins), mark both shares
  of a sibling gap, the outer edge, a wrapped group and an explicitly
  positioned child. Cross zero into overlap. Show which item receives the
  press, then reverse the edit. Include a field drawn before its button.
- [ ] **Trace one color from Python to the display and back.** Use one
  signed, above-white tuple across [HDR and color](HDR_PORTABILITY.md),
  [decoration](GUI_STYLING.md#decoration), [effects](GUI_STYLING.md#effects)
  and [Inspect](SOURCE_BINDINGS.md#inspecting-a-styled-fill). Label the
  authored tuple, resolved fill, composited pixel and saved value. Show
  why picking the resolved fill can differ from sampling the screen.
- [ ] **Show the same style on different drawing paths.** Compare a stock
  control, a draw-list mark, a collection leaf and a hosted ImGui view.
  Mark where a selector can name a Python call, where the native binding
  applies a style, and what remains outside either mechanism. Link
  [selector tests](../tests/test_style_inside.py) and
  [hosted view tests](../tests/test_gui_module.py).

## Third pass — make the rest of the framework navigable

### Getting started and choosing a view

- [ ] **Give a new app author a short route to a working window.** Join
  [Setup](DEVELOPMENT.md#setup), [the first app](APPS.md) and
  [the public calls](GUI_VIEW_GUIDE.md#public-views). Show which imports
  come from `meltygui` and which come from `meltygui.rust`. Include the
  launch command, what appears on screen and what survives a restart.
- [ ] **Complete the public view index.** On 29 December,
  [the stub](../meltygui/rust.pyi) declared 30 `draw_*` functions. Before
  this list, `draw_class`, `draw_none` and `draw_value` had no mention in
  `docs/`. Explain how callers reach each through `draw_any`. Link the
  other four names missing from the view guide to their existing coverage
  elsewhere in the docs. Those are `draw_any_nested`, `draw_context_menu`,
  `draw_history` and `draw_tab`. Keep full signatures in the stub.
- [ ] **Explain how a Python value gets its editor.** Show the order in
  [`default_for`](../meltygui/core/rendering/gui_any.py) with a named field,
  an RGB tuple and an unfamiliar type. Compare registering a default,
  exposing keys with [`keyed_as`](../meltygui/core/rendering/keyed.py)
  and replacing a renderer in one style scope. Add a read-only adapter,
  then give it a setter.

### Following values, gestures and windows

- [ ] **Where did my edit go?** Connect [identity](GUI_VIEW_GUIDE.md#identity),
  [state](GUI_VIEW_GUIDE.md#state) and [persistence](APPS.md#where-state-lives).
  Reorder two editors on the same model. Omit an argument, pass explicit
  `None`, clear an override and reopen. Track what the caller receives
  separately from what the control remembers.
- [ ] **Who owns the pointer?** Walk through a press, movement, a pause and
  release in [Input and scrolling](GUI_VIEW_GUIDE.md#input-and-scrolling).
  Show how `event.reach`, capture and the current hit differ. Include
  the [file browser’s](../meltygui/view/common/file_browser_view.py)
  double click and the unclaimed gestures that move and resize windows.
  Explain when a cached view needs to run again for an active ImGui item.
- [ ] **What runs again?** Add a decision table to
  [What runs a view](GUI_VIEW_GUIDE.md#what-runs-a-view). Compare sharing
  a [`LiveDict` value](APPS.md#share-a-computed-result), following a
  [view handle](DIFF_PAIR.md#use-another-producer), invalidating an object
  edited in place and [waking a reader](GUI_PROTOTYPE.md#results-from-other-threads)
  from a worker. Include a case where nothing should run.
- [ ] **What changes when a control becomes a window?** Show the same
  control inline, floating, in a popup and in a [second native window](GUI_VIEW_GUIDE.md#windows-and-popups).
  Which call owns its value, when does the edit arrive, and what happens
  if the calling branch disappears?

### Inspect, computation and debugging

- [ ] **Follow one calculation in both directions.** Start with two equal
  gains owned by different callers. Use [`derivatives()`](SOURCE_BINDINGS.md)
  in plain Python, then inspect the result on screen. Identify which inputs
  contributed, which have known slopes and which have a writable owner.
  Include an [inactive limit and an unknown dependency](SOURCE_BINDINGS.md#input-metadata).
- [ ] **Show where a new operation belongs.** Trace a scalar and a shared
  color through [`Bindings._assign`](../meltygui/model/source_binding_model.py),
  [fitting and pinning](../meltygui/model/source_expression_model.py)
  and [writeback](NATIVE_EDITOR.md#what-gets-written). Show what the
  default and a custom inspector receive, and how to check that the
  [live value](SOURCE_BINDINGS.md#runtime-state) agrees with the next run.
- [ ] **Bring the tensor goal into a small example.** Start with an
  ordinary PyTorch expression and compare a value with its derivative.
  Link [current rendering support](TENSOR_RENDERING_REQUIREMENTS.md#implementation-status).
  Show what stays on the owning GPU and what crosses to the display.
  Label the boundary between public calls and internal renderers.
- [ ] **Give contributors a short debugging recipe.** Connect
  [a missed press](repo-map.md#chat-symptoms) to a one-frame check in the
  [test host](../tests/editor_host.py). Show how to tell a cache hit from
  a missed wake and [measure 512 views](DEVELOPMENT.md#measure-the-workload).
  Distinguish evidence from offscreen checks, desktop interaction and
  hardware measurements.

## How I’d review a documentation pass

1. **Try it from the docs alone.** Give a fresh reader the goal and the
   public guides. Can they run the example, see the expected change and
   undo it without searching implementations, tests or stubs?
2. **Change one fact.** Move the controller after its dependent field, use
   an empty collection, or put the same view in a floating window. Record
   the first step the guide leaves unexplained.
3. **Check the boundary.** For a framework contributor, follow the named
   symbols to a focused test. For example, [renderer swaps](../tests/test_style_inside.py)
   and [omitted values](../tests/test_gui_value.py) exercise different
   parts of the same call. Keep an observed limitation distinct from an
   intended guarantee.
4. **Keep one place for each answer.** Link from the public call to its
   guide, then to the runtime owner and a small reproducer. Keep historical
   comparisons and [implementation proposals](INSPECT_PLAN.md) clearly
   labeled so a search result cannot make a proposed API look available.
