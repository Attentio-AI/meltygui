# Editing a result through Source

Two bars have the same gain. Which one moves when you edit the result?
Save this as `bars.py` in a scratch folder. Run it with
`.venv/bin/python -i /path/to/bars.py`. `derivatives()` returns an
editable mapping. Edits here change that file.

```python
from meltygui import derivatives


def meter(gain):
    width = gain * 200
    return derivatives()


def mixer(levels):
    return meter(levels["left"]), meter(levels["right"])


def app():
    levels = {"left": 0.5, "right": 0.5}
    return mixer(levels)


left, right = app()
```

Both widths are 100. `right.gain = 0.6` edits the literal under `"right"`.
`right.width` becomes 120. Set `right.width = 100` to solve back to 0.5.
The left bar stays at 100. Both slopes are 200. The owners differ.

In a view, `draw_any(derivatives())` shows these rows. Or right-click
the lower [bar](DESIGN.md#inspect-a-drawing-while-it-runs) and drag
`gain`. The binding lasts through the drag. Running locals keep their
values. The next draw reads the edit.

[Usage, slope and ownership](#input-metadata) answer different questions.
In `min(width, limit)` a higher limit contributes with zero slope.
An opaque operation can leave a dependency unknown. A known measurement
can still lack a writable owner.

## Editing the return value

Pass an ordinary Python function to `derivatives` to run it once. Try
`.venv/bin/python ../cleanslate/inspect_calculation.py` or run this example.

```python
from meltygui import derivatives


def total(order, *, product):
    price = order[product]["price"]
    return price * order[product]["quantity"]


order = {"coffee": {"price": 5., "quantity": 4},
         "tea": {"price": 5., "quantity": 4}}
fields = derivatives(total, order, product="tea")
start = fields["return"]
fields.assign("return", 24., through="price")
assert order["tea"]["price"] == 6. and order["coffee"]["price"] == 5.
fields.assign("return", start, through="price")
```

Read back `fields["return"]` for the achieved result. The solver uses
recorded arithmetic. Side effects in the function and its helpers happen
only on the original call. The returned mapping describes that execution.
Call again for a changed branch or a replaced owner. If the function
returns `price` directly, `through="price"` still works. Two paths to the
same price share one editable value. Replacing a parent on one path
invalidates edits through that path, even when the new parent contains
the same child. This includes tuples and objects with a `__call__` method.
A read of `item.price` inside `item.cost()` keeps the same checks as a
direct read. Replacing the item or adding an instance override cancels an
old edit to the class default before it can change the Python file.

Recording needs CPython 3.12 or 3.13 and an available monitoring slot.
Without one, the function still runs once and the return is read-only.
Operations the recorder cannot follow may also yield read-only results.
Use `derivatives()` inside a function to ask about the current scope.

## From an edit to its owner

The [default inspector](GUI_VIEW_GUIDE.md#right-click-inspection) passes
a stack of grouped bindings to `draw_any`. A custom inspector receives
the original mapping. A recorded selection also exposes `fields.stack`
unless a local already has that name. All paths share the same edits.

1. [`Bindings._assign`](../meltygui/model/source_binding_model.py) checks
   writability and the source revision. Direct edits go to their owner.
2. [`Expression.solve`](../meltygui/model/source_expression_model.py)
   fits a scalar target. `_solve_components` groups outputs sharing inputs.
   `_fit` finds a joint answer, as in [gray](#tuples-and-colors).
   For a [styled fill](#inspecting-a-styled-fill), [`_Pins`](../meltygui/model/inspect_fill_model.py)
   supplies other colors for `_pin` to preserve where possible.
3. `_write` applies the result. Read the achieved value, then compare
   the next draw and the [saved definition](NATIVE_EDITOR.md#what-gets-written).
   For a new operation check both the [recording](GUI_PROTOTYPE.md#drawing-inspection)
   and its [value and gradient](#explicit-bindings).

Signature defaults affect callers still using them. Supplied arguments,
local state and decorator options retain precedence. [`local`](#runtime-state)
edits one view. `defaults` edits the shared definition. Captured cells
change in memory for every closure sharing them.

Inspect can replace a body constant at its exact instruction. Equal
literals remain independent. Folding can remove an operand. An unknown
function or a wider instruction can delay the edit until reload.

The nearest name wins. Use `source.some_input` for the local and
`source["editor_window.some_input"]` for its caller. Plain callers
contribute names used in the calculation. Enclosing views expose even
unused parameters under `callers`.

### Booleans and strings

`fields.enabled = False` and `fields.label = "Open"` assign directly.
The popup uses `draw_bool` and `draw_str`. Source preserves types,
quotes and escaping. Mixed tuples can still fit numeric components.

Inspect follows executed switches and comparisons. A label can come
from `add_text` or a field inside an f-string. The formatting expression
survives. Editing a condition can change the next drawing.

### Tuples and colors

```python
def design():
    color = (0.2, 0.7, 1.5, 0.8)
    point = (100, 200)
    x, y = point
    gain = 0.5
    gray = (gain, gain, gain)
    return derivatives()
```

With `fields = design()`, `fields.point = (120, 210)` edits both
coordinates in one splice. `fields.x = 150` edits the first. `draw_any`
shows [tuple rows or a color chip](GUI_VIEW_GUIDE.md#how-draw_any-picks-an-editor).

Nested tuples can cross calls and dictionary entries. Unpack them or
use constant integer indices, including negative ones. Preserve shape
and leaf types. Numbers must be finite. Live dictionaries receive a
replacement tuple at the original key.

`fields.gray = (1., 0., 0.)` asks one gain for three different values.
The joint fit gives one third. All three uses of `gain` survive. Even
unchanged channels count. Nonlinear fits can find a local approximation.

### Dictionary entries

In the [mixer](#editing-a-result-through-source), `gain` and
`levels["right"]` in the second call share one edit. Passing a live dict,
as in `mixer(Mixer.levels)`, edits it in place under its [usual save
policy](APPS.md#where-state-lives).

Standalone `derivatives()` follows straight-line Python arithmetic, tuples,
direct calls, `min`, `max`, numeric module values and constant string,
integer and tuple keys through nested dictionaries and aliases. Custom lookups,
dynamic keys, branches or a file still loading can leave rows missing.
Without recording, class ownership can be lost across a finished helper
call or a possible mutation. Fresh reads and independent inputs survive.

`size = Theme.Editor.width` can expose both names. Editing either updates
the definition via Source and the live class, even without a decorator.
Inherited fields follow their defining class. An equal replacement
class can’t take over an existing edit. `draw_any(Theme)` still follows
the class’s save policy.

### Following a temporary list

An edit through `gain = list(levels.values())[1]` reaches the dictionary
slot that supplied the second value. A list created during the call keeps
the origin of each element. A list passed into the calculation still
provides writable inputs. See [the example and diagnostic](INSPECT_PROVENANCE.md).

The recorder can follow ordinary structural operations on exact builtins,
including shared iterator pulls, unpacking, slicing and reversal. Sorting
can use observed Python key results with ordinary scalar and tuple order.
When a native callback hides a permutation, that route can remain read-only.
Inspection never calls a user key function again to recover the order.

A call can affect a cursor even if its return value is discarded.
For example, `any(rows)` can advance `rows`. If the recorder cannot
account for the movement, the following `next(rows)` supplies no writable
position. The result remains visible at the value Python returned.
[Ownership checks](INSPECT_PROVENANCE.md#when-a-label-stops-being-evidence)
also cover mutations through aliases and pulls shared with a generator.

## Inspecting a drawing

Right-click `print` in `draw_editor`. Open the purple swatch beside
`colors["builtin"]` to recolor Python builtins, including `len`. A string
on the same line selects its own color. The recorder follows
`colors.get(kind, PLAIN)` to the chosen entry or, for a missing key,
the fallback. [The palette](../meltygui/editor/python.py) saves edits
to its defining file at checkpoint or clean exit. The displayed program
stays untouched.

With a free Python 3.12+ monitoring slot, [Inspect](GUI_VIEW_GUIDE.md#right-click-inspection)
records the next execution of the selected drawing. Following the actual
branch distinguishes equal inputs, dynamic dictionary keys and projected
points after a depth sort. Literals edit their file. Live dictionaries
keep their owner.

Right-click the background of a tinted definition or the highlight under
a use of its name. The **tint** swatch edits the RGB channels at the
declaration, including in another project file for a resolved import.
For example, with `# [tint=(0.82, 0.273, 0.336, 1.0)]` above a function,
the fourth number stays intact. The separate `def_block_alpha` and
`def_symbol_alpha` controls change the editor's opacity settings in
`toggles.py`. A vertical guide exposes `scope_guide_alpha` and
`scope_guide_thickness` there too.

Source records one range per declaration and shares it across uses.
Inspect binds the original numbers when needed. Identical values from
different places keep independent edits. A guessed reference or a
caller-supplied color without a source range has no automatic writeback.
If another edit invalidates a range, a fresh reading supplies the new
location.

Inspect includes numbers passed directly to the drawing. For example, in
`add_rect_filled(12., 14., 130., 45., (.2, .5, .8), 6.)` you can edit
`rounding`, either corner and the color tuple `col`. Inside calculations,
unnamed numbers use their source line and column, such as `@21:19`.
Named inputs keep their names. Ordinary Python helpers contribute their
arguments, defaults and calculations during the drawing pass. While a
definition loads, its value stays visible. The control becomes editable
when the source arrives.

The recorded calculation keeps the operands of `min` and `max` and
the exponent in `gain ** power`. A drag can cross a limit. The solver
tries individual inputs first, then a combined step if needed. A
measurement without a writable owner remains visible and contributes
to the calculation. Unsupported native operations can still leave
parts of an expression unknown. An omitted view value with local
state can be edited there. Scalar module constants update the defining
file and the live namespace. Two explicit imports of the same number in
a calculation share one solver input. Reading a class constant through
an instance follows the class until the instance has its own value.
Runtime dictionary entries and instance overrides stay with their
owners. A computed value without a literal definition can still be
edited in memory.

### Following a result

Open [the cards example](GUI_VIEW_GUIDE.md#right-click-inspection).
A card's written `rounding` and resolved `radius` have separate owners.
Expand `radius` to see the rule and the completed `mix` call. Change
`gain` there or drag the result to fit it. Independent corners have
clockwise names starting at top left. Inspect an outline to compare
`thickness` with `outline`. Text uses the logical `font_size` and
`weight` even while a preview font is on screen.

A custom inspector receives these values in the usual mapping. When
a previous drawing also covers the point, `fields.stack["behind"]`
contains its own stack. An expanded target over empty space may have
no drawing beneath it. The enclosing view can supply its own `tint`.

A dictionary iteration supplies its key even if you unpack the pair
from `levels.items()` inside the loop. Saving `rows = enumerate(levels)`
and calling `next(rows)` before the loop preserves the actual key of each
remaining row. In `zip(range(len(levels)), levels)` the selection follows
the key across reorders, including with `list(levels)` or `reversed(levels)`
as the second argument. A record's `id` or the key behind a computed tuple
can also identify a repeated drawing. For example, a point assigned to
`points[key]` can be unpacked after sorting the values.
The key survives the sort. The fresh tuple is only evidence within that run.

When a keyed drawing disappears or repeats ambiguously, pick again.
A held edit stops if its input changes owners, even between components
of the same tuple or inside an expanded collection. Replacing a parent
ends the gesture even when its child is shared. A tuple rebuilt by the
gesture remains editable. An external replacement requires a fresh press.
Independent Source references retain their own
lifetime. Anonymous calls can still depend on order. Tracing cannot
recover every producer through arbitrary Python code.

### Inspecting a styled fill

Run `.venv/bin/python ../cleanslate/inspect_background.py` from the
MeltyGUI checkout. Right-click the middle rectangle
under **Tint**. Click the **background** swatch. Drag in the picker
and watch the RGB offset change in the editor above. The same offset
applies to all three nested rectangles under **Tint**. Under **Contrast**,
one multiplier controls all three channels.

Try `.venv/bin/python ../cleanslate/pin_backgrounds.py`
for a rule with more independent inputs. Right-click any of the three
fills and drag its **background** color. The other two can stay fixed
because the written rule already has independent RGB terms. Both demos
edit their own source. Inspect leaves the calculation itself intact.

Inspect fits the chosen color first. Among edits that keep that result,
it minimizes the sum of squared channel changes to other traced fills
using the same rule. The targets come from the completed drawing before
the drag, including cached children, later siblings and retained views
in other windows using that rule. The fit uses the style's extended
Rec. 2020 channels. One shared offset can force all three fills to move.
A nonlinear rule may yield a local approximation. A fill whose calculation
cannot be traced cannot participate in the fit.

A custom inspector edits `fields.background` as a Melty color tuple.
If a local already uses that name, use `fields["styled background"]`.
This [resolved fill](HDR_PORTABILITY.md) precedes effects and compositing.
The original `col` stays separate.

For a mark such as an `add_rect` outline, **styled color** includes its
offset from the fill. Editing it changes the rule. On unstyled drawings
edit the original color argument.

Style helpers and lambdas use the [same live literal edits](#editing-a-result-through-source)
as drawing code. Equal numbers at different instructions stay independent.
An inline function recreated on the next draw uses the updated code,
even when a helper creates the function.
A scalar background offset uses the same drag-start color as a callable.

On a pick the binding follows the supporting fills, including a parent
view when its seat is still valid. During the next frame Inspect records
ordinary rule executions, including cache checks that precede drawing.
`Recording.capture` returns the answer and a segment with the origins of
the parameters, constants and return value. `_Origins.connect` supplies
the parameters with the expressions from the selected use. A cached
answer used twice can have different parents. Both uses of the same
literal lead to a single input in the solver.

The existing style fold links the layers. Each step is checked against
its native result. The solver tries only recorded arithmetic, then Source
writes the chosen input. This needs Python 3.12 or later with instruction monitoring
and a binding with paint tracing. Missing recordings, unsupported operations
or ambiguous source can leave the color read-only. This covers a single fill or a single mark that follows a fill. Custom
decoration and shader results and automatic tracking of worker threads
are outside it.

The [worker example](../tests/test_origin_paths.py) exercises the same
connection explicitly. A worker computes a square and returns a recording.
After it exits, the consumer binds the same recording to two different
inputs and doubles each result. Editing one output from 18 to 32 changes
only that input. This requires an explicit handoff of the recording.

### Style blocks

Right-click empty space in a view with `with style(effect=effects.glass()):`.
Open **with style**, **effect**, then **glass** and drag **blur**. This adds a keyword to that
glass call. A bare `effects.glass` becomes a call on the first edit.
Another glass call keeps its own defaults. An argument supplied
from a live dictionary still edits that entry. A custom inspector can use
`fields.style.effect.blur` on the same mapping.

Each block in the view gets its own group in opening order. The last
block asks for the popup as it exits. A right-click on a drawing keeps
that drawing's own popup and shows the enclosing blocks there.

## Runtime state

Inspect shows a view’s resolved parameters, including omitted and unused
inputs. Expand a caller, then `parameters` for its inputs, `local` for the
view’s own values, `defaults` for shadowed signature literals and `context`
for framework values. Additional terms appear under `operands`. The original
mapping keeps `callers` and the flat names.
A helper can overwrite a parameter. In that case `input.gain` names the
original argument and `gain` the current calculation.

An input can have two editable destinations. Drag a signature default to
edit its source, or click **Local** first to edit just this view. Drag a
local value to update it. **Reset** removes the override. The next call
resolves its argument normally. `initial=` only seeds the slot once.
Use **Set** for a missing typed scalar. A supplied argument outranks
local state while present. An unbound primary edit goes back to its
caller through the view’s normal return value.

For example, orbit the right cloud in [Point Pair](../examples/point_pair.py).
Right-click a dot. Drag `yaw` to change the right cloud’s current angle,
or choose `yaw` beside `x` and drag the coordinate. **Auto** lets the
solver choose. `points` and `nearest` remain visible even though the view
excludes them from saved state. Values calculated again by the view can
change on its next run.

In a custom inspector, `fields.local.yaw = .6` creates a local override.
After the view runs again, `fields.yaw` is that override and
`fields.defaults.yaw` edits the shared definition. Use
`del fields['yaw']` to clear the local value. Existing state persistence,
including `no_save`, applies. Runtime objects are expanded on demand.
Inputs without a controllable owner remain visible as observations.

## Input metadata

Right-click a drawing. **Unused** means the recorded arguments and the
conditions that led to this call have no path to that input. **Unknown**
means Inspect couldn’t establish whether the input contributed. Inputs
that contributed have no label. Edit any of them as usual. For example,
an inactive bound of `min` is still used even when its slope is zero.

An operation Inspect can’t follow leaves only its possible inputs
uncertain. In `width = math.floor(offset) + gain`, Inspect can still
trace `gain` and mark an unrelated title **Unused**. If the drawing
also reads `offset` directly, that confirmed use wins.

Right-click empty space to inspect the view as a whole. Usage then
reflects what the view read during this run, including nested fields
and individual entries read in loops. A branch that didn’t run adds
no reads.

A custom inspector receives the same `Bindings`. Metadata stays separate
from the value and the editable keys.

```python
info = fields.metadata("gain")
info.usage     # "used", "unused" or "unknown"
info.owner     # for example, "local" after a per-view edit
info.affects   # for example, ("lower_right_x",)
fields.metadata("meter", "ticks", 1)
```

`owner` describes the binding. A literal or source-backed setting is
`source`, a view slot is `local`, a live member is `runtime`, and a value
returned to its caller for editing is `caller`. Other bindings are
`calculation` or `observation`. `affects` names the drawing arguments
reached by the input. `visibility` denotes a condition controlling the
selected call, `receiver` is the object the drawing method ran on, and
`view` indicates a read during a background inspection. An empty
tuple can mean the trace was incomplete. Check
`usage` to distinguish those cases.

For `fields = derivatives()` without a picked drawing, usage defaults
to `unknown`. Ask about a named calculation with
`fields.metadata("gain", result="length")`. Read a parameter itself
named `metadata` as `fields["metadata"]`.

## Explicit bindings

Run `.venv/bin/python tools/inspection/source_bindings.py`. Click **100 px** and watch the assignment to `some_value_two` change. Click **Reset**, select **Adam**, and try **100 px** again. Both numbers should change. Drag `width` or either caller input. The right pane shows the Python saved to this worktree’s `.venv/width_example.py`. The example never edits itself.

To choose the inputs or optimizer yourself, build the same kind of mapping explicitly. This example uses an in-memory document.

```python
from meltygui import Adam, Expression, Source

document = Source("some_value = 200.0\nsome_value_two = 0.5\n")
scale = Source(document, "some_value")
gain = Source(document, "some_value_two")

width = Expression(lambda scale, gain: scale * gain * gain, gain=gain, scale=scale)
fields = dict(width=width, scale=scale, gain=gain, some_value=scale, some_value_two=gain)
source = Source(fields)
source.width = 100
print(document.text)

joint = Source(fields, optimizer=Adam)
joint.width = 225
print(dict(joint))
```

The solver evaluates only the arithmetic in each `Expression`. Keep drawing and I/O outside that calculation.

- `Source(document, "color")` binds a number, Boolean, string or tuple through the native tree. A tuple of keys follows a path. For example, `Source(document, ("color", 0))` binds red and `Source(document, ("app", "locals", "point", -1))` binds the final coordinate. References expose `.value` and `.code`.
- `Source(code, start, end, value)` binds an inline literal in a code object or document. Each endpoint is a pair of one-based line and zero-based UTF-8 byte column. The end is exclusive. For `gain = 0.5` on line 1, use `Source(document, (1, 7), (1, 10), 0.5)`. Include the sign when binding a negative number.
- `Expression(function, **inputs)` binds named references or nested expressions. The calculation must be pure. The small scalar evaluator supports addition, subtraction, multiplication, division and powers with variable exponents. For a positive base it differentiates both operands. An undefined real slope is reported as NaN. `width(gain=1.0)` tries an input without writing. `width.gradient` gives the partials by immediate argument. `width.evaluate({scale: 200.0, gain: 0.5})` returns the value and gradient by distinct origin.
- `Source(fields)` exposes values by key and attribute. Use item access for keys such as `items` that name mapping methods. Aliases share the original literal. A direct edit changes only that literal.
- `expression.solve(target, optimizer, pins=[(other, other.value)])`
  returns candidate input values without writing. The solver keeps the
  primary fit and uses the remaining freedom to minimize changes to the
  pinned results. Only pass expressions over inputs you intend to edit.
- Scalar result assignment first tries one input at a time, deepest nested expression first. Ties follow keyword insertion order, so the example tries gain first. If no single input can reach the target, a combined attempt can move through a clamp. The default uses Newton steps. `optimizer=Adam` lets all inputs move together. Adam’s step size scales with each starting magnitude, using a minimum scale of one. The moments last for one assignment.

## Boundaries

Candidate evaluations run in memory. When a step crosses the target, the solver refines between the last two candidates. An unsuccessful search raises `ValueError` without applying the candidates. This is a bounded numerical search, not a guarantee of finding every solution. The prototype uses floating-point tolerance and can change an integer input into a float.

A successful solve prepares the changes for every affected document and uses one splice per changed document. A shared input has one gradient and one written location. The file worker handles persistence. There is no cross-file disk transaction. The next execution of the edited Python sees the new inputs. Already running Python locals keep their values.

A named reference follows its Source path when statements or keys move. A missing key or a changed literal invalidates it. An Inspector calculation also depends on its calls and operators. After an outside edit, call `derivatives()` again before assigning a result. A view doing this as it draws already gets the new mapping. If an operand or repeated call no longer matches, the affected calculation can disappear until the edited Python runs.

Use positions from the current document and keep the resulting references. An edit before a bound literal shifts its location. An outside edit touching the literal invalidates it. Bind again after such an edit. A range checks the expected literal type and value. The caller supplies the correct document and location when two numbers are identical. Create bindings once the document is available.
