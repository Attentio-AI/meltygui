"""Build hook: both Rust extensions are part of the package.

`Source` (native/source, `tools/build_source.py`) is built for every wheel and
for `uv pip install -e .`, against Python's stable ABI, as
meltygui/model/_source_native.*.

The `@gui` host (native/gui_prototype, `tools/build_gui_prototype.py`) is built
for a regular wheel only, as meltygui/core/rendering/_gui_native<EXT_SUFFIX>.
It targets one CPython version, so that wheel is tagged for this interpreter
(`cp312-cp312-<platform>`). An editable install skips it to stay fast: a
checkout builds it with the script once and after native edits.

Both scripts need cargo on PATH or in ~/.cargo/bin.
"""
import subprocess
import sys
import sysconfig
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface
from packaging.tags import sys_tags


class SourceBuild(BuildHookInterface):
    def initialize(self, version, build_data):
        tools = Path(self.root) / 'tools'
        subprocess.run([sys.executable, str(tools / 'build_source.py')], check=True, close_fds=False)
        build_data['pure_python'] = False
        # The built libraries are ignored by git: name them so the wheel takes them.
        build_data['artifacts'].append('meltygui/model/_source_native*')
        if version == 'editable':
            return
        subprocess.run([sys.executable, str(tools / 'build_gui_prototype.py')], check=True, close_fds=False)
        build_data['artifacts'].append('meltygui/core/rendering/_gui_native' + sysconfig.get_config_var('EXT_SUFFIX'))
        build_data['tag'] = str(next(sys_tags()))
