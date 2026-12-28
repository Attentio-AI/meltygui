# HDR and color

Use the full Rec. 2020 HDR picker by default. A saved color must survive
a trip from the model through a picker and back, including negative
channels and values above white.

| Boundary | Representation |
| --- | --- |
| Python app, tint and draw-list arguments | Extended sRGB float tuples `(r, g, b)` or `(r, g, b, a)`. A neutral 1 is SDR white. |
| Picker gamut and relative background rules | Rec. 2020. Rules use extended channels with an sRGB transfer curve. |
| Compositing, shader effects and texture samples | Linear light. Effects return premultiplied RGBA. |
| Display | Determined by backend, negotiated color description and hardware limits |

Pass floats directly. Let [the binding and color helpers](../meltygui/hdr_color.py)
pack the values. Keep the original precision and gamut until an output
boundary requires conversion. Preserve source image color profiles and
transfer curves. A clipped preview must leave the saved value intact.

## Picker

`draw_color(value)` opens a picker from a chip. `draw_color_picker(value)`
draws the field itself. Omit `selector=` for the default square and HDR
band. `headroom=` controls the range above white, normally 32 times white.
`hardware_max=` and `sdr_white_max=` describe the display in nits.
Nits are display information. The tuple stores color relative to white.

A negative Rec. 2020 component puts the marker at the visible edge.
Grabbing that marker keeps the original hue and signed offset. Move
back to the press point to recover the original. Press elsewhere in
the field to pick an absolute color.

`SRGB_PLUS` shows the smaller square with the wider gamut beside it.
`SRGB` restricts the field. `PERCEPTUAL` uses Oklch. The experimental
`DYNAMIC_PERCEPTUAL` field uses JzCzhz and depends on display brightness.
See the [album color](../examples/theme.py) and the
[picker](../meltygui/view/common/color_picker_view.py).

## Presentation and verification

- On native Wayland, [color negotiation](../meltygui/core/graphics/wayland_color.py)
  and the [scene target](../meltygui/core/graphics/scene_target.py) determine
  whether the surface can use extended linear float buffers, BT.2020 PQ
  or sRGB. `Toggles.HDR.output` defaults to `"auto"`. The float path
  depends on compositor support and compatible driver formats.
- Reference white, brightness scaling and the panel's peak are separate.
  The local patched Hyprland setup supplies information that another
  compositor may lack. The PQ fallback reference is
  `Toggles.HDR.pq_reference_nits`. Verify the actual output mode before
  trusting nits. Vertex packing has a finite `Toggles.HDR.vertex_range`
  even when the texture field can show a wider range.
- The desktop OpenGL picker and the plain ImGui [iOS Metal host](../meltygui/platforms/ios/README.md)
  have different presentation paths. SDR output cannot establish HDR
  display correctness.
- Check round trips, gradients across white, corners of the gamut, a tint,
  a texture and the same value after saving. Separate numeric checks,
  render readback and physical display observations. See
  [color tests](../tests/test_hdr_color.py) and
  [picker tests](../tests/test_color_picker_view.py).
