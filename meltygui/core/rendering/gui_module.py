"""A standalone ImGui app, a module with its own window and frame loop, as a @gui view.

    draw_counter = gui_module('counter_app.py', width=420, height=160)
    changed, text = draw_counter('Not hello', name='left')      # in any @gui body

Two shapes of app are hosted: one with its own GLFW frame loop, and a meltygui
app, whose `@os_window` function is its frame.

The module is not imported: each view instance runs it, and the .py files
beside it, in namespaces of its own, so its globals are that instance's state.
The main file is a module named after its path (`MAIN_NAME`) that reads its own
`__name__` as '__main__'; a file beside it keeps its plain name. Both are in
sys.modules for what finds a class by its module (inspect, pickle, CodeDict):
the first instance holds the name. An import of the pre-rename framework
(`FOREIGN`) is refused: it would start a second runtime in the host's context.
A top level `name = <value>` is a parameter: a value passed to the call
replaces the global on every frame it is passed (and the module's own value is
not computed), an omitted one leaves the global to the module. No name is
special: `view(title='x')` sets the module's `title`. The call's positional
value goes to the first parameter in the file, and a change to that one is
what the call returns. A global named like one of the view's own values
(VIEW_VALUES: `width`, `name`, `depth`, ...) is not a parameter: the view's
value would silently replace it on every run.

How the module becomes lifecycle code (`split`):
- The app is suspended where it waits for events (WAIT_CALLS): the code up to
  its first wait is load, from one wait to the next is a draw, and when the
  view closes the wait ends its loop (`break`), so what follows the loop, and
  every `finally` / `with` around it, is terminate. Locals stay locals.
- Functions that reach a wait, and the module's own tail from the statement
  that starts it, are generators (`yield from`), so the loop can sit in
  `main()`, behind `if __name__ == '__main__':` or in a method.
- A meltygui app has no loop of its own: the hosting view calls its
  `@os_window` / `@glfw_window` functions directly, with its own size, and
  `meltygui.run` does nothing. Closing runs their `on_close`.
- A legacy app, `@glfw_window` over `@render_func` (the code editor), is drawn as
  it is standalone: its root is a Melty window, here pinned over the hosting
  view instead of the OS window (`legacy_frame`, `draw_legacy`). The legacy
  pipeline keeps its window coordinates, caches and layer pass; no bridge.
- A thread whose target holds the loop is not started; its generator runs on
  the render thread. Other threads are real.
- Windowing is imported from shims (`SHIMS`): GLFW, the ImGui context / frame /
  backend calls, GL clears, signal and atexit handlers, `sys.argv` and argparse
  (the app's command line is empty, not the host's). The app
  sees the view as its OS window: its size, pointer and focus. An ImGui window
  it begins is a region of the view, where and as large as it set it
  (`Imgui.begin`); the size it reads for its OS window is the room the view is
  laid out in, so a view that wraps hands it what its parent has. Where a windowing
  call is plainly one of those that do nothing hosted (swap_buffers, render,
  new_frame, glClear...), it is compiled away (`Quiet`) and costs nothing.
- What belongs to the host stays the host's: writes to io are dropped, the
  host bakes the app's fonts with relative styles, style colors are recorded and
  pushed around each draw, a backend's frame methods do nothing. The foreground
  draw list is the view's top layer (`Top`), not the host window's.
- A popup or a tooltip is a window ImGui owns, over every view and not held to
  this one's rectangle: the capture floats it from the view onto the host
  (meltygui-imgui retained_capture.h, `floats`), so the app opens and fills it
  with the view's own pointer. While one shows the view runs every frame, as
  ImGui needs it submitted (`App.shows`).

When the view runs: on the host's invalidation (input, arguments); and, for an
app that also blocks in a wait, on the frame after one it polled in (`live`).
A run in which the app's loop drew nothing (it was idle) gives it a window
refresh and runs it once more: the view was asked for a frame.

When the app's own timed wait runs out, or one of its threads posts it an
event, its loop runs outside the view (`App.probe`) up to where it begins a
frame (`imgui.new_frame()` in the frame loop, a suspension like the waits).
Only then does the view run; an iteration that goes back to waiting costs the
app's own code and no view run. An app whose new_frame is somewhere else
(`Program.probes` false) runs its view on every such wake, as a host event would.

The module's statements before the loop starts run on one shared loader thread
the first time a file is hosted, and for as long as they take longer than
INLINE; a file known to load fast loads on the render thread and draws in its
first frame. `background=False` always loads on the render thread, for a
module that needs GL there. The launch function's own setup runs on the
render thread with the first draw.

Cost (tests/benchmark_gui_module.py): a run is the @gui view's own cost plus
this file's `view` and `App.draw`; keep both free of per-run allocation.
Compiled programs are shared by every instance of a file (`program`).

Gaps: edits to the file are not picked up by a running instance, a wait inside
a lambda, a comprehension or a sibling file is not supported, a window
function's decoration (tint, scroll, events) and `settings=` are dropped and
its injected state objects are not saved with the session, an app that needs
command line arguments has none, classes of the main file pickle under the
module's hosted name (not '__main__'), style variables
(rounding, padding) set on the style object are not applied, a window the app begins has no
title bar and is not moved, resized or collapsed, one begun inside another is
clipped by it, a window width of 0 is not fitted to its content, and in-place
edits of a mutable first parameter are not reported as changed. A window function
that is a legacy `@render_func` is a Melty window pinned over the view (`legacy_frame`): it draws above the host's own views.
"""
import ast
import atexit
import builtins
import functools
import importlib
import inspect
import os
import queue
import signal
import sys
import threading
import time
import traceback
import types
from pathlib import Path

from meltygui.core.rendering.gui_imgui_input import CLICK_PIXELS
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.styling import disclosure

# Lever: the calls an app waits for events with; the first never blocks, the others do.
WAIT_CALLS = ('poll_events', 'wait_events', 'wait_events_timeout')
# Lever: the host owns these; a hosted module's calls to them do nothing.
IMGUI_HOST_CALLS = ('create_context', 'destroy_context', 'set_current_context', 'end_frame', 'render')
GL_HOST_CALLS = ('glClear', 'glClearColor', 'glViewport')
BACKEND_HOST_CALLS = ('process_inputs', 'render', 'refresh_font_texture', 'shutdown')
# What @gui itself hands a view's **kwargs: never routed to a module global of the same name.
VIEW_VALUES = frozenset(('depth', 'height', 'left', 'max_height', 'min_height', 'name', 'return_extras',
                         'scroll_offset', 'tint', 'top', 'unique', 'view_events', 'width', 'key'))

MAIN, DRIVE, WAIT, ARGS, APP = '__gui_main__', '__gui_drive__', '__gui_wait__', '__gui_args__', '__gui_app__'
DRAWN = '__gui_drawn__'     # set true in the app's namespace where it began a frame (imgui.new_frame)
BEGIN = '__gui_begin__'     # the name of BEGINS in a hosted namespace
# Lever: GLFW calls that do something for a hosted app. Any other one, called for nothing but its
# effect, is dropped when the module is compiled (`Quiet`); so are the IMGUI / GL host calls above.
GLFW_LIVE = frozenset((*WAIT_CALLS, 'window_should_close', 'set_window_should_close', 'post_empty_event'))
# The modules whose calls are known by name, and how a module may have bound them.
HOSTS = {'glfw': 'glfw', 'imgui': 'imgui', 'meltygui_imgui': 'imgui', 'OpenGL.GL': 'gl'}
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda,
          ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
# What a shimmed event wait returns: the rewritten call site suspends on it.
WAITING = object()
# What a frame loop suspends with where it begins a frame: `App.probe` stops there, a view run goes on.
BEGINS = object()
UNSET = object()

class Program:
    """A compiled app file, shared by every instance of it.

    code: the rewritten module; parameters: the names it assigns at top level, in order
    (first: the one the call's value goes to); blocks: it also waits without polling, so
    its polls ask for the next frame; probes: every frame it begins is a suspension, so its
    idle iterations can run outside the view (`App.probe`); beside: {import name: path of the file next to the
    app, or None}, filled as instances import; seconds: how long its last load took (None:
    never loaded), which decides where the next one runs (INLINE).
    """
    __slots__ = ('code', 'parameters', 'first', 'blocks', 'probes', 'beside', 'seconds')

    def __init__(self, code, parameters, blocks, probes=False):
        self.code, self.parameters, self.blocks, self.probes = code, tuple(parameters), blocks, probes
        self.first, self.beside, self.seconds = (parameters[0] if parameters else None), {}, None


class SplitError(ValueError):
    """The module does not wait for events where this wrapper can suspend it."""


def own(node):
    """The nodes of one scope: nested functions, classes and lambdas are not entered."""
    todo = [node]
    while todo:
        for child in ast.iter_child_nodes(todo.pop()):
            yield child
            if not isinstance(child, SCOPES):
                todo.append(child)


def called(node):
    """The name a call goes by: `f()` and `x.f()` are both 'f'."""
    if isinstance(node, ast.Call):
        target = node.func
        return target.id if isinstance(target, ast.Name) else getattr(target, 'attr', None)


def calls(node):
    return {called(child) for child in own(node)} - {None}


def bound(statements):
    """Names the statements bind at their own scope (what a wrapped tail must declare global)."""
    names = set()
    for statement in statements:
        for node in (statement, *(() if isinstance(statement, SCOPES) else own(statement))):
            if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                names.add(node.id)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                if any(alias.name == '*' for alias in node.names):
                    raise SplitError(f'line {node.lineno}: a star import must come before the frame loop starts')
                names.update(alias.asname or alias.name.partition('.')[0] for alias in node.names)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                names.add(node.name)
    return names


def hosts(tree):
    """`host(call)` for a module: ('glfw' | 'imgui' | 'gl', function name) when the call is
    certainly one into a host module, else None. Certain means reached through a name that an
    import bound (`glfw.f()`, `import glfw as g`, `from glfw import f`) and nothing else rebinds."""
    modules, functions, stored = {}, {}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in HOSTS and (alias.asname or '.' not in alias.name):
                    modules[alias.asname or alias.name] = HOSTS[alias.name]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            for alias in node.names:
                if f'{node.module}.{alias.name}' in HOSTS:      # from OpenGL import GL, from meltygui import imgui
                    modules[alias.asname or alias.name] = HOSTS[f'{node.module}.{alias.name}']
                elif node.module == 'meltygui' and alias.name == 'imgui':
                    modules[alias.asname or alias.name] = 'imgui'
                elif node.module in HOSTS and alias.name != '*':
                    functions[alias.asname or alias.name] = (HOSTS[node.module], alias.name)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            stored.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            stored.add(node.name)
        elif isinstance(node, ast.arg):
            stored.add(node.arg)

    def host(node):
        if not isinstance(node, ast.Call):
            return None
        target = node.func
        if isinstance(target, ast.Name) and target.id not in stored:
            return functions.get(target.id)
        if (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                and target.value.id not in stored and target.value.id in modules):
            return modules[target.value.id], target.attr
    return host


def plain(node):
    """An argument that only reads values: dropping the call it is passed to loses nothing."""
    if isinstance(node, (ast.Name, ast.Constant)):
        return True
    if isinstance(node, (ast.Attribute, ast.UnaryOp, ast.Starred, ast.keyword)):
        return plain(node.operand if isinstance(node, ast.UnaryOp) else node.value)
    if isinstance(node, ast.BinOp):
        return plain(node.left) and plain(node.right)
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(plain(item) for item in node.elts)
    return False


class Quiet(ast.NodeTransformer):
    """Compile away what a hosted app's windowing calls would do nothing with.

    Their shims are still there for a call this does not recognise (`hosts`);
    this only makes the common frame loop cost its own draw code and no more:
    - a host call made for its effect alone (swap_buffers, render, glClear...) is dropped,
    - `imgui.new_frame()` is the store that marks the frame as drawn,
    - `glfw.window_should_close(w)` reads the app's closing flag.
    """

    def __init__(self, host):
        self.host, self.marks = host, []     # marks: per enclosing function, whether it sets DRAWN
        self.frames = 0                      # the new_frame calls it made DRAWN stores

    def visit_Expr(self, node):
        found = self.host(node.value)
        call = node.value
        if found is None or not all(plain(part) for part in (*call.args, *call.keywords)):
            return self.generic_visit(node)
        kind, name = found
        if kind == 'imgui' and name == 'new_frame':
            if self.marks:
                self.marks[-1] = True
            self.frames += 1
            return ast.copy_location(ast.Assign([ast.Name(DRAWN, ast.Store())], ast.Constant(True)), node)
        if (kind == 'imgui' and name in IMGUI_HOST_CALLS or kind == 'gl' and name in GL_HOST_CALLS
                or kind == 'glfw' and name not in GLFW_LIVE and not name.endswith('_callback')):
            return ast.copy_location(ast.Pass(), node)
        return self.generic_visit(node)

    def visit_Call(self, node):
        self.generic_visit(node)
        if self.host(node) == ('glfw', 'window_should_close') and all(plain(part) for part in node.args):
            return ast.copy_location(ast.Attribute(ast.Name(APP, ast.Load()), 'closing', ast.Load()), node)
        return node

    def visit_FunctionDef(self, node):
        self.marks.append(False)
        self.generic_visit(node)
        if self.marks.pop():
            first = node.body[0]
            documented = isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
            node.body.insert(int(documented), ast.copy_location(ast.Global([DRAWN]), first))
        return node

    def visit_ClassDef(self, node):
        return node     # a class body is not a frame: left to the shims


class Drive(ast.NodeTransformer):
    """In one scope, suspend at the event waits and run the calls that reach one as `yield from`.

    A wait suspends with what it asks of the host: `yield 0.0` for a poll, the
    timeout for a timed wait, infinity for a plain one. A wait `host` is not
    sure of goes through its shim, which answers WAITING and leaves the time on the app.
    Where the frame loop begins a frame (Quiet's DRAWN store) it suspends with BEGINS.
    """

    def __init__(self, names, direct, host):
        # names: calls that may wait; direct: those that are this module's own generator functions.
        self.names, self.direct, self.host, self.loops = names, direct, host, 0
        self.frames = 0     # the frame beginnings it made suspensions

    def visit_Assign(self, node):
        target = node.targets[0]
        if self.loops == 1 and isinstance(target, ast.Name) and target.id == DRAWN:
            # `if (yield <begins>): break` before the store: the view's close leaves the loop here too.
            self.frames += 1
            begin = ast.If(ast.Yield(ast.Name(BEGIN, ast.Load())), [ast.Break()], [])
            return [ast.copy_location(begin, node), node]
        return self.generic_visit(node)

    def asked(self, call):
        """The `yield <seconds>` of a certain wait call, or None."""
        found = self.host(call)
        if found is None or found[0] != 'glfw' or found[1] not in WAIT_CALLS:
            return None
        timed = found[1] == 'wait_events_timeout' and (call.args or call.keywords)
        seconds = (call.args[0] if call.args else call.keywords[0].value) if timed else ast.Constant(
            0.0 if found[1] == 'poll_events' else float('inf'))
        return ast.Yield(seconds)

    def loop(self, node):
        self.loops += 1
        self.generic_visit(node)
        self.loops -= 1
        return node

    visit_While = visit_For = loop

    def visit_Expr(self, node):
        call = node.value
        if self.loops == 1 and called(call) in WAIT_CALLS:
            # The frame loop's own wait: `if (yield <seconds>): break`, or for an uncertain one
            # `if <wait>() is <waiting> and (yield): break`. One yield a frame, no generator of
            # its own; the true value the view's close sends leaves the loop.
            stop = self.asked(call)
            if stop is None:
                waiting = ast.Compare(call, [ast.Is()], [ast.Name(WAIT, ast.Load())])
                stop = ast.BoolOp(ast.And(), [waiting, ast.Yield()])
            return ast.copy_location(ast.If(stop, [ast.Break()], []), node)
        return self.generic_visit(node)

    def visit_Call(self, node):
        self.generic_visit(node)
        name = called(node)
        if name in WAIT_CALLS:
            asked = self.asked(node)
            if asked is not None:
                return ast.copy_location(asked, node)
        if isinstance(node.func, ast.Name) and name in self.direct:
            return ast.copy_location(ast.YieldFrom(node), node)
        if name not in self.names:
            return node
        driven = ast.Call(ast.Name(DRIVE, ast.Load()), [node], [])
        return ast.copy_location(ast.YieldFrom(driven), node)

    def keep(self, node):
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = visit_Lambda = keep
    visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = keep


class Named(ast.NodeTransformer):
    """`__name__` read in the app's main file is '__main__', as when it is run: the module itself
    has a name of its own (`App.start`), so its classes are found by their `__module__`."""

    def visit_Name(self, node):
        if node.id == '__name__' and isinstance(node.ctx, ast.Load):
            return ast.copy_location(ast.Constant('__main__'), node)
        return node


def waits(tree):
    return [node for node in ast.walk(tree) if called(node) in WAIT_CALLS]


def split(source, filename='<gui_module>'):
    """Module source -> Program: suspended at its event waits, its top level names made parameters."""
    tree = Named().visit(ast.parse(source, filename))
    host = hosts(tree)
    quiet = Quiet(host)
    tree = quiet.visit(tree)
    functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    found = waits(tree)
    for node in found:
        scope = node
        while scope in parents and not isinstance(scope, SCOPES):
            scope = parents[scope]
        if isinstance(scope, SCOPES) and not isinstance(scope, ast.FunctionDef):
            raise SplitError(f'{filename} line {node.lineno}: an event wait must be in a plain function or at module level')

    # Every function that reaches a wait, by name.
    colored, size = set(WAIT_CALLS), -1
    while len(colored) != size:
        size = len(colored)
        colored.update(function.name for function in functions if calls(function) & colored)
    names = colored | {'join'}
    # Called by its bare name, a module level one is known to be a generator: no check at run time.
    direct = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)} & colored - set(WAIT_CALLS)
    begun = 0       # frame beginnings that suspend
    for function in functions:
        if function.name in colored:
            drive = Drive(names, direct, host)
            function.body = [drive.visit(statement) for statement in function.body]
            begun += drive.frames

    def starts(statement):
        return not isinstance(statement, SCOPES) and any(called(node) in names for node in own(statement))

    start = next((index for index, statement in enumerate(tree.body) if found and starts(statement)), len(tree.body))
    head, tail = tree.body[:start], tree.body[start:]

    parameters = []
    for statement in head:
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)):
            name = statement.targets[0].id
            if name.startswith('_') or name in parameters or name in VIEW_VALUES:
                continue
            parameters.append(name)
            # name = <args>[name] if name in <args> else <value>: load code sees the caller's value.
            take = ast.parse(f'{ARGS}[{name!r}] if {name!r} in {ARGS} else 0', mode='eval').body
            take.orelse = statement.value
            statement.value = ast.copy_location(take, statement.value)

    if tail:
        declared = sorted(bound(tail))
        drive = Drive(names, direct, host)
        body = ([ast.Global(declared)] if declared else []) + [drive.visit(statement) for statement in tail]
        begun += drive.frames
        main = ast.FunctionDef(name=MAIN, args=ast.parse('lambda: 0', mode='eval').body.args, body=body,
                               decorator_list=[], type_params=[])
        tree.body = head + [ast.copy_location(main, tail[0])]
    blocks = any(called(node) != WAIT_CALLS[0] for node in found)
    code = compile(ast.fix_missing_locations(tree), filename, 'exec')
    return Program(code, parameters, blocks, probes=0 < begun == quiet.frames)


# path: (mtime, value). One compile per file, shared by every instance; a later instance sees an edit.
_programs, _beside = {}, {}


# Lever: seconds a file's compiled program is used before its mtime is looked at again, so a
# frame that starts hundreds of instances stats the file once.
RECHECK = 0.25
_checked = {}


def program(path):
    """The Program of the app file at `path`."""
    now = time.monotonic()
    entry = _programs.get(path)
    if entry is not None and now - _checked[path] < RECHECK:
        return entry[1]
    stamp = os.stat(path).st_mtime_ns
    if entry is None or entry[0] != stamp:
        entry = _programs[path] = (stamp, split(Path(path).read_text(), path))
    _checked[path] = now
    return entry[1]


def beside(path):
    """The code of a file next to an app: part of the app, but it may not wait for events."""
    now = time.monotonic()
    entry = _beside.get(path)
    if entry is not None and now - _checked[path] < RECHECK:
        return entry[1]
    stamp = os.stat(path).st_mtime_ns
    _checked[path] = now
    if entry is None or entry[0] != stamp:
        source = Path(path).read_text()
        if waits(ast.parse(source, path)):
            raise SplitError(f'{path}: an event wait must be in the app\'s main file')
        entry = _beside[path] = (stamp, compile(source, path, 'exec'))
    return entry[1]


def drive(value):
    """What a rewritten call returns: an event wait suspends here, a generator that waits runs in place."""
    if value is WAITING:
        return (yield)
    if type(value) is types.GeneratorType:
        return (yield from value)
    return value


def quiet(*args, **kwargs):
    return None


class Null:
    """A window, a monitor: every attribute, item and call gives it back."""

    def __getattr__(self, name):
        return self

    def __call__(self, *args, **kwargs):
        return self

    __getitem__ = __getattr__


NULL = Null()


class Shim(types.ModuleType):
    """A real module with some names replaced; star imports still see the real names.

    The app is handed `module_of(shim)`, not the shim. `Passing` is for modules whose values change.
    """

    def __init__(self, real, **replaced):
        super().__init__(real.__name__)
        self.__dict__.update(replaced, _real=real)

    def __getattr__(self, name):
        if name == '__all__':
            return [name for name in dir(self._real) if not name.startswith('_')]
        value = self.__dict__[name] = getattr(self._real, name)
        return value


class Passing(Shim):
    def __getattr__(self, name):
        return getattr(self._real, name)


def module_of(shim):
    """`shim` as the app imports it: a module of the plain type that keeps every name it was asked
    for in its own dict. Only that type takes the interpreter's fast attribute path, so `imgui.text`
    in a draw loop costs what it costs unhosted (5 ns a read; 44 on a module class with a
    `__getattr__`, as the shims are). A name it has not got is asked of the shim, once."""
    module = shim.__dict__.get('_plain')
    if module is None:
        module = shim.__dict__['_plain'] = types.ModuleType(shim.__name__)
        space = module.__dict__

        def missing(name):
            value = getattr(shim, name)
            if isinstance(value, Shim) and not isinstance(value, Passing):
                value = module_of(value)
            space[name] = value
            return value
        space['__getattr__'] = missing
    return module


@functools.cache
def gl_shim():
    import OpenGL
    import OpenGL.GL
    return Shim(OpenGL, GL=Shim(OpenGL.GL, **dict.fromkeys(GL_HOST_CALLS, quiet)))


@functools.cache
def signal_shim():
    # The host keeps its handlers; a hosted module ends through its frame loop.
    return Shim(signal, signal=lambda number, handler: signal.SIG_DFL)


class Guest:
    """A host object as the app sees it: reads pass through, writes are dropped. The host's object
    is fetched once for a run of the app (`fresh`, from App.step), not at every read."""

    def __init__(self, real, **replaced):
        self.__dict__.update(replaced, _real=real, _held=None)

    def __getattr__(self, name):
        held = self.__dict__['_held']
        if held is None:
            held = self.__dict__['_held'] = self._real()
        return getattr(held, name)

    def fresh(self):
        self.__dict__['_held'] = None

    def __setattr__(self, name, value):
        pass


class Io(Guest):
    """ImGui's io for a hosted app: the display is its view, input state is a copy."""
    display_size = property(lambda self: sys.modules['meltygui_imgui'].Vec2(*self._app.extent()))
    mouse_down = property(lambda self: list(self.__getattr__('mouse_down')))


class Font:
    """A font the app added to its atlas. The host bakes it into its own (FontManager.file) when
    the app first draws with it, beside the frames: until then, and for ImGui's default font
    (`key` None), the text is drawn with the font around it."""
    __slots__ = ('atlas', 'path', 'size', 'ranges', 'merges', 'key', 'run', 'held')

    def __init__(self, atlas, path=None, size=0.0, ranges=None):
        self.atlas, self.path, self.size, self.ranges, self.merges = atlas, path, size, ranges, []
        self.key, self.run, self.held = None, -1, None

    def handle(self):
        """The host's font to push for this one, or None. Render thread. The host is asked once a run
        of the app (Fonts.run), which is also what tells it the font is still drawn with."""
        if self.run != self.atlas.run:
            self.run, self.held = self.atlas.run, None
            if self.path is not None:
                from meltygui.core.melty import Melty
                manager = Melty.font_mgr
                if manager is not None:
                    if self.key is None:
                        self.key = manager.file(self.path, self.size, self.ranges, tuple(self.merges))
                    self.held = manager.handle(self.key)
        return self.held


class FontConfig:
    """imgui.core.FontConfig for a hosted app: what the host reads of it is whether it merges."""

    def __init__(self, **options):
        self.__dict__.update(options)


def glyph_ranges(codes):
    """imgui.core.GlyphRanges for a hosted app: the codes themselves, as the host's bake takes them."""
    return tuple(codes)


class Fonts:
    """The app's font atlas: none is built. `added` is its fonts in the order it added them, the
    first its default (App.draw pushes it); a font added in merge mode folds into the one before."""
    texture_id = 0

    def __init__(self):
        self.added, self.run = [], 0    # run: counted up by App.step, a font asks the host for its handle once in each

    def clear(self):
        self.added = []

    clear_fonts = clear

    def add_font_from_file_ttf(self, filename, size_pixels, font_config=None, glyph_ranges=None):
        ranges = tuple(glyph_ranges) if isinstance(glyph_ranges, (tuple, list)) else None
        if getattr(font_config, 'merge_mode', False) and self.added and self.added[-1].key is None:
            self.added[-1].merges.append((str(filename), float(size_pixels), ranges))
            return self.added[-1]
        font = Font(self, str(filename), float(size_pixels), ranges)
        self.added.append(font)
        return font

    def add_font_default(self, *args, **kwargs):
        font = Font(self)
        self.added.append(font)
        return font

    def get_tex_data_as_rgba32(self):
        return 1, 1, bytes(4)

    get_tex_data_as_alpha8 = get_tex_data_as_rgba32

    def __getattr__(self, name):
        return quiet


class Colors(dict):
    """Style colors the app set: pushed around each of its draws, read back from the host otherwise."""

    def __init__(self, real):
        super().__init__()
        self.real = real

    def __missing__(self, index):
        return self.real().colors[index]

    def __setitem__(self, index, value):
        # Read back as ImGui gives a colour: a Vec4 (`.w`), whatever sequence the app stored.
        super().__setitem__(index, sys.modules['meltygui_imgui'].Vec4(*value))


class Top:
    """The app's foreground draw list: its calls are kept and drawn last, in the view's own
    coordinates and over its child windows (`App.overlay`)."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        calls = self.calls

        def keep(*args, **kwargs):
            calls.append((name, args, kwargs))
        self.__dict__[name] = keep
        return keep


class Frame:
    """Draw data of a hosted app: the host draws its frame."""
    commands_lists, valid = (), False

    def scale_clip_rects(self, *scale):
        pass


def pipeline():
    """The binding's shader renderer, which a backend's own GL setup builds on: imported when one asks."""
    from meltygui_imgui.integrations.opengl import ProgrammablePipelineRenderer
    return ProgrammablePipelineRenderer


class Shaders(type):
    """A backend class reads the base's shader sources (to edit them into its own) as the binding has them."""

    def __getattr__(cls, name):
        if name in SHADERS:
            return getattr(pipeline(), name)
        raise AttributeError(name)


# Lever: the shader sources a backend class may name, and what marks a device object of the base's setup.
SHADERS, DEVICE = ('VERTEX_SHADER_SRC', 'FRAGMENT_SHADER_SRC'), ('_handle', '_attrib_')


class Backend(metaclass=Shaders):
    """A platform backend (imgui.integrations): the app may subclass it, the host does its work."""
    io = None       # the app's guest io, set on the per app subclass (Integrations)

    def __init__(self, window=None, *args, **kwargs):
        self.window, self._font_texture = window, None

    def __init_subclass__(cls):
        for name in BACKEND_HOST_CALLS:
            if name in vars(cls):
                setattr(cls, name, quiet)

    def __getattr__(self, name):
        # A device object of the base's setup (`_shader_handle`, `_vao_handle`, `_attrib_proj_mtx`): the app's
        # own GL setup goes on from it, so it is made as standalone, from the app's shaders, when first read.
        # The host still draws the frame. Anything else the base has is a call that does nothing.
        if name in SHADERS:
            return getattr(pipeline(), name)
        if name.startswith('_') and any(mark in name for mark in DEVICE) and '_shader_handle' not in self.__dict__:
            pipeline()._create_device_objects(self)
            if name in self.__dict__:
                return self.__dict__[name]
        return quiet


class Integrations:
    """imgui.integrations: any module path, any renderer class name is the app's Backend."""

    def __init__(self, io):
        self.io, self.backend = io, None

    def __getattr__(self, name):
        if not name[:1].isupper():
            return self
        if self.backend is None:
            self.__dict__['backend'] = type('Backend', (Backend,), {'io': self.io})
        return self.backend


class Shared(Shim):
    """A Shim of which every app has an instance: real names are kept on the class, once for all."""

    def __getattr__(self, name):
        if name == '__all__':
            return [name for name in dir(self._real) if not name.startswith('_')]
        value = getattr(self._real, name)
        # staticmethod: a function kept on the class must not bind to the shim. Python functions bind,
        # and so do Cython 3's (meltygui_imgui built from source); both have __get__, constants do not.
        setattr(type(self), name, staticmethod(value) if hasattr(value, '__get__') else value)
        return value


class Imgui(Shared):
    """ImGui for a hosted app: the context and frame belong to the host (IMGUI_HOST_CALLS), and a
    window of its own is a region of the view (`begin`)."""
    get_draw_data = Frame
    # The HDR convention of hosted apps: a colour is extended sRGB floats (above 1 brighter than SDR white,
    # below 0 outside sRGB), packed here where it enters ImGui. An app with an encoding of its own for its
    # own renderer reads this (`getattr(imgui, 'WIDE', False)`) and hands its colours on as they are.
    WIDE = True

    _pack = None    # hdr_color.style_color, bound with the first hosted app

    # Trial F12: a disclosure a style forces is forced for a guest too (core/styling/disclosure.py). On the
    # class from the start: the app's module keeps each name it asked for, so one bound later is never seen.
    tree_node = staticmethod(disclosure.tree_node)
    collapsing_header = staticmethod(disclosure.collapsing_header)
    set_next_item_open = staticmethod(disclosure.set_next_item_open)

    def __init__(self, app):
        if Imgui._pack is None:
            from meltygui import hdr_color
            Imgui._pack = staticmethod(hdr_color.style_color)
            Imgui.get_color_u32_rgba = staticmethod(hdr_color.pack_color)
        super().__init__(sys.modules['meltygui_imgui'], _app=app)

    # Its io, style and backends are built when the app first asks: most frames never do.
    def get_io(self):
        io = self.__dict__.get('_io')
        if io is None:
            app = self._app
            app.fonts = Fonts()
            io = self.__dict__['_io'] = Io(self._real.get_io, fonts=app.fonts, _app=app)
            app.guests.append(io)
        return io

    def get_style(self):
        style = self.__dict__.get('_style')
        if style is None:
            colors = self._app.colors = Colors(self._real.get_style)
            style = self.__dict__['_style'] = Guest(self._real.get_style, colors=colors)
            self._app.guests.append(style)
        return style

    @property
    def core(self):
        # The font types an app describes its atlas with are the host's stand-ins (Fonts); the rest is the binding's.
        return Shim(self._real.core, GlyphRanges=glyph_ranges, FontConfig=FontConfig)

    @property
    def integrations(self):
        made = self.__dict__.get('_integrations')
        if made is None:
            made = self.__dict__['_integrations'] = Integrations(self.get_io())
        return made

    def new_frame(self):
        self._app.namespace[DRAWN] = True


    def get_foreground_draw_list(self):
        # The host's own foreground list is not part of the view: it is painted in the host
        # window's coordinates and is gone on a frame the view does not run.
        app = self._app
        top = app.top
        if top is None:
            top = app.top = Top()
        return top

    get_overlay_draw_list = get_foreground_draw_list

    # Popups and tooltips are windows ImGui owns: the capture places them with the view's own pointer
    # and floats them onto the host. One that shows asks for the next frame (`App.shows`).
    def begin_popup(self, *args, **kwargs):
        shown = self._real.begin_popup(*args, **kwargs)
        if shown:
            self._app.shows = True
        return shown

    def begin_popup_modal(self, *args, **kwargs):
        shown = self._real.begin_popup_modal(*args, **kwargs)
        if shown[0]:
            self._app.shows = True
        return shown

    def clicked(self, button):
        """The button was released where it was pressed: what opens a context menu. A release further
        than CLICK_PIXELS from its press ended a drag (the host's window resize, on the right button)."""
        real = self._real
        if not real.is_mouse_released(button):
            return False
        dx, dy = real.get_mouse_drag_delta(button, CLICK_PIXELS)
        return not (dx or dy)

    def begin_popup_context_item(self, label=None, mouse_button=1):
        real = self._real
        if label is None:
            if real.is_mouse_released(mouse_button & 3) and not self.clicked(mouse_button & 3):
                return False        # the end of a drag: ImGui would open on it
            # ImGui names this popup after the item, an id this binding does not give: left to ImGui.
            shown = real.begin_popup_context_item(None, mouse_button)
            self._app.shows |= shown
            return shown
        if self.clicked(mouse_button & 3) and real.is_item_hovered(real.HOVERED_ALLOW_WHEN_BLOCKED_BY_POPUP):
            real.open_popup(label)
        return self.begin_popup(label)

    def begin_popup_context_window(self, label=None, popup_flags=1, also_over_items=True):
        real = self._real
        label = 'window_context' if label is None else label
        if self.clicked(popup_flags & 3) and (also_over_items or not real.is_any_item_hovered()):
            (x, y), (width, height) = real.get_mouse_pos(), self._app.extent()
            if 0 <= x < width and 0 <= y < height:      # the app's window is its view
                real.open_popup(label)
        return self.begin_popup(label)

    def set_tooltip(self, text):
        self._real.set_tooltip(text)
        self._app.shows = True

    def begin_tooltip(self):
        self._app.shows = True
        return self._real.begin_tooltip()

    def begin_child(self, *args, **kwargs):
        # Workaround: the capture resets a child window's draw list without its base clip rect and
        # font texture (meltygui-imgui retained_capture.h, detach_child), so a view that runs twice
        # in one frame asserts in end_child. Remove these pushes once the binding restores them.
        imgui = self._real
        visible = imgui.begin_child(*args, **kwargs)
        self._app.children += 1
        draw = imgui.get_window_draw_list()
        (x, y), (width, height) = imgui.get_window_position(), imgui.get_window_size()
        draw.push_clip_rect(x, y, x + width, y + height, True)
        draw.push_texture_id(imgui.get_io().fonts.texture_id)
        return visible

    def end_child(self):
        self._app.children -= 1
        self._real.end_child()

    # A window of the app's is a region of the view, where and as large as the app set it: a list that
    # fills the rest of it ends with it and scrolls, and what is below its edge is clipped and not drawn.
    # Lever: what a window has that a child region lacks is handed on in `region` (padding, fill, rounding,
    # border). Not handed on: a title bar, moving, resizing and collapsing, and a window begun inside
    # another is clipped by it.
    # Regions stack in the order they are begun. A window that stays behind when focused
    # (WINDOW_NO_BRING_TO_FRONT_ON_FOCUS, `back`) is begun, as it was in its last frame, ahead of the first
    # other window of the run; the app's own begin of it then goes on in that region.
    def set_next_window_position(self, x, y, condition=1, pivot_x=0.0, pivot_y=0.0):
        self.__dict__['_place'] = x, y, pivot_x, pivot_y

    def set_next_window_size(self, width, height, condition=1):
        self.__dict__['_size'] = width, height

    def region(self, label, x, y, width, height, flags, padding, rounding, fill, border):
        real = self._real
        corner = self.__dict__['_corner']
        real.set_cursor_screen_pos((corner[0] + x, corner[1] + y))
        real.push_style_var(real.STYLE_WINDOW_PADDING, padding)
        real.push_style_var(real.STYLE_CHILD_ROUNDING, rounding)
        real.push_style_color(real.COLOR_CHILD_BACKGROUND, *fill)
        try:
            return self.begin_child(label, width, height, border, flags | real.WINDOW_ALWAYS_USE_WINDOW_PADDING)
        finally:
            real.pop_style_color()
            real.pop_style_var(2)

    def begin(self, label, closable=False, flags=0):
        real, own = self._real, self.__dict__
        if self._app.state is None:     # outside a run of the view (the app's setup): there is no frame to draw in
            return True, True
        frame = self._app.runs
        if own.get('_frame') != frame:
            # The first window of this run of the view. opened: the windows begun and not ended; begun: this run's
            # labels; back: {label: its `region` arguments} of the windows that stay behind.
            begun, back = own.setdefault('_begun', set()), own.setdefault('_back', {})
            if not back.keys() <= begun:    # one the app did not draw in its last run
                own['_back'] = {name: held for name, held in back.items() if name in begun}
            begun.clear()
            own['_frame'], own['_opened'], own['_corner'] = frame, [], real.get_window_position()
        opened, begun, back, fitted = own['_opened'], own['_begun'], own['_back'], own.setdefault('_fitted', {})
        x, y, pivot_x, pivot_y = own.pop('_place', None) or (0.0, 0.0, 0.0, 0.0)
        room = self._app.extent()
        # No size set, or a width of 0: the rest of the view from its corner. A height of 0: as tall as
        # what was in it in its last frame (`end`), and nothing of it in its first.
        width, height = own.pop('_size', None) or (0.0, room[1] - y)
        width, fits = max(width or room[0] - x, 1.0), not height
        if fits:
            height = fitted.get(label, 1.0)
            flags |= real.WINDOW_NO_SCROLLBAR | real.WINDOW_NO_SCROLL_WITH_MOUSE
        height = max(height, 1.0)
        if pivot_x or pivot_y:
            x, y = x - pivot_x * width, y - pivot_y * height
        style = real.get_style()
        padding = style.window_padding
        held = (label, x, y, width, height, flags, (padding.x, padding.y), style.window_rounding,
                tuple(real.get_style_color_vec_4(real.COLOR_WINDOW_BACKGROUND)), style.window_border_size > 0)
        cursor = real.get_cursor_screen_pos()
        if flags & real.WINDOW_NO_BRING_TO_FRONT_ON_FOCUS:
            back[label] = held
        elif back and not opened:
            for name, behind in back.items():
                if name not in begun:
                    begun.add(name)
                    self.region(*behind)
                    self.end_child()
        begun.add(label)
        opened.append((label, cursor, padding.y if fits else None))
        return self.region(*held), True

    def end(self):
        real = self._real
        own = self.__dict__
        opened = own.get('_opened')
        if not opened or own['_frame'] != self._app.runs:   # nothing open: a begin during setup, or one an earlier run left
            return
        label, cursor, padding = opened.pop()
        if padding is not None:     # the cursor is one item spacing below the last item
            self.__dict__['_fitted'][label] = real.get_cursor_pos()[1] - real.get_style().item_spacing.y + padding
        self.end_child()
        real.set_cursor_screen_pos(cursor)

    # The host packs colours its own way (hdr_color.py); an app's ordinary sRGB floats are
    # translated where they enter ImGui. Lever: a colour call missing here reads too opaque.
    def push_style_color(self, index, r, g, b, a=1.0):
        self._real.push_style_color(index, *self._pack(r, g, b, a))

    def text_colored(self, text, r, g, b, a=1.0):
        self._real.text_colored(text, *self._pack(r, g, b, a))

    def push_font(self, font):
        if font.__class__ is Font:
            font = font.handle()
        self.__dict__.setdefault('_pushed', []).append(font is not None)
        if font is not None:
            self._real.push_font(font)

    def pop_font(self):
        if self.__dict__['_pushed'].pop():
            self._real.pop_font()


for _name in IMGUI_HOST_CALLS:
    setattr(Imgui, _name, staticmethod(quiet))


class Glfw(types.ModuleType):
    """GLFW with the view as its one window: constants are real, the rest succeeds and does nothing."""
    _real = UNSET       # the real module, for its constants: imported with the first hosted app that uses GLFW
    init = staticmethod(lambda: True)
    get_window_content_scale = staticmethod(lambda window: (1.0, 1.0))

    def __init__(self, app):
        super().__init__('glfw')
        if Glfw._real is UNSET:
            try:
                Glfw._real = importlib.import_module('glfw')
            except ImportError:
                Glfw._real = None
        self.__dict__.update(_app=app, _started=time.perf_counter())

    def poll_events(self):
        self._app.wait = 0.0
        return WAITING

    def wait_events(self):
        if self._app.wait is None:
            self._app.wait = float('inf')
        return WAITING

    def wait_events_timeout(self, seconds):
        app = self._app
        app.wait = seconds if app.wait is None else min(app.wait, seconds)
        return WAITING

    def post_empty_event(self):
        wake = self._app.wake
        if wake is not None:
            wake()

    def window_should_close(self, window):
        return self._app.closing

    def set_window_should_close(self, window, value):
        self._app.closing = bool(value)

    def get_time(self):
        return time.perf_counter() - self._started

    def get_window_size(self, window):
        return self._app.extent()

    get_framebuffer_size = get_window_size

    def get_cursor_pos(self, window=None):
        import meltygui_imgui as imgui
        return tuple(imgui.get_mouse_pos())

    def get_window_attrib(self, window, which):
        # Lever: the view counts as hovered and focused while the pointer is on it, so an app
        # that takes the keyboard when focused holds a live text field only then.
        if which in (getattr(self._real, 'HOVERED', None), getattr(self._real, 'FOCUSED', None)):
            (x, y), (width, height) = self.get_cursor_pos(), self._app.extent()
            return 0 <= x < width and 0 <= y < height
        return True

    def __getattr__(self, name):
        if name.startswith('set_') and name.endswith('_callback'):
            refresh = self._app.refresh

            def value(window, function):
                if name == 'set_window_refresh_callback' and function is not None:
                    refresh.append(function)
                return quiet
            self.__dict__[name] = value
            return value
        value = getattr(self._real, name, None)
        value = NULL if value is None or callable(value) else value
        setattr(Glfw, name, value)      # the same for every app: looked up once
        return value


# Lever: what `@glfw_window(...)` says about the OS window; the rest decorates the root view.
WINDOW_ONLY = ('width', 'height', 'app_id', 'app_name', 'on_close', 'settings')
# app: (root, its value, its decoration, the surface it is on, width, height) of each hosted legacy root (`draw_legacy`).
_legacy = {}


def legacy_frame(function, app, decoration):
    """The frame of a legacy `@render_func` root, as `@glfw_window` draws one standalone: a Melty
    window pinned over the hosting view. Legacy views draw in window coordinates and finish in the
    host's layer pass (menus, popovers, shadows), so the view itself only says where and how large;
    `draw_legacy` draws the root after the host's own, every frame of the surface."""
    kwargs = {name: value for name, value in decoration.items() if name not in WINDOW_ONLY}
    value = kwargs.pop('value', None)       # the root's input value, as `@glfw_window(value=...)` gives it

    def frame(draw_state, cache, values):
        from meltygui.core.melty import Melty as Host
        if not _legacy:
            from meltygui.core.runtime import extensions
            extensions.register('hosted_roots', draw_legacy)
        if 'unique_name' not in kwargs and cache is not None and cache.stack:
            # The root's identity is under the hosting view's: each instance has its own draw states,
            # and with them the state objects injected into the root and every view below it.
            kwargs['unique_name'] = f'{kwargs.get("name") or function.__name__} {cache.uniques[cache.current]}'
        _legacy[app] = function, value, kwargs, Host.current_surface(), values['width'], values['height']
    return frame


def draw_legacy(surface):
    """The legacy roots hosted on `surface`, each over its view (extension 'hosted_roots', app.py)."""
    from meltygui.core.melty import Melty as Host
    from meltygui.core.windowing.surface_frame import root_view_kwargs
    for app, (function, value, kwargs, home, width, height) in tuple(_legacy.items()):
        if home is not surface or not app.ready:
            continue
        fill = Host.root_fill, Host.root_fill_used
        try:
            corner = app.origin()
            # The view is the root's whole window: no OS chrome to keep clear of.
            Host.root_fill, Host.root_fill_used = (width, height, 0.), False
            name = kwargs.get('name') or function.__name__
            pinned = root_view_kwargs(name, **{'header_indent': 0., 'with_header_end': None,
                                               'display_name': name, **kwargs})
            pinned['window_pos'] = corner
            pinned['initial'] = {'width': width, 'height': height, 'window_pos': corner}
            function(value, **pinned)
        except Exception:
            app.fail()
            if app.show is not None:
                app.show()
        finally:
            Host.root_fill, Host.root_fill_used = fill


# code object: (the view values it declares, its parameters that may be injected state). Every
# instance of a file has the same window functions: their signature is read once.
_plans = {}


def window_frame(function, app=None, decoration=()):
    """How the hosting view calls a window function: `frame(draw_state, cache, values)`.

    The function gets what it declares of `width`, `height`, `draw_state` and
    `cache` from the hosting view, and a state object of its own for each
    parameter annotated with a DictConversion class (not saved with the session).
    The size is read from `values`, the view's own kwargs: a draw_state attribute
    costs a native call (about 0.2 us each).
    """
    if getattr(function, '__render_func__', False):
        return legacy_frame(function, app, decoration)
    plan = _plans.get(function.__code__)
    if plan is None:
        declared = inspect.signature(function).parameters
        wants = tuple(name for name in ('width', 'height', 'draw_state', 'cache') if name in declared)
        states = tuple(name for name, parameter in declared.items()
                       if parameter.default is None and parameter.annotation is not parameter.empty)
        plan = _plans[function.__code__] = (wants, states)
    wants, states = plan
    fixed = {}
    if states:      # annotated with a class of this instance's own namespace
        from meltygui.core.conversion.dict_conversion import DictConversion
        from meltygui.core.rendering.injected_state import parameter_annotations
        annotations = parameter_annotations(function)
        fixed = {name: annotations[name]() for name in states
                 if inspect.isclass(annotations.get(name)) and issubclass(annotations[name], DictConversion)}
    if not fixed and not wants:
        return lambda draw_state, cache, values: function()
    if not fixed and wants == ('width', 'height'):
        return lambda draw_state, cache, values: function(width=values['width'], height=values['height'])

    def frame(draw_state, cache, values):
        arguments = dict(fixed)
        for name in wants:
            arguments[name] = draw_state if name == 'draw_state' else cache if name == 'cache' else values[name]
        return function(**arguments)
    return frame


class Melty(Shared):
    """meltygui for a hosted meltygui app: its window functions are the hosting view's frame, the loop is the host's."""
    run = boot = staticmethod(quiet)

    def __init__(self, app):
        import meltygui
        super().__init__(meltygui, _app=app)

    def os_window(self, function=None, **decoration):
        if function is None:
            return lambda function: self.os_window(function, **decoration)
        app = self._app
        if decoration.get('on_close'):
            app.exits.append(decoration['on_close'])
        app.roots.append(window_frame(function, app, decoration))
        return function

    glfw_window = os_window

    def gui(self, function=None, *, glfw_window=False, **decoration):
        return self.os_window(function, **decoration) if glfw_window else gui(function, **decoration)


def joined(loop):
    while loop.gi_frame is not None:
        yield


def thread_shim(app):
    frames = app.frames

    class Thread(threading.Thread):
        """A thread that would run the frame loop hands it to the render thread instead."""
        loop = None

        def start(self):
            run = next((run for run in (self.run, self._target) if inspect.isgeneratorfunction(run)), None)
            if run is None:
                return super().start()
            self.loop = run() if run is not self._target else run(*self._args, **self._kwargs)
            frames.append(self.loop)

        def join(self, timeout=None):
            return super().join(timeout) if self.loop is None else joined(self.loop)

        def is_alive(self):
            return super().is_alive() if self.loop is None else self.loop.gi_frame is not None

    return Shim(threading, Thread=Thread)


def arguments(app):
    """argparse for a hosted app: it reads the command line from the real `sys`, which is the host's."""
    import argparse
    script = os.path.basename(app.program.code.co_filename)

    class ArgumentParser(argparse.ArgumentParser):
        def __init__(self, prog=None, **options):
            super().__init__(prog=script if prog is None else prog, **options)

        def parse_known_args(self, args=None, namespace=None):
            return super().parse_known_args([] if args is None else args, namespace)
    return Shim(argparse, ArgumentParser=ArgumentParser)


def register(app):
    def register(function, *args, **kwargs):
        app.exits.append(functools.partial(function, *args, **kwargs))
        return function
    return Shim(atexit, register=register)


# Lever: what a hosted module, and the files beside it, get when they import these names:
# name: (make(app), None) for a shim each app has its own of, (None, shim()) for a shared one.
SHIMS = {'imgui': (Imgui, None), 'meltygui_imgui': (Imgui, None), 'meltygui': (Melty, None),
         'glfw': (Glfw, None), 'threading': (thread_shim, None), 'atexit': (register, None),
         'sys': (lambda app: Passing(sys, argv=[app.program.code.co_filename]), None),
         'argparse': (arguments, None),
         'OpenGL': (None, gl_shim), 'signal': (None, signal_shim)}


# Lever: the name a hosted main file's module has in sys.modules, before its path.
MAIN_NAME = '__main__ '
# Lever: imports that bring a second copy of the framework (the pre-rename one in latent-descent).
# It would start its own runtime in the host's ImGui context (font atlas, GL) and take the host down.
FOREIGN = ('melty', 'src.lsd')


def load(name, globals=None, locals=None, fromlist=(), level=0):
    """`__import__` of every hosted namespace: the importing module's globals name its app."""
    app = globals.get(APP) if globals else None
    if app is None or level:
        return builtins.__import__(name, globals, locals, fromlist, level)
    top, _, rest = name.partition('.')
    if top == FOREIGN[0] or name.startswith(FOREIGN[1]):
        raise ImportError(f'{name}: the app is written for another copy of the framework '
                          f'(`melty` / `src.lsd.gl_gui`), which cannot share the host\'s ImGui context')
    shim = SHIMS.get(top)
    if shim is not None:
        make, shared = shim
        if name not in sys.modules or top == 'imgui':     # the real module, for what the shim passes through
            real = 'meltygui_imgui' + name[5:] if top == 'imgui' else name
            if real not in sys.modules and top not in ('glfw', 'sys'):
                importlib.import_module(real)
        if make is None:
            module = shared()
        else:
            module = app.made.get(make)
            if module is None:
                module = app.made[make] = make(app)
        for part in rest.split('.') if fromlist and rest else ():
            module = getattr(module, part)
        if fromlist and isinstance(module, types.ModuleType) and not isinstance(module, Shim):
            # A real submodule: the real import also loads the submodules `from` names.
            return builtins.__import__(module.__name__, globals, locals, fromlist, 0)
        return module if isinstance(module, Passing) or not isinstance(module, (Shim, Glfw)) else module_of(module)
    if not rest:
        # A file next to the app is part of it: one copy per instance, on the same shims.
        module = app.modules.get(top)
        if module is not None:
            return module
        known = app.program.beside
        if not fromlist and known.get(top, UNSET) is None:
            module = sys.modules.get(name)      # an ordinary module that is loaded: no import machinery
            if module is not None:
                return module
        path = known.get(top, UNSET)
        if path is UNSET:
            path = os.path.join(os.path.dirname(app.program.code.co_filename), f'{top}.py')
            path = known[top] = path if os.path.isfile(path) else None
        if path is not None:
            code = beside(path)
            module = app.modules[top] = types.ModuleType(top)
            module.__dict__.update({'__file__': path, '__builtins__': SCOPE, APP: app})
            # What looks a class up by its `__module__` (CodeDict, inspect, dataclasses, and pickle, whose
            # files name the module as a standalone run does) finds the module by name: the first
            # instance to load a file of that name holds it until it closes.
            sys.modules.setdefault(top, module)
            exec(code, module.__dict__)
            return module
    held = sys.modules.get(top)
    if not rest and held is not None and held.__dict__.get(APP, app) is not app:
        # Another hosted app's file holds this name (above): this app's import is its own, kept here.
        del sys.modules[top]
        try:
            module = app.modules[top] = importlib.import_module(top)
        finally:
            sys.modules[top] = held
        return module
    try:
        return builtins.__import__(name, globals, locals, fromlist, level)
    except ModuleNotFoundError:
        if not adopt(app.program.code.co_filename):
            raise
    return builtins.__import__(name, globals, locals, fromlist, level)


# Lever: where a hosted app's own packages are looked for, relative to the app's folder and each
# folder above it (the first that exists wins). Only an environment of the running Python version.
SITES = (f'.venv/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages',
         '.venv/Lib/site-packages')
_sites = {}     # app folder: its import path was already added


def adopt(path):
    """Add what the app at `path` would import from when run on its own, after the host's own path:
    its folder (packages beside it) and the environment of its project. True when this call
    added something (import again)."""
    folder = os.path.dirname(os.path.abspath(path))
    if _sites.setdefault(folder, False):
        return False
    _sites[folder] = True
    added = folder not in sys.path
    if added:
        sys.path.append(folder)
    above = folder
    while True:
        for site in SITES:
            site = os.path.join(above, site)
            if os.path.isdir(site):
                if site not in sys.path:
                    import site as sites        # runs the folder's .pth files: editable installs
                    sites.addsitedir(site)
                    added = True
                above = ''
                break
        above, last = os.path.dirname(above), above
        if above == last:
            break
    if added:
        importlib.invalidate_caches()
    return added


# The builtins of every hosted namespace: one table for all apps (a copy each was most of an instance).
SCOPE = {**vars(builtins), '__import__': load, DRIVE: drive, WAIT: WAITING, BEGIN: BEGINS}


# Lever: a file whose last load took no longer than this (seconds) loads on the render thread, in
# the frame that first draws it: handing a small module to the loader costs more than running it.
# The first instance of a file, and any slower one, loads in the background (`background=True`).
INLINE = 0.0002
_loads, _loader = queue.SimpleQueue(), []


def load_later(run):
    """Run `run` on the one loader thread: instances load in turn, the render thread only queues."""
    if not _loader or not _loader[0].is_alive():
        def serve():
            while True:
                _loads.get()()
        _loader[:] = [threading.Thread(target=serve, name='gui_module load', daemon=True)]
        _loader[0].start()
    _loads.put(run)


def nowhere():
    """The corner of a view that draws straight into the host window: its coordinates are the host's."""
    return 0., 0.


class App:
    """One running instance of a module: its namespaces and what draws its frame."""

    def __init__(self, program):
        self.program, self.parameters, self.first = program, program.parameters, program.first
        # What one view execution calls with (draw_state, cache, values): `draw`, or the window function
        # itself when that is all there is (`start`).
        self.run = self.draw
        self.layout = None  # transient, while submitting a styled frame
        self.prepare_layout = False
        # frames: its own frame loops (generators); roots: a meltygui app's window functions (window_frame).
        self.frames, self.roots, self.exits, self.refresh, self.modules = [], [], [], [], {}
        self.colors, self.made = {}, {}     # made: its own shims, by maker (SHIMS)
        self.fonts, self.guests = None, []  # its font atlas once it asked for its io (Fonts); its io and style (Guest)
        # wake: thread safe, from the app's threads and timers: `probe` then decides whether the view runs.
        # show: thread safe, the view runs (a background load ended); again: the next frame, from its own draw.
        # wait: seconds asked by an event wait that went through its shim, until `step` takes it.
        # state: the hosting view's draw_state; room: the height its body was called with (extent).
        self.namespace = self.error = self.wake = self.show = self.again = self.wait = self.timer = self.state = None
        self.room = None
        # ready: loaded without error and with something to draw. follow: its polls ask for the next frame.
        # held: `probe` left a loop where it begins a frame, for the view run it asked for.
        self.loaded = self.ready = self.closing = self.follow = self.held = False
        self.children = 0       # child windows the app has open
        self.runs = 0           # its draws so far: a window's bookkeeping starts afresh with each (Imgui.begin)
        self.top = None         # its foreground draw list (Top), once it asked for one
        # origin: the view's corner in the host window (a legacy root is pinned there, `draw_legacy`);
        # shows: a popup or tooltip showed in this run (Imgui.begin_popup).
        self.origin, self.shows = nowhere, False

    def extent(self):
        """The app's window size: the room the view's body is laid out in. For a view that wraps that is
        what its parent has for it, not its own size, which is the app's content's."""
        state = self.state
        if state is None:
            return 1, 1
        return max(int(state.width), 1), max(int(self.room or state.height), 1)

    def fail(self):
        self.error, self.ready = traceback.format_exc(), False

    def start(self, args, wake=None, again=None, background=False, show=None):
        """Run the module up to where its frame loop starts. With `background`, on the loader
        thread unless the file is known to load fast (INLINE); `show` then reports the end."""
        program = self.program
        # The main file is a module under a name of its own, not the host's '__main__': inspect, pickle
        # and dataclasses find its classes there. The first instance of a file holds the name.
        module = types.ModuleType(MAIN_NAME + program.code.co_filename)
        sys.modules.setdefault(module.__name__, module)
        self.namespace = module.__dict__
        self.namespace.update({'__file__': program.code.co_filename, ARGS: args, APP: self, DRAWN: False,
                               '__builtins__': SCOPE})
        self.wake, self.again, self.show = wake, again, show
        self.prepare_layout = self.layout is not None
        if background and (program.seconds is None or program.seconds > INLINE):
            load_later(self.load_module)
        else:
            self.load_module(None)

    def load_module(self, wake=UNSET):
        """The module's own code, timed; `wake` defaults to the app's `show` (a background load reports its end)."""
        program, namespace, started = self.program, self.namespace, time.perf_counter()
        try:
            exec(program.code, namespace)
            if MAIN in namespace:
                self.frames.insert(0, namespace[MAIN]())
            elif not self.frames and not self.roots:
                raise SplitError(f'{program.code.co_filename}: nothing to draw (no frame loop calling '
                                 f'{" / ".join(WAIT_CALLS)} and no @os_window)')
            if not self.frames and len(self.roots) == 1:
                self.run = self.roots[0]
            if self.frames and self.prepare_layout:
                # Compile on the same loader as the program, before a frame runs.
                from meltygui.core.styling.layout_children import Children
                Children.hosted(namespace)
            self.ready = True
        except BaseException:
            self.fail()
        program.seconds = time.perf_counter() - started
        self.loaded = True
        if wake is UNSET:
            wake = self.show
        if wake is not None:
            wake()

    def step(self, stop=False, probe=False):
        """Each frame loop runs to its next event wait; `stop` makes that wait end its loop.
        With `probe`, a loop stops where it begins a frame instead (`held`).
        Returns the shortest wait they asked for, in seconds (None: none of them said)."""
        frames, wait = self.frames, None
        for guest in self.guests:
            guest.fresh()
        if self.fonts is not None:
            self.fonts.run += 1
        for loop in tuple(frames):
            try:
                if loop.gi_suspended:
                    asked = loop.send(stop)
                elif stop:              # never started: nothing of it to end
                    loop.close()
                    frames.remove(loop)
                    continue
                else:
                    asked = next(loop)
                if asked is BEGINS:
                    if probe:
                        self.held = True
                        continue
                    asked = loop.send(stop)
            except (StopIteration, SystemExit, KeyboardInterrupt):
                frames.remove(loop)
            except Exception:
                frames.remove(loop)
                self.fail()
            else:
                if asked is not None and (wait is None or asked < wait):
                    wait = asked
        if self.wait is not None:       # a wait that went through its shim left its time here
            wait, self.wait = (self.wait if wait is None else min(wait, self.wait)), None
        if not frames and not self.roots:
            self.ready = False          # the app ended its own loop: nothing more to draw
        return wait

    def probe(self):
        """Render thread, outside the view (`cache.wake_if`): the app's wait ran out, or it was posted
        an event. Its loops run on from their wait. True when the view has to run: a loop began a
        frame and is held there, or the app ended, failed or cannot be probed. An iteration that
        only went back to waiting is over here, with its next wait asked for."""
        if not self.ready:
            return False
        program, namespace = self.program, self.namespace
        if self.held or self.state is None or not program.probes:
            return True
        wait = self.step(probe=True)
        if namespace[DRAWN]:        # it began a frame where nothing suspends it: not an app to probe
            program.probes = False
        if self.held or not self.ready or self.error is not None or namespace[DRAWN]:
            return True
        self.sleep(wait, self.wake)
        return False

    def draw(self, draw_state, cache, values=None):
        """One view execution: window functions run; a frame loop runs to its next event wait."""
        for frame in self.roots:
            frame(draw_state, cache, values)
        if self.frames:
            colors, namespace, pushed = self.colors, self.namespace, 0
            if colors:
                import meltygui_imgui as imgui
                from meltygui.hdr_color import style_color
                for index, value in colors.items():
                    imgui.push_style_color(index, *style_color(*value))
                pushed = len(colors)    # counted now: the app's setup may set colours during this run
            # The app's first font is its default, as ImGui's is: what it draws without a push of its own.
            font = self.fonts.added[0].handle() if self.fonts is not None and self.fonts.added else None
            if font is not None:
                import meltygui_imgui as imgui
                imgui.push_font(font)
            try:
                self.held = False
                self.runs += 1
                wait = self.step()
                # Setup, or an idle iteration, drew nothing and the view needs a frame: the app
                # is told its window wants a redraw, as GLFW would, and runs once more.
                if not namespace[DRAWN] and self.ready:
                    for refresh in self.refresh:
                        refresh(None)
                    wait = self.step()
                namespace[DRAWN] = False
                top = self.top
                if top is not None and top.calls and not self.children:
                    self.overlay(top.calls)
            finally:
                if self.children:
                    # The app raised inside a child window: close it, so the error shows instead of the host asserting.
                    import meltygui_imgui as imgui
                    while self.children:
                        self.children -= 1
                        imgui.end_child()
                if font is not None:
                    imgui.pop_font()
                if pushed:
                    imgui.pop_style_color(pushed)
            if self.shows:
                # A popup or tooltip is shown for the frames it is submitted in: the view runs in the next one.
                self.shows = False
                if self.again is not None:
                    self.again()
            if wait is not None and (wait > 0 or self.follow) or self.timer is not None:
                self.sleep(wait)
            return wait

    def overlay(self, calls):
        """Draw what the app put on its foreground list: in a child window the size of the view,
        begun after the app's own, so it is the last of the view's draw lists. Lever: `flags`, the child shows and nothing else."""
        import meltygui_imgui as imgui
        shim = self.made[Imgui]
        flags = (imgui.WINDOW_NO_INPUTS | imgui.WINDOW_NO_BACKGROUND | imgui.WINDOW_NO_SCROLLBAR
                 | imgui.WINDOW_NO_SCROLL_WITH_MOUSE | imgui.WINDOW_NO_NAV | imgui.WINDOW_NO_FOCUS_ON_APPEARING)
        x, y = imgui.get_cursor_pos()
        imgui.set_cursor_pos((0, 0))
        try:
            shim.begin_child('##foreground', *self.extent(), False, flags)
            draw = imgui.get_window_draw_list()
            for name, args, kwargs in calls:
                getattr(draw, name)(*args, **kwargs)
            shim.end_child()
        finally:
            calls.clear()
            imgui.set_cursor_pos((x, y))

    def sleep(self, wait, again=None):
        """Ask the host for what the app's wait of `wait` seconds wants: a `wake` when it runs out,
        `again` (the app's own: a view run on the next frame) after a poll. Lever: `live` (gui_module)."""
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None
        if self.wake is None or wait is None or not self.frames:
            return
        if wait <= 0:
            if self.follow:
                (again or self.again)()
        elif wait != float('inf'):
            self.timer = threading.Timer(wait, self.wake)
            self.timer.daemon = True
            self.timer.start()

    def close(self):
        """Terminate: end the loops, run the module's cleanup, release its namespaces."""
        if self.namespace is None or not self.loaded:
            return
        if self.timer is not None:
            self.timer.cancel()
        self.closing = True
        _legacy.pop(self, None)
        # A loop waiting on another (join) ends on the pass after it.
        for _ in range(len(self.frames) + 1):
            self.step(stop=True)
        for loop in self.frames:
            loop.close()
        for leave in reversed(self.exits):
            try:
                leave()
            except Exception:
                self.fail()
        for module in self.modules.values():
            if APP in module.__dict__:      # its own file, not an ordinary module kept for it (`load`)
                if sys.modules.get(module.__name__) is module:
                    del sys.modules[module.__name__]
                module.__dict__.clear()
        name = self.namespace.get('__name__')
        if getattr(sys.modules.get(name), '__dict__', None) is self.namespace:
            del sys.modules[name]
        self.namespace.clear()
        self.__init__(self.program)


def differs(before, after):
    if before is after:
        return False
    try:
        return bool(before != after)
    except (TypeError, ValueError):
        return True


# (path, options): view. The same file with the same options is one view function, so a module
# that hosts itself, or is hosted from many places, binds once.
_views = {}


def gui_module(path, *, background=True, live=None, **decoration):
    """A @gui view that runs the standalone ImGui app at `path`.

    Call it like any view: `view(value, name=..., <parameter>=...)`: each keyword
    goes to the module global of that name, `value` to the file's first one. Every
    call site (name / key) is its own running app. `live`: None follows the app
    (see the module text), True redraws every frame, False only on the host's
    invalidation and the app's timed waits. `decoration` is @gui's.
    """
    if type(path) is not str:
        path = str(path)
    try:
        known = (path, background, live, *decoration.items())
        view = _views.get(known)
    except TypeError:       # an unhashable option: this view is its own
        known = view = None
    if view is not None:
        return view
    label = os.path.basename(path)
    decoration.setdefault('state_id', f'gui_module:{path}')
    no_save = (*decoration.pop('no_save', ()), 'app')
    inject = {**decoration.pop('inject', {}), 'app': lambda: App(program(path))}

    def start(app, values, input_value, cache):
        """First call, or the first one after the view was retired: a fresh run."""
        chosen = app.program
        args = {name: values[name] for name in chosen.parameters if name in values}
        if input_value is not None and chosen.first is not None:
            args[chosen.first] = input_value
        wake = again = show = None
        if cache is not None and cache.stack:     # an immediate view (use_cache=False) has no node
            node = cache.current
            cache.on_retire(node, app.close)
            show, again = functools.partial(cache.wake, node), functools.partial(cache.wake_next, node)
            wake = functools.partial(cache.wake_if, node, app.probe)

            def origin():
                (left, top), (x, y) = cache.origin, cache.position(node)
                return left + x, top + y
            app.origin = origin
        app.follow = chosen.blocks if live is None else bool(live)
        app.start(args, wake, again, background and wake is not None, show)

    # The per run path: keep it to dictionary stores and one call into the app.
    @gui(inject=inject, no_save=no_save, **decoration)
    def view(input_value=None, draw_state=None, cache=None, app=None, **values):
        namespace = app.namespace
        if namespace is None:
            start(app, values, input_value, cache)
            namespace = app.namespace
        if app.ready:
            # **values also carries the view's own named values (VIEW_VALUES), which are not parameters.
            for name in app.parameters:
                if name in values:
                    namespace[name] = values[name]
            first = app.first
            if input_value is not None and first is not None:
                namespace[first] = input_value
            before = namespace.get(first)
            app.state = draw_state
            app.room = values.get('height')
            try:
                if app.layout is None or not app.frames:
                    app.run(draw_state, cache, values)
                else:
                    layout, scope = app.layout
                    layout.hosted(scope, app, draw_state, cache, values)
            except Exception:
                app.fail()
            if app.error is None:
                after = namespace.get(first)
                if after is not before and differs(before, after):
                    return True, after
                return
        import meltygui_imgui as imgui
        if not app.loaded:
            imgui.text(f'Loading {label}')
        elif app.error is not None:
            from meltygui.view.common.error_view import show_error
            show_error(f'{label} failed\n{app.error}', cache)

    if known is not None:
        _views[known] = view
    return view
