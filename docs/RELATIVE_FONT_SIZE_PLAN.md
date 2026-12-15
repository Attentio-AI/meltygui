# Relative font size on the corner radius system (plan)

**Historical proposal.** For the current font interface see the
[view guide](GUI_VIEW_GUIDE.md#10-drawing) and [runtime](GUI_PROTOTYPE.md#relative-fonts-stylefont_size-styleweight).
Flowing text can use styled metrics if the layout settles. A rule can
step at a block and again at a nested view, while a numeric offset applies
once in its scope. The [15 December design](GUI_STYLING_REVIEW.md#relative-values-across-layers)
describes how a font rule preserves the local difference from its parent. The [testing notes](DEVELOPMENT.md#reproducing-the-styling-studies)
explain why a bare host can make font changes appear inert.

2026-12-14. Flowing text now measures with its fill font and wraps inside
container margins. See [the current layout path](GUI_PROTOTYPE.md#relative-fonts-stylefont_size-styleweight).
The drawing-only limits below describe the earlier proposal.

2026-12-12. The drawing stage now covers size, weight and lists. The approved
[interface](GUI_VIEW_GUIDE.md#10-drawing) keeps bare text in blocks. The binding
uses the existing font rules through `refont` and `fonts`. It shares the fill lookup
with colour. Layout adjustment remains open. The original proposal follows.

2026-12-10. A plan, not built. Starts from the stable code: meltygui `prototype/more-textures`
after e1840db5, meltygui-imgui `main` after 81be188 (binding 2.0.20). The set-aside v7 build is on
`archive/style-levels-v7` and is not used.

## Goal

`style(font_size=...)` works the way `radius` works today, and nothing else changes:

- An opaque fill is a level, as it is for colour and corners (`Style::add`, found by containment
  with `Style::under`). No new kind of level.
- A level's font size is what the rule makes of the size of the level it is drawn on (`parent`,
  as styled) and its own offset from it as written (`delta`):
  `font_size=lambda parent, delta: parent + delta - 1` makes each fill 1 point smaller than the one
  it sits on, compounding level by level as `radius` does.
- Text keeps its written offset from the level it is drawn on, as text colour does: text written
  at the level's size draws at the level's styled size, a pushed font 6 points larger draws 6
  points larger than that.
- Only drawing changes. The body measures and places everything with the fonts as written, as a
  larger radius moves nothing. Views see the same world styled as unstyled.

## What is copied from radius

| | radius (today) | font size (planned) |
|---|---|---|
| written, per level | `Level::corners`, the fill's rounding | `Level::size`: the font in force when the fill is drawn (`_Data->Font`, `_Data->FontSize`), in points |
| styled, per level | `Level::rounded` | `Level::sized` |
| asked | `Style::add`: `round(parent=below.rounded, delta=corners - below.corners)` | `Style::add`: `font(parent=below.sized, delta=size - below.size)` |
| applied | the fill's corners, when it is drawn | text, in the `AddText` hook: the level under it, drawn at `sized + (written - size)` |
| told from Python | `restyle(..., radius)`, `rules(..., radius)` | the same calls, with a `font` argument |
| a child seated again | `seat` (outline counted only for a child that styles outlines) | size counted for a child under a font rule |

The closest template is the outline width change (meltygui 2dea99f9, meltygui-imgui 5be3378): a
property added to the same level system, about 130 binding lines and 70 Python lines.

## Steps

1. **Tests first** (they fail on the stable code):
   - binding, `tests/test_relative_style.py`: a fill under `parent + delta - 2` draws its text 2
     points smaller and a fill inside it 4; text after the fill, outside it, is as written; a
     pushed font keeps its offset; `font_size=16` makes every level 16; item positions, `CalcTextSize`
     and the cursor are the same with and without the rule; a size not baked draws with a
     stand-in and is asked for.
   - meltygui, `tests/test_relative_style.py`: a child view in its parent's box draws at that
     box's size, and runs again when the parent's rule changes it; no body runs twice in a frame;
     nothing runs when idle; a `font_size` rule in `@style`, in a block and in a push reaches the binding.
2. **Binding** (meltygui-imgui 2.0.21):
   - `relative_style.h`: `size` and `sized` on `Level` (line 74); a font rule on `Style` beside
     `round` (`told`); asked in `Style::add` (line 332) as `round` is; level 0 takes them from
     the ground.
   - `imgui_draw.cpp`, `ImDrawList::AddText` (line 1647): the lookup `mark` already does finds the
     level; when its `sized` differs from its `size`, the text is drawn with
     `font_for(family, styled size, weight)` at the styled size, from its written position. A
     size not baked gets the stand-in the font manager hands out today (drawn grey until baked).
   - `retained_capture.h`, `seat` (line 412): a child under a font rule is seated again when the
     size of the level under it changed.
   - `core.pyx`: `restyle` (line 4935) and `rules` (line 4984) take `font`; `core.pyi`.
3. **meltygui** (`relative_style.py`): a `font_size` number or rule is told with `restyle` and `rules`
   beside `radius` (lines 700 to 710, 1003), and no longer with `refont`. `refont` and the
   binding's `FontRun` stay for `weight`, `font`, `level` and the `font_size` lists. `pyproject.toml`
   pins the binding.
4. **Docs**: the font paragraphs of the `relative_style.py` docstring, `GUI_PROTOTYPE.md`, the font
   example in `GUI_VIEW_GUIDE.md`, the binding's README, and his decisions below in
   `GUI_REQUIREMENTS.md`.

## Decisions for Lukas

Each has a recommendation; the plan assumes it.

1. **A block.** `with style(font_size=...)` acts on the fills opened inside it, as a radius block does;
   text drawn in the block on no new fill keeps its size. Today a font block resizes its own text.
   Recommended: as radius.
2. **A view's tint.** It is a level for colour but not for corners (the raster paints it sharp).
   Recommended: a level for font size, so each tinted view (value views, buttons) steps.
3. **The rest of the font.** `weight`, `font`, `level` and the `font_size` lists keep the stable
   behaviour (they step per view, at layout). Recommended: leave them for a later step.
4. **A number.** `font_size=16` is the size of every level under the style, as a number radius is every
   rectangle's. Today it is the size of the view it is written above. Recommended: as radius.
5. **Where larger text grows from.** Its written top left, as ImGui draws any size. Recommended:
   top left; the lever is the `AddText` hook.

## Not in this plan

- Nothing moves: text drawn larger than its room runs past it and is cut by the clip rects ("if it
  clips it clips"). A child drawn larger pushing later rows down (2026-12-09) is not built.
- Wrapped text wraps at the drawn size, so it can take more lines than were laid out.
- Shapes ImGui sizes from the font (a checkbox, arrows, the scrollbar) keep their size.
- Clicks land where things were laid out, which is where they are drawn: nothing is remapped.
- `style_font_inside`, `value_view.row(1)` and `dict_view.pitch(1)` stay. Under a size rule they
  return the written size, since the size no longer reaches layout; removing them is separate.

## Cost and checks

- Per text: the level lookup the colour already does, and one font lookup (a hash). Per fill: one
  rule answer, cached as radius answers are. Nothing per frame when idle.
- Benchmarks before and after: the binding's `tests/benchmark_relative_style.py` with a case for
  text on a styled level, and `tests/benchmark_gui_redraw.py --trees 5:4,2:512 --hot --frames 600`
  (512 views under 8 ms).
- Real windows: `~/Desktop/tile-view/theming_lab.py` (its Font size and Font factor controls),
  `~/Desktop/cleanslate/style_font_demo.py`, and a nested dict in `draw_any` (each open dict's box
  is a fill, so each nesting steps).
- Expected size: about 150 binding lines, 80 meltygui lines and 250 test lines.
