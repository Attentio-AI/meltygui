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
import ast
from meltygui import Adam, Expression, Source

document = Source("some_value = 200.0\nsome_value_two = 0.5\n")
first, second = ast.parse(document.text).body
scale = Source(document, first.value)
gain = Source(document, second.value)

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

- `Source(code, node)` takes a Python code object and the numeric literal’s AST node in whole-file coordinates. Use the node for the signed value when editing a negative number. `Source(document, node)` also works with a buffer or a file scope. Bind once and keep the references. A reference exposes `.value` and `.code`.
- `Expression(function, **inputs)` binds named references or nested expressions. The calculation must be pure. The small scalar evaluator supports addition, subtraction, multiplication, division and fixed powers. `width(gain=1.0)` tries an input without writing. `width.gradient` gives the partials by immediate argument. `width.evaluate({scale: 200.0, gain: 0.5})` returns the value and gradient by distinct origin.
- `Source(fields)` exposes values by key and attribute. Use item access for keys such as `items` that name mapping methods. Aliases share the original literal. A direct edit changes only that literal.
- Result assignment first tries one input at a time, deepest nested expression first. Ties follow keyword insertion order, so the example tries gain first. The default uses Newton steps. `optimizer=Adam` lets all inputs move together. Adam’s step size scales with each starting magnitude, using a minimum scale of one. The moments last for one assignment.

## Boundaries

Candidate evaluations run in memory. When a step crosses the target, the solver refines between the last two candidates. An unsuccessful search raises `ValueError` without applying the candidates. This is a bounded numerical search, not a guarantee of finding every solution. The prototype uses floating-point tolerance and can change an integer input into a float.

A successful solve prepares the changes for every affected document and uses one splice per changed document. A shared input has one gradient and one written location. The file worker handles persistence. There is no cross-file disk transaction. The next execution of the edited Python sees the new inputs. Already running Python locals keep their values.

The caller supplies nodes from the current document. An unrelated edit before a bound literal shifts its location. An outside edit touching the literal invalidates it. Bind again after such an edit. The prototype checks line coverage and literal text, but cannot authenticate an arbitrary AST against a different file with the same numeric text. Create bindings once the document is available. The file reader never blocks a GUI frame on first load.
