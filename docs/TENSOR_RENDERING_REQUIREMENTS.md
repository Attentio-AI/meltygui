# Tensor rendering

**Raymarch a CUDA tensor in place on the GPU that owns it. Only the
image crosses.** The design target is 80 GB at 120 fps. A small demo
cannot establish that result.

## Implementation status

The migration to Essential’s `@gui` is in progress. The legacy
`@render_func` view `draw_voxels` and its automatic dispatch for volumes
have not been migrated. [`meltygui.rust`](../meltygui/rust.py) does not
export `draw_voxels`, and `draw_any` has no built-in voxel view.

The rendering code remains in [tensor_core.py](../meltygui/core/graphics/tensor_core.py).
`voxel_pass` draws a 3D OpenGL texture. `_cuda_render` runs the CUDA
raymarcher on the tensor’s GPU. Both are internal rendering paths.

Keep both renderers supported and test changes to shading, camera behavior,
transfer functions and labels on both.

## Choose by location

| Input | Path |
| --- | --- |
| CPU volume or a suitable GL texture | OpenGL 3D texture on the display GPU |
| CUDA tensor on the display GPU | CUDA in place, or compatible same-device GL interop without host staging |
| CUDA tensor on another GPU, or a strided view needing its own layout | CUDA on the source GPU, reading its pointer, shape, strides and dtype |
| Unsupported in-place path | Show a local error explaining why rendering failed. Leave the tensor where it is. |

For example, an H100 can hold the tensor while an RTX 4090 owns the
window. The H100 does the march. Match GPUs by **UUID** across processes.
Device indices depend on `CUDA_VISIBLE_DEVICES`.

Never move the volume to the host, a staging file or a different GPU,
including via peer copy. Never routinely create a second dense volume
with `contiguous()`, a dtype conversion or a repack on the original GPU.
Use [slice_volume_view](../meltygui/model/tensor_model.py) for a view.
`slice_volume` can materialize data.

Bound drawing allocations to the output image and the marcher's
auxiliaries, such as the LUT, shading parameters, coarse traversal data
and floor map. User-requested transforms such as averaging or sorting
can produce a result on the tensor's own GPU once per setting change.
Keep those operations out of the frame loop. A buffer shared from
another process is transformed in its owning interpreter.

## Across processes and GPUs

A project may use its own process, interpreter and PyTorch version.
Either run the kernel there or share the allocation through a CUDA driver
IPC handle and map it on the same device. The rendering process can use
`meltygui_pycuda` and buffer metadata without importing the project's
PyTorch. Keep the allocation alive through the last read. No shared GL
context between processes is required.

The **image** can use a CUDA-registered display buffer, peer transfer,
a pinned host buffer or another suitable route. Keep the host image path
working when CUDA cannot reach the GL display. Never fall back to
copying the tensor. Unmap on failure and unregister CUDA before deleting
a GL buffer.

## Review a change

Trace the volume and image separately. Check allocation sizes, device
identity, failure behavior and steady frame cost. Include strided inputs
and distinct source and display GPUs. State which hardware, volumes and
transport routes actually ran.

| Responsibility | Implementation |
| --- | --- |
| GL pass and CUDA march | [tensor_core.py](../meltygui/core/graphics/tensor_core.py), [cuda_march_core.py](../meltygui/core/graphics/cuda_march_core.py) |
| Context leases and interop | [cuda_context_core.py](../meltygui/core/graphics/cuda_context_core.py), [cuda_interop_core.py](../meltygui/core/graphics/cuda_interop_core.py) |
| Versioned textures and final image | [cuda_texture_model.py](../meltygui/model/cuda_texture_model.py), [texture_model.py](../meltygui/model/texture_model.py) |
| Focused checks | [slices](../tests/test_tensor_model.py), [march](../tests/test_cuda_march.py), [GL](../tests/test_voxel_roll_gl.py), [image interop](../tests/test_cuda_image_interop.py) |
