"""The repository's test context (tests/conftest.py) and its hidden window host (tests/editor_host.py)."""
import importlib.util
import os
import sys

TESTS = os.path.join(os.path.dirname(__file__), '..', '..', 'tests')
sys.path.insert(0, os.path.abspath(TESTS))
_spec = importlib.util.spec_from_file_location('melty_tests_conftest', os.path.join(TESTS, 'conftest.py'))
_shared = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_shared)
globals().update({name: value for name, value in vars(_shared).items() if not name.startswith('__')})
