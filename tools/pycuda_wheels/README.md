# Local GL-enabled PyCUDA build

This isolated recipe builds `pycuda` under its original import name.
MeltyGUI uses the separate [namespaced distribution](../../docs/SUPPORT_WHEELS.md).
Keep this experiment in its own environment. Do not install competing
distributions into the same namespace.

## Build

From the meltygui checkout:

```sh
uv run --no-project --python 3.12 tools/pycuda_wheels/build.py \
  --cuda-root /usr/local/cuda-12.1 --output dist/pycuda-gl
```

Build from the pinned sources with CUDA and GL development headers,
a compatible host compiler and a CUDA toolkit. The repaired Linux wheel
bundles cuRAND. Keep the NVIDIA notices with it. The driver and runtime
kernel compiler remain system dependencies.

In a fresh environment install the repaired wheel with NumPy and
PyOpenGL. Run `tools/pycuda_wheels/verify.py` with that interpreter for
kernel and CUDA-to-OpenGL round-trip checks. Repeat in another fresh
environment with the source archive and `--no-binary pycuda` to exercise
the build fallback.
