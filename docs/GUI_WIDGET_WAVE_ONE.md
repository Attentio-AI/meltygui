# First widget wave

**17 December 2026.** Can a fresh agent take an ordinary request and
independently deliver a working view that reads like the
[reference examples](../examples/widget_designs.py)? Use the six
assignments below to improve instructions, documentation and tools.
Keep the submissions as evidence. Library integration is deferred.

## How to run a trial

Give the agent the user's task, the agreed call and its workspace. Let
it find the usual project guidance, run checks and fix its own mistakes.
Observe without sending hints, diagnoses or review requests. If the agent
gets stuck, keep the failure. Preserve the first submitted result, its
tool calls and any tests it chose to run. Review it separately.

Record the first attempt to run the view and the first submission
separately. A self-correction tells us where the environment caused
friction even when the finished view works. Count every attempt, including
unfinished ones. A1 and F2 received coaching and belong to the pilot
record only.

After review, change the smallest useful part of the environment and try
again with fresh agents and clean copies. Include an unfamiliar task to
check whether the improvement carries over. Keep the following fixtures
and pilot observations for the reviewer. Avoid copying them into the task
prompt.

## Shared caller

Run the [comparison](../examples/widget_comparison.py) in the reference
or a candidate folder. Pick a group along the top. Switch Default to
Larger to change font and margins. Floating copy opens an independent
instance. Width and height on Sizing can change separately. In Progress,
click each job to advance it, then reverse the order. In Choices, look
at the returned path and type when the captions match.

```sh
.venv/bin/python examples/widget_comparison.py
.venv/bin/python tests/benchmark_widget_comparison.py
```

Keep both files unchanged. Each group is one function in the example.
A missing public call is marked unavailable. After publishing a candidate
with `.venv/bin/python stubs.py`, reopen the example. Missing features
are printed separately from the checks for duplicate runs and idle work.
Try the [playground](../examples/widget_playground.py) for editable inputs,
style controls and the source editor. Keep any extra interaction in its own
runnable example.

The available values are `options=` in the planned API. The installed
dropdown still takes `choices=`. Use `draw_dropdown(mode, MODES)` in the
shared comparison. Both spellings take the sequence second. Plan the
keyword migration across real callers and saved playground arguments
once, outside the competing implementations.

These are proposed Python calls. `draw_text`, the sliders, `draw_progress`
and `draw_list` are not yet published. The radio and tab references live
in [widget_designs.py](../examples/widget_designs.py).

```python
MODES = ("Source", "Preview", "Both")
TASKS = tuple(range(10_000))


def title(task):
    return f"Job {task // 2}"   # Adjacent IDs have the same visible title.
```

## Assignments

| Group | What the person wants to do | Start with | Evidence to bring back |
| --- | --- | --- | --- |
| A, sizing | Put a chip or field between two buttons without guessing its width. | `draw_str(text, width=None)`, then bool, int, float, color and dropdown. | At default and larger fonts, compare the last visible character, hit area and position of the next button. Check wrap, fill and fixed independently on each axis. |
| B, text | Add a short label or a paragraph and restyle it from the caller. | `draw_text(text)` | An empty string, a glyph, two explicit lines, a long word and a paragraph. Narrow the parent past a line break and reverse. Compare the next control's position with the rendered text. |
| C, numbers | Drag beyond a bound, reverse, then type an exact value. | `draw_float(x, min_value=-2.0, max_value=4.0, speed=0.01)` and the integer sibling. | Show what happens at a bound and after direct entry. Keep the old unbounded call usable. Try the same bounds with `draw_int_slider` and `draw_float_slider`. Show type and returned value. |
| D, progress | Watch several jobs finish and keep each result with its job. | `draw_progress(fraction, key=job_id)` | Drive the values directly through zero, a fraction and completion. Reorder the jobs. Check the final resting frame, narrow widths and how outside styling changes the fill. |
| E, choices | Select the right file even when titles repeat. | `draw_tabs(path, options=paths, label=basename)`, then radio and the existing dropdown. | Try two different main.py paths, integer 1 and string "1", and a selection hidden by a filter. Toggle a list down to empty. Record what re-selecting does and how a command can still fire twice. |
| F, scrolling | Find one job quickly, then reuse the control for richer rows. | `draw_list(selected, options=TASKS, label=title, search_text=query)` | Compare 0, 1 and 10,000 items. Filter while scrolled to the end. Change font and margins. Reach the last item by pointer and keyboard. Count row bodies on open, scroll and at rest. |

For F keep the simple call above in all three versions. Compare a default
row replaced through style, a passed child that supplies content, and a
passed child that receives selection and reports a press. Use the
[list interface sketches](GUI_WIDGET_INTERFACES.md#list-interface-experiments).
Try a favorite button inside one row. Watch whether it also opens the job.
Keep `item=` provisional until the comparison.

## Review after submission

1. Use the candidate from an outside caller. Try nested and floating views,
   empty data and previously saved state. Open two instances and change
   only one. Try resizing and right-clicking the surrounding window.
2. Record the caller, the view body and any code needed elsewhere. Show
   what you wish you could have written from memory and why the actual
   code differs. Flag repeated measurement, event routing or cache work.
3. Show the result under an outside style, with the pointer resting after
   an edit and after reopening. Record idle body runs and any duplicate
   renders. Measure shared framework changes separately from concurrent
   builds.
4. Compare each submission to the examples. Could you write the view
   again from memory? Does it reuse existing views and let Melty own
   layout, state and invalidation? Record the code you would have to
   rewrite and why. Leave the submitted implementation intact.
5. Locate the first wrong turn in the tool calls. Did the agent find the
   right example? Did it follow the example and still fail? Did the
   checks catch the failure? Identify what to change and how a fresh run
   could disprove the diagnosis.

## Reference observations

Measured 17 December 2026 in `~/Desktop/meltygui-widget-reference` on a
reserved Wayland desktop with the OpenGL host and a GeForce RTX 4090.

| Group | What the comparison starts with |
| --- | --- |
| A | In the 800 × 600 test host, both axes wrapping, Apply measures 47 × 17 px. String, Boolean, Integer, Float, Color and Dropdown each reserve 1 × 17 px. Change Width to Fixed to expose the field between Reset and After. |
| B | The five inputs are visible as plain ImGui text for reference. There is no public `draw_text` yet. |
| C | Unbounded drag fields are available. Neither field accepts the three numeric controls. Neither slider is published. |
| D | Manual job steps and reordering work. There is no public progress view yet. |
| E | Picking the current `src/main.py` again returns `(True, 'src/main.py')`. The second main.py returns `(True, 'tests/main.py')`. The mixed pair can return the string '1' as distinct from the integer. Radio and tabs are examples only. |
| F | The caller supplies 0, 1 or 10,000 integer IDs, a query and matching titles in pairs. The last ID is 9999 with title Job 4999. There is no public list yet. |

**Known failure in Floating copy.** The built-in dropdown popup can open
behind a Melty window (Hub bug `302b22c97ed6`). In Sizing the pointer
cannot pick Fixed in the copy. Opening Width and pressing Down, Enter
changes Wrap to Fixed. Test pointer selection in Nested as well. Keep
the floating case in view and report any difference from this baseline.

The [comparison check](../tests/benchmark_widget_comparison.py) observed
zero duplicate runs at mount and through ten more frames, and zero body
runs during the last five frames, for all six groups at both sizes.
Those numbers describe the available controls only. Check the actual
gesture yourself after implementing a view.

The following focused set passed 130 checks in 1.30 seconds. In the
separate redraw benchmark, 512 children plus their parent took 3.416 ms
median and 3.554 ms p95 to redraw. Unchanged frames took 0.164 ms median.
These measure CPU submission, excluding GPU completion. Repeat timings
on an otherwise quiet machine, one candidate at a time.

```sh
.venv/bin/python -m pytest -q tests/test_button_view.py tests/test_gui_dropdown.py \
    tests/test_gui_value.py tests/test_gui_edit_delivery.py tests/test_gui_any_view.py
.venv/bin/python tests/benchmark_gui_redraw.py --trees 2:512 --frames 52 --warm 8 --hot \
    --output .venv/comparison/redraw.json
```

## Original worktree allocation

Use `~/Desktop/meltygui-` followed by the suffix in the table. A1 is
`~/Desktop/meltygui-size-intrinsic`. The numbers identify assignments
within wave one. Record each Hub agent ID next to its assignment at launch.
The suffix is a starting idea. Keep room for a better approach.

| Group | 1 | 2 | 3 |
| --- | --- | --- | --- |
| A | `size-intrinsic` | `size-content` | `size-reservation` |
| B | `text-lines` | `text-paragraph` | `text-flow` |
| C | `number-drag` | `number-range` | `number-precision` |
| D | `progress-fill` | `progress-track` | `progress-jobs` |
| E | `choice-value` | `choice-label` | `choice-filter` |
| F | `list-style` | `list-content` | `list-press` |

Each experiment has its own Python 3.12 environment, copies of the
native modules, ImGui and melty-meta, and its own MeltyGUI import path.
The experiment interpreter sets HOME and the four XDG storage roots under
`.venv/comparison/`. This applies to every Python process in that environment.
`@save` files stay beside the module in that worktree. Use the interpreter
directly from that folder. Running the comparison needs no arguments.
Reserve an agent desktop when starting the interactive check and release
it when done. Use A1 through F1, then A2 through F2 and A3 through F3
for the separate quiet timing pass. Run implementation work in parallel.

## First independent run, December 17

[Results and runnable examples for all six submissions](GUI_WIDGET_FIRST_RUN.md)

| Assignment | Experiment | Hub agent |
| --- | --- | --- |
| A2 | `size-content` | `cde7fabf-f3c6-49e3-ae5f-b350fcf26f1c` |
| B1 | `text-lines` | `fa866125-e62f-44eb-875c-ab37468d67a6` |
| C1 | `number-drag` | `07700b57-0401-4ae7-ab2c-435a9b3e4523` |
| D1 | `progress-fill` | `e2f8356a-3b87-4c45-a464-b9d598a57f12` |
| E1 | `choice-value` | `4d274895-4bd2-4013-99ce-4c2a7facb910` |
| F3 | `list-press` | `e3d6d960-f17f-467d-955e-3c88a442951a` |

## Pilot notes

A1 ran as `1683dd61-b1f3-4517-b748-1036d55ab6ed` and F2 as
`063a34e4-d00f-43e0-bf7f-e0985dac7e47`. These are experiments. Keep
their implementations independent of the other candidates.

- Run the benchmark directly so its exit status reaches the tool. A render
  error can look like a tiny field or an idle list. The benchmark now fails
  with the original message. In a [Host](../tests/editor_host.py) test,
  `check_render(host)` from `benchmark_widget_comparison` checks the same
  thing. Check after the action, before another frame can clear the error.
- [Button sizing](../tests/test_button_view.py) and [text editing](../tests/test_gui_any_view.py)
  show how to measure a real rectangle and type inside it. Check fixed and
  fill sizes too. The stock closed dropdown formats one label for 10,000
  choices at fixed and fill widths. Count label calls before timing.
- [Scrolling](GUI_VIEW_GUIDE.md#8-lists-and-scrolling) and
  [the collection view](../meltygui/view/common/dict_view.py) show how
  to declare visible rows. For [injected state](GUI_VIEW_GUIDE.md#5-state)
  use `def view(input_value, found: Found, options=()):`. A plain class
  parameter defaulted to `None` receives `None`. Try a reordered list
  of the same length and a click below the last filtered result.
- For a standalone demo, put `@os_window` directly on a plain function.
  It starts automatically. Omit a second decorator and a call to the
  function. For a demo imported by a test, use the guard at the bottom of
  [widget_comparison.py](../examples/widget_comparison.py).
- Treat a red mark as a framework diagnostic. The comparison still
  counts duplicate runs with developer mode off.

## Example task prompt

I want to find a job in a list of 10,000 where two jobs can have the
same title. Build a reusable `@gui` view with
`draw_list(selected, options=jobs, label=title, search_text=query)`.
I want to customize the contents of a row and still select the right
job. Work in the assigned experiment and leave a runnable example.
