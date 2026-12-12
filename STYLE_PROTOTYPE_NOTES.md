# Astra relative styles prototype

## Measurement

The baseline on the reserved Linux GL desktop was 103 passed and 112 strict xfails, including the 89 existing relative style cases. The requested benchmark measures CPU frame submission in milliseconds over 600 frames per variant. All captures and benchmarks used the reserved Linux OpenGL desktop on an NVIDIA RTX 4090.

| Stage | Tree | Full redraw | Parent redraw | Hot |
| --- | --- | ---: | ---: | ---: |
| Baseline | 5:4 | 2.831 | 0.771 | 0.341 |
| Baseline | 2:512 | 3.829 | 1.688 | 0.330 |
| After inside | 5:4 | 3.657 | 0.974 | 0.399 |
| After inside | 2:512 | 5.399 | 2.421 | 0.411 |
| After effects | 5:4 | 2.842 | 0.764 | 0.339 |
| After effects | 2:512 | 4.513 | 2.020 | 0.363 |
| Final with margin correction | 5:4 | 3.214 | 0.883 | 0.377 |
| Final with margin correction | 2:512 | 6.964 | 3.151 | 0.527 |

The untouched raw-drawing control for 2:512 also varied across these runs, from 0.335 to 0.419, 0.372 and 0.550 ms. The final standalone redraw mean was under 8 ms. Its p95 was 9.757 ms.

For a second comparison I rebuilt both starting revisions from archives of the two Astra repositories. In an alternating control/candidate/candidate/control sequence before the margin correction, the 2:512 means averaged 4.572 / 2.034 / 0.354 ms for the control and 4.511 / 2.033 / 0.365 ms for Astra. For 5:4 they averaged 3.304 / 0.898 / 0.372 and 2.915 / 0.802 / 0.354 ms. Each run retained the stock pixel and body-count checks.

To measure the final code against the original under the same load, two processes alternated complete benchmark frames, one of all four variants at a time, with the same random seed and CPU affinity (cores 8–11). Synchronization was outside the timed region and after GPU completion. Each process ran the stock benchmark against its own Python, binding and Rust sources. Both retained its layout, pixel and body-count assertions.

| Tree | Build | Raw | Full redraw | Parent redraw | Hot |
| --- | --- | ---: | ---: | ---: | ---: |
| 5:4 | Original | 0.430 | 5.176 | 1.434 | 0.625 |
| 5:4 | Final | 0.416 | 5.145 | 1.421 | 0.633 |
| 2:512 | Original | 0.488 | 5.852 | 2.658 | 0.487 |
| 2:512 | Final | 0.487 | 5.867 | 2.647 | 0.478 |

The paired 512-child full-redraw difference was +0.015 ms (+0.26%). Its median was 5.511 ms in both builds. On this run parent redraw changed by -0.011 ms and an unchanged frame by -0.009 ms. These are measurements of the path with no table or effect in force.

An empty Python function called 50,000 times per repeat took 16.6 ns before installing a table, 3,963.2 ns under a matching swap row and 18.7 ns after exit (best of seven). Its original code object was restored. A call to the same function from a second thread during that block ran the original body.

A real GL host delivered 210 synthetic presses to one unchanged view, after 30 warmup presses. Median time from handing input to the host to observing the press in the body was 0.199 ms for the rebuilt control and 0.224 ms for Astra. The respective p95 values were 0.363 and 0.347 ms. This interval ends before presentation.

## Selectors

Each retained declaration holds the progress of each selector, including rows that have yet to match anything. Consuming a call advances at most one prefix entry per row. The terminal selector is checked separately, so the same row can continue matching later descendants. When a call is swapped the replacement supplies its identity for advancing all prefixes.

The collection has a stable string identity for rows, including arbitrary hashable Python keys. Its leaf keys now also carry the original keys as data. This allows walking a keyed object without decoding a repr, or changing saved view identities. A tuple key supplied by another view is resolved as a path only when it leads to the value being declared.

## Swaps and replay

A retained node keeps its original declaration handle and state. A swap binds the replacement's parameter plan to the same native runtime. Its call has the caller's geometry and the replacement body sees its own declared parameters. Descendant matching consumes the replacement function. A named ordinary function gets an in-place trampoline for the duration of an active table, so old references and closure cells still work. Exiting the scope restores its original code. A cached view running by itself reinstalls the named functions for its table. Plain functions only become steps when the active table names them. A decorator's table starts inside its view. An omitted value is matched using saved state or the definition's literal default when available. A first-use factory value becomes available after construction.

The matcher lives in Python. It advances the prefix once per actual or recovered collection node. A plain dictionary starts fresh. A relative table preserves a row's progress when the returned dictionary contains its same key and original style object. A newly written row starts at the new scope. Terminal names have priority, then path length, then terminal class distance, then insertion order. Each property chooses its winner independently. An ordinary tuple key is a collection path only if traversing it reaches the supplied object by identity. An explicit name overrides the final key.

The C++ hook is at the opaque level branch of AddRectFilled. It uses the existing containment index, post-style colour and radii. Interior passes reuse the actual fill mesh, with local pixel coordinates in the UVs. Each reach pass emits a separate quad first. Marks retain their regular draw commands. The bridge reserves a GL texture name as a command identifier and keeps its Python object alive with the draw list.

Python builds a GLSL function per interior stage and one fragment program for their composition. Named values are function parameters backed by packed vec4 uniforms. The Rust cache owns the linked programs, uniform rows, draw order, premultiplied blending and a reusable half-float backdrop texture. A linked program that actually samples the backdrop copies the current accumulation buffer immediately before drawing. Blur samples its mip levels. A view tint with reach is emitted at the point its parent composites that view, using the parent's clip. Promoted and individually cached views keep using their textures.

When the existing margin pass moves or resizes nested boxes after drawing, it identifies each effect command by its captured fill level. It moves the interior mesh and the reach quad with that box and updates local pixel coordinates and the shader's size. Each moving fill remembers its containing fill's answers. On a host frame, the surface evaluates the moving rows in capture order. Changed uniforms request composition and a subsequent frame. A changed reach invalidates the owner because it changes geometry. A static frame requests nothing. Program reflection determines whether time or mouse is live. Each surface owns its program and failed-compilation cache until close. Replacing an unbounded series of distinct shader sources grows that cache. Sampling behind a separately rasterized surface sees only the pixels in that pass.

## Cases to harden

- The fixture installs a dummy decorated style in every test. A real app that starts with only a local block takes a different route through capture creation. Test both starts.
- The no-end swap accepts any RecursionError, including one raised before dispatching a replacement. Assert a replacement body ran and open a healthy view on the same surface afterwards.
- The font probes retain the last observation of every tag across frames. A stale tag can satisfy a presence assertion after its view disappears. Check the retained tree or pixels for removal.
- A path may match multiple ancestors of the same type. The cases check the selected leaves but cannot distinguish which matching ancestor supplied a relative value. A repeated path with different ancestor values would distinguish these interpretations.
- The state swap test reads the shared count but never writes the replacement-only shade. Give the two renderers different parameter order and exercise both unique and shared fields across a round trip.
- Check a closure called through an old reference, exceptions inside a plain replacement, and two independent surfaces. The plain-function cases currently use only module functions.
- The identity effect could silently fail compilation and fall back to the fill while still passing the whole-picture comparison. Pair it with a visibly different result from the same program or assert a successful link and an empty diagnostic. The malformed-shader case checks two idle frames after the first diagnostic. Re-record the same bad body on another fill to exercise diagnostic deduplication.
- The time case observes frame requests but never samples two different time values. The changing-uniform case checks pixels and body runs but cannot detect relinking or a redundant static replay. Check program counts and GPU replay counts separately.
- The 72-shape case checks coordinates and size. It accepts 72 separate programs or 72 backdrop copies. The rows-of-views case redraws a child with the same value and could pass on a stale texture. Change its uniform and check that its siblings retain theirs.
- The effect-list case distinguishes composition order but uses disjoint parameter names. Use two stages with the same parameter name and different types or values. This implementation scopes parameters to their individual GLSL functions.
- The direct-call and collection tests use only string names, builtin scalar values and default dimensions. Cover arbitrary hashable dict keys, separators in keys, ambiguous tuple identity versus tuple ancestry, values injected from saved state, and a swap to a callable instance. The retention test uses equal original and replacement widths. Here the declaration owns layout while the replacement supplies the body.
- Rebuilding an equivalent table that itself contains fresh nested styles is a separate idle case. A scratch probe reproduced a perpetual redraw that the flat-table test missed. Rows now snapshot the ordered contents of nested tables, including references back to an enclosing table.
- The ground reach case covers a single shared-pass child. Add a clipped child, an independent child redraw with a new reach, and an isolated raster. The behind/blur tests sample only the same view's fills, which leaves backdrop behavior across a cache boundary open.
- The look examples constrain a few pixel inequalities, not a blur kernel or a particular normal at an equidistant corner. This prototype uses a mipmap blur and symmetric distance differences. A zero gradient gives a zero normal.
- The busy-layout identity shader case covers authored radius, colour, a child tint and marks. Its layout has no margin that resizes a container after capture. On the deep stock collection the first implementation gave an effect mesh the placement of an image rather than the fill it belonged to. Even a shader returning its input colour disagreed on 1,872 RGBA components in a small reproduction. The same comparison now passes pixel for pixel within 0.006 per component.
- The nested-table idle case also needs a freshly allocated inner lambda that closes over a newly constructed style. The real-window probe originally reran its owner on all 24 driven frames, despite unchanged displayed data. The signature now compares a captured style by its properties and a nested function by its code, defaults, globals and captured values. Other mutable captured user objects use identity. In the final probe a setting switch and switch back each ran the owner once and updated the displayed replacement. Each of the three phases then ran zero owner bodies over 24 frames.
- The cases do not specify the precedence of Shaped versus an overlapping exact type, ties among multiple base classes on earlier path steps, multiple underlays, or the parent for repeated uniforms of different effects. Here equal-ranked terminals break by insertion order, reach passes run in list order, and a value inherits the nearest recorded value with the same body and parameter name. At the outermost fill it starts from its declaration.

## Verification and demos

All 74 inside cases, 52 effect cases and 89 existing relative-style cases passed. The only edits to the two specification files removed their now-passing marks. The final expanded run covered 242 cases including 15 existing collection, window and stub checks and 12 scratch probes. It promoted unraisable exceptions to errors. The binding's own 39 relative-style cases also passed. An earlier run emitted a native runtime teardown warning. The variant caches now clear on the owning surface's close. The final expanded run passed without that warning in 29.31 s. The slowest individual case took 2.63 s. Binding verification took 0.15 s.

The application API adds `meltygui.effect` and the `inside`, `view` and `effect` keywords of `meltygui.style`. The binding exposes `DrawCapture.effects` and `DrawCapture.effect_rect` to the retained host. Program, row, sizing and replay methods belong to the private Rust texture cache. `draw_any` and the collection view perform ordinary value routing. The collection's leaf key also carries its original keys.

Run `examples/gui_style_inside.py` for the original and swapped tiles, `examples/gui_style_glass.py` for a seven-level stock `draw_any` tree (add `--plain` for comparison), and `examples/gui_glass_workspace.py` for four movable Melty windows. Use both Astra folders on `PYTHONPATH` and the main checkout's Python environment. Each floating window samples its own local background. A single startup entry point loads each demo.

The screenshot session covered a list of dictionaries and dataclasses, an ordered mapping with a shape-matched RGB tuple, a deque of named tuples, a mapping proxy containing a SimpleNamespace, and tuple, integer and literal slash-containing keys. In the four-window demo moving and resizing the Input rack and collapsing its Preamps branch survived a process restart. I verified Linux OpenGL shared and individual raster targets. Cross-window desktop glass and Metal are outside this verification.

