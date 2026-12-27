# Editing a result through Source

This experiment starts where a future `derivatives()` has already found the inputs. The application gets one mapping. An edit to a result gives the optimizer a target.

```python
source.width = 100
source["width"] = 225
```

Run `.venv/bin/python examples/source_bindings.py`. Click **100 px** and watch the assignment to `some_value_two` change. Click **Reset**, select **Adam**, and try **100 px** again. Both numbers should change. Drag `width` or either caller input. The right pane shows the Python saved to this worktree’s `.venv/width_example.py`. The example never edits itself.

## The handoff from discovery

This is a complete example using an in-memory document.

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

Discovery supplies the field names, source locations and pure calculation. The demo binds `bar` directly. A tracked drawing would supply only its arithmetic. This prototype has no automatic discovery, instrumentation or GUI dependency in the solver.

- `Source(document, "some_value")` binds a numeric field through Source's native tree. A tuple follows nested keys, as in `Source(document, ("app", "locals", "some_value"))`. A reference exposes `.value` and `.code`.
- `Source(code, start, end, value)` binds an inline literal in a code object or document. Each endpoint is a pair of one-based line and zero-based UTF-8 byte column. The end is exclusive. For `gain = 0.5` on line 1, use `Source(document, (1, 7), (1, 10), 0.5)`. Include the sign when binding a negative number.
- `Expression(function, **inputs)` binds named references or nested expressions. The calculation must be pure. The small scalar evaluator supports addition, subtraction, multiplication, division and fixed powers. `width(gain=1.0)` tries an input without writing. `width.gradient` gives the partials by immediate argument. `width.evaluate({scale: 200.0, gain: 0.5})` returns the value and gradient by distinct origin.
- `Source(fields)` exposes values by key and attribute. Use item access for keys such as `items` that name mapping methods. Aliases share the original literal. A direct edit changes only that literal.
- Result assignment first tries one input at a time, deepest nested expression first. Ties follow keyword insertion order, so the example tries gain first. The default uses Newton steps. `optimizer=Adam` lets all inputs move together. Adam’s step size scales with each starting magnitude, using a minimum scale of one. The moments last for one assignment.

## Boundaries

Candidate evaluations run in memory. When a step crosses the target, the solver refines between the last two candidates. An unsuccessful search raises `ValueError` without applying the candidates. This is a bounded numerical search, not a guarantee of finding every solution. The prototype uses floating-point tolerance and can change an integer input into a float.

A successful solve prepares the changes for every affected document and uses one splice per changed document. A shared input has one gradient and one written location. The file worker handles persistence. There is no cross-file disk transaction. The next execution of the edited Python sees the new inputs. Already running Python locals keep their values.

Use positions from the current document and keep the resulting references. An edit before a bound literal shifts its location. An outside edit touching the literal invalidates it. Bind again after such an edit. A range checks the expected numeric type and value. The caller supplies the correct document and location when two numbers are identical. Create bindings once the document is available.
