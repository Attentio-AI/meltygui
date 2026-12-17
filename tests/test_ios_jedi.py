"""Completions, signatures and navigation inside embedded CPython."""
import builtins
import importlib
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

from meltygui.code import completion
from meltygui.code import source_context


@pytest.fixture
def device_analysis(tmp_path, monkeypatch):
    monkeypatch.setattr(completion, 'sys', SimpleNamespace(platform='ios', path=sys.path, modules=sys.modules))
    monkeypatch.setattr(completion, '_jedi_pools', {})
    monkeypatch.setattr(completion, '_jedi_projects', {})
    monkeypatch.setattr(completion, '_completion_ns_cache', None)
    project = SimpleNamespace(key=(str(tmp_path),), root=str(tmp_path), source_paths=(str(tmp_path),),
                              environment='/desktop-only/.venv')
    monkeypatch.setattr(source_context, 'analysis_project', lambda **kwargs: project)
    original_import = builtins.__import__

    def no_process_import(name, *args, **kwargs):
        if name == 'multiprocessing' or name.startswith('multiprocessing.') or name == 'concurrent.futures.process':
            raise AssertionError(f'iOS attempted process import: {name}')
        return original_import(name, *args, **kwargs)

    def no_external_python(*args, **kwargs):
        raise AssertionError('Jedi attempted to start an external interpreter')

    monkeypatch.setattr(builtins, '__import__', no_process_import)
    monkeypatch.setattr(subprocess, 'Popen', no_external_python)
    yield tmp_path
    pools = list(completion._jedi_pools.values())
    completion.shutdown_jedi_pool()
    for pool in pools:
        pool.shutdown(wait=True, cancel_futures=True)


def test_device_executor_uses_one_worker_in_current_process(device_analysis):
    caller = threading.get_ident()
    pool = completion._get_jedi_pool('ac')
    assert pool is completion._get_jedi_pool('index')
    pid, worker = pool.submit(lambda: (os.getpid(), threading.get_ident())).result(timeout=5)
    assert pid == os.getpid() and worker != caller
    with pytest.raises(RuntimeError, match='embedded interpreter'):
        completion._get_jedi_mp_ctx()


def test_analysis_lookup_does_not_hide_app_modules_from_other_threads(device_analysis, monkeypatch):
    from jedi.inference.compiled.subprocess import functions
    root = device_analysis
    runtime = root / 'runtime'
    runtime.mkdir()
    (runtime / 'runtime_sidecar.py').write_text('value = 42\n')
    (root / 'analysis_helper.py').write_text('value = 7\n')
    monkeypatch.syspath_prepend(str(runtime))
    script = completion._jedi_script(root / 'main.py', '')
    processor = script._inference_state.compiled_subprocess
    entered, release = threading.Event(), threading.Event()
    original = functions._find_module

    def paused_lookup(**kwargs):
        entered.set()
        assert release.wait(5)
        return original(**kwargs)

    monkeypatch.setattr(functions, '_find_module', paused_lookup)
    future = completion._get_jedi_pool().submit(processor.get_module_info,
        string='analysis_helper', sys_path=[str(root)])
    try:
        assert entered.wait(5)
        assert importlib.import_module('runtime_sidecar').value == 42
    finally:
        release.set()
        found, package = future.result(timeout=5)
        sys.modules.pop('runtime_sidecar', None)
    assert str(found.path) == str(root / 'analysis_helper.py') and not package


def test_compiled_inspection_uses_runtime_imports_without_replacing_sys_path(device_analysis, monkeypatch):
    from jedi.inference.compiled import access
    root = device_analysis
    runtime = root / 'runtime'
    runtime.mkdir()
    (runtime / 'runtime_compiled_probe.py').write_text('value = 42\n')
    monkeypatch.syspath_prepend(str(runtime))
    path = sys.path
    seen = []
    monkeypatch.setattr(access, 'create_access_path', lambda state, module: seen.append((module.value, sys.path is path)))
    script = completion._jedi_script(root / 'main.py', '')
    try:
        script._inference_state.compiled_subprocess.load_module(
            dotted_name='runtime_compiled_probe', sys_path=[str(root)])
    finally:
        sys.modules.pop('runtime_compiled_probe', None)
    assert seen == [(42, True)]


def test_embedded_lookup_preserves_builtins_namespaces_and_package_paths(device_analysis):
    root = device_analysis
    namespace = root / 'analysis_namespace'
    namespace.mkdir()
    (namespace / 'helper.py').write_text('value = 42\n')
    script = completion._jedi_script(root / 'main.py', '')
    process = script._inference_state.compiled_subprocess
    paths = sys.path
    assert process.get_module_info(string='sys', sys_path=[]) == (None, False)
    assert process.get_module_info(string='absent_module_probe', sys_path=[]) == (None, None)
    found, package = process.get_module_info(string='analysis_namespace', sys_path=[str(root)])
    assert package and found.name == 'analysis_namespace' and list(found.paths) == [str(namespace)]
    found, package = process.get_module_info(string='helper', path=[str(namespace)],
        full_name='analysis_namespace.helper', is_global_search=False, sys_path=[])
    assert not package and str(found.path) == str(namespace / 'helper.py')
    assert sys.path is paths


def test_completion_and_signature_help_resolve_local_project_without_external_python(device_analysis):
    root = device_analysis
    (root / 'helper.py').write_text('class Widget:\n    def greet(self, who: str) -> str:\n        return who\n')
    path = str(root / 'main.py')
    code = 'from helper import Widget\nWidget().'
    future = completion._submit_interactive(completion._jedi_complete_worker, code, 2, len('Widget().'), path)
    assert ('greet', 'function') in future.result(timeout=10)
    code = 'from helper import Widget\nWidget().greet('
    signatures = completion._submit_interactive(completion._jedi_signatures_worker, code, 2,
                                                len('Widget().greet('), path).result(timeout=10)
    assert signatures and signatures[0][0] == 'greet'
    assert any('who' in parameter for parameter in signatures[0][1])


def test_goto_uses_in_memory_source_and_bundled_environment(device_analysis):
    root = device_analysis
    helper = root / 'helper.py'
    helper.write_text('def useful(value):\n    return value\n')
    code = 'from helper import useful\nanswer = useful(42)\n'
    main = root / 'main.py'
    main.write_text('old = 0\n')

    def lookup():
        script = completion._jedi_script(main, code)
        definitions = script.goto(2, 12, follow_imports=True)
        return [(item.module_path, item.line, item.name) for item in definitions]

    assert completion._get_jedi_pool().submit(lookup).result(timeout=10) == [(helper, 1, 'useful')]


def test_device_namespace_uses_native_imgui_and_window_facade(device_analysis, monkeypatch):
    requested = []
    import importlib
    original = importlib.import_module

    def record(name):
        requested.append(name)
        if name == 'glfw':
            raise AssertionError('desktop GLFW is not an iOS completion dependency')
        return original(name)

    monkeypatch.setattr(importlib, 'import_module', record)
    monkeypatch.setattr(completion, '_COMPLETION_MODULES', {'imgui': 'imgui', 'glfw': 'glfw'})
    namespace = completion._completion_namespace()
    assert namespace['imgui'] is sys.modules['meltygui_imgui']
    assert namespace['glfw'] is sys.modules['meltygui.core.windowing.window_api']
    assert 'glfw' not in requested
    code = 'value = "hello"\nvalue.'
    completed = completion._submit_interactive(completion._jedi_complete_worker, code, 2, 6).result(timeout=10)
    assert ('upper', 'function') in completed


def test_cancelling_queued_completion_preserves_other_jobs_and_shutdown(device_analysis):
    entered, release = threading.Event(), threading.Event()

    def slow():
        entered.set()
        release.wait(timeout=5)
        return 1

    first = completion._submit_interactive(slow)
    assert entered.wait(timeout=5)
    queued = completion._submit_interactive(lambda: 2)
    assert queued.cancel()
    release.set()
    assert first.result(timeout=5) == 1
    assert queued.cancelled()
    completion.shutdown_jedi_pool()
    assert completion._submit_interactive(lambda: 3).result(timeout=5) == 3


def test_importing_completion_does_not_import_process_executor():
    script = '''
import builtins
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name == 'multiprocessing' or name.startswith('multiprocessing.') or name == 'concurrent.futures.process':
        raise AssertionError(name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
import meltygui.code.completion
'''
    subprocess.run([sys.executable, '-c', script], check=True, close_fds=False)
