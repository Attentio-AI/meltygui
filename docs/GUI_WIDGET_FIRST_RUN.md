# First independent widget submissions

Six Opus 5.5 agents worked separately from ordinary requests. The assignment IDs and worktrees are in [the wave plan](GUI_WIDGET_WAVE_ONE.md#first-independent-run-december-17). Each agent had the usual repository instructions and could find the shared comparison. Each received its prompt once. The reviewer left the implementations as submitted.

## What I would keep and change

| Trial | Runnable example | Review |
| --- | --- | --- |
| A2 Sizing | `size-content/examples/gui_wrap_fields.py` | One helper lets six existing views report their size. All six grow beyond the stock 1 px and the following button lands after the field. Wrapped dropdowns scan even a closed list. At 10,000 options my label counter recorded 10,002 calls on mount, versus one at fixed width. I would keep the field changes and revisit how the dropdown chooses its width. |
| B1 Text | `text-lines/examples/gui_text.py` | The body delegates measurement, wrapping and drawing to the text primitive under the caller's style. This is the closest to a body I could write again from memory. The first render exposed overlapping content in the example. The agent grouped each pane's contents in a view and demonstrated reflow and persistence. The optional `color=` is a candidate API addition. |
| C1 Numbers | `number-drag/examples/number_drag.py` | Resetting the drag origin at a bound gives immediate reversal. The two slider views share track logic. The slider rounds the computed value after mapping the pointer to its range. In a 220 px host with bounds 0.1251 and 4.98765 I got 0.125 and 4.988 at the ends. I would keep the drag rule and require exact endpoints before adopting the sliders. |
| D1 Progress | `progress-fill/examples/progress_jobs.py` | A stateless track and clipped fill give the caller control over appearance. The progress view is compact and tests job identity through reordering. The example became substantially larger because the agent also implemented live jobs and drag reordering. Its first drag stalled after one row. The agent corrected it and exercised a reversal. |
| E1 Selection | `choice-value/examples/choice_value.py` | Radio is a loop over buttons. Tabs return the underlying value and preserve a multi-selection list. The two equal captions lead to different files. Using the index as a child key makes identity follow the slot when options are filtered or reordered. I would keep the composition and revisit identity before using stateful or substituted children. |
| F3 Scrolling | `list-press/examples/gui_job_list.py` | A custom row can select one of 10,000 jobs and star another. Visible rows alone run. The filter caches labels by container identity and the row keys are indices. I reversed the same three-element list in place, reapplied the filter “alpha” and clicked the only result. The list returned “gamma”. I would revisit filtering and key ownership before building a file browser on this view. |

Worktree names above are relative to `~/Desktop/meltygui-`. For instance, from `~/Desktop/meltygui-text-lines` run `.venv/bin/python examples/gui_text.py`.

## How the agents worked

The Hub IDs in the plan identify the original conversations. They include the first attempts, tool results, render captures, autonomous corrections and final reports. A2 began with a failing width test. B1 corrected overlapping contents after seeing the first render. C1 caught a bounded integer test failure. D1 repaired a reorder gesture that stalled. E1 corrected a test host argument clash and tested Shift in the host when its desktop key command failed. F3 diagnosed a hanging timing script and revised the layout and favorite handling after using its demo.

F3 reported that importing the window-decorated example for timing may have briefly opened up to three windows on Lukas's main desktop. The visibility there is unconfirmed. After submission I found no running job-finder Python process and no Board.pkl beside the worktree example. The separate desktop test copy under /tmp/listpress/app had its own saved state.

## Independent checks and next comparison

I read the implementations and inspected the agents' real-window captures. I ran the common comparison in all six final environments. Each reported zero idle body runs and zero duplicates at both sizes. Those observations cover the resting and mount checks. The three extra reviewer probes covered wrapping a large dropdown, fractional slider endpoints and filtering after an in-place reorder. Floating-window gestures and outside-application use across all six remain unverified. The available render evidence is Linux Wayland/OpenGL.

For the next run I would improve two things first. Give agents an importable demo example whose standalone window starts only under a main guard. Add an observable selection example in which two equal captions survive filtering and an in-place reorder, including state belonging to the selected row. Preserve the ordinary task prompts and keep the precise reviewer probes private from candidate worktrees. The next unfamiliar caller can show whether the improved environment helps without repeating these six tasks.
