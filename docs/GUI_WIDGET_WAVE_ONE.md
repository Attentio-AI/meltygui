# First widget wave

**Proposed launch brief, 17 December 2026.** Compare three independent
implementations of each of six assignments. This is a plan for 18 Opus
agents. No candidate has been selected. The public API is listed in
[the widget catalog](GUI_WIDGET_SURVEY.md#available-today).

## Shared caller

Use [the playground](../examples/widget_playground.py) to edit inputs,
switch between two instances and a floating window, change the style and
inspect returns. Keep each comparison runnable from its own checkout.
Give every candidate for one assignment the same inputs, calls and
interactions. Start each from the same framework version and preserve
the original example. Try another interaction after the first one works
and keep the discovery available beside the comparison.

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

## How to choose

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
4. Choose once per family after using all three. Review overlap between A
   and C on the value views, and E and F on choices. Bring a single
   implementation of each shared behavior into the next layer. The first
   integrated caller is the [file browser](GUI_WIDGET_CALLERS.md#1-browse-a-folder-and-preview-a-file).

## Before launch

Prepare a frozen comparison caller per group and run it against stock
where the view exists. Capture existing failures separately. Start the
six trios in named experimental worktrees with isolated saved state.
Reserve desktop and benchmark time for each candidate. Keep the first
wave independent of unresolved style design and Source API work.
