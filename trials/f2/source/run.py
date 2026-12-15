"""Run a variant of the F2 source control from a private copy: `@save(to_code=True)` and the tree write to the
file they are given, so the checkout's copy stays as written.

    .venv/bin/python trials/f2/source/run.py direct|helper [folder]
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

variant = sys.argv[1] if len(sys.argv) > 1 else 'direct'
folder = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tempfile.mkdtemp(prefix='f2-source-'))
folder.mkdir(parents=True, exist_ok=True)
copy = folder / f'control_{variant}.py'
if not copy.exists():
    shutil.copy(Path(__file__).parent / copy.name, copy)
print('running', copy, flush=True)
os.execv(sys.executable, [sys.executable, str(copy)])     # the copy is the app: its window opens as its top level returns
