# Following a result across calls

Design and implementation notes, 29 December 2026. Part of the [Inspect plan](INSPECT_PLAN.md).
See [result bindings](SOURCE_BINDINGS.md#following-a-result) for the running interaction.

The first implementation connects view options, completed helper calls,
the drawing behind a selection, fill and corner trails, transient outlines
and logical font size and weight. It uses the existing layer fold and
per-pass recordings. Automatic worker handoff, durable recordings across
cache generations and a public scoped recorder remain proposals.

Right-click the purple part of Note tile 71. A swatch should appear beside
`tint` in the open `note` row. Follow it to line 56 of Tile View.

```python
@gui(listen=(), tint=(0.24, 0, 0.28, 1.0))
def note(input_value: dict, width=0.0):
    ...
```

Editing this literal recolors every Note that inherits it. If one caller
supplies its own tint, picking that Note should lead to the caller. This
must work even when both tuples have identical channels. The author of
`note` has already said everything the framework needs.

## One rule for a live call, a cache hit and a decorator

**Wherever code consumes a value, connect that use to the call or
declaration that supplied it.** The consumer knows which answer it used.
The producer knows how it got the answer. Inspect starts at the selected
use and follows those links backward.

Keep two relationships in the same recording. A caller tells us where
to show a call. A value's origin tells us what an edit changes. A shared
calculation can appear under two callers and still have one editable
coefficient. A function that simply returns its argument deserves a row
in the call history even though there is no arithmetic to differentiate.

| Existing piece | Proposed change |
| --- | --- |
| [`Recording.capture` and `Segment`](../meltygui/model/origin_model.py) | Keep the input slots and result origin. Also keep the contributing calls, their source locations, named arguments, return origins and links to nested calls. Index them within the segment. |
| [`_Origins.connect`](../meltygui/model/derivatives_model.py) | Bind those slots to this use's actual inputs. Keep the call information beside the resulting binding. Share existing Source and runtime owners across uses. |
| [`Bindings`](../meltygui/model/source_binding_model.py) | Let a selected call have named results alongside its arguments. A result can be an existing binding, a connected calculation or a read-only observation. |
| [`stack` and `Group.detail`](../meltygui/model/inspect_stack_model.py) | Show live callers in order. Expanding a result follows its producer calls, including completed helpers. Expand one level at a time and stop at repeated references on the current path. |

The proposed internal operation can be as small as this. The result name
belongs to the caller that already knows it.

```python
# When the producer runs, keep the recording with the answer.
value, segment = recording.capture(function, args, slots)

# When the selected call uses the answer, supply this use's bindings.
call = origins.connect(segment, arguments)
selected.result(name, call.result, producer=call)

# A direct assignment can share the existing binding.
selected.result(name, argument)
```

Here `call.result` binds the return origin once, including each component
of a vector. A producer can return several results. Connect the specific
component to the destination that read it. Carry the recording alongside
the answer in the cache, view invocation or job that already holds it.
Application code keeps using ordinary Python values.

For example, these are the edges for two possible picks on tile 71.

```text
note → tint → @gui argument on line 56
note → background → Look.background → mix → gain
                                   → incoming tint → same @gui argument
```

The second path applies if a style transforms the tint. Without a
transformation, show the direct swatch once. With one, editing the
resolved background should adjust the rule by default. Editing the
incoming tint should still lead straight to the declaration.

Both [`derivatives()`](../meltygui/model/derivatives_model.py) and the
popup should ask the same recording for the selected call's bindings.
A right-click chooses the call. The proposed [scoped recording](INSPECT_PLAN.md#start-with-two-equal-gains)
can choose it in a test without a window. The flat mapping, `fields.stack`
and a custom inspector must share the same edit. Keep colliding names
distinct by call and slot, even when a flat label needs qualification.

## The Note tile and other annotations

A call has inputs that the framework consumes on behalf of its body.
Retain access to these even when the Python signature omits them.
On inspection, follow the actual read through [retained arguments and caller keys](../meltygui/core/rendering/retained_gui_prototype.py),
the [native parameter origin](../native/gui_prototype/src/lib.rs) or a
state slot. Each resolver reports its own choice. Reconstructing precedence
in Inspect would miss overrides written during the body.

For tile 71 the input comes from `@gui`. Reuse `_Scope.decoration`,
`_Parameter` and [`parameter_edited`](../meltygui/core/rendering/gui_prototype.py)
to edit the verified Source occurrence and update live declarations.
Generalize the decorator lookup to accept the defining call site and
argument key from the decorator. This removes the need for a list of
decorator names in the binder. Resolve the source lazily. Keep a computed
option visible when its origin is unknown. Never rerun a decorator to
find an input.

The same distinction applies to `@style`, a style class, a `with style`
block and an `inside` match. Keep the winning declaration for each
property alongside the selection made by the [style engine](../meltygui/core/styling/relative_style.py).
`joined` merges properties and `layer` shares equal values, so a layer ID
alone cannot identify the author.

For `state: Settings`, the annotation explains construction. Once
constructed, the live instance owns its edited fields.
An explicitly supplied object keeps its caller. A parsed annotation such
as `# [tint=(...)]` can supply its existing [source range](SOURCE_BINDINGS.md#inspecting-a-drawing)
when the editor draws a use of the symbol.

**Timing matters.** The [executor](../native/gui_prototype/src/executor.rs)
finishes the capture before it calls `_background`. Keep declaring the
popup while the view is live. Attach a direct option as soon as its owner
is known. Let the final consumer publish the actual result to the same
selection after return. Match the surface, view identity, execution and
output slot. Discard results from a replaced execution. Wake just the
popup for a late result.

A styled tint can already have a trail from `Styles.backdrop` at view
entry. Attach the value used for painting, before effects, even when
the compositor receives transparent pixels because a margin caused
the view to paint its own background.

## Ask the style engine what it applied

On one rectangle, keep the written inputs and resolved results separate.

```text
v add_rect_filled
    col                  [swatch]
    rounding             16
    background           [swatch]
  v radius               8 px
      Look.radius        parent + delta * 0.5
        parent           0
        delta            16
        0.5              look.py
> draw_card
> main
```

1. **Pick the use.** Replace the `fills[0]` selection in
   [`Drawing._after`](../meltygui/core/rendering/drawing.py) with the
   selected drawing or view's identity. Each property actually applied
   to it can report its result. Keep direct drawing hits ahead of empty
   space. A view's own painted ground is a selectable result too.
2. **Record the decisions once.** In `meltygui-imgui`, `Style::fold`
   already applies layers. Its `Level` holds `tones`, `rounds` and
   `strokes`. Extend the color-only `core.pyx` export to describe each
   applied stage on demand. Include the incoming and parent references,
   the chosen declaration, offset or rule answer, component mask and
   actual result. Record transient marks at use before their trail goes
   away. Connect additions, deltas, pass-through components and clamps
   with existing expression operations. The renderer decides which
   layers, parents and stops applied.
3. **Join the rule.** Observe the scalar and vector paths of
   `_style_answer`, including component fallback. Keep a recording with
   the specific cached answer and revision. Link each stage to that
   answer when consumed, including on a cache hit. A cached answer can
   serve several parents. Bind each use separately. A deduplicated
   list of answers read by a view loses this distinction. Keep the
   association per stage while tracing, using the answer held by
   `rule_ask`. Reuse the engine's normal cache checks for older answers.
4. **Offer ordinary values.** The producer supplies the value's meaning.
   Preserve signed, above-white Rec. 2020 values through the fit. Keep
   the existing conversion to the color picker's RGB or RGBA tuple.
   Present four radii as named corner fields backed by the same tuple
   components. Four floats alone would select
   the color picker. Keep outline width a scalar. Show one radius when the
   four corners share the same calculation.

Generalize the existing [gesture and pinning logic](../meltygui/model/inspect_fill_model.py)
to operate on bindings sharing writable owners. Start with the innermost
contributing layer. Let the user choose another input. Fit the selected
result first, then minimize movement of the other observed results from
their values at press. Compare like units. Keep raw drawing arguments
independently editable. Solve using the recorded arithmetic and check
the achieved result on the next real draw.

Hold the original inputs and their written form for the gesture. When
the target returns to the starting value, restore them exactly if the
owner, expression and other inputs are unchanged. Honor intervening edits.
Keep native precision and color conversion at the value boundary.

Remove the background-only rule search, offset lookup, trail reconstruction
and `hasattr(field, 'layer')` test as the producer supplies those facts.
Replace `_StyleCall` in the instruction recorder with ordinary recorded
arguments consumed at style entry.
Adding outline width should require no branch in Inspect, the recorder
or the solver.

## Lifetime and missing information

Record on demand. Keep the [existing scheduler](GUI_PROTOTYPE.md#live-python-callers)
and independent popup redraws. Outside a recording, add no tracing,
per-shape allocations or polling. Release records on dismissal, replacement,
failure or retirement. Before writing, validate the selection, owner and
source revision. A changed target cancels the old edit. A missing recording
can be filled on the next ordinary evaluation. Until then show the
known value and any independently verified inputs.

Detach completed recordings from Python frames before keeping them in
a cache. A literal's `Site.trace.frame` can currently hold unrelated
locals alive. Keep the source site, code revision and references needed
to validate the owner. A worker can hand off a segment with its result.
The consumer accepts the matching job and generation and drops superseded
results. Equal output values never establish ownership.

## Proof and implementation order

- **Direct assignment.** In a disposable copy, exposing the existing
  decorator binding gave tile 71 a real swatch. Editing and reversing
  changed only line 56 and updated all five inheriting Notes. Next check
  an equal caller override, its removal and a state change during the body.
- **Three different results.** In the [hosted style fixture](../tests/test_relative_style.py),
  connecting the outer rule invocation let the ordinary solver change
  the four radii from 8 to 12 px, outline width from 3 to 4.5 px and a
  gray fill from 0.33 to 0.465 independently. All three returned
  to their starting values within native precision. Bypassing the usual
  color conversion and rounding left the color literal at 0.5000000033
  instead of 0.5. Check the source as well as the next draw.
- **Select the right call.** The experiment picked the outer invocation
  manually and wrapped the scalar call. Picking the last invocation
  instead edited a nested probe. In `core.pyx`, scalar rules currently
  bypass the observer in `_style_call`. The next test should pick the
  actual drawing through the popup and use the native scalar path.
- **Generalize.** Repeat with equal declarations, nested cached views,
  shared rules across windows, signed HDR colors, independent corners,
  a clamped result and reversal. Check one helper that returns its input
  and another that computes it. Extend the [worker test](../tests/test_origin_paths.py)
  with out-of-order completion and a check that unrelated locals can be
  collected while the result is held.
