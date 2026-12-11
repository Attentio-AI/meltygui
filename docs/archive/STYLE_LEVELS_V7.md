# Archived: the level design of 2026-12-09 (versions 1 to 7)

**A failed experiment. Nothing here is a requirement, and nothing is to be built from it.**
Lukas, 2026-12-11: "Can you move the levels v7 stuff to an archive, I don't want agents
accidentally stumbling on it, that was a failed experiment."

This is the record as it stood in `docs/GUI_REQUIREMENTS.md`, section 18, until that day: what
a level was to be (a run of pushes), `StyleFlags`, the answers to the numbered questions of the
design documents (`DESIGN.md` to `DESIGN (7).md` in Hub Files), and the first build, which was
set aside on 2026-12-10. The branches that hold that build were `style-levels-v7` and are now
`archive/style-levels-v7`, in meltygui and in meltygui-imgui. What he said in those days about
views and the styling system at large stayed in `GUI_REQUIREMENTS.md`; it is repeated below
only because it was written among the rest.

## What he had asked for, which is still in GUI_REQUIREMENTS.md

- **A level is a scope of the clip and ID stack, for every attribute** (2026-12-09). Asked where
  the font that changes with each nested dict stood, Lukas: "it should work exactly like corner
  radius works. we don't need a new way to do this, it should use the push clip push id like the
  rest of the attributes." Told that radius finds its level as the last fill drawn that holds a
  shape (meltygui-imgui: `Style::under`), not from the clip stack: "no radius was built wrong
  without my input apparently." The levels he asked for on 2026-11-30 ("push clip pop clip gives
  us the view hierarchy and current depth") were replaced by fill containment in the second
  attempt (2026-12-01) without his decision, and background, radius, outline and margin are
  built on that; the margin's own "We use push clip to determine where we are in the view stack"
  (2026-12-03) was set aside the same way. "Shapes inside one view are levels too" in his review
  of 2026-12-01 above is Claude's reading of "There is no gap in the theming lab", not his words.
  Not rebuilt yet ("no code changes"); open: what of a clip push and an ID push makes a level.

## The design and its build

- **A level is a run of pushes with no UI between them** (2026-12-09). Lukas: "I'd like a level
  to be any combination of push_id push_group or push_clip with no ui in between them." His
  examples, one level, then two:

      pushid                              pushid
          pushgroup                           pushgroup
              pushclip                            imgui.text("level 1")
                  imgui_text("level 1")           pushclip
                                                      imgui_text("level 2")

  "This needs to run with the same performance as the current version." A baseline is measured
  first, and an Opus subagent designs the system before any code is written.
- **His answers to the level design's questions** (2026-12-09; the design by an Opus subagent,
  `DESIGN.md` in Hub Files). No code until he has read the thoughts on them:
  - The pushes ImGui makes inside its own widgets make levels too: "I'm not really afraid of stray
    levels. We can dial it back after I get a feel for where the levels live."
  - A view call is always its own level.
  - Pops: "it should work the same way it does for push":

        pushgroup
            pushid
                imgui.text("level2")
            popid
            imgui.text("level1")
        popgroup

  - Every level takes the margin: "all levels".
  - `with style(...)` is a level: "actually yes that's a good idea."
  - A `push_id` in a loop:

        for i in range(10):
            imgui.text("level 1")
            imgui.pushid(f"{i}")
                imgui.text("level 2")
            imgui.popid()
            imgui.text("level 1")

  - The box rule stays, inside the push rule: "I'm not opposed to keeping the box rule. Its fine
    to keep it, but we should incorporate it into the pushid pushgroup push clip rules. First view
    after a run of box, pushid, pushgroup pushclip works for me."
  - The hook on every shape and the benchmark: "Do your best on this one."
- **His answers to the follow-ups on levels** (2026-12-09):
  - Pops work as pushes do, as Claude read his example: pushes are one level only when no UI
    comes between them and none between their pops. A run of pushes is taken as one level as it
    opens; when its pops split it, the colours are corrected in the same run and the font on the
    view's next run, in the next frame: "that sounds fine".
  - A box's level ends at the first UI drawn outside its rectangle, the rule of today: "todays
    rule is fine".
  - A level that paints nothing steps all the same (`rule(parent, 0)`): "that's fine". "margins
    apply to text as well."
  - Performance as proposed (a fixed array of levels reused every frame, the current level read
    directly by each shape, a property resolved where something first needs it): "Performance
    sounds good. Lets do the design."
- **Where each property steps is a flag, for experiments** (2026-12-09). "I think this is gonna
  need some experimentation. I need to write code against the library, build some uis and see
  how it feels. I think the thing to do is gate the level cuts behind a constant in code." His
  sketch:

      @save(to_code=True)
      class StyleFlags:
          font = ["style"]
          outline = ["background", "clip"]
          margin = ALL
          not_a_relative_attrib = "allow this, adding new attributes should be easy"

          # not specified default to all

  Agreed ("that sounds good"): the levels stay one rule and the flags only say, per property,
  at which of them it steps; elsewhere it passes the parent's value on. A level has the kinds
  of what opened it (`view`, `style`, `id`, `group`, `clip`, `background` for a box, `window`,
  `widget` for a push ImGui makes inside a widget) and a property steps where one of them is in
  its list. A property not named steps at `ALL`, `[]` at none, and a name no property reads is
  allowed. `StyleFlags` and `ALL` go in `relative_style.py`. Not built: folded into the design
  first.
- **Nothing in the relative style system is frozen** (2026-12-09). Asked to keep today's look as
  the flags' starting values: "don't worry about today's look. everything we are doing and have
  done up to this point is prototyping. nothing is frozen." What is built (seating, containment,
  the margin kinds, the font number) may be removed or reshaped where the new design is simpler.
- **His answers on the level design, version 3** (2026-12-09; `DESIGN (3).md` in Hub Files):
  - `ALL` is a tuple: "tuple is fine, actually preferable".
  - `to_code` stays as it is: "don't change to_code. I brought it up to align us on the design
    and principals of the framework. I'm aware of the edge cases. to_code is meant as an
    alternative to editing code in a text editor. It's inherently unsafe and meant to be."
    Writing into site-packages from a wheel "is intended behavior for now"; "to_code will
    eventually be smart enough to open pr's against meltygui on github but not yet."
  - `margin = ALL` under the lab's compounding rule: "that's fine I want to see what it looks
    like".
  - Radius and outline after a split: "as long as they're up to date on the next frame that's
    fine."
  - Adding and removing list entries in `draw_any`: "draw_any rust is a wip it doesn't have add
    delete yet. ignore that, out of scope for this change."
  - How the style system sees a `StyleFlags` edit (2026-12-09): "for now tuples are fine, direct
    comparison of object ids is fine as well ... what's not fine is a deep recursive loop over
    large objects for comparison purposes". So every flag value is a tuple and a frame compares
    the attributes with `is`; a tuple's entries are read only in `draw_any`, so flags are edited
    in the source. Long term "I want this pattern to work seamlessly": `@save(to_code=True)
    class Flags: some_options = [1,2,3]`, a list edited in place or in the source and seen by
    what reads it. Filed as bug e2f5981de65d.
  - The design's recommendations taken (2026-12-09, "16,17,18,20,21 those are fine"; `DESIGN (4).md`):
    - Q16: a second box directly inside the first opens a level of its own; one box per run.
    - Q17: a style block counts as `style` only for the properties it gives, so a block that only
      sets a colour does not step the font.
    - Q18: one stderr line per name, once, for a tuple attribute no property reads, a kind no
      level has, and a property whose value is not a tuple. Other attributes stay quiet.
    - Q20: a margin rule's `kind` is the level's kinds as a frozenset (`'background' in kind`),
      replacing `'view'`, `'box'`, `'rect'` and `'line'`.
    - Q21: text a view draws at coordinates in its own level is not moved by the view's margin,
      which reaches its items through the cursor.
  - `draw_any` knows nothing of the styling system (2026-12-09): "draw any should have no
    knowledge of the styling system." Asked while weighing Q12 (the dict view's pushes); Q12 is
    still open.
  - Views do not anticipate the styling system (2026-12-09): "it's not the job of the views to
    anticipate what the styling system might do. Views are simple and they draw how they want
    to draw using imgui. Its the styling systems job to change the look and feel while breaking
    as little as possible." This supersedes rows "asked ahead of the call" (`value_view.row(1)`,
    `dict_view.pitch(1)`, `style_font_inside`) in the 2026-12-07 font entry; the designer is
    working out row heights without them.
  - A child the styling system draws larger than its box (2026-12-09): the styling system grows
    the child and pushes the later rows down, the way margins push siblings down: "this is how
    it needs to work". Not the font shrunk to fit the box ("no"), and not the child sizing
    itself with its size handed back to the caller on the next frame ("no definitely not").
  - The rule is firm, and a scrolled dict view stays wrong under it (2026-12-09): "The rule
    against communicating backwards with the style system is hard for now because I don't
    trust agents not to see draw_any break the rule and start breaking it themselves. We will
    keep the bug and the firm rule until the patterns are more entrenched." A view neither asks
    the styling system ahead nor reads back what it did, not even to fix the dict view, which
    picks its rows by the position it wrote them at while the styling system pushes them down
    (bug 270a0dba0a7d, left open on purpose).
  - His answers on the level design, version 5 (2026-12-09; `DESIGN (5).md` in Hub Files):
    - A view sees the same world styled as unstyled: "no feedback loops. the view should
      receive the same input styled as unstyled. The world looks the same from the views
      perspective." Said of v5's dict view, which kept its own measurement per depth and asked
      for a run on the next frame when it changed; that is out, and so is a body told a height
      grown by the styling system.
      It covers what a view measures, not only its arguments: `calc_text_size`,
      `get_text_line_height` and ImGui's own measuring in its widgets answer the same styled as
      unstyled, so the styling system draws text at the styled font and moves what follows
      ("Nope you understood correctly. let's update the design.").
    - How much a styled view grows: v5 grew it by the difference of one line height at a view
      call. "The style system always granular hight changes, way more granular than 1 line
      hight." A child that does not fit: "if it clips it clips that's fine will deal with it
      later."
    - A smaller font: "no. Absolutely not. if style system says draw the font smaller it draws
      smaller." (v5 proposed that a view at a smaller font keep its box.)
    - The scrolled dict view: "leave the bug" (270a0dba0a7d).
    - `style_font_inside` is removed with every view that predicts a child's font
      (`value_view.row(1)`, `dict_view.pitch(1)` and the others): "agreed".
    - A test that fails when a common view talks to the styling system: "don't do that."
  - Margins out of layout (2026-12-09, Q27 of `DESIGN (6).md`): today's flow margin (`ItemSize`,
    `SameLine`) and a view's own margin (`margin_enter`, `lay`) move the cursor and shrink the
    room a body reads back. "we should change this if we can without impacting performance."
  - The design's recommendations on Q28 to Q30 taken (2026-12-09, "28-30 sound good"):
    - Q28: a style edit restyles the captured output without running any view body, as a
      second step once the reflow works; until then every view runs once with the same input.
    - Q29: the reflow moves things sideways only along ImGui lines and in views whose width
      wraps; what is placed at coordinates never moves sideways, and text wider than its clip
      is cut.
    - Q30: shapes ImGui sizes from the font that are not text (a checkbox's square, a radio's
      circle, arrows, the scrollbar) keep their unstyled size for now.
  - Design version 7 approved (2026-12-09, `DESIGN (7).md` in Hub Files): "Yup sounds good.
    approved on all points. Launch a new opus subagent to implement the design."
    - Q12: the dict view pushes `push_id`, `push_clip_rect` and its box per open nested dict as
      plain ImGui, at one pitch, with nothing kept or woken.
    - Q27a: margins leave ImGui's layout for the reflow, if its benchmark cases (`margin_flow`,
      `margin_flat`) come out within noise or better; otherwise they stay in layout.
    - Q27b: fill-width items shrink by the margins, right-aligned items stay at the right edge,
      wrapped text wraps again at the inset edge, and what is placed at coordinates stays.
    - Q27c: an ImGui-scrolled window that cannot reach its last stretch stays with bug
      270a0dba0a7d.
    - Q27d: a popup, menu or tooltip is drawn grown by the reflow, and a click on the grown part
      reaches it.
    - Q27e: a click on a moved item finds it through the same `unmap`.
  - A background wraps its contents (2026-12-09, on the first build's screenshots): "I notice the
    backgrounds don't wrap their contents properly. That should be solvable." Seen there: a nested
    dict's box kept its written height while margins pushed its rows below it, and a button's
    frame was inset by its margin while its label spilled past it.
  - The first build of version 7 is set aside (2026-12-10): after testing it, "too many bugs for
    me to write down quickly". "Put the agents changes on a branch and get me back to a stable
    commit." Its commits (meltygui 51eb2f68 and 19f770ae, meltygui-imgui 96b2124 and 5681bf5)
    are kept on the branch `style-levels-v7` in both repositories and undone on the working
    branches: the code is as it was before it. The design's answers above still stand.
