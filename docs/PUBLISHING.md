# Publishing MeltyGUI

The earlier 0.1.0 release dates to 18 September 2026. It predates the
desktop engine transition. For the current source use the
[checkout instructions](DEVELOPMENT.md#setup). Check the exact version
and artifacts when validating a release.

## Prepare

- Keep the commercial IDE out of the public repository and artifacts.
  Include the Apache 2.0 license and required third-party notices.
- Check the version and dependency ranges in [project metadata](../pyproject.toml).
  Use a new version for changed artifacts. ImGui and PyCUDA have
  [independent releases](SUPPORT_WHEELS.md).
- [The manual workflow](../.github/workflows/release.yml) builds a source
  archive and a wheel per supported CPython. Use `publish=false` first.
  Check the source revision, platform compatibility and clean installs
  outside the checkout. Validate CUDA changes on hardware.
- The optional `imgui_run_id` and `pycuda_run_id` identify successful
  support builds for verification. The workflow can stage wheels from
  those source revisions. Verify public availability of dependencies
  before publishing the core package.

For a local artifact check, start with a clean output directory. The
[collector](../tools/release.py) verifies package boundaries, version,
license and metadata. Its combined-package defaults refer to earlier
support versions. Use core-only verification here.

```sh
uv build --no-sources
python3 tools/release.py collect --core-only --require-license
uvx --from twine==7.0.0 twine check --strict dist/release/*.whl dist/release/*.tar.gz
```

## Release and check

Use the verified artifacts for the exact approved source revision.
If preparation artifacts expire, prepare again. Confirm the intended
version and revision with `expected_version` and `expected_sha`.
Check `SHA256.json` and the files selected for upload in `dist/release`.

The workflow uses the `pypi` environment, a trusted publisher for
`Attentio-AI/meltygui` and `release.yml`, the repository variable
`MELTYGUI_PUBLISH_ENABLED=true` and the manual publish input.
See [trusted publisher setup](https://docs.pypi.org/trusted-publishers/adding-a-publisher/).

After upload, use a new environment for each supported interpreter.
Install the exact version from the public index without local wheel
sources. Check `meltygui.__file__`, start an external app and verify
the optional tensor package on an NVIDIA system.
