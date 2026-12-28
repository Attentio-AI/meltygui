# Inspecting the editor's own settings

27 December 2026. This experiment follows the [recorder comparison](INSPECT_RECORDER_DESIGN.md). Four Astra agents and four Fable agents investigated editor inputs, framework reuse and picking. Two further prototypes combine their findings. MeltyGUI subsequently integrated the `settings` variant with an additional standalone check for class replacement across helper calls. The global, literal and picking experiments remain separate.

## From print to purple

28 December 2026. Inspect now follows the lookup, shows the drawing arguments first in large popups and edits the [saved palette](../meltygui/editor/python.py). The timing comparison below describes the experimental drag behavior.

Right-click the `p` in `print("hello")`. The useful row is `colors["builtin"]`, a purple swatch that opens the existing picker at `#8583CF`. Right-click the string on the same line and the row should be `colors["string"]`, in green. Both draws come from the same line in [`paint`](../meltygui/view/common/editor_view.py).

```python
dl.add_text(cx(column), ty, colors.get(kind, PLAIN), piece)
```

### Where Inspect lost the color

[Hit testing](../meltygui/core/rendering/drawing.py) already selects the right invocation of `add_text`. In the live trace, `piece` was `"print"`, `kind` was `"builtin"` and `colors` was the actual [`COLORS` dictionary](../meltygui/editor/python.py). The third argument, `col`, was `_Opaque`. That explains why `kind` showed **Unknown** even though its value was right.

In the [recorder](../meltygui/model/origin_model.py), `colors[kind]` goes through `_subscript` and `Recording.entry`, which retain the owner and key. Python implements `dict.get` in C. There is no Python body to record. The recorder now keeps the receiver at `_load_attr` and resolves the selected entry at `_invoke`.

Treat the lookup like a branch. Keep the key as a dependency and the selected entry as the edit destination. For a plain dictionary, use the same entry logic as a subscript. On a confirmed miss, follow the default. On a hit, Python still evaluates `PLAIN`, but it contributes no color. Distinguish a missing key from an unresolved lookup. Keep uncertain calls opaque when inspecting them could run user code again, including custom key comparisons.

### What worked

A temporary recorder change recovered the live entry without changing `draw_editor`. [`_Origins.drawn`](../meltygui/model/derivatives_model.py) and [`_ItemRef`](../meltygui/model/source_binding_model.py) already knew how to bind the tuple. Both the key and the entry affected `col`. [`draw_any`](../meltygui/view/common/inspect_view.py) supplied the picker automatically.

- With two keys pointing at the very same tuple, changing the picker replaced only `builtin`. With that key removed, Inspect found `PLAIN`. The displayed program stayed unchanged.
- The color was the 38th row in the small test window. Putting the selected call’s arguments first in the [default presentation](../meltygui/model/inspect_state_model.py) brought the chip into view. This can use the bound fields directly, leaving the other inputs available.
- A second cached editor stayed purple after the first turned green. It sees the same dictionary, but reads it through a global. Calling [`cache.associate(colors)`](../meltygui/core/rendering/retained_gui_prototype.py) once per block paint let the existing `cache.invalidate` on write wake both editors. A [`LiveDict`](APPS.md#share-a-computed-result) also worked with lookup tracing. I would start with the block association. It keeps the plain dictionary and avoids tracking every token read.

### Where the palette edit belongs

28 December 2026. Inspect follows the drawing to the live dictionary and key. The owner decides how to persist the edit. This supersedes the suggestion that Inspect should trace arbitrary initialization code back through `_hex`.

I tried the palette as a dictionary field on a class in a disposable module. Both [save modes](APPS.md#where-state-lives) restored the edited color on the next import. With `@save` the Python file stayed unchanged. With `@save(to_code=True)`, the [checkpoint writer](../meltygui/core/runtime/app_save.py) replaced just `_hex('#8583cf')` with `(1.5, -0.25, 0.75, 0.4)`. That preserved every channel, the comment and the other entries. This works with the current class decorator. The editor uses `COLORS = save({...}, to_code=True)` to apply the same policy to its module dictionary directly.

### Keeping a drag fast

On a warm 24-line block, forcing a redraw with the prototype inspecting `print` on line 1, 10 or 23 took 17.9, 34.8 or 56.9 ms respectively. The recorder saw 6,857, 14,822 and 26,327 instruction events. On line 10, 30.1 ms passed before binding the fields even began. The original recorder without the lookup took 34.7 ms on the same line.

I tried reusing [the binding that survives a popup resize](../meltygui/core/rendering/gui_inspection.py) during a drag of that direct color. Each pass moved the pointer through 19 positions and produced 19 different colors.

| Line 10 picker drag | Median frame | Recorder events per frame |
| --- | ---: | ---: |
| Trace every frame | 37.3 ms | 14,822 |
| Hold the binding | 3.2 ms | 0 |
| Resume tracing | 37.4 ms | 14,822 |

The next step is to keep a direct edit attached to its owner during the gesture and refresh the trace on release. A replaced palette, a changed key or a vanished drawing must invalidate the edit. The experiment held a stable target. It leaves the initial trace cost and changing targets open.

Measured in the hidden GLFW/OpenGL host on Linux, CPython 3.12.3 and an RTX 4090. The block contained 24 lines of `print(len("hello"), v + i)` with a different integer literal for each `i`. Forced redraws used five warmups and 21 samples. Drag passes used three warmups each. These are CPU frame times in the test host, excluding buffer swap.

## Why Toggles disappears

A direct setting read loses its owner before differentiation starts. On the baseline, the following drawing exposes only `end = 64`.

```python
size = Toggles.TextEditor.scope_guide_thickness
end = 64. * size
draw.add_rect_filled(0, 0, end, 32., (.6, .4, .3))
```

1. [`_load_attr`](../meltygui/model/origin_model.py) reads the number using `getattr_static` and returns `Live(1.0)`. It discards the receiver and the field name. A dictionary subscript already keeps both.
2. [`_Origins.field`](../meltygui/model/derivatives_model.py) requires an owner to bind a live number. The unowned number becomes a fixed multiplier. The literal `64.` is the remaining editable input to `end`. Dragging the result can therefore change the scale instead of the setting.
3. Passing the setting straight to `add_line` returns an empty mapping. The baseline enumerates numeric locals and omits the selected call's operands. Standalone `derivatives()` takes a separate path where `_plan` clears its stack at `LOAD_ATTR`.

The [editor](../meltygui/view/common/editor_view.py) adds a second problem. A right-click on a vertical scope guide correctly selected `paint` at line 390. Both the color and thickness arguments had lost their origins. Only `paint` and `block` were being recorded. The live ancestors `pane` and `draw_editor` were missed across calls with attribute arguments and keyword unpacking.

By that point `look(file_tint)` has returned. It builds a namedtuple, including a color of the form `(*rgb[:3], alpha)`. The editor keeps the previous `ed.look` when the new table compares equal. Following only the new object's identity misses the table the painter reads. Matching by number would be unsafe. Three of the five settings start at 1.0.

## What works in the settings prototype

Use the `settings` folder in the kit for the broadest **class setting** coverage. There is no list of recognized settings and the prototype needed no edits to `draw_editor`. The table covers all five direct `Toggles.TextEditor` reads in `look()`. Additional brightness and saturation inputs read inside `Tint` remain outside this pass.

| Target in draw_editor | Row in the popup | Result of a drag in a disposable process |
| --- | --- | --- |
| Vertical scope guide | `scope_guide_alpha` | 0.50 to 0.56, with and without a file tint |
| Same guide | `scope_guide_thickness` | 1.00 to 1.06, with and without a file tint |
| Wash behind a tinted definition | `def_block_alpha` | 1.00 to 1.06. The table kept its 0.055 multiplier. |
| Edge of the highlight behind a use of the symbol | `def_symbol_alpha` | 1.00 to 1.06. The table kept its 0.14 multiplier. |
| Current line highlight | `cursor_line_alpha` | 0.08 to 0.14 **only when explicitly targeting the band**. A normal click lands on the block above it. |

An untinted definition returned neither tint multiplier. The tests used the real popup and compared the live owner, the table on the next redraw and the files before and after. Every drag changed just one attribute. Two idle frames added zero recorder events and closing released the monitoring slot. The default popup now measures its longest label at opening. In a native window, 408 pixels cut off the end of `scope_guide_thickness`.

### How the prototypes fit together

- **Class ownership.** Keep the lookup class, nested path and original value. Reuse tuple reconstruction and the existing class edit policy. Each row checks its owner before writing. The direct planner also handles straight-line dotted names. Descriptors, custom metaclass lookups, stale paths and ambiguous overwrites are left alone. A plain class stays in memory. Existing `@save` and `@save(to_code=True)` behavior passed on disposable classes. [Toggles](../meltygui/core/runtime/toggles.py) is undecorated.
- **The chosen argument.** Inspect visits the recorded call's operands as well as locals. Retained view identities supply the ancestor chain even when argument parsing stops. The recorder follows a recognized namedtuple factory, its argument map and a known final component of a starred tuple. When the assignment in `if fresh != obj.table: obj.table = fresh` is skipped, the link belongs to that object and attribute. A test using two holders of the same tuple caught an earlier version assigning the setting to both.
- **Tinted definitions.** The settings variant also follows simple Python helpers that receive a calculation and have no global or attribute names in their code. It can retrieve the table from a plain object slot. This follows the actual return branch of `tone`. It represents a narrow class of helpers and can still observe more code than necessary.
- **Redraws.** [Readers](../meltygui/core/rendering/gui_readers.py) wakes the inspected view after an edit. Recording pauses after the selected drawing in an unshared painter and resumes when the pass ends. Shared recordings and active loop checkpoints keep their monitoring. Bypassing checkpoints for every draw containing an attribute cost 16.80 ms on the waveform. Expanding only the picked iteration's arguments brought that back under 2 ms.

## Comparison

The `attributes` variant fixes direct class reads but misses the real guide. The `table` variant reaches the cached guide. `guides` combines those approaches with standalone discovery, guarded owner checks and the shorter recording window. `settings` extends it to the two tinted regions. The final three rows isolate module names, inline operands and hit testing.

Net runtime lines exclude tests. Timings are milliseconds per warm forced redraw, with the popup open except for the 512-child control. The small guide scene uses a custom inspector to collect fields. Each kit folder is a standalone overlay on the same reference.

| Kit folder | Lines added | Small guide | Wave | Helix | 512 children | Tests passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference | 0 | 3.57 | 1.68 | 1.10 | 3.80 | 139 |
| `attributes` | 86 | 3.48 | 1.69 | 1.03 | 3.70 | 147 |
| `table` | 166 | 4.72 | 1.65 | 1.11 | 3.76 | 143 |
| `guides` | 259 | 2.81 | 1.70 | 1.08 | 4.03 | 155 |
| `settings` | 273 | 2.79 | 1.80 | 1.15 | 3.69 | 158 |
| `globals` | 39 | 4.35 | 1.71 | 1.08 | 3.88 | 142 |
| `literals` | 91 | 3.63 | 1.66 | 1.15 | 3.61 | 145 |
| `picker` | 31 | 3.54 | 1.66 | 1.13 | 3.76 | 154 |

The 512-child control uses 25 warmups and 160 frames. Its numbers vary on a shared machine. For the reference and guides rows the table uses the median of three run medians for that control. Other columns use one run except where stated. The picker includes the editor pointer suite. The test totals overlap. The globals and literals runs each emitted nine native cleanup warnings about objects dropped on another thread. The independent tester ran the 26 origin tests for settings in 0.56 s and repeated both definition tint drags.

### Real editor file

We displayed all 1,521 lines of `editor_view.py` with the normal popup, jumped to line 115 and clicked the nested guide. The viewport was 732 by 508. Each run used three warmups and eleven measurements. The table shows the median of three process medians on CPython 3.12.15, Linux, RTX 4090 and GLFW/OpenGL.

| Variant | Guide redraw | Instruction events | Guide fields |
| --- | ---: | ---: | --- |
| Reference | 12.42 ms | 16,268 | None |
| Guides | 4.42 ms | 3,287 | Alpha and thickness |
| Settings | 4.83 ms | 3,299 | Alpha and thickness |

The first combined version recorded the rest of the painter after the selected call, taking 15.41 ms. The improvement depends on where the drawing occurs. A glyph on the same row was reached later in the function. It took 10.20 ms in the settings variant and still exposed no text fields. The separate literals variant recovered the actual syntax color and vertical offset there in 13.57 ms. Those costs exceed an 8.33 ms frame budget.

Every tested variant retained the 29 original right-click writes and the previous-value edit, both original drags, the changing-input checks on 45 frames per drawing and the sorted point slope within 1.3 × 10⁻⁹ of finite differences. Three existing standalone checks involving branches still return no edit. These checks cover the tested drawings. They do not imply arbitrary Python calls, caching patterns or other CPython versions work.

## Other constants and remaining limits

- **Module values.** The globals prototype exposed `LINE`, `PAD`, `FOLD` and `PLAIN`. `BAR` was available after a scrollbar was drawn. Live module edits changed measured line height from 16 to 23 and gutter width from 43 to 57 in a disposable editor. The broad scan includes fallback arguments Python evaluated even when unused. For example, `colors.get(kind, PLAIN)` evaluates `PLAIN` even on a hit.
- **Inline values.** The literals prototype followed the actual palette entry and the `.5` text offset. It distinguished the two equal `.5` endpoints of the guide. In a direct scrollbar probe it separated the two 2-pixel insets and 3-pixel rounding. Those values belong to source occurrences. A user-facing combination should distinguish editing a local literal from editing a shared setting.
- **Picking.** The picker prototype reached line numbers, fold triangles and a tinted background through empty views. Selecting a primitive alone can still leave incidental locals such as `x`. A block with its own drawing still covers the caret band and scrollbar. The width of the scrollbar and the minimum thumb size of 24 are separate from the class settings.
- **Next integration.** Keep the class owner and the selected-argument walk together. The settings prototype is the strongest editor result. Treat the cache guard and factory recognition as the maintenance risk. Combine the selected literal and palette work only with evidence for the actual operand. Use the broad global scan for diagnosis. Offering every read risks editing a fallback that never contributed to the drawing.
