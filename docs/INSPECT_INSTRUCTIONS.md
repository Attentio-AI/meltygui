# Generate the instruction rules shared by Inspect and derivatives()

Implementation plan, 30 December 2026. [Decision](GUI_REQUIREMENTS.md#runtime) and
[current behavior](GUI_PROTOTYPE.md#drawing-inspection).

**Keep ordinary Python and the existing edits.** Get the mechanical facts
about instructions from CPython. Give each question about a value's origin
one handwritten answer in MeltyGUI. Judge the work by edits that land on
the right owner and rules we can delete. Leave performance tuning for later.

## The first edit to protect

Use the [partly consumed iterator](../tests/test_running_calculation.py)
with two equal values. This is also a useful example outside a window.

```python
from meltygui import derivatives


def total(levels):
    rows = enumerate(levels.items())
    next(rows)
    for _, (key, gain) in rows:
        return gain * 4


levels = {39: 5., 40: 5.}
fields = derivatives(total, levels)
assert fields["return"] == 20.
fields.assign("return", 24., through="gain")
assert levels == {39: 5., 40: 6.}
fields.assign("return", 20., through="gain")
assert levels == {39: 5., 40: 5.}
```

A recorder can return 20 and still edit the wrong key. Repeat with a
different skipped value and a counted helper. The real call runs once.
In the bar view, reorder the dictionary after picking and reverse the drag
before release. Check both keys and the next drawing.

## 1. Find disagreements before changing execution

Start with a development tool in `tools/inspection/`. Give it pinned CPython
source checkouts for 3.12 and 3.13. Use each release's existing generator
to read instruction definitions. Start with the [3.12 metadata writer](https://github.com/python/cpython/blob/v3.12.3/Tools/cases_generator/generate_cases.py)
and [3.13 analyzer](https://github.com/python/cpython/blob/v3.13.12/Tools/cases_generator/analyzer.py).
Reuse the input and output descriptions before they collapse to a net
stack change. Keep adapters for differences between releases in the tool.

Compare those descriptions with the 48 opcode mappings and 36 stack effects in
[the current recorder](../meltygui/model/origin_model.py). Report each
difference alongside the affected instruction, Python version and a small
example. Distinguish a missing rule from a deliberate treatment of a
retained input. For instance, `GET_LEN` leaves the object and adds a result.
Replacing both slots with unknown values would lose a known origin.

Check the audit against two observations from a separate loop over
`for key, gain in levels.items()` with two rows and a return after the loop.

- `dis.stack_effect` reports −2 for `END_FOR` on 3.12.3 and −1 on 3.13.12.
  Melty currently lists two pops for both. A monitored two-row dictionary
  loop skipped `END_FOR` on both interpreters. Report the disagreement
  separately from any demonstrated wrong edit.
- The same loop on 3.13.12 emitted one `STORE_FAST_STORE_FAST` per row.
  On 3.12.3 it used separate stores. Both must yield the same key and gain.

The first deliverable is a difference report with execution traces on
both stock interpreters. Leave the running recorder unchanged. If the
generator needs its own C parser or a second hand-maintained opcode table,
narrow it to the facts the upstream tools already expose.

## 2. Replace one repeated decision end to end

Start with local loads and stores, including the three fused pairs on 3.13.
Keep `dis` for instruction boundaries, decoded arguments and source positions.
Expose the local reads and writes of each instruction in order. For example,
`STORE_FAST_LOAD_FAST (gain, scale)` stores `gain` then reads `scale`.
Use one explicit rule for operand order where the upstream description is
insufficient. Stack counts alone cannot identify which local was read.

Keep the real offset, the next physical offset and the source span on the
group. A fused store followed by a load can read the just-written local.
Settle the write using the observed frame before resolving that load.
Never invent a monitoring event between the two operations.

| Consumer | Replace |
| --- | --- |
| [Recording](../meltygui/model/origin_model.py) | Separate pair handlers and repeated tests in `assigned`, `_header` and `_subscript_slot` |
| [Late scope inspection](../meltygui/model/derivatives_model.py) | Fused-op branches in `_scan` |
| [Call matching](../meltygui/model/inspect_call_model.py) | Special casing the first name of a fused load in `_calls` |

Preserve [literal positions](../meltygui/model/inspect_literal_model.py) and
test a moved call after a Source edit. Remove each old interpretation as its
consumer moves. Verify that changing a local instruction rule now takes one edit.

## 3. Generate only the stack mechanics we can prove

Replace the applicable entries in `_EFFECTS` with small, deterministic
Python tables keyed by CPython minor version and instruction name.
Keep retained slots distinct from consumed inputs and fresh results.
Cover fixed effects first, then argument-dependent sizes such as tuple
construction and unpacking. Check both counts against upstream metadata
and their difference against the running interpreter's [dis.stack_effect](https://docs.python.org/3.13/library/dis.html#dis.stack_effect).

Keep `sys.monitoring` and the existing `_table` as the execution path.
Use the observed successor for jumps and loop exhaustion. Account for
exceptions separately. Preserve specific handling for calls, aliases,
copies, mutation and branch dependencies. Unknown provenance must never
authorize a write. Keep independently known inputs visible and editable.
A new unclassified instruction should appear in the regeneration report.

Generate during development, record the upstream revision, and include the
reviewed tables in the normal wheel. Regeneration from the same inputs must
produce the same files. No CPython source download, code generation or
new interpreter hook at install or startup.

## 4. Share the calculation while preserving the evidence

Follow [the existing calculation plan](INSPECT_PLAN.md#2-give-derivatives-one-way-to-build-its-answer)
one operation family at a time. Start with multiplication through a named
input. Use the same expression builder for a live recording and a late
`derivatives()` request when both have enough evidence. Remove the
corresponding duplicate arithmetic in `_scan` and `_combine` as it moves.
Keep the late path conservative when an earlier branch or overwrite has
erased the evidence. Never rerun user code to find it.

CPython's descriptions cannot tell us which dictionary entry survived
`next()`, which point was picked after sorting, or whether a replaced
parent still owns an edit. Preserve the actual reads, selected item and
[write validation](SOURCE_BINDINGS.md#from-an-edit-to-its-owner). Leave
the solver, persistence policy, public calls and popup scheduling intact.

## When to adopt each change

- Compare the old and proposed builds on independent copies of the same
  inputs. Use the intended owner, actual return and next drawing as the
  authority when they disagree. Count side effects. A formerly editable
  result becoming read-only is a regression unless the old edit was wrong.
- Run [calculation](../tests/test_running_calculation.py), [scope](../tests/test_derivatives_plan.py),
  [origin](../tests/test_origin_paths.py) and [identity](../tests/test_inspect_identity.py)
  cases on 3.12 and 3.13. Cover replaced parents, repeated aliases, exceptions,
  unavailable monitoring and release of hooks. Preserve the existing 3.11
  scope behavior.
- In [Linked points](../examples/point_pair.py), edit x through yaw across a
  depth reorder and back. Check the same point in the real renderer with
  loop shortcuts enabled and disabled where available. Check an installed
  wheel from outside the checkout. Treat [frame timings](INSPECT_PLAN.md#review-each-change-independently)
  as a regression check. A faster recorder cannot justify a lost edit.
- Count handwritten rules and places to change, including generator adapters
  and exceptions. Report generated lines separately. If a generated rule
  needs as much manual upkeep as its predecessor, keep the smaller shared
  rule and use generation to check it. Ship one implementation of each rule.
