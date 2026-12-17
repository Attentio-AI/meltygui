"""Build the Rust `@gui` host (native/gui_prototype) for this Python interpreter.

    .venv/bin/python tools/build_gui_prototype.py   # extra arguments go to cargo, e.g. --offline

The library lands as meltygui/core/rendering/_gui_native<EXT_SUFFIX>. A regular
wheel build runs this (hatch_build.py); an editable install does not. Needs
cargo (on PATH or in ~/.cargo/bin); `MELTY_RUST_TOOLCHAIN` picks an installed
rustup toolchain.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import sysconfig


def main():
    root = Path(__file__).resolve().parents[1]
    cargo = shutil.which('cargo') or shutil.which('cargo', path=str(Path.home() / '.cargo/bin'))
    if cargo is None:
        raise SystemExit('Install Rust/cargo before building the gui prototype.')
    toolchain = os.environ.get('MELTY_RUST_TOOLCHAIN')
    command = [cargo, *([f'+{toolchain}'] if toolchain else []), 'build', '--release',
               '--manifest-path', str(root / 'native/gui_prototype/Cargo.toml'), '--locked', *sys.argv[1:]]
    if not (root / 'native/gui_prototype/Cargo.lock').exists():
        command.remove('--locked')
    subprocess.run(command, check=True, close_fds=False,
                   env={**os.environ, 'PYO3_PYTHON': sys.executable})
    library = ('_gui_native.dll' if sys.platform == 'win32' else
               'lib_gui_native.dylib' if sys.platform == 'darwin' else 'lib_gui_native.so')
    source = root / 'native/gui_prototype/target/release' / library
    destination = root / 'meltygui/core/rendering' / ('_gui_native' + sysconfig.get_config_var('EXT_SUFFIX'))
    # Atomic replacement keeps another process's loaded mapping intact.
    temporary = destination.with_suffix('.building')
    shutil.copy2(source, temporary)
    temporary.replace(destination)
    print(f'Built {destination}')


if __name__ == '__main__':
    main()
