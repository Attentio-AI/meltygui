# Follow an edit through ordinary Python

Implementation and design, 30 December 2026. [Instruction audit](INSPECT_INSTRUCTIONS.md)
and [editing contract](SOURCE_BINDINGS.md#editing-the-return-value).

**Success means a new way of writing the same calculation needs zero
changes to MeltyGUI.** Once the operations in an expression are understood,
their composition should determine where the edit goes. Spend engineering
effort on the mechanism we can keep. Preserve the public calls and stock
Python installation.

## Try the edit

```python
from meltygui import derivatives


def total(levels):
    for _, gain in reversed(list(zip("ab", levels))):
        return gain * 4


levels = [5.] * 2
fields = derivatives(total, levels)
fields.assign("return", 24., through="gain")
assert levels == [5., 6.]
assert total(levels) == 24.
fields.assign("return", 20., through="gain")
assert levels == [5., 5.]
```

Both slots contain the same float. The old recorder changed slot 0
because the consuming loop started at position 0. The fresh calculation
still returned 20. The recorder now carries the label for slot 1 through
zip, materialization and reversal. Only this pure fixture runs `total`
again to verify the edit.

With `pair = [levels["a"], levels["b"]]`, an edit through `pair[1]` used to
change the temporary copy. Each position in a constructed list now carries
the origin of the value that filled it. An actual caller-supplied list
still owns its entries.

### Baseline before the change

[The diagnostic](#reproduce-the-baseline) runs 20 ways to read the
second entry with three pairs of values. The pairs share one float object,
use two distinct equal floats, or have different values. Each case checks
the named edit, the other slot, the file, a fresh result and reversal where
the forward edit succeeds. Fixtures live in temporary files.

| Outcome | CPython 3.12.3 | CPython 3.13.12 |
| --- | ---: | ---: |
| Correct edit and reversal | 24 | 24 |
| Named edit raised KeyError | 26 | 26 |
| Reported success, fresh result unchanged | 9 | 9 |
| Changed the wrong slot | 1 | 1 |

These are targeted counterexamples. They say little about the fraction of
edits that work across an app. Run the diagnostic with each build's Python
and keep the cases separate by outcome. Moving a wrong edit into the missing
category is useful during development. It does not complete the feature.

### Reproduce the baseline

Use the [diagnostic](../tools/inspection/provenance.py) in a matching
environment. It runs the original 60 cases plus seeded compositions
against the real recorder, using a disposable file per case.

```sh
.venv/bin/python tools/inspection/provenance.py --check
.venv/bin/python tools/inspection/provenance.py --seed 30556 --cases 600 --check
.venv/bin/python tools/inspection/provenance.py --explain 18
```

The last command traces the opening example through its actual instructions.
The challenge chooses the destination before composing the program. For
each failure kind it searches shorter combinations for the same symptom
and prints the smallest reproducer it finds.

### When a label stops being evidence

The initial 14,440-case check covered nonrepeating combinations of nine
supported transformations on four input slots. Each transformation was
already known. It missed two distinct failures. An unknown consumer could
advance or mutate a tracked input without changing its recorded labels.
A generator could advance a shared cursor before the recorder accounted
for a preceding column of the same zip.

[Unknown effects](../tests/test_unknown_origins.py) invalidate the affected
positions across aliases and dependent cursors. An unknown list order
stays unknown after appending. A separate iterator over the same source
and reads completed before the effect keep their own evidence. A disagreement
with Python's actual return value rules out the recorded answer. Equal
values alone cannot prove a write destination.

[Generator order](../tests/test_generator_order.py) is checked as the
generator runs. For `next(zip(it, (x for x in it)))` the first column has
already advanced `it` when Python enters the generator. The recorder
accounts for that pull before accepting the generator's label. Only the
application resumes user generators.

[Dictionary stores](../tests/test_dictionary_recording.py) share key
validation for the lifetime of the observed owner. After checking the
initial keys, each observed store checks its own key. An unobserved
mutation invalidates that evidence. The next lookup must recheck key
safety before reading, and a successful explicit store can establish
a new origin for the slot it wrote.

### Implementation status

[Recording](../meltygui/model/origin_model.py) uses the actual instruction
path and generated [transfers](../meltygui/model/instruction_model.py).
`_rows` creates inert iterators, `_Iteration` carries a yielded row into
the drawing and `_Producer` links Python yields to their consumer.
`Recording.settle` applies successful mutations. A later read through a
temporary uses that slot's producer. Dynamic targets, prior pulls and
stable Python sort keys no longer require reconstructing a loop header.
A point with a saved computation can carry its key through sorting while
deferring arithmetic until a component is read.

[Dispatch.bind](../meltygui/core/runtime/dispatch.py) uses a cached
signature on an inert function returning its own locals. The callee body
and actual defaults never execute in the binder. Both recorded and late
inspection use it. `Trace.release` detaches frames and pending work at
the end of a capture, including suspended generators.

The remainder of this document records the design and acceptance criteria.
Unknown native transformations still need producer evidence. The
implementation uses monitoring, with no bytecode rewriting or replacement
evaluator. The instruction tool can propose a transfer or name the missing
evidence. It does not synthesize trusted handlers for arbitrary C code.

## The design

Give **each use of a value** an identity within the execution. Link that
use to the read, write or calculation that produced it. For the example,
the recorder should be able to explain the edit in this order.

```text
return 24 requested through gain
  gain came from component 1 of the first row yielded by reversed
  that row came from entry 1 of the materialized list
  that entry came from the second successful pull of zip
  component 1 came from the second pull of the levels iterator
  the read was levels[1] in the caller
  changing that slot from 5 to 6 gives 24
```

Every step is local. Reversal only needs to know which entry it emitted.
It knows nothing about zip, gain or the edit. A helper can be inserted at
any arrow without changing the answer.

Keep three questions separate throughout.

| Question | Evidence |
| --- | --- |
| What produced this value? | Execution, operation, result position, input uses and observed branch |
| What can I change? | A path to a live input, state slot, captured cell or verified Source location |
| Is this still the same edit? | Drawing key, current path, owner and revision checks at write time |

Two reads of the same slot can share one solver variable. Keep both paths
so replacing one parent invalidates only the affected route. Two slots
containing the same object remain distinct. The selected point and the
shared camera that moves it also remain distinct.

**What stays handwritten?** The stable core assigns identities to reads,
connects inputs to results, versions writes, and validates an edit. A
domain operation can supply its own derivative or identify its persistent
owner. Melty still decides whether a style default, local override or
explicit argument should change. Preserve the existing `Calc`, `Bindings`
and `Selection` paths. A proven data dependency alone does not give a
derivative or permission to change every input.

### 1. Generate data movement from the interpreter

Extend [the existing generator](../tools/inspection/instructions.py) from
counting stack entries to describing where each output came from. Use the
pinned CPython definitions for named operands, retained slots, local
indices, instruction families and ordered operations inside a fused
instruction. Preserve the original byte offset, inline cache range,
exception target and Source span. A generated rule must explain every
output, including any it marks unknown. For `BUILD_LIST 2`, preserve the
two incoming labels in order under the new container. For a successful
integer subscript on that list, read the corresponding label. These two
rules also work when the list holds a helper's result or another list.

Start with load, store, copy, swap, pack and unpack. Generate a small
sequence of operations over origin labels. Check the sequence against
real execution with distinct labels in every slot. A matching stack
height alone cannot catch two exchanged values. Where a definition gives
only shape, use a reviewed operation with a clear contract. Avoid
interpreting arbitrary C expressions or matching fragments of C text.

Use this same description to answer three requests. The live recorder
follows actual successors. The picker follows the selected drawing's
inputs. Late `derivatives()` keeps only facts provable after execution,
including agreements across incoming branches. A missing history cannot
be recovered by guessing from the current value. Preserve 3.11 scope
inspection and the existing behavior when monitoring is unavailable.

### 2. Observe only the facts we cannot derive

Keep [Recording](../meltygui/model/origin_model.py) and ordinary Python
execution. Record the actual call, successful return, branch, exception,
yield and resume. A failed store creates no new value. Attribute resolution
and iterator advancement can have side effects. Never invoke either to
check an assumption.

[Python's instruction event](https://docs.python.org/3.13/library/sys.monitoring.html#callback-function-arguments)
supplies a code object and offset. It does not expose the operand stack.
First use facts already delivered through frame entry, locals, returns and
framework dispatch. Log the first missing fact in each failing case.

For an attribute, record the receiver and the definition that supplied
the value. Change an instance, a class default and a shared inherited
default in turn. Each read must identify the correct slot. A property
getter can contribute a recorded calculation. The existence of a setter
alone cannot prove that assigning the displayed value will invert it.
A bound method carries the receiver's path into the callee as an argument.

For remaining gaps, prototype narrowly placed observations in selected
bytecode on stock Python. For example, save the actual receiver and key
at a subscript and capture its result on success. Map observations back
to the original instruction. Test exception ranges, source positions,
tracebacks, closures, suspended frames, recursion, hotswap and coexistence
with `torch.compile`. Discard this approach if it changes the executed
program or requires maintaining a second evaluator. No permanent hook,
global replacement of builtins or custom Python distribution.

### 3. Let Python bind the arguments

Focus on repeated changes. [Recording.receive](../meltygui/model/origin_model.py)
changed in seven of the ten recorder revisions preceding the first generator.
The old stack effect table changed in none.

Use [dispatch.layout and dispatch.bind](../meltygui/core/runtime/dispatch.py)
to create a separate function with the same parameter layout and an inert
body that returns the bound labels. Each supplied argument, receiver and
default gets its own label. Feed it the already expanded arguments from
the observed call. CPython places the labels into parameter slots, including
positional-only parameters, keyword-only defaults, `*args` and `**kwargs`.
Never expand a user iterator twice. Keep written arguments distinct from
values supplied by the framework. Cache the template by layout, with
current defaults and receiver supplied per invocation.

**Feasibility check.** The original experiment tried two signatures and 80 argument
combinations apiece. On each interpreter the existing dispatcher matched
all 72 valid bindings and rejected the same 88 invalid calls. The 3.12.3
`inspect.Signature.bind` comparison rejected eight valid calls involving
a defaulted positional-only parameter and a same-named keyword. This
checks argument placement only. The recorder must still prove which
operands reached the call. Next include method calls, closures, unnameable
parameters, forwarding, exceptions and calls from native code. Keep
compilation out of edit delivery.

### 4. Make temporary containers transparent

Associate every observed container slot with its last successful producer.
A new list built from two reads inherits their two labels. A list supplied
from outside the calculation starts with addressable caller slots. A store
records its input and advances the slot version. A read retains the version
it saw, even if the container is mutated later. Keep aliases, copies,
repeated writes, slices and tuples distinct. A temporary can carry a path
to an owner. Merely surviving until the popup opens cannot make it one.

Use the existing [owner checks](../meltygui/model/source_binding_model.py)
and source definitions to decide where a change persists. A temporary
literal constructed from source can still have a writable source location.
A local with injected state still belongs to that view. Keep constants,
measurements and uncertain inputs visible even if a particular write cannot
be established.

### 5. Automate native operations by running them on labels

For exact builtins whose routing depends only on structure, use the
operation itself on inert labels. Model `iter`, `next`, `zip`, `enumerate`,
materialization, reversal and slicing this way. A label for a list entry
can travel through any nesting of these operations. Every reference to
the same iterator must share one cursor. Preserve laziness, prior pulls,
partial consumption when another input ends, strict zip errors and mutation
between pulls. Copy the component labels at each yield.
[CPython can reuse a zip result tuple](https://github.com/python/cpython/blob/v3.13.12/Python/bltinmodule.c#L2755-L2785).

Do this only for exact, known operations on recorder-owned data. The
application runs once. The labels never enter user code. Never call a
user's iterator, comparison, hash, descriptor, key function or callback a
second time. For a Python generator, carry the actual yield's labels to its
consumer and restore the suspended state on resume.

**Feasibility check.** I composed four operations at a time from zip,
enumerate, list materialization and reversal for lengths two through eight.
The label-only experiment preserved all 8,960 slot identities across 1,792
pipelines on each interpreter. The expected index follows solely from the
number of reversals. This only tests the labels. The new generated
challenge exercises the real recorder, including two references to the
same iterator.

For value-dependent ordering, use observed keys and stable order where
that determines a unique permutation. A Python callback supplies its
actual result through the call recording. Two references to one object
sorted by a hidden stateful native key can trade places without changing
the visible sequence at all. Even perfect bytecode analysis cannot
distinguish those two histories. That boundary needs a producer supplying
the permutation. Otherwise retain the known dependencies and withhold
only the unsupported write. Keep tensor computation on its existing
backend. A compiled operation needs evidence from its producer too.

### 6. Give the recording one lifetime

Let the recording own its event subscriptions and per-invocation state.
A return seals a [segment](INSPECT_CALLS.md#one-rule-for-a-live-call-a-cache-hit-and-a-decorator)
of inputs, outputs and dependencies. A yield suspends an invocation.
Exception unwinding closes only the frames that left. Cancel and release
through the same path on dismissal, hotswap and error. A nested inspector
uses its own capture and cannot disarm its parent.

For a drawing, publish the requested result only after checking for a
later duplicate. A cached calculation reconnects its input slots to the
selected use. Expanding an unchanged row reads the completed result.
A write asks the existing scheduler for fresh evidence when necessary.
No popup retains an entire Python frame. This replaces per-feature cleanup
in `Recording.pause`, which changed in five of the last ten revisions
examined.

### 7. Automate the next operation and the next Python release

Build a development tool that generates distinguishing inputs for an
operation. Give every occurrence a unique label, then vary aliasing,
lengths, omitted arguments, order, exhaustion and exceptions. Derive a
candidate from the instruction description or a composition of known
transfers. Test it on unseen cases and reduce disagreements to the
smallest ordinary Python example.

For example, if both “copy entry 0” and “copy the last entry” fit the
observations, generate a two-entry case that forces them to disagree.
If the output still depends on an unseen decision, report the event
the operation needs to supply. Save the minimized example and expected
destination as a regression. The next run should produce a proposed rule,
a counterexample or a precise reason more evidence is needed.

Matching examples alone cannot authorize a write.
Require a derivation from a declared transfer, a structure-preserving
operation on inert data, or observed producer evidence. Keep inferred
candidates in the audit until that condition holds. New CPython releases
should produce a report of changed transfers and counterexamples.
Review those differences once. Avoid teaching the recorder each new
caller spelling.

## Build order and deletion targets

Use an isolated worktree. Keep the current implementation as a comparison
on separate fixture inputs. Move one operation family at a time and delete
its superseded logic as it passes. Never run two copies of a user's call.

| Milestone | Prove | Retire |
| --- | --- | --- |
| First two edits | Both opening failures, direct reads, genuine caller lists, aliases and reversal | Temporary promotion in `Recording.load` for covered cases and position guesses through materialized rows |
| Calls | Same destination through positional, keyword, default, bound, forwarded and starred forms | Repeated argument placement in `Recording.receive` and `_Scope.arguments` |
| Iteration | Finish all 60 cases per version, including generators and sorting | Special cases in `_iterable`, `_range_column`, `_header` and `_bind_row` once their evidence comes from the producer |
| Drawing | Pick a dot, change x through yaw across a depth swap, reverse, remove it and replace a parent | Independent reconstruction in `iterator_source` and picking. Keep [Selection](../meltygui/model/selection_model.py) responsible for continuity |
| Generalization | Unseen compositions and a second CPython minor work from the same rules | Duplicate operand handling in `_scan` and any loop shortcuts that establish their own semantics |

First build the two failing examples in one Python file. Trace the selected
element from its external slot through a temporary list. Then add zip and
reversal one operation at a time. Test other orders without adding rules.
Require a trace explaining a successful destination or the first missing
fact. Keep that diagnostic available without a window.

Then run an independent challenge. Have a separate generator write unseen
ordinary functions from those operations, with the expected owner chosen
before the function is written. Use repeated values, arbitrary local names,
nested wrappers, reassignment and aliasing. Test the actual recorder in
this round. The label-only feasibility check above cannot pass this gate
on its own.

## How we know we are done

- **Correct edits.** Require the requested owner, untouched siblings and
  files, fresh result, then reversal. Include negative cases for stale
  paths, alias replacement, competing draws and ambiguous native results.
  One wrong-owner write or false success blocks adoption.
- **No lost features.** Preserve every valid current edit, including
  nested views, styles, late scope, custom inspectors, defaults, source
  edits and tuple replacement during a drag. Verify the next real frame
  and saved source. Run the [existing suites and wheel checks](INSPECT_INSTRUCTIONS.md#how-to-verify-changes).
- **No special cases for compositions.** Freeze the rules, then generate
  new combinations of helpers, containers, calls and iteration. Use an
  independent expected owner, including distinct slots with identical
  values. A new wrapper around supported operations should require zero
  code edits. Publish missing, incorrect and unsupported results separately.
- **Ordinary execution.** Count user calls, iterator pulls, callbacks and
  drawing passes. Compare exceptions and side effects with plain Python.
  Release frame references on return, cancellation, error and dismissal.
  Keep unrelated views cached and idle views asleep.
- **Maintenance.** Replay the last ten recorder changes against the design.
  Count new handwritten rules, existing rules modified, consumer-specific
  branches and removed code, including the generator. A larger stable
  implementation is acceptable when new compositions stop sending us
  back into the same functions. Report timings separately.
