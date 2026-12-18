# The iOS host

UIKit drives the application lifecycle and display link. Metal owns GPU
submission. This host runs plain ImGui `@glfw_window` roots.
The desktop `@gui` renderer requires OpenGL and both Rust extensions.
A macOS checkout wheel contains desktop binaries which device packaging
rejects. Keep this boundary in mind when preparing an app.

## Application inputs

The build tools are installed with MeltyGUI:

```sh
python -m meltygui.platforms.ios stage --help
python -m meltygui.platforms.ios generate --help
```

They read existing `[tool.melty.app]` metadata from the application's
`pyproject.toml`. A minimal application can use:

```toml
[tool.melty.app]
entry = "main.py"
bundle_id = "org.example.counter"
dependencies = ["meltygui"]
```

`entry` accepts a relative file or dotted module. `sources` defaults to
`["*.py"]`. Include package directories and declare fonts, images and
other assets in `resources`. Dependencies default to the project's
dependencies, or MeltyGUI for a script app. The project interpreter
(default `.venv/bin/python`, override `--project-python`) determines
runtime version and dependency markers.

## Prepare a device build

Use full Xcode, the iPhoneOS SDK and MetalToolchain. Device builds
require device-compatible wheels and signing. Device recipes target
ARM64. Packaging checks runtime headers and Mach-O platform metadata.
Use `--wheel-dir` for prebuilt dependencies, `--package-source` for
compatible source packages and `--lock` for a separate recipe catalog.
See [the recipes](dependencies.json) and [provisioning](provision.py).

From the application folder, with compatible packages and frameworks:

```sh
python -m meltygui.platforms.ios stage --application . --wheel-dir /device/wheels
DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer \
python -m meltygui.platforms.ios generate --application . \
  --python-framework /device/Python.framework --python-lib /device/lib \
  --embed-framework build/ios/dependencies/platform/frameworks/freetype.framework \
  --embed-framework build/ios/dependencies/platform/frameworks/spatialindex_c.framework \
  --team YOURTEAMID

DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer \
xcodebuild -project build/ios/MeltyIOS.xcodeproj -scheme Melty \
  -configuration Debug -destination 'generic/platform=iOS' build
```

For a generated project use `python -m meltygui.platforms.ios prepare --application .`.
The first preparation can download or compile the Python support package
and native dependencies. Caches under `$XDG_CACHE_HOME/meltygui/ios` are
keyed by runtime, SDK and recipe. `MELTY_IOS_BUILD_DIR` selects a build
location, normally `build/ios`. Check `host-build.json`, `MeltyIOS.xcodeproj`
and the staged `app-bundle/manifest.json`. A working device build needs
signing, pairing and Developer Mode.

The launcher reads the desktop icon or the configured icon in app
metadata. Supply HDR artwork as a tagged 16-bit Rec. 2020 PQ PNG.
The master keeps its HDR data. Home Screen copies are fitted for
Display P3. Preserve alpha and use linear light when resizing. A
declared icon that cannot be decoded should fail visibly. Icon changes
require a native rebuild. See [app_icon.py](app_icon.py).

## Runtime ownership

- The selected UIKit tab owns active input. Switching roots cancels
  previous touch, focus and keyboard state while preserving each
  root's view state. Use logical UIKit points, converting to Metal
  pixels at the boundary. Respect safe areas, keyboard animation and
  cutouts in both regular and fullscreen mode.
- Keep coalesced samples together. Use contact timestamps for flicks
  and presentation time for momentum. A new press stops momentum and
  can activate its target immediately. Keep positions fractional
  through clipping and replay. Allocate enclosing physical texels,
  account for fractional capture origins and avoid repainting the
  entire subtree for a scroll.
- App sources live in a writable copy under
  `Library/Application Support/meltygui/app-source`. Keep local saves
  and back up conflicting device changes under `app-source/backups`.
  The bundle and dependencies stay read-only. Bytecode caches are
  disposable and scoped by runtime.
- Source-only updates stage a separate generation. Preserve the last
  committed payload on failure. Changes to the host, dependencies,
  native extensions, signing inputs or icons require a rebuild.
  Preserve the app data container across updates.
- Idle rendering pauses. The FPS overlay uses completed presentations.
  Use `frame_diagnostics` in `HostSettings.plist` and compare changes in
  `displayed_frames` and `last_presentation_time`. Separate CPU work,
  GPU work and presentation. Inspect `ios-host.log` and `startup.log`
  for startup and first-frame timings.

## Verification and limits

Use the Mac simulator for UI checks and `python -m pytest tests/ios`
for the toolkit. On macOS, `MELTY_METAL_TEST=1` enables pixel checks.
An offscreen test cannot verify presentation cadence. Physical hardware
is needed for panel latency and sustained 120 Hz claims. Check keyboard
transitions, suspension, relaunch and source-update preservation.

Full text composition, accessibility, external writer coordination and
durable handling of queued text at suspension remain gaps. Neither
tensor drawing nor arbitrary live GLSL has a Metal implementation.
Report unsupported operations without copying tensors.
