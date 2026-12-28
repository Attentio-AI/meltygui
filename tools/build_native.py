"""Build both native extensions, or select source or gui_prototype and pass Cargo flags."""
import argparse
import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "source": ("model", "_source_native", ".pyd" if sys.platform == "win32" else ".abi3.so"),
    "gui_prototype": ("core/rendering", "_gui_native", sysconfig.get_config_var("EXT_SUFFIX")),
}


def build(crate, flags):
    directory, name, suffix = TARGETS[crate]
    project = ROOT / "native" / crate
    cargo = shutil.which("cargo") or shutil.which("cargo", path=str(Path.home() / ".cargo/bin"))
    if not cargo:
        raise SystemExit("Install Rust and Cargo to build MeltyGUI.")
    command = [cargo]
    if toolchain := os.getenv("MELTY_RUST_TOOLCHAIN"):
        command.append(f"+{toolchain}")
    command.extend(["build", "--release", "--manifest-path", str(project / "Cargo.toml")])
    if crate == "gui_prototype" and (project / "Cargo.lock").exists() and "--locked" not in flags:
        command.append("--locked")
    subprocess.run([*command, *flags], env={**os.environ, "PYO3_PYTHON": sys.executable},
                   check=True, close_fds=False)

    library = {"win32": f"{name}.dll", "darwin": f"lib{name}.dylib"}.get(sys.platform, f"lib{name}.so")
    destination = ROOT / "meltygui" / directory / (name + suffix)
    # Replace atomically so running apps keep their existing mappings.
    temporary = destination.with_suffix(".building")
    shutil.copy2(project / "target/release" / library, temporary)
    temporary.replace(destination)
    if crate == "source":
        # Python prefers interpreter-specific builds over the stable ABI.
        for stale in destination.parent.glob(name + "*"):
            if stale != destination:
                stale.unlink()
    print(f"Built {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["all", *TARGETS], nargs="?", default="all")
    parser.add_argument("flags", nargs=argparse.REMAINDER, help="additional cargo build arguments")
    args = parser.parse_args()
    targets = TARGETS if args.target == "all" else [args.target]
    for target in targets:
        build(target, args.flags)
