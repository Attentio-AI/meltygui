"""Run Python on the render thread of a live app, from any other thread.

`request_eval(code)` and `request_call(fn)` queue the work and block until the
next frame's post-render (core/melty.py calls `process_evals`) has run it, with
the GL context current and Melty + imgui state safe to read and poke. An agent's
tool or an inspection bridge rides this; `Melty` is pre-bound for `code`, import
anything else. A trailing expression's repr is returned with captured
stdout/stderr.

This is arbitrary in-process code execution, meant for inspecting and poking
live state while iterating.
"""

import threading

_pending = []
_lock = threading.Lock()


def _run_code(code):
    """Execute `code`, returning (stdout_text, result_repr_or_None, error_or_None).

    Tries to evaluate it as a single expression first (to capture a value);
    falls back to exec for statements.
    """
    import io
    import contextlib
    import traceback
    from meltygui.core.melty import Melty

    ns = {"__builtins__": __builtins__, "Melty": Melty}
    buf = io.StringIO()
    result = None
    error = None
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            try:
                compiled = compile(code, "<eval_python>", "eval")
            except SyntaxError:
                compiled = None
            if compiled is not None:
                value = eval(compiled, ns)
                if value is not None:
                    result = repr(value)
            else:
                exec(compile(code, "<eval_python>", "exec"), ns)
        except Exception:
            error = traceback.format_exc()
    return buf.getvalue(), result, error


def _wait(req, timeout):
    """Queue `req` for the render thread, wake it, and wait. False on timeout."""
    with _lock:
        _pending.append(req)
    try:
        from meltygui.core.windowing.glfw_utils import request_render
        request_render()  # force a frame so the request is served soon
    except Exception:
        pass
    if req["event"].wait(timeout):
        return True
    with _lock:
        if req in _pending:
            _pending.remove(req)
    return False


def request_eval(code, timeout=10.0):
    """Run `code` and return formatted text (stdout + result/error)."""
    req = {"code": code, "event": threading.Event(), "out": "", "result": None, "error": None}
    if not _wait(req, timeout):
        return f"timed out after {timeout:.0f}s waiting for the render thread"
    return _format(req["out"], req["result"], req["error"])


def request_call(fn, timeout=10.0):
    """Run the no-arg callable `fn` on the render thread and return
    `(result, error_text)`: the same queue as request_eval, a Python value back."""
    req = {"fn": fn, "event": threading.Event(), "result": None, "error": None}
    if not _wait(req, timeout):
        return None, f"timed out after {timeout:.0f}s waiting for the render thread"
    return req["result"], req["error"]


def process_evals():
    """Run pending requests on the render thread. Call from post_frame."""
    import traceback
    with _lock:
        if not _pending:
            return
        reqs = _pending[:]
        _pending.clear()
    for req in reqs:
        if "fn" in req:
            try:
                req["result"] = req["fn"]()
            except Exception:
                req["error"] = traceback.format_exc()
        else:
            req["out"], req["result"], req["error"] = _run_code(req["code"])
        req["event"].set()


def _format(out, result, error):
    parts = []
    if out.strip():
        parts.append("stdout:\n" + out.rstrip())
    if result is not None:
        parts.append("result: " + result)
    if error:
        parts.append("error:\n" + error.rstrip())
    return "\n".join(parts) or "(no output)"
