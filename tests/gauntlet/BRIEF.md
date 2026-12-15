# One Dear ImGui screen

You write one file: `app.py` in this folder. It is a Python Dear ImGui screen that reproduces the layout of a real
screen or page. It joins a collection of about a hundred screens by different authors, kept as test fixtures for a GUI
toolkit, so write it the way you would write a real application screen, in your own style. `TASK.md` says which
screen is yours and how it is to be built.

## This folder

- `source.png`: a picture of the original (a dialog, an invoice, a help page, a manual). A few folders have none.
- `target.png`: its measured layout. Each box is one piece of content: blue is text, green a control or panel, orange
  an image, pink a line. Grey outlines are the groups the pieces belong to. Coordinates are your window's.
- `target.json`: the same as numbers: `size` [width, height], `items` [kind, left, top, right, bottom],
  `groups` (lists of item numbers; a larger group contains the smaller ones), `source` (where it came from).

## The file

```python
import meltygui_imgui as imgui

TITLE = "Print"            # what the screen is
SIZE = (width, height)     # the window it is designed for: target.json's size
STATE = {...}              # everything that changes at run time, as plain values

def draw():                # called every frame, inside an open window that fills SIZE
    ...
```

- Python's standard library and `meltygui_imgui` only. No files, network, clock, randomness or frame counters: the same
  STATE always draws the same frame.
- `draw()` creates no context, frame or top-level window. Child windows, tables, tab bars and popups inside it are fine.
- Helper functions, classes and data tables are yours to design. Keep sizes and spacings as named values at the top of
  the file.
- A screen that wants typefaces or pictures declares them as `FONTS` and `IMAGES` beside STATE: `API.md` says how.

## What it shows

The same regions in the same places as the target: the same sections, rows, columns and nesting, with about as many
pieces. Write the text you can read in `source.png` and plausible text where you cannot. It will not be pixel exact,
the font differs. Where a region of the original stretches with the window, take its width from ImGui
(`get_content_region_available()`), not from a constant. Unless you paint the text yourself, let ImGui wrap long
text (`text_wrapped`, `push_text_wrap_pos`): do not break it into lines by hand to copy the original's line breaks.

Some screens have no original, or rework a finished screen into something that behaves differently. `TASK.md` says so
when yours is one: what it says about the content, the window size and the target then replaces this section, and the
checker prints no overlap to aim for. Look at `out.png` all the same: it has to look like a real screen.

## Live state

STATE holds at least three entries that change the layout, and the widgets on the screen read and write them. Pick what
suits the screen, for example:

- a section that collapses, or a panel that is shown or hidden
- a list or table whose number of rows changes
- a size: a sidebar's width, a row's height, a spacing
- a text whose length changes, so it wraps onto more lines
- a tab or mode that swaps what a region holds

The layout must follow at every value: what is below moves up when something closes, a background still fits what it
holds, nothing overlaps or is left behind. The checker tries each entry: a flag flipped, a number halved and raised, a
list cut to one item and emptied, a text made longer. It puts each old value back and names the entries that leave
a mark behind (a scroll bar that stays, a pop up left open): avoid those where you can. Once all were tried, the
screen must draw as it started.

## Check it

The command at the end of `TASK.md` runs the app without a display. It prints any error, what each STATE change did
and a rough overlap with the target, and writes `out.png` into this folder. Open `out.png` and compare
it with `target.png` and `source.png` after every round: PASS alone is not enough, it has to look like the target.
An overlap of 0.35 or more is a good match.

The binding is described in `API.md`. Read it before you start.

## Rules

- Write only inside this folder. Do not open any other author's folder: each screen is independent work.
- This is plain Dear ImGui. The surrounding project's instruction files and its `@gui` guides do not apply: do not read
  or change any repository, do not mark anything ready and do not commit.
- When the check passes and the picture matches, reply with: what the screen is, each STATE entry and what it changes,
  the last lines the checker printed, and anything that does not work.
