# Editing a result through Source

Call `derivatives()` after the calculation you want to inspect. It returns an editable Source mapping. Assigning a result gives the optimizer a target and writes the chosen input back to its owner.

```python
from meltygui.model.derivatives_model import derivatives


def bar(scale, gain):
    width = scale * gain * gain
    right = width + 12
    return derivatives()


def app():
    some_value = 200.0
    some_value_two = 0.5
    return bar(some_value, some_value_two)
```

Save this snippet in a disposable file. In that file, `source = app()` gives a width of 50. Setting `source.width = 100` changes `some_value` to 400. The next run computes a right edge of 112.

Inside a view, use `draw_any(derivatives())` from `meltygui.rust`. The rows for `scale` and `some_value` edit the same literal. The view keeps those bindings during a drag. The current call finishes with its original locals. The next call reads the edited values.

Inspect updates the running function when it can identify the owner. Editing a signature default affects callers still using it. Explicit arguments, local state and decorator options keep precedence. A captured value edits its closure cell in memory. Other closures that share the cell see the edit.

For a body literal, Inspect can replace the constant used by that exact instruction without recompiling Python. Equal literals keep independent edits. A calculation folded away by Python may have no editable operand. If there is no known function or the replacement would need a wider instruction, a source edit waits for the edited code to load.

An omitted scalar argument can be edited at its literal default in the function signature. A supplied argument takes precedence even when it has the same value. When view state overrides a signature literal, `local` edits the view's value and `defaults` edits the shared definition.

The nearest scope keeps the short name. If both the inspected function and its caller `editor_window` use `some_input`, use `source.some_input` for the local and `source["editor_window.some_input"]` for the caller. A plain Python caller contributes names used by the calculation. Enclosing views also expose their inputs under `callers`, including unused parameters.

### Booleans and strings

Use `fields.enabled = False` or `fields.label = "Open"` to edit a
Boolean or a string. The popup uses the same controls as `draw_bool`
and `draw_str`. Inspect can follow a switch or a string comparison in
the drawing’s executed conditions. A label can come directly from an
`add_text` argument or from a field used inside an f-string. Inspect
keeps the original formatting expression.

These are direct assignments. They keep their Python type, and Source
quotes and escapes the text. In a mixed tuple, strings and booleans
are edited directly while numeric components can still be fitted.
Changing a condition can change the drawing on the next run.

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

`fields = design()` returns the same editable mapping. `fields.point = (120, 210)` edits both coordinates in one splice, and `fields.x = 150` edits the first. `draw_any(fields)` uses the normal tuple rows and the HDR picker for numeric RGB and RGBA tuples containing a float.

Tuples can nest, pass through calls and dictionary entries, and contain scalar calculations. Use constant integer indices, including negative ones, or unpack a tuple into names. A replacement needs the same shape and matching leaf types. Numbers must be finite. A live dictionary receives a replacement tuple at its original key.

Each component has its own inputs. An edit of several components sharing inputs fits the requested values together, including any channels left unchanged. For example, `fields.gray = (1., 0., 0.)` writes a gain of one third and leaves the three uses of `gain` intact. Read the tuple back to see the achieved result. Nonlinear fits use a bounded search and may find only a local approximation.

### Dictionary entries

```python
def meter(gain):
    width = gain * 200
    return derivatives()


def mixer(levels):
    return meter(levels["left"]), meter(levels["right"])


def app():
    levels = {"left": 0.5, "right": 0.5}
    return mixer(levels)
```

With `left, right = app()`, setting `right.gain = 0.6` edits the literal under `"right"`. The rows `gain` and `levels["right"]` share that edit. The mappings now report widths of 100 and 120. Drawing code sees the new literal when it runs the edited definition.

A plain dictionary supplied as runtime state, such as `mixer(Mixer.levels)` with an `@save` class, receives the change in place. Its usual persistence policy applies. Discovery follows constant string and integer keys through nested dictionaries and aliases. It skips custom lookups and dynamic keys. A missing input can leave other arguments editable.

A read such as `size = Theme.Editor.width` can expose both `size` and `Theme.Editor.width`. Editing either writes the definition through `Source` and updates the live class. This works without a decorator. Inherited values follow the class that defines them. A replacement class with the same value cannot take over an existing edit. Editing the live class with `draw_any(Theme)` still follows its [save policy](APPS.md#where-state-lives).

A standalone `derivatives()` call follows straight-line arithmetic, numeric module values, tuples and direct calls in Python bytecode, including the built-in `min` and `max`. Without a recording it cannot recover a class owner across a completed helper call or a potentially mutating write. It omits that earlier setting while keeping fresh reads and independent inputs. It can also omit calculations after a branch. While a file loads, some or all rows can be absent.

## Inspecting a drawing

Right-click `print` in `draw_editor`. Open the purple swatch beside
`colors["builtin"]` to recolor Python builtins, including `len`. A string
on the same line selects its own color. The recorder follows
`colors.get(kind, PLAIN)` to the chosen entry or, for a missing key,
the fallback. [The palette](../meltygui/editor/python.py) saves edits
to its defining file at checkpoint or clean exit. The displayed program
stays untouched.

On Python 3.12 and later, [right-click inspection](GUI_VIEW_GUIDE.md#right-click-inspection) can record the selected drawing's actual execution when a monitoring slot is available. The next run follows the branch taken and the assignments that produced the selected values. This can distinguish equal inputs, follow dynamic keys in ordinary dictionaries and recover a projected point through a depth sort. The same Source bindings handle edits. A literal edit changes its defining file. A live dictionary edit changes its existing owner.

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

Inspect passes the values to `draw_any`. RGB and RGBA results get the
same swatch and HDR picker as any other color.
A custom inspector reads and writes `fields.background` as a Melty color
tuple. A conflicting local keeps its name and the result is then called
`styled background`. The color is the resolved fill before compositing and
shader effects. The drawing's original `col` remains independent.

For a mark that follows a styled fill, such as an `add_rect` outline,
**styled color** includes its original offset from the fill. Editing it
changes the underlying rule. On an unstyled drawing, use the original
color argument. Neither path requires a particular drawing function.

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
Drag **blur** under **style** and **effect**. This adds a keyword to that
glass call. A bare `effects.glass` becomes a call on the first edit.
Another glass call keeps its own defaults. An argument supplied
from a live dictionary still edits that entry. A custom inspector can use
`fields.style.effect.blur` on the same mapping.

Each block in the view gets its own group in opening order. The last
block asks for the popup as it exits. A right-click on a drawing keeps
that drawing's own popup and shows the enclosing blocks there.

## Runtime state

Inspect shows a view’s resolved parameters, including omitted and unused
inputs. Open `local` for the view’s own values, `defaults` for shadowed
signature literals, `callers` for enclosing views, and `context` for
framework values. Large drawings group additional terms under `operands`
in the default popup. A custom renderer still receives the flat names.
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
