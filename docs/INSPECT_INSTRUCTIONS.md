# Generate the instruction rules shared by Inspect and derivatives()

Implementation and audit, 30 December 2026. [Decision](GUI_REQUIREMENTS.md#runtime) and
[current behavior](GUI_PROTOTYPE.md#drawing-inspection).

**Keep ordinary Python and the existing edits.** Get the mechanical facts
about instructions from CPython. Give each question about a value's origin
one handwritten answer in MeltyGUI. Judge the work by edits that land on
the right owner and rules we can delete. Leave performance tuning for later.

[Following an edit](INSPECT_PROVENANCE.md) covers ownership through calls,
temporary containers and iterators. It includes a runnable diagnostic
for the cases that previously changed the wrong destination.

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

## Generate the rules

Run the [generator](../tools/inspection/instructions.py) with the matching
Python minor version and an unpacked, trusted CPython release. It uses the
[3.12 metadata writer](https://github.com/python/cpython/blob/v3.12.3/Tools/cases_generator/generate_cases.py)
or [3.13 analyzer](https://github.com/python/cpython/blob/v3.13.12/Tools/cases_generator/analyzer.py).
Only `Tools/cases_generator` and `Python/bytecodes.c` are needed.
The tool checks the pinned instruction file before loading upstream tools.

```sh
python3.12 tools/inspection/instructions.py /path/to/Python-3.12.3
python3.13 tools/inspection/instructions.py /path/to/Python-3.13.12
```

The default checks for drift. Pass `--write` to regenerate and review
[_stack12.py](../meltygui/model/_stack12.py) or
[_stack13.py](../meltygui/model/_stack13.py). Use `--audit` in a matching
MeltyGUI environment to compare the real recorder with CPython on distinct
and aliased inputs and list instructions without a rule. Use `--suggest COPY`
or `--suggest MATCH_SEQUENCE` to see which operands transfer and which
need more evidence. A normal wheel contains both tables. Generation never
runs when installing or drawing.

For a new release update `RELEASES` and inspect the differences.
Add an operation to `OPAQUE` only when an unknown result and its possible
inputs are enough. Otherwise implement the meaning of the read or write
in [the recorder](../meltygui/model/origin_model.py). If neither applies,
clear the uncertain operand stack. Independent locals remain available.

## What the comparison found

The original recorder listed 48 handler mappings and 36 stack effects
across versions. The counts below cover the ordinary physical opcodes in
each interpreter's `dis.opmap`, excluding instrumented and pseudo opcodes.
Unclassified entries include reserved slots and operations such as
generator suspension. These counts describe instructions only.

| CPython | Handled operations | Generic stack effects | Unclassified |
| --- | ---: | ---: | ---: |
| 3.12.3 | 53 | 23 | 35 |
| 3.13.12 | 59 | 23 | 37 |

Handled operations include 13 generated transfers on 3.12 and 16 on
3.13. Some handlers use generated counts as well. Each opcode appears
in only one column.

- A two-row `for key, gain in levels.items()` loop followed by a return
  skipped `END_FOR` on both interpreters. The instruction itself pops two
  items on 3.12 and one on 3.13. The old table specified two for both.
  The discrepancy alone demonstrates no wrong edit in that loop.
- `TO_BOOL` and `CONVERT_VALUE` on 3.13 consume and replace a value. The
  old table treated them as no-ops. The recorder keeps the inputs behind
  conditions and formatted strings without repeating the conversion.
- A shared input/output prefix stays in place. For example, `GET_LEN`
  keeps the object and pushes a new result. For a variable count such as
  `MAKE_FUNCTION` on 3.12, the generated table gives the fixed side. At decode time
  [dis.stack_effect](https://docs.python.org/3.13/library/dis.html#dis.stack_effect)
  determines the other side from the actual argument.

- [Shared transfers](../meltygui/model/instruction_model.py) move labels
  through copies, swaps, packing and unpacking. A starred target receives
  a list. Its neighbors retain their original positions even when all
  the labels refer to the same object.

## One instruction, one offset

CPython 3.13 combined the two stores in that loop. Its analyzer identifies
fused instructions. The generator checks their operand order and records
how many operands are stores. `local_access` splits the names supplied by
`dis` into writes and reads. A store followed by a load must see the new
local. The recorder settles the load at the next event after binding the
unpacked row. Both operations keep the real offset and source positions.

The recorder, [late scope inspection](../meltygui/model/derivatives_model.py)
and [call matching](../meltygui/model/inspect_call_model.py) use this same
split. The live frame still supplies the key yielded after `next(rows)`.
The [bindings](SOURCE_BINDINGS.md#from-an-edit-to-its-owner) check that
the selected path still reaches the intended owner before writing.

## One calculation, different evidence

Inspect and `derivatives(f, ...)` record the executed path. A late
`derivatives()` request can only recover provable inputs. Both describe
arithmetic as `Calc` nodes. The shared expression builder handles operators,
powers and limits. Late inspection verifies the source, checks for shadowed
builtins and compares against the value in the frame. Recording supplies
the observed operands and their labels. Neither path replays the function.
Python 3.11 retains late scope inspection without instruction monitoring.

## How to verify changes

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
