# Relative styling evidence

**15 December 2026 | 24 studies and follow-up checks**

The question was whether an existing interface can be restyled predictably.
The clearest failures concern relationships. A label can move away from its
field, a background can stop following its text, and a scrollable list can
lose its last row. These observations survive considerable disagreement
about the ideal layout.

Read the [design and open questions](GUI_STYLING_REVIEW.md) alongside the
[working interface](GUI_STYLING.md). Study numbers below identify folders
in the [research archives](DEVELOPMENT.md#reproducing-the-styling-studies).
These measurements describe the build on that date. They establish neither
a general failure rate nor a choice of replacement algorithm.

## What the runs measured

| Evidence | Question it answers | Limit |
| --- | --- | --- |
| 01–03, anonymous rectangles with stable IDs | Does grouping change when geometry changes? | No live identity recovery or input. A separate four-row capture checks drawing. |
| 04–09, paired visual predictions | Which relationships would reviewers try to preserve? | They saw only the starting picture. |
| 10–14, five sets of equivalent layouts | How does the drawing technique affect a style? | Equal starting coordinates can mask different constraints. |
| 15–18, driven controls and scrolling | Can a user reach and operate the drawn items? | Programmatic input through a test host, with gaps in popup and clipping coverage. |
| 19–23, sequences and reduced cases | Does a change settle, reverse and agree with a fresh draw? | Deliberate stress cases and forced redraws. |
| 24, transformation coverage | Which screens respond in a particular host? | A changed buffer says little about the usefulness of the result. |

Several studies share screens, hosts and grouping code. Count each question
separately. No study implemented the proposed reset followed by formatting.

## History and grouping

**Rigid motion.** On a one-pixel translation, 111 of 1,747 trees changed
when given previous state. Fresh grouping changed none. Undo retained all
111 changes. LibreOffice dialogs contributed 78 of them. Mean agreement
with reference groups actually rose from 0.61025 to 0.61384. Agreement
with source structure and stability can point in different directions.

**Local edits.** All 110 differences between fresh and retained grouping
after widening one label by 1 px matched the translation changes in those
scenes. In a separate styled four-row capture, adding a glyph and undoing
left the last row 9 px lower. Only the latter demonstrates drawn movement.

**Invoices.** The collection has 66 sample and 4,578 synthetic pages.
Starting twice from the same tree, widen one text line by 1/64 pt in one
run and translate the whole page down by 1/64 pt in the other. Both updates
produced the same memberships on all 3,176 pages with embedded text.
Relative to the starting tree, 11/52 sample and 1,480/3,124 synthetic pages
changed. All affected trees still differed after undo. The equivalence is
specific to this probe. A one-point diagonal translation differed from the
small text edit on 69 synthetic pages. Repeated templates, different source
families and text-free pages preclude a pooled estimate of visual defects.

**Why memory still matters.** In the binding's `visual_hierarchy.h`,
`Partition::memory` uses the previous immediate owners of two band
representatives to adjust the gap threshold. Two rows can have different
owners within one section. Rebuilding on motion can therefore introduce a
new break. Disabling this bias in an isolated comparison removed the 111
translation changes. But the [small gap control](../tests/test_visual_hierarchy.py)
keeps two paragraphs at a borderline gap where a fresh evaluation finds
none, then merges them when the gap closes. Both behaviors matter. Remembering
the previous split at the relevant level is one hypothesis to test.

## What the visual reviewers agreed on

Six reviewers made 180 predictions for 30 scenes, each with three changes
at a fixed viewport. They considered 50% more whitespace, half the whitespace
and a 2 pt font increase. Each scene had two reviewers.

| Question | Explicit agreement | Opposite answers | At least one uncertain |
| --- | ---: | ---: | ---: |
| Scrolling | 76 | 2 | 12 |
| Wrapping | 51 | 13 | 26 |

On [Photos](../tests/gauntlet/screens/125_photos_tiles.py) both allowed
fewer columns and expected captions to follow tiles, yet gave opposite
wrap answers. Some described permission to reflow and others predicted
whether reflow would occur. Twenty source PNGs were references used to
build the screens and differed in dimensions from the final targets. The
other ten came from contact sheets. Use these judgments to choose concrete
checks. Rating matching styled renders remains open.

## Equivalent starting layouts

| Study | Matched observation |
| --- | --- |
| 10 Form | Under `margin=4`, two implementations produced 16 px gaps and one produced 24 px. A label drifted 4 px. Increasing the guest height from 206 to 207 moved the bottom from 157 to 201 in two variants under a list margin. |
| 11 Chats | At 335 × 480 the fifth row moved 44, 84 or 0 px with the same list margin. At height 314 even the original helper lost that adjustment. |
| 12 Grid | Index, columns and flow agreed, including a 3 px caption misalignment after a horizontal inset. A fixed-coordinate variant already differed on unstyled resize. |
| 13 Text | At width 240 the same plain block grew by 204, 432 or 258 px under `margin=6`. Under another margin the note text moved 48 px while its fill moved 4. |
| 14 Invoice | Table and cursor layouts left 14 px before the button. Absolute drawing extended the panel 26 px over it. All three began with matching landmarks. |

Compare plain responses to changing width, content and font before attributing
differences to styling. A fixed column and a flexible column can coincide at
one width. A caption that loses its tile is a clearer failure than disagreement
over the precise pitch.

## Neutral margins

In a fresh host with Melty fonts, a button immediately followed by wrapped
text in 400 px of room produced these extremes of the combined text geometry.

| Condition | Right edge | Bottom |
| --- | ---: | ---: |
| Plain, empty style, zero outline or zero font offset | 390 px | 78 px |
| Zero margin, two zero margin stops, zero-returning margin rule or skip rule | 72.7 px | 276 px |
| Insert 2 px between the items, every condition above | 390 px | 80 px |

Vertex count stayed constant. The comparison narrows the failure to enabling
margin processing in this example. On [invoice 35](../tests/gauntlet/screens/35_aws_textractor_sample_invoice.py)
scalar zero moved individual vertices by up to 67.27 px with the bare host
and 83.52 px with Melty fonts. Neither number measures whole-page displacement.

## Interaction and time

- **Visible controls (15, 17, 18).** Hover and press followed the paint
  on the six tested screens, including 199 partly clipped controls. None of
  217 points past the clip hovered the item. All 88 executed caret checks
  and 44 selection drags passed. At a +22 font offset some fields left the
  viewport. Overlap ownership can differ inside child windows. Popup placement,
  menu handling and a missing capture during a style switch limited coverage.
- **Reachability (16).** [Invoice 106](../tests/gauntlet/screens/106_google_invoice_parser_overflow.py)
  derives scroll limits and visible indices from the written row height.
  With a positive list margin, the wheel stopped at 74.2 px against a maximum
  of 131 px. The balance was unreachable. This screen accounts for all three
  failed end checks out of 224 and all 12 failed expansion rounds out of 176.
  Chat bubbles and avatars also separated from their rows on 135 and 134.
- **Settled yet wrong (18, 21, 22).** All 144 idle comparisons in 18
  returned to their starting vertices, even though diagram labels and dots
  could lose their intended positions. In 21, 26 of 40 stressed recording
  reuses differed from a fresh draw. All 16 rebuilt and 28 no-margin
  comparisons agreed. A three-row branch drew at 168 instead of 186 px.
  Clicks followed the painted rows. In 22, 53 of 110 scalar transitions on
  one stack depended on the path taken even though going back could succeed.
- **Continuity (20, 22).** Shrinking a retained board from 303 to 302 px
  switched to native placement. Column gaps fell from 28 to 12 and row
  gaps from 14 to 8. Plain gaps stayed fixed. Reducing a margin from −8
  to −9 reopened a closed gap to 8 px. Other switches were smooth. Even
  accepted placement let rows escape a panel in one case.
- **Reversal (23).** Of 368 settled pairs traversed in both directions,
  seven differed in both hosted modes and four additional pairs differed
  with margins. On [Team 123](../tests/gauntlet/screens/123_team_fitting.py),
  width 520 → 521 → 520 left a 14 px narrower clip and 349 of 772 matched
  anchors moved over 3 px. Plain returned exactly. The offset did not
  accumulate. On 137, ordinary ImGui already showed scrollbar sensitivity.
  A grid adding a column or an explicit breakpoint can legitimately move
  hundreds of pixels.
- **Cycles (19, 23, 24).** Pricing 139 also cycled in plain ImGui at
  particular widths. [Editor 160](../tests/gauntlet/screens/160_image_editor_menus.py)
  failed in a different configuration. With Melty fonts and `margin=4`,
  the canvas clip's right edge alternated between 688 and 702 px in two
  24-frame runs and with the popup initially closed. Plain, zero, the
  list margin and the bare-font control settled. Forcing the canvas scrollbar
  on or off in diagnostic copies stopped the cycle. This implicates scrollbar
  feedback. Study 19 excluded 160 after a host error. A shorter repeat of
  38 did not reproduce its original mismatch.

Study 11 began fresh hosts with the style installed. Study 12's fresh grid
hosts started plain and then enabled styling. First application can lag a
frame. A font bake or a scrollbar can add other transitions. Forced frames
do not show what an idle window schedules.

## The 192-screen audit

This section covers study 24 and its cross-checks. See the
[separate offline measurements](GUI_STYLING_EXPERIMENTS.md#three-separate-readouts)
for the recorder, source discovery and explicit inverse solver. Those
runs reuse the screens but vary different inputs and observe different
outputs.

Study 24 recorded two controls and a duplicate failure row for screen 192.
Of 192 unique screens, six failed baseline hosting even with the child-exit
workaround. Screen 187 aborted during the transform sweep. Screens 178 and
186 lacked repeatable plain comparisons. **183 screens were comparable,
including 13 of 22 real application ports.** Counts below exclude controls.

| Change | Detected effect | Unchanged | Other |
| --- | ---: | ---: | --- |
| Margin +4 | 181 | 0 | Error on 123, cycle on 160 |
| Margin −2 | 138 | 45 | |
| Margin `[0, (0, 4, 0, 6)]` | 97 | 86 | |
| Margin `(3, -2, 3, -2)` | 183 | 0 | |
| Font size +2 | 183 | 0 | |
| Background +0.06 | 142 | 41 | |
| Radius +4 | 117 | 66 | |
| Outline +1 | 105 | 78 | |

The positive control registered measured placement. No comparable screen
had that flag on its sampled final submissions. The [hosted path](GUI_PROTOTYPE.md#relative-layout)
uses a different mechanism from the [explicit solver experiment](GUI_STYLING_REVIEW.md#drawing-and-placement).
Only nine of the earlier 486 explicit requests reached numerical fitting.
These findings identify coverage gaps. They leave the quality of fitting
with adequate measurements unresolved.

**Cross-checks.** On 170 shared screens, studies 19 and 24 matched final
position hash prefixes in all 170 plain and list-margin cases and 164 font
+2 cases. The list changed 95 and left 75 unchanged. Comparing studies 22
and 24 on 183 screens, the same list changed 69 in both, 28 only in the
font-equipped audit and two only in the bare host. Neither changed the
other 84. Font setup, rounding and frame sequences differ.

**Avoid a single quality score.** Of 181 positive-margin effects, 35 showed
no detected glyph-origin movement above half a pixel with equal counts.
The +8 font probe flagged potential collisions on 58 screens using textured
triangles before final clipping. Equal counts do not establish correspondence.
A larger inset can correctly move right-aligned text left. Check visible
relationships, input and intended constraints before classifying a failure.

The follow-up checks used Linux OSMesa and captured geometry. The studies
do not certify hardware presentation, macOS behavior or 120 fps. See the
[reproduction procedure](DEVELOPMENT.md#reproducing-the-styling-studies)
and the [proposed next experiment](GUI_STYLING_REVIEW.md#next-milestone).
