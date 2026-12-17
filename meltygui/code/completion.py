"""Jedi completion and signature help for the editor, off the render thread.

    future = submit_member_completion(text, line0, column, address)   # [(name, type), ...]
    future = submit_signature_help(text, line0, column, address)      # [(callee, [param, ...]), ...]

`address` (anything with `path`, `start`, `end`; `start` None: `text` is the whole file) gives jedi the
whole file around a span; without it the span is read alone against live modules (`_COMPLETION_MODULES`).
Desktop jobs run in one forkserver worker process; iOS runs them on one thread in the embedded
interpreter (`code/embedded_jedi.py`). `warm_interactive_jedi` starts the worker, `shutdown_jedi_pool`
ends it. Levers: `_COMPLETION_MODULES`, the pool sizes in `_get_jedi_pool`.
"""
import sys
import threading
from concurrent.futures import Executor
from concurrent.futures import Future

from meltygui.code.locate import current

# ── Jedi workers ──────────────────────────────────────────────
# Desktop analysis runs in child processes to avoid the render thread's GIL.
# iOS uses one thread in the embedded interpreter: processes are unavailable,
# and concurrent Jedi jobs must not race its shared parser/inference caches.

# Two pools, same forkserver context. "index" (4 workers) runs the heavy
# symbol-index and usage jobs; "ac" (1 worker) is reserved for INTERACTIVE jobs
# (member completion, signature help). Interactive jobs have their own pool for
# two reasons: a multi-second index job is never run ahead of the popup; and
# every interactive job lands on the SAME worker process, so parso's per-process
# parse cache stays warm for the file being edited (~10-30ms per completion vs
# ~1s re-parsing cold on whichever index worker happened to be idle).
_jedi_pools: dict[str, Executor] = {}
_jedi_pool_lock = threading.Lock()
_jedi_mp_ctx = None


def _get_jedi_mp_ctx():
    """The multiprocessing context the jedi pool forks workers from — `forkserver`,
    NOT the default `fork`.

    With `fork`, ProcessPoolExecutor forks its 4 workers straight from THIS process.
    The pool is built lazily (first autocomplete) and rebuilt on every restart-in-place
    — both AFTER the ~4.6 GB Mistral model is resident — so each worker COW-inherits the
    whole model-laden address space: 4 × 4.6 GB ≈ 18 GB of RSS the jedi workers never
    touch (and which slowly faults to real RAM as refcounts dirty the shared pages).
    That is the per-restart "memory overhead": almost entirely phantom model pages.

    `forkserver` re-execs a clean, minimal server process (no model — verified ~0.4 GB,
    torch but no CUDA context) and forks workers from THAT. The server is clean no matter
    when the pool is built, so restarts don't reintroduce the model. We preload this
    module so the server imports the worker fns' dependencies once and the 4 workers
    COW-share that ~0.4 GB base instead of each re-importing it. Built once and cached:
    the server persists across restarts, so rebuilt pools fork from the same clean base."""
    global _jedi_mp_ctx
    if sys.platform == 'ios':
        raise RuntimeError('iOS Jedi analysis uses the embedded interpreter, not multiprocessing')
    if _jedi_mp_ctx is None:
        import multiprocessing as _mp
        if "forkserver" in _mp.get_all_start_methods():
            ctx = _mp.get_context("forkserver")
            try:
                ctx.set_forkserver_preload([__name__])
            except Exception:
                pass
        else:
            # Windows has only `spawn`: each worker is a fresh interpreter, so it is
            # just as free of the studio's address space, without the shared preload.
            ctx = _mp.get_context("spawn")
        _jedi_mp_ctx = ctx
    return _jedi_mp_ctx


def _get_jedi_pool(kind: str = "index") -> Executor:
    if sys.platform == 'ios':
        from concurrent.futures import ThreadPoolExecutor
        with _jedi_pool_lock:
            pool = _jedi_pools.get('ios')
            if pool is None or pool._shutdown:
                pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='melty-jedi-ios')
                _jedi_pools['ios'] = pool
            return pool
    # A studio restart-in-place ends the session, which fires concurrent.futures'
    # atexit (_python_exit) even though THIS process keeps running. That sets the
    # module-level _global_shutdown flag and kills the worker processes, so EVERY
    # ProcessPoolExecutor.submit() raises "after global shutdown" forever -
    # silently disabling jedi + every off-GIL task. Clear that stale signal (the
    # process is not actually exiting) and rebuild BOTH pools.
    import concurrent.futures.process as _cfp
    from concurrent.futures import ProcessPoolExecutor
    with _jedi_pool_lock:
        if getattr(_cfp, "_global_shutdown", False):
            _cfp._global_shutdown = False
            _jedi_pools.clear()
        pool = _jedi_pools.get(kind)
        if pool is None or getattr(pool, "_shutdown_thread", False):
            pool = ProcessPoolExecutor(max_workers=1 if kind == "ac" else 4,
                                       mp_context=_get_jedi_mp_ctx())
            _jedi_pools[kind] = pool
        return pool


def warm_interactive_jedi():
    """Spin up the interactive jedi worker in the background so the FIRST
    completion popup of a session doesn't wait on it — cold it pays forkserver
    worker spawn + `import jedi` + grammar/typeshed load (seconds in the loaded
    app). Fully async and idempotent: on a warm pool this is one trivial ~30ms
    subprocess job. Called from Melty.init."""
    _submit_interactive(_jedi_complete_worker, "import os\nos.", 2, 3)


def _submit_interactive(worker, *args) -> Future:
    """Future for `worker(*args)` on the interactive ("ac") jedi worker, without
    ever touching the pool on the CALLING thread. This runs on the render thread
    (per keystroke), and a cold pool's first submit blocks on spawning the
    forkserver — which preloads this module, >1s of imports — so pool get +
    submit happen on a short-lived daemon thread and the pool future's result is
    mirrored into the returned Future (same done()/add_done_callback contract)."""
    if sys.platform == 'ios':
        # Thread startup does not import/spawn a second interpreter. Returning
        # its own Future also preserves cancellation of queued device work.
        return _get_jedi_pool('ac').submit(worker, *args)
    out = Future()

    def _bg():
        try:
            f = _get_jedi_pool("ac").submit(worker, *args)
        except Exception as e:
            out.set_exception(e)
            return

        def _copy(f):
            try:
                out.set_result(f.result())
            except BaseException as e:
                out.set_exception(e)

        f.add_done_callback(_copy)

    threading.Thread(target=_bg, daemon=True, name="jedi-ac-submit").start()
    return out


_jedi_projects = {}


def _jedi_project(file_path=None):
    """A cached Jedi project using the file owner's source paths and venv."""
    import jedi
    from meltygui.code.source_context import analysis_project
    project = analysis_project(path=file_path)
    held = _jedi_projects.get(project.key)
    if held is None:
        held = _jedi_projects[project.key] = jedi.Project(
            path=project.root, environment_path=None if sys.platform == 'ios' else project.environment,
            added_sys_path=list(project.source_paths))
    return held


def _jedi_script(file_path, code=None):
    """jedi.Script on the file’s owning project. `code` (in-memory source) overrides
    the on-disk file so unsaved edits are analyzed; path still drives resolution."""
    import jedi
    kwargs = {}
    if sys.platform == 'ios':
        # Threading alone is insufficient: Script's default Environment probes
        # an executable and runs compiled-module introspection in a subprocess.
        # Keep lookups inside bundled CPython without replacing sys.path while
        # the app's rendering/decoder threads are importing their own modules.
        from meltygui.code.embedded_jedi import EmbeddedEnvironment
        kwargs['environment'] = EmbeddedEnvironment()
    return jedi.Script(code=code, path=str(file_path), project=_jedi_project(file_path), **kwargs)


def shutdown_jedi_pool():
    with _jedi_pool_lock:
        pools = list(_jedi_pools.values())
        _jedi_pools.clear()
    for pool in pools:
        # Desktop workers can be killed. An iOS job already executing in a
        # thread must finish; shutdown cancels its queued requests only.
        for pid, proc in list(getattr(pool, '_processes', {}).items()):
            try:
                proc.kill()
            except Exception:
                pass
        pool.shutdown(wait=False, cancel_futures=True)


# ── Type-aware member completion (jedi, async) ────────────────
# Powers the editor's `imgui.`-style attribute popup. Two obstacles, two answers:
#   1. The buffer holds only a function/class SPAN, so `import imgui`, the
#      enclosing class (for `self.`), and every module-level name live above it -
#      jedi on the span and never sees them. Fixed by handing jedi the
#      WHOLE FILE with the live buffer spliced over the span (_full_file_context):
#      the span's Address knows its path + line range, and the file's text is
#      the editor's (`locate.current`: an open `File`, else the disk). With the file's real
#      path + the src-scoped Project, jedi resolves `self.`, locals built from
#      project classes, src imports, and import-statement completion. A plain
#      buffer with no Address falls back to the old dedent-the-span mode.
#   2. imgui (and torch, numpy) are compiled C-extension modules: jedi's STATIC
#      analysis finds no members in them (it works for pure-python like `os.`).
#      `jedi.Interpreter` solves that - it completes against LIVE names via C
#      introspection, so we hand it a namespace binding the names worth completing
#      (the live modules) and it resolves `imgui.<790 real members>`. To support
#      another module, add it to _COMPLETION_MODULES.
# (The editor also short-circuits dotted receivers it can resolve against the
# live module namespace in-process - see _ensure_member_completions - so jedi
# only sees the receivers that need static inference: locals, self, imports.)
_COMPLETION_MODULES = {
    "imgui": "imgui",
    "glfw": "glfw",
    "np": "numpy",
    "torch": "torch",
}
_completion_ns_cache = None


def _completion_namespace():
    """{alias: live module} for Interpreter completion, imported once per worker.
    A module that fails to import is simply omitted (no completion for it)."""
    global _completion_ns_cache
    if _completion_ns_cache is None:
        import importlib
        ns = {}
        modules = _COMPLETION_MODULES
        if sys.platform == 'ios':
            modules = dict(modules, imgui='meltygui_imgui',
                           glfw='meltygui.core.windowing.window_api')
        for alias, mod in modules.items():
            try:
                ns[alias] = importlib.import_module(mod)
            except Exception:
                pass
        _completion_ns_cache = ns
    return _completion_ns_cache


def _jedi_complete_worker(code: str, line: int, col: int, path: str = None):
    """Child-process worker: jedi.Interpreter completions at (1-indexed `line`,
    0-indexed `col`) in `code`, resolving names against the live module namespace.
    `path` (full-file mode) is the real file the code came from — with it jedi
    gets the src-scoped Project, so relative/src imports resolve statically.
    Returns picklable [(name, type), ...] (type ∈ jedi's
    module/class/function/instance/param/keyword/statement/property/path)."""
    import jedi
    try:
        script = (_jedi_script(path, code) if path else
                  jedi.Interpreter(code, [_completion_namespace()]))
        comps = script.complete(line, col)
    except Exception:
        return []
    return [(c.name, c.type) for c in comps if c.name]


def _completion_common_indent(text: str) -> int:
    """Smallest leading-space count among non-blank lines — the block indent that
    dedenting the span removes (so the caret column can be shifted to match)."""
    indents = [len(l) - len(l.lstrip(" ")) for l in text.split("\n") if l.strip()]
    return min(indents) if indents else 0


def _full_file_context(text: str, address):
    """(code, caret_line_shift, path_str) for jedi over the WHOLE file the edited
    span lives in: the file's current text (`locate.current`) with the live buffer
    `text` spliced over the span's line range. The buffer keeps its file indentation, so lines splice verbatim
    and a caret at buffer line L sits at file line `shift + L` (same column).
    None when the span has no usable file context (a plain buffer, an unreadable
    file) — callers fall back to the dedented-span mode."""
    try:
        if address is None or getattr(address, "path", None) is None:
            return None
        if getattr(address, "start", None) is None:
            return text, 0, str(address.path)
        file_text = current(address.path)[0]
        if file_text is None:
            return None
        lines = file_text.split("\n")
        if not (0 <= address.start <= len(lines)):
            return None
        buf = text[:-1] if text.endswith("\n") else text
        end = address.end if address.end is not None else address.start
        end = max(address.start, min(end, len(lines)))
        lines[address.start:end] = buf.split("\n")
        return "\n".join(lines), address.start, str(address.path)
    except Exception:
        return None


def submit_member_completion(text: str, line0: int, col: int, address=None):
    """Submit a jedi member-completion job for a caret at 0-indexed (`line0`,
    `col`) within editor `text` (a function/class span). With an `address` the
    job runs over the whole surrounding file (full context: self., src imports,
    project-typed locals — see _full_file_context); without one the span is
    dedented to column 0 and parsed alone. Returns a Future of
    [(name, type), ...] — or None if the pool is unavailable. Non-blocking;
    poll Future.done() from the render loop."""
    try:
        ctx = _full_file_context(text, address)
        if ctx is not None:
            code, shift, path = ctx
            return _submit_interactive(
                _jedi_complete_worker, code, shift + line0 + 1, col, path)
        ci = _completion_common_indent(text)
        dedented = "\n".join(l[ci:] if len(l) >= ci else l for l in text.split("\n"))
        return _submit_interactive(
            _jedi_complete_worker, dedented, line0 + 1, max(0, col - ci))
    except Exception:
        return None


def _jedi_signatures_worker(code: str, line: int, col: int, path: str = None):
    """Child-process worker: jedi.Interpreter signature help at (1-indexed `line`,
    0-indexed `col`) — the callee whose parens enclose the caret. `path` (full-
    file mode) scopes jedi to the src Project so src-defined callees resolve.
    Returns picklable [(call_name, [param_string, ...]), ...] (param strings like
    'x', 'y=0', '*args')."""
    import jedi
    try:
        script = (_jedi_script(path, code) if path else
                  jedi.Interpreter(code, [_completion_namespace()]))
        sigs = script.get_signatures(line, col)
    except Exception:
        return []
    out = []
    for s in sigs:
        try:
            params = [p.to_string() for p in s.params]
        except Exception:
            params = []
        out.append((s.name, params))
    return out


def submit_signature_help(text: str, line0: int, col: int, address=None):
    """Submit a jedi signature-help job for a caret at 0-indexed (`line0`, `col`)
    inside a call's parens within editor `text`. Same full-file/fallback split as
    member completion: with an `address` jedi sees the whole surrounding file (so
    src-defined and self. callees resolve); without one, the dedented span + the
    live-module namespace (so `imgui.text(` still resolves). Returns a Future of
    [(call_name, [params]), ...] or None. Non-blocking."""
    try:
        ctx = _full_file_context(text, address)
        if ctx is not None:
            code, shift, path = ctx
            return _submit_interactive(
                _jedi_signatures_worker, code, shift + line0 + 1, col, path)
        ci = _completion_common_indent(text)
        dedented = "\n".join(l[ci:] if len(l) >= ci else l for l in text.split("\n"))
        return _submit_interactive(
            _jedi_signatures_worker, dedented, line0 + 1, max(0, col - ci))
    except Exception:
        return None
