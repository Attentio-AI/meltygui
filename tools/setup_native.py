"""Finish tools/setup in the checkout's interpreter."""
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import sysconfig
from importlib.metadata import Distribution
from pathlib import Path

ROOT = Path.cwd()
CACHE = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) / 'meltygui/native'
SUFFIX = sysconfig.get_config_var('EXT_SUFFIX')


def copy(source, destination):
    temporary = destination.with_suffix('.building')
    shutil.copyfile(source, temporary)
    temporary.replace(destination)


def install(crate, destination, compiler):
    folder = Path('native') / crate
    script = Path('tools/build_native.py')
    key = hashlib.sha256(compiler)
    flags = {k: v for k, v in os.environ.items() if k.startswith(('RUST', 'PYO3_', 'CARGO_PROFILE_'))}
    key.update(str((destination, sys.version, sorted(flags.items()))).encode())
    inputs = [script, folder / 'Cargo.toml', folder / 'Cargo.lock', *folder.glob('build.rs')]
    for path in inputs + sorted((folder / 'src').rglob('*.rs')):
        key.update(str(path).encode() + b'\0' + path.read_bytes())
    artifact = CACHE / key.hexdigest() / destination.name
    if artifact.exists():
        print(f'Cached {destination}')
        if not destination.exists() or destination.read_bytes() != artifact.read_bytes():
            copy(artifact, destination)
    else:
        args = ['--locked'] if crate == 'source' else []
        subprocess.run([sys.executable, script, crate, '--jobs', '2', *args], check=True, close_fds=False)
        artifact.parent.mkdir(exist_ok=True)
        copy(destination, artifact)


def link_imgui():
    binding = ROOT.parent / 'meltygui-imgui'
    for module in ('core', 'internal'):
        if not (binding / 'meltygui_imgui' / (module + SUFFIX)).exists():
            sys.exit(f'Build {binding.name} for {SUFFIX} first (docs/DEVELOPMENT.md).')
    # Hub finds editable siblings through PEP 610. Reuse the in-place build's metadata.
    site = Path(sysconfig.get_path('purelib'))
    metadata = binding / 'meltygui_imgui.egg-info'
    if not (metadata / 'PKG-INFO').is_file():
        sys.exit('Run setup.py egg_info in meltygui-imgui (docs/DEVELOPMENT.md).')
    version = Distribution.at(metadata).version
    info = site / f'meltygui_imgui-{version}.dist-info'
    installer = info / 'INSTALLER'
    if not info.exists() or (installer.is_file() and installer.read_text() == 'tools/setup\n'):
        info.mkdir(exist_ok=True)
        installer.write_text('tools/setup\n')
        (info / 'WHEEL').write_text('Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        (site / 'meltygui_imgui.pth').write_text(f'{binding}\n')
        copy(metadata / 'PKG-INFO', info / 'METADATA')
        url = {'url': binding.as_uri(), 'dir_info': {'editable': True}}
        (info / 'direct_url.json').write_text(json.dumps(url))
        files = ['meltygui_imgui.pth', *(f'{info.name}/{name}' for name in
                  ('METADATA', 'direct_url.json', 'INSTALLER', 'WHEEL', 'RECORD'))]
        (info / 'RECORD').write_text(''.join(f'{name},,\n' for name in files))


def main():
    link_imgui()
    os.environ['PATH'] += os.pathsep + str(Path.home() / '.cargo/bin')
    os.environ.pop('CARGO_TARGET_DIR', None)
    if toolchain := os.getenv('MELTY_RUST_TOOLCHAIN'):
        os.environ['RUSTUP_TOOLCHAIN'] = toolchain
    compiler = subprocess.check_output(['rustc', '-vV'])
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / 'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        install('source', Path('meltygui/model/_source_native.abi3.so'), compiler)
        Path('meltygui/model/_source_native' + SUFFIX).unlink(missing_ok=True)
        install('gui_prototype', Path('meltygui/core/rendering/_gui_native' + SUFFIX), compiler)


if __name__ == '__main__':
    main()
