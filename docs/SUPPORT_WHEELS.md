# Native dependencies

Use [pyproject.toml](../pyproject.toml) for version ranges and platform
markers. The app uses `from meltygui import imgui`.

| Distribution | Import | Release source |
| --- | --- | --- |
| `meltygui-imgui` | `meltygui_imgui` | [ImGui binding](https://github.com/Attentio-AI/meltygui-imgui) |
| `meltygui-pycuda` | `meltygui_pycuda` | [CUDA binding](https://github.com/Attentio-AI/meltygui-pycuda) |

Keep these namespaces independent from upstream `imgui` and `pycuda`.
The release tooling targets CPython 3.11–3.13 with manylinux wheels
and Windows x86-64 ImGui wheels. The tensor extra requests the CUDA
binding only on Linux. Check wheel tags for the actual environment.

## When no wheel matches

An installer may try a source build. Use verbose output to check which
artifact it selected or `--only-binary :all:` to require wheels. Source
builds need a C++ toolchain. PyCUDA also needs the toolkit with `nvcc`
on PATH or `CUDA_ROOT`. The driver stays external. Kernel compilation
needs a compatible host compiler even with a wheel installed. Preserve
the [CUDA tensor contract](TENSOR_RENDERING_REQUIREMENTS.md) on failure.

## Build

Run each repository's build and verification tools in that repository.

```sh
python3 tools/build.py                                    # meltygui-imgui
python3 tools/build.py --cuda-root /usr/local/cuda-12.1   # meltygui-pycuda
python3 tools/verify.py dist
```

Keep the source revision, pinned build image, artifact checksums,
upstream licenses and any required notices for bundled libraries
together. Check the source fallback and the installed namespace.
Run [the CUDA and OpenGL check](../tests/verify_cuda_gl.py) in an
environment with the installed MeltyGUI binding. It exercises a kernel
on each GPU and checks a buffer round trip on a compatible EGL device.

## Local release-candidate install

Pass the absolute path to the matching wheel as `WHEEL`. Create a fresh
environment outside the source tree. Add `--find-links` only for staged
support artifacts.

```sh
uv venv --python 3.12 /tmp/meltygui-check
uv pip install --python /tmp/meltygui-check/bin/python "$WHEEL"
/tmp/meltygui-check/bin/python -I -c 'import meltygui; print(meltygui.__file__)'
```

Verify both native libraries load, then run the README example from
outside the checkout. See [publishing](PUBLISHING.md).
