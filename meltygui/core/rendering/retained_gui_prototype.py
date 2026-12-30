"""Retained @gui graph with explicit invalidation and tracked reads.

Rust owns graph reconciliation, dirty scheduling, result mailboxes, command
storage, texture allocation and GL replay. This bridge owns Python callables,
draw capture scopes in the host ImGui context and retained input invalidation.
Cache boundaries accept a constrained width and fixed or measured height.
"""
from contextlib import contextmanager
from collections import deque, OrderedDict, defaultdict
from pathlib import Path
from types import FunctionType
from typing import Callable, NamedTuple
import math
import inspect
import time

from meltygui.core.rendering.gui_size import FILL, FILL_FROM, UNBOUNDED, canvas as _canvas
from meltygui.core.rendering.gui_prototype import (
    _bind_native, _new_native, _renderer_name, _check_position_arguments, _view_call, ABSENT, FILLED, VIEWS, positional)
from meltygui.core.rendering.gui_imgui_input import ImGuiInput
from meltygui.core.input.event import Event, QUIET, WHEEL
from meltygui.core.styling import relative_style
from meltygui.core.rendering.keyed import KeyPath



class _ScrollRegion(NamedTuple):
    move: Callable[[float], bool]
    rect: tuple


class _Here(NamedTuple):
    x: float
    y: float
    width: float
    height: float

    def __call__(self, x, y):
        return self.x + x, self.y + y


_SCALARS = (str, int, float, bool, type(None))


def _same(a, b):
    """Cheap argument semantics: exact primitives by value, objects by identity."""
    return a is b or (type(a) is type(b) and type(a) in _SCALARS and a == b)


# Lever: the longest string still treated as a path. A longer one is a value
# (a whole file's text): aliasing it by content would copy and hash it on
# every declaration, so it aliases by identity like any other object.
PATH_ALIAS = 4096


def _alias(value):
    if isinstance(value, Path) or (isinstance(value, str) and len(value) <= PATH_ALIAS):
        return 'path:' + str(value)
    # A view that was passed nothing is tracked with the ones passed None, as when both were None.
    return f'object:{id(None if value is ABSENT else value)}'


def _references(value, arguments, keys):
    """Aliases for the primary input and caller-supplied data, without traversing containers."""
    refs = [_alias(value)]
    for name in keys:
        if name not in FILLED and type(obj := arguments[name]) not in _SCALARS:
            refs.append(_alias(obj))
    return refs


# Absent tint, distinct from every caller value including None.
_MISSING = object()
# Background of a view without a tint: transparent.
_CLEAR = (0., 0., 0., 0.)


MIN_WIDTH = 1.0     # px a view with no room left is drawn at: the narrowest cache texture
INFINITE = float('inf')
# Lever: the parameters exempt from a new declaration. A call that differs from the remembered one
# only in their values is placed again (`_placed`) and keeps the rest of its resolution: what kind
# of view it is, its other arguments, its identity. They are also the ones that do not run a
# body by themselves. A parameter belongs here when the state holds it and `_settle` writes it.
PLACED = ('left', 'top', 'width', 'height', 'scroll_offset', 'content_offset')
SIZED = frozenset(('left', 'top', 'width', 'height'))  # None selects flow for positions and wrap for sizes
NOTHING = {}
# Lever: the size of a filling view that has no parent to fill: a floating window or popup, a root
# without a host. (FILL and WRAP, what a size can be besides pixels: gui_size.py.)
UNSIZED = (300., 100.)


def _fills(size):
    return size is not None and FILL_FROM <= size < INFINITE      # infinity is a caller's bug, not a size
# Levers of the double render mark (`RetainedGui._doubles`): how long it stays after the view last ran
# twice in a frame (seconds), its colours (r, g, b, a), the outline's thickness, and the tag's
# text, text scale and padding (px).
DOUBLE_HOLD = 1.0
DOUBLE_RED = (0.95, 0.10, 0.10, 1.0)
DOUBLE_INK = (1.0, 1.0, 1.0, 1.0)
DOUBLE_LINE = 2.0
DOUBLE_TAG = 'double render'
DOUBLE_SCALE = 0.8
DOUBLE_PAD = 3.0


def _axis(state, initial, name, default):
    """The local coordinate the next declaration will use, before sizing the view."""
    if name in initial and state._peek(name) is None:
        return initial[name]
    return state._local(name, default)


def _pane_position(start, cursor, offset):
    if offset is not None:
        return start + offset
    # The cursor is float32. Keep the solver's exact edge on untouched axes.
    return start if abs(cursor - start) < .001 else cursor


def _sized(func, state, width, height, automatic):
    """The size a declaration asks for. An automatic height is the one measured last; a size with
    no room left is floored and one that is no size is refused (`_fit_size`)."""
    if automatic:
        height = state._peek('height', 0.) or 0.
    if not (MIN_WIDTH <= width <= 8192. and 0. <= height < INFINITE):
        width, height = _fit_size(func, width, height)
    return width, height


def _settle(func, state, caller, initial, left, top, width, height, minimum, maximum, bar=0., placement=None):
    """Resolve a rectangle on first declaration and subsequent placements. The caller
    wins over saved values, which win over defaults. Translate positioned axes last."""
    state.configure({'width': width, 'height': height, 'left': left, 'top': top,
                     'scroll_offset': (0., 0.), 'content_offset': (0., bar)}, caller, initial, placement)
    width, height = state._peek('width'), state._peek('height')
    if not (MIN_WIDTH <= width <= 8192. and 0. <= height < INFINITE):
        width, height = _fit_size(func, width, height)
    return float(state._peek('left')), float(state._peek('top')), float(width), min(maximum, max(minimum, float(height)))


def _fit_size(func, width, height):
    """The size a view is declared with. A caller that has run out of room (`width - left - PAD` in a
    narrow window) gets the smallest view, not an exception: MIN_WIDTH wide, or no height. Only a
    size that is no number at all, or wider than a cache texture, is the caller's bug."""
    if not (math.isfinite(width) and math.isfinite(height)) or width > 8192:
        raise ValueError(f'{func.__qualname__}: width must be finite and at most 8192, height finite '
                         f'(got width={width}, height={height})')
    return max(width, MIN_WIDTH), max(height, 0.)


class _Call:
    """A definition's declaration inputs in one window. The slow path resolves new calls."""
    __slots__ = ('cache', 'renderer', 'names', 'first', 'generation', 'now', 'context_stamp', 'font_here',
                 'resolve', 'me')

    def __init__(self, cache, func, renderer, resolve, me):
        self.cache, self.renderer, self.resolve, self.me = cache, renderer, resolve, me
        self.names, self.first = positional(func)
        self.generation = 0
        self.now, self.context_stamp = relative_style.NOW, relative_style.STAMP
        self.font_here = getattr(cache.imgui, 'style_font', None) or int


class _Binding:
    """One view identity: the definition's shared native engine, this
    identity's handle and state. The native declaration table remembers the
    identity's last resolved call under the same handle."""
    __slots__ = ('native', 'renderer', 'call', 'func', 'state', 'unique', 'handle')

    def __init__(self, native, renderer, func, state, unique, handle):
        self.native, self.renderer, self.func = native, renderer, func
        # The native renderer the executor calls directly.
        self.call = renderer.__gui_native__
        self.state, self.unique, self.handle = state, unique, handle


class RetainedGui:
    _inspected = None  # Also covers open windows when the runtime is hot-swapped.
    _inspections = None
    _refresh_inspect = False

    def __init__(self, *, graphics=True, state_registry=None, calibration=True, input=ImGuiInput,
                 texture_bytes=None):
        # Lever: bytes of node textures the GPU cache may hold (None: the native default).
        self.texture_bytes = texture_bytes
        self.imgui = None
        # The binding's texture keepalive list, resolved on first capture.
        self._keepalive = None
        if graphics:
            import meltygui_imgui as imgui
            self.imgui = imgui
            # A child's room in its parent's layout: the binding tells it from what a body lays out itself.
            self.child_dummy = imgui.child_dummy if hasattr(imgui, 'child_dummy') else imgui.dummy
            if not hasattr(getattr(imgui, 'DrawCapture', None), 'begin_view'):
                raise RuntimeError(
                    'The retained GUI prototype requires meltygui-imgui 2.0.5 with DrawCapture.begin_view. '
                    'Install the matching binding wheel into the Python environment running '
                    'this app; rebuilding the Rust extension does not update the binding. '
                    'See docs/GUI_PROTOTYPE.md for setup instructions.')
        from meltygui.core.rendering._gui_native import RetainedGraph, Identities, Declarations
        self.identities = Identities(state_registry)
        self.uniques = {}
        self.caller_keys = {}
        self.graph = RetainedGraph()
        self._windows = {}  # Cache -> immediate root arguments, shared by one desktop window tree.
        # Remembered resolutions of repeated declarations, declared natively.
        self.declared = Declarations(self.graph, self.identities, self.imgui)
        self.declared.exempt(PLACED)
        self.graphics = graphics
        self.gpu = None
        from meltygui.core.rendering.gui_calibration import Calibration
        self.calibration = Calibration(enabled=graphics and calibration)
        from meltygui.core.runtime.toggles import Toggles
        self._toggles = Toggles
        self._auto_cache = Toggles.Rust.auto_cache
        self._glass_windows = set()
        self._scene = self._scene_key = None
        self._scene_dirty = False
        from meltygui.core.rendering.gui_cache_policy import RasterPolicy
        self.raster_policy = RasterPolicy()
        self.bakes = None       # the font atlas bake the retained packets were recorded against (`flush`)
        self.stack = []
        self.records = {}
        self.bindings = {}
        self.scroll_tiles = OrderedDict()
        self.capture_children = defaultdict(set)
        self.capture_info = {}
        self.scroll_tile_bytes = 0
        self.max_scroll_tiles = 256
        self.scroll_tile_budget = 32 * 1024 * 1024
        self._scroll_tile_revision = 0
        self._eviction_inputs = None
        self.invocations = {}
        # Node to its identity binding, so retirement can drop the memoized call.
        self.declarations = {}
        # Per-definition [runtime, renderer] pairs, emptied by close().
        self.shared_natives = []
        self.regions = {}
        self.staged_regions = {}
        # Node to what `send` and the hit regions left for its next run: its `view_events`.
        self.events = {}
        # Node to its Event (core/input/event.py): the views whose body takes `event`, made as each
        # first runs (`_input`), and the ones declared `listen=()`, which share QUIET. A view in here
        # runs for what its Event was told, never for raw samples. Empty until an app has one.
        self.inputs = {}
        # The views whose Event was told something they have not run for yet (`ImGuiInput.wake`).
        self.fresh = set()
        # Views declared with `cursor=`: node to the pointer shape over it.
        self.cursors = {}
        # Views a worker thread asked to run again (`wake`), drained by flush().
        self.woken = deque()
        # Next-frame requests in order. True holds a late resize through this frame's final flush.
        self.later = {}
        # The baseline spans input, root declarations, retirement and the final flush.
        # Outside a frame (including a direct graph) there is no execution history to check.
        self.due, self.since, self.hosted = {}, None, False
        self.confirming = False
        # Under a host with a tree, what runs every view (a bake of the font atlas, a rule that was
        # written) counts an epoch instead of marking them all (`_renew`): `atlas` is the epoch as
        # each view call compares it (with the font around the call: the wrapper's `around`), so a
        # view runs again where it is declared, with the views inside it. `drawn` is Executor.runs
        # when the epoch began: a view that ran since has it.
        self.epoch = self.atlas = self.drawn = 0
        # While input runs, remember how many queued requests predate it.
        self.before_input = None
        # For threads without the interpreter (`waker`): what hands out their handles, and what
        # turns the tokens they queued into `wake` calls. None until a view asks for a waker.
        self.wakers = self.drain = None
        self.renderers = []
        self.captures = {}
        # The relative styles of this surface (`@style`, core/styling/relative_style.py): it makes the
        # captures, which hand their draw lists to it, and moves a tint with its level.
        self.levels = relative_style.Styles(self)
        self.states = {}
        self.backgrounds = {}
        self.texture_refs = {}
        # Set by melty_colors(): the raster follows the host's glyph settings each frame.
        self.melty = False
        self.auto_layout = False
        self.reporting = False  # An error in the diagnostic itself must not open another window.
        self.error_pins = {}
        self.request_frame = None
        # Node to when (time.monotonic) its view last ran more than once in a frame: `_doubles` marks it.
        self.doubled = {}
        # Node to the callback its view registered with on_retire().
        self.retiring = {}
        self.scroll_handlers = {}
        self.through = set()
        self.root_ids = set()
        self.origin = (0, 0)
        self.hover = None
        self.drag = None
        self.closed = False
        self.frame_roots = None
        self._last_pointer = None
        self._frame_started = None
        self.layout_log = deque(maxlen=64)
        # `input` decides which views execute for pointer and keyboard input.
        self.imgui_input = input(self)
        # Who has the keyboard, and the open temporary popups (`popup=` on a call).
        from meltygui.core.input.focus import Focus
        self.focus = Focus(self)
        from meltygui.core.rendering.gui_layout_prototype import GuiGeometry
        self.geometry = GuiGeometry(self)
        # Runs one view execution natively over these same dictionaries and
        # calls the hooks below (_layout_begin, _background, ...) for the rest.
        from meltygui.core.rendering._gui_native import Executor
        from meltygui.core.rendering.gui_imgui_input import _NO_CLAIM
        self.executor = Executor(self, self.graph, graphics, self.imgui_input, self.stack, self.events,
                                 self.inputs, self.fresh,
                                 self.backgrounds, self.texture_refs, self.staged_regions, self.regions,
                                 self.capture_info, self.geometry.changes, self.imgui_input.right_active,
                                 self.imgui_input.pointer_claims, self.imgui_input.active, _NO_CLAIM, _CLEAR)
        self.executor.set_origin(self._origin)
        self.executor.set_auto_cache(self._auto_cache)
        # A dirty child declared from its remembered call runs there directly.
        self.declared.set_executor(self.executor)

    @property
    def origin(self):
        """Where presentation places this cache's content; captures follow it."""
        return self._origin

    @origin.setter
    def origin(self, value):
        self._origin = value
        executor = getattr(self, 'executor', None)
        if executor is not None:
            executor.set_origin(value)

    @property
    def costs(self):
        """Immutable local cost snapshot; CPU and GPU estimates stay separate."""
        return self.calibration.snapshot

    @property
    def current(self):
        return self.stack[-1]

    def associate(self, value, node=None):
        self.graph.associate(node or self.current, _alias(value), ABSENT if value is None else value)

    def _join_window(self, parent, value, arguments, retained):
        # Immediate roots have no graph node. Track their arguments with the same alias rules.
        if self._windows is not parent._windows:
            self._windows = parent._windows
            self._windows.setdefault(parent, ())
        self._windows[self] = () if retained else _references(value, arguments, arguments)

    def invalidate(self, value):
        """Objects, paths, functions and returned native drawstates are aliases."""
        self.geometry.frozen.clear()
        definition = value.__dict__.get('__gui_definition__') if isinstance(value, FunctionType) else None
        if definition is not None:
            value = definition[0]
        count = self._invalidate(value)
        if count and self.request_frame:
            self.request_frame()
        return count

    def _invalidate(self, value, sender=0):
        """Notify each window that receives this value."""
        alias = _alias(value)
        if self._windows and type(value) not in _SCALARS and not isinstance(value, (FunctionType, Path)):
            for cache, inputs in self._windows.items():
                if cache is not self and (cache._readers(alias) or alias in inputs):
                    cache.geometry.frozen.clear()
                    if cache.request_frame:
                        cache.request_frame()
        return self._readers(alias, sender)

    def _readers(self, alias, sender=0):
        if self.hosted and not sender and (self.since is None or self.before_input is not None and not self.stack):
            peers = self.graph.peers(alias)
            self.woken.extend(peers)
            return len(peers)
        # Before the first body runs, every reader can still run together in the native graph.
        if self.since is None or (not self.stack and self.executor.runs == self.since):
            return self.graph.invalidate(alias, sender)
        count = 0
        for peer in self.graph.peers(alias):
            if peer == sender:
                continue
            self._schedule(peer)
            count += 1
        return count

    def invalidate_node(self, node):
        """Schedule on the render thread. False means deferred to the next frame or already retired."""
        if node not in self.records:
            return False
        if self.hosted and self.since is None:
            self.wake(node)
            return True
        if not self._schedule(node):
            return False
        self.geometry.frozen.discard(node)
        if self.since is None and self.request_frame:
            self.request_frame()
        return True

    def invalidate_id(self, unique):
        self.invalidate_node(unique)

    def _defer(self, node):
        if self.since is None or (node not in self.stack and not self.executor.ran_since(node, self.since)):
            return False
        self.wake_next(node)
        return True

    def with_callers(self, enabled: bool = True) -> None:
        """Keep live Python callers on the stack when this view or a child wakes.

        Use this for manual requests. Right-click Inspect manages its own callers.
        Later wakes run through the enclosing views in the same desktop
        window, including melty_window=True. Pass False to stop. A request
        after the call site has passed waits for the next frame.
        """
        if self._inspected is None:
            if not enabled:
                return
            self._inspected, self._callers = set(), set()
        # An immediate host has no retained node. Its children have parent 0.
        node = self.current if self.stack else 0
        if enabled and node not in self._inspected:
            self._inspected.add(node)
            self._add_callers(node)
        elif not enabled and node in self._inspected:
            self._remove_callers((node,))

    def inspect_drawing(self, node, point=None):
        """Start or dismiss just this view's inspection. Node 0 is the immediate root."""
        if self._inspections is None:
            self._inspections = {}
        previous = self._inspections.pop(node, None)
        if previous:
            previous.close()
        if point is not None:
            from meltygui.core.rendering.gui_inspection import Inspection
            self._inspections[node] = Inspection(self, node, point)
        if self._inspected is None:
            self._inspected, self._callers = set(), set()
        self._remove_callers(())

    def _add_callers(self, node):
        while node and node not in self._callers:
            self._callers.add(node)
            node = self.graph.parent(node)

    def _remove_callers(self, nodes):
        self._inspected.difference_update(nodes)
        self._callers.clear()
        for node in self._inspections or ():
            self._add_callers(node)
        for node in self._inspected:
            self._add_callers(node)

    def _dragged_inspector(self):
        gesture = self.geometry.gesture
        if gesture and self._inspections and self.focus.stack:
            popup = self.focus.stack[-1]
            if popup.parent in self._inspections and any(
                    owner == popup.node for _, _, owner in gesture['targets'].values()):
                return popup.node
        return None

    def _inspection_popup(self, node):
        return self._inspections and any(p.node == node and p.parent in self._inspections for p in self.focus.stack)

    def _needs_callers(self, node):
        # Explicit live callers include their whole subtree. A result's readers
        # can run independently until an edit requests a fresh execution.
        if node in self._callers:
            return True
        while node:
            if node in self._inspected:
                return True
            if self._inspection_popup(node):
                return False
            node = self.graph.parent(node)
        return 0 in self._inspected

    def _prepare_callers(self):
        graph = self.graph
        # The native fast path would run an inspected child without entering _execute.
        for node in self._inspections or ():
            if node:
                self.declared.forget(self.declarations[node].handle)
        # Input, worker wakes and wake_next meet here, before any root declaration.
        for node in self.due:
            if node in self.records and self._needs_callers(node):
                graph.invalidate_node(node)
        for node in graph.dirty_nodes():
            if node in self.geometry.frozen or not self._needs_callers(node):
                continue
            while (node := graph.parent(node)):
                graph.invalidate_node(node)

    def _hold_call(self, node):
        if not self._needs_callers(node):
            return False
        # The last flush found work after the call site passed. Keep the event
        # for the next tree, even if another root flushed in the meantime.
        if self.before_input is None and self.frame_roots is None:
            self.wake_next(node)
        return True

    def _schedule(self, node):
        """Mark a view at its earliest opportunity. Layout can keep it frozen during a drag."""
        if self._defer(node):
            return False
        if self.before_input is not None and not self.stack and node not in self.fresh:
            # Keep unrelated raw ImGui input free to resolve pointer ownership before layout.
            self.woken.append(node)
        else:
            self.graph.invalidate_node(node)
        return True

    def wake(self, node):
        """A worker can wake a view when its result arrives. Use wake_if for a conditional wake."""
        self.woken.append(node)
        if self.request_frame:
            self.request_frame()

    def wake_if(self, node, check):
        """Thread safe, like `wake`, for a view that may have nothing new to
        draw: `check()` is called on the render thread at the frame loop's
        next turn (`glfw_utils.ask`), outside any view and without a frame.
        Only if it returns true is this `wake(node)`, which asks for one."""
        from meltygui.core.windowing import glfw_utils
        self.drain = glfw_utils.drain_wakes     # a host without a frame loop asks at its next flush

        def asked():
            if node in self.records and check():
                self.wake(node)
        glfw_utils.ask(asked)

    def wake_next(self, node):
        """Run `node` again on the next host frame: for a view that animates
        itself. Render thread only. Unlike `wake`, a call made while the view
        runs is not served by this frame's later flush, and the next frame
        serves it only after the host's tree has run (`frame`), for a view
        nothing else ran by then: its caller may have a new size or value for
        it, and a run ahead of that would be a second one in the frame (which
        also appends to its child windows)."""
        if self.since is not None and node in self.later:
            return
        self.later.setdefault(node, False)
        if self.request_frame:
            self.request_frame()

    def _take_later(self):
        """The frame's input pass begins: what asked for this frame (`wake_next`) waits for the tree
        (`frame`), so a view its input or its caller also runs still runs once. A host that never
        declares through `frame` has no tree to wait for: there it runs with the input."""
        # A frame after the app's first push (Styles.refresh): the recorders are swapped here, ahead
        # of the input pass, so a view the input runs has one and the tree leaves it alone.
        self.since = self.executor.runs
        if self.hosted:
            self.before_input = len(self.woken)
            # Give independent result readers a chance to propose edits before
            # the application runs. The normal queue skips a reader that ran.
            if self._inspections and self.before_input:
                for popup in self.focus.stack:
                    if popup.parent in self._inspections and popup.node in self.woken:
                        self.graph.invalidate_node(popup.node)
            self.confirming = self.graph.confirm(self.graphics)
            self._renew()
        if self.later:
            if self.hosted:
                self.due.update(self.later)
            else:
                self.woken.extend(self.later)
            self.later.clear()

    def on_retire(self, node, callback):
        """Run `callback` once, on this thread, when `node`'s view is retired
        or the cache closes: where a view ends what its injected state runs.
        (The state itself can outlive the window in the session's registry.)"""
        self.retiring[node] = callback

    def waker(self, node):
        """`wake(node)` for a thread that never takes the interpreter lock:
        a (handle, token) pair it calls by C ABI (`glfw_utils.waker`). What
        it queues joins `woken` at the next flush, of any cache."""
        if self.wakers is None:
            from meltygui.core.windowing import glfw_utils
            self.wakers, self.drain = glfw_utils.waker, glfw_utils.drain_wakes
        return self.wakers(self, node)

    @contextmanager
    def frame(self, context=relative_style.ROOT):
        """Reconcile declarations made by the external, uncached host."""
        if self.frame_roots is not None:
            raise RuntimeError('nested retained host frame')
        if self._frame_started is None:
            self._frame_started = time.monotonic()
        self.identities.begin_frame()
        self.hosted = True
        queued, self.before_input = self.before_input, None
        if queued is None:
            # Tree-only hosts may never flush after declaring their roots.
            self.since = self.executor.runs
            if self.later:
                for node in self.later:
                    self.invalidate_node(node)
                self.later.clear()
            self._renew()
            self.graph.confirm(self.graphics)
        elif queued:
            # Input may have served an earlier request. New arrivals still need scheduling.
            for _ in range(queued):
                node = self.woken.popleft()
                if not self.executor.ran_since(node, self.since):
                    self.invalidate_node(node)
        if self.woken:
            self._wake_views()
        # A view follows its caller within a few frames of an edit the caller did not take (retained.rs, `SETTLE`).
        if self.graph.settle() and self.request_frame:
            self.request_frame()
        dragging = self._inspections and self._dragged_inspector()
        if self._refresh_inspect and not dragging:
            self._refresh_inspect = False
            for node in self._inspections:
                if node:
                    self.graph.invalidate_node(node)
        if self._inspected or self._inspections:
            self._prepare_callers()
        previous = self.root_ids.copy()
        self.frame_roots = set()
        self.regions.pop(0, None)
        # The font an immediate root's `@style` gives, for the text its body draws.
        self.levels.readers.pop(0, None)
        observer = None
        if self._inspections and not dragging:
            from meltygui.model.inspect_style_model import observe
            observer = observe(self._inspections.values())
        styled = False
        try:
            styled = (context is not relative_style.ROOT or bool(relative_style.STYLES)) and self.levels.enter(context)
            if self._inspections:
                if dragging:
                    # A pushed edge can resize any caller, including an enclosing inspector.
                    for popup in self.focus.stack:
                        if inspection := self._inspections.get(popup.parent):
                            inspection.held = self.invocations[popup.node][0]
                for inspection in self._inspections.values():
                    if inspection.callers and inspection.held is None:
                        inspection.recording.arm(inspection.callers)
            yield self
            if self.error_pins:
                from meltygui.view.common.frame_view import pins
                pins(self)
        except BaseException:
            for node in self.frame_roots - previous:
                self.graph.retire(node)
            self.root_ids = previous
            raise
        else:
            for node in previous - self.frame_roots:
                self.graph.retire(node)
            self.root_ids = self.frame_roots
        finally:
            if self._inspections:
                for inspection in self._inspections.values():
                    inspection.recording.pause()
                    inspection.held = None
                if dragging and not self._refresh_inspect:
                    self._refresh_inspect = 0 in self._inspections or any(
                        self.executor.ran_since(node, self.since) for node in self._callers)
            if observer is not None:
                observer.close()
            if styled:
                self.levels.leave()
            self.frame_roots = None
            if relative_style.EDITS[0] != self.levels.edits and self.request_frame:
                # A rule was written since this frame's input pass began: the next frame is its.
                self.request_frame()
            if self.due:
                # What asked for this frame (`wake_next`) and did not run with the tree or its input.
                ran, since = self.executor.ran_since, self.since
                self.woken.extend(node for node in self.due if not ran(node, since))
                self.due.clear()
            self._retire()

    def _renew(self):
        """Every view runs again after the atlas was repacked (a font was added: every packet holds
        glyphs of the old one) and after a rule was written (a source edit). Under a host with a
        tree each runs once in the frame, where it is declared and with the views inside it
        (`epoch`): its caller may have a new size, value or font for it (a slider that drives a
        font, a resize), which a run of them all ahead of the tree would not have had. Both are
        looked at where the frame's input pass begins (`_take_later`), so a view the input runs has
        the new atlas and rules, declares the views inside it anew and is left alone by the tree.
        A rule written later in a frame (an editor that saves in a body) is the next frame's: a
        view that ran before it would run a second time in this one."""
        again = self.levels.refresh(True)
        from meltygui.core.melty import Melty
        fonts = Melty.font_mgr
        if fonts is not None and fonts.bakes != self.bakes:
            self.bakes, again = fonts.bakes, True
        if again:
            self.epoch += 1
            self.atlas, self.drawn = (self.epoch & 0xFFFF) << 32, self.executor.runs
        # The binding knows the fonts of this bake: the font around a view call has a number (`around`).
        relative_style.baked(self.imgui)

    def gui(self, func=None, *, left=None, top=None, width=FILL, height=FILL, min_height=0, max_height=8192,
            inject=None, events=(), state_id=None, no_save=(), scroll=False, listen=None,
            cursor=None, through=False, **decoration):
        _check_position_arguments(decoration, no_save)
        if listen is not None and tuple(listen):
            raise TypeError(f'@gui(listen={listen!r}): events are no longer listed. Give the view an `event` parameter '
                            'and ask it (event.left_mouse_down(), event.is_hovered(): core/input/event.py); '
                            '`listen=()` remains, for a view that only paints.')
        if func is None:
            return lambda fn: self.gui(fn, left=left, top=top, width=width, height=height, min_height=min_height,
                                       max_height=max_height, inject=inject, events=events,
                                       state_id=state_id, no_save=no_save, scroll=scroll,
                                       listen=listen, cursor=cursor, through=through, **decoration)
        on_scroll = decoration.pop('on_scroll', None)
        decorated_left, decorated_top = left, top
        parameters = inspect.signature(func).parameters

        def position_default(name, decorated):
            parameter = parameters.get(name)
            if decorated is None and parameter is not None and parameter.default is not inspect.Parameter.empty:
                return parameter.default
            return decorated
        left, top = position_default('left', left), position_default('top', top)

        def refresh_positions():
            nonlocal parameters, left, top
            previous = (left, top)
            parameters = inspect.signature(func).parameters
            call.names, call.first = positional(func)
            left = position_default('left', decorated_left)
            top = position_default('top', decorated_top)
            if previous == (left, top):
                return
            # The high bits of the declaration stamp track edits to position defaults.
            call.generation = (call.generation + (1 << 48)) & 0xFFFFFFFFFFFFFFFF
            defaults = {name: value for name, value in (('left', left), ('top', top)) if value is not None}
            for node, (_, _, renderer_func) in self.records.items():
                if renderer_func is not func:
                    continue
                arguments = self.invocations[node][1]
                caller = {key: arguments[key] for key in self.caller_keys[node] if key in arguments}
                self.states[node].configure(defaults, caller, {})
                if left is None or top is None:
                    parent = self.graph.parent(node)
                    if parent: self.graph.invalidate_node(parent)
        renderer_name = _renderer_name(func, state_id)
        renderer_id = self.identities.renderer(renderer_name)
        definition = [func, func.__code__, refresh_positions]
        self.renderers.append(definition)
        graphics, imgui, bindings = self.graphics, self.imgui, self.bindings
        # One native runtime and compiled parameter plan for every identity of
        # this definition; each identity only adds its own state. close()
        # empties it so the native objects are released on the owning thread.
        shared = []
        self.shared_natives.append(shared)
        # This definition's renderer on the runtime of another definition, for the identities that one made
        # and this one draws now (`drawn`): runtime -> renderer.
        others = {}
        self.shared_natives.append(others)
        # The view itself, for its own body below. Not named there: a function that names itself is a cycle,
        # and what its body captured (a style, its rules) would wait for a collection. close() empties it.
        me = []
        self.shared_natives.append(me)

        def drawn(binding):
            """An identity another definition drew until now is this one's from here on: a style swapped the
            view that draws the thing. Its state stays the object it is, in the runtime that made it, so what
            the other view kept there is read by this one's parameters of the same name. What was remembered of
            the other's call is forgotten. (That call is never taken for this one's first: the body that makes
            it runs under another table of styles then, and has every call resolved in full: relative_style.py,
            `begin_view` and `Styles.call`.)"""
            self.declared.forget(binding.handle)
            native = binding.native
            if shared and shared[0] is native:
                renderer = shared[1]
            else:
                renderer = others.get(native)
                if renderer is None:
                    renderer = others[native] = _bind_native(native, func, inject=inject, events=events,
                                                             state_id=state_id, no_save=no_save, **decoration)
            binding.renderer, binding.call, binding.func = renderer, renderer.__gui_native__, func

        # Data defaults live on the renderer. Merging them into the call would hide an omitted argument.
        layout = {k: v for k, v in decoration.items() if k in FILLED or k == 'freeze_resize'}
        # The views whose body pushes a style (`with style(...)`): the views they call are told it below.
        levels = self.levels
        root_context, now = relative_style.ROOT, relative_style.NOW

        def resolve(input_value, kwargs, key, parent, around, stamp, outcome):
            identities, declared = self.identities, self.declared
            geometry, graph = self.geometry, self.graph
            kind = type(outcome)
            if key.__class__ is KeyPath:
                # A collection's key (keyed.py): what is remembered of the call is the text, as it always
                # was. Asked here and not above, where a call that is as it was has been finished: the
                # native side reads such a key as its text (identity.rs: Key::read, retained.rs: same_argument).
                key = kwargs['key'] = str(key)
            if kind is list and len(outcome) == 2 and (now[0].spaces or renderer_name in relative_style.DECORATED
                                                      or _fills(kwargs.get('width')) or _fills(kwargs.get('height'))):
                # A number replaced by FILL is no placement: the size is resolved from the parent.
                outcome, kind = outcome[0], int
            portal = popup = pane_flow = False
            placed = 0
            if kind is list and len(outcome) == 4:
                # Declared from the remembered resolution; continue below with
                # change detection, execution and placement.
                identity_handle, node, flags, resolved = outcome
                binding = bindings[identity_handle]
                state = binding.state
                arguments, x, y, w, h, auto_height, scrollable, extras, caller_keys = resolved
            elif kind is list:
                # Placed again: only parameters of PLACED differ from the remembered call (a
                # resize passes a new width on every frame). Its rectangle is settled anew, the
                # rest of the resolution stands.
                identity_handle, resolved = outcome
                binding = bindings[identity_handle]
                state = binding.state
                # (A size the call does not pass stands as it was resolved: one that fills is never placed again.)
                arguments, _, _, w, h, auto_height, scrollable, extras, caller_keys = resolved
                caller = {name: kwargs[name] for name in PLACED
                          if name in kwargs and (kwargs[name] is not None or name not in SIZED)}
                # (Only where no cursor is read, without a host: a flowed axis starts at the parent's corner.)
                for name in ('left', 'top'):
                    if name in kwargs and kwargs[name] is None: caller[name] = 0.
                w, h = _sized(func, state, kwargs.get('width', w), kwargs.get('height', h), auto_height)
                if 'width' in caller: caller['width'] = w
                if 'height' in caller: caller['height'] = h
                x, y, w, h = _settle(func, state, caller, kwargs.get('initial', decoration.get('initial', NOTHING)),
                                     0. if left is None else left, 0. if top is None else top, w, h,
                                     arguments['min_height'], arguments['max_height'])
                arguments = {**arguments, **caller, 'width': w, 'height': None if auto_height else h}
                if 'canvas' in arguments:
                    asked = arguments['canvas']
                    arguments['canvas'] = _canvas(kwargs.get('width', asked.width), kwargs.get('height', asked.height))
                declared.remember(identity_handle, kwargs, stamp, None, None, None, None,
                                  (arguments, x, y, w, h, auto_height, scrollable, extras, caller_keys), state)
                node, flags = graph.declare_view(parent, 0, identity_handle, input_value, arguments,
                                                 (x, y, w, -1. if auto_height else h), False, state, scrollable)
            else:
                identity_handle = outcome
                if 'popup' in kwargs:
                    # A temporary popup (core/input/focus.py): its value is the open event, and it is
                    # declared only while it is open. Closed, this lookup is all the call costs.
                    popup = True
                    if not self.focus.shown(identity_handle, kwargs.pop('popup')):
                        closed = self.focus.result(identity_handle, None if input_value is ABSENT else input_value)
                        return (*closed, None) if kwargs.get('return_extras') else closed
                binding = bindings.get(identity_handle)
                first = binding is None
                if first:
                    if not shared:
                        native = _new_native(graphics=graphics, identities=identities)
                        shared.extend((native, _bind_native(native, func, inject=inject, events=events,
                                                            state_id=state_id, no_save=no_save, **decoration)))
                    native, renderer = shared
                    unique = identities.unique(identity_handle)
                    binding = bindings[identity_handle] = _Binding(native, renderer, func, native.state(unique),
                                                                   unique, identity_handle)
                elif binding.func is not func:
                    drawn(binding)
                state = binding.state
                if 'window_pos' in kwargs or ('initial' in kwargs and 'window_pos' in (kwargs['initial'] or {})):
                    raise TypeError('@gui uses relative left and top, not window_pos')
                raw, kwargs = kwargs, kwargs.copy()
                kwargs.pop('key', None)
                portal = kwargs.pop('melty_window', False) or popup
                if popup and identity_handle not in self.focus.open:
                    # Each opening starts afresh: what is not saved returns to its default.
                    for name in no_save:
                        parameter = parameters.get(name)
                        if parameter is not None and parameter.default is not inspect.Parameter.empty:
                            setattr(state, name, parameter.default)
                scrollable = kwargs.pop('scroll', scroll)
                move = kwargs.pop('on_scroll', on_scroll)
                caller = dict(kwargs)
                if kwargs.pop('glfw_window', False):
                    raise NotImplementedError('This experiment implements internal windows; native child surfaces are not connected yet')
                initial = kwargs.pop('initial', decoration.get('initial', {}))
                extras = kwargs.pop('return_extras', False)
                w, h = kwargs.pop('width', width), kwargs.pop('height', height)
                asked = w, h
                minimum = kwargs.pop('min_height', min_height)
                maximum = kwargs.pop('max_height', max_height)
                if (not math.isfinite(minimum) or not math.isfinite(maximum)
                        or not 0 <= minimum <= maximum <= 8192):
                    raise ValueError('height bounds must satisfy 0 <= min_height <= max_height <= 8192')
                minimum, maximum = math.ceil(minimum), math.ceil(maximum)
                allocation = geometry.allocation(parent) if not portal else None
                context = now[0]
                px, py = kwargs.get('left', left), kwargs.get('top', top)
                # Old divider drags saved the whole solved cell as four overrides.
                # Only migrate unpositioned fills. A local edit can still move them later.
                if (first and allocation is not None and px is None and py is None and _fills(w) and _fills(h)
                        and SIZED.isdisjoint(initial) and SIZED.issubset(state._overrides())):
                    for name in SIZED:
                        state._reset_local(name)
                if graphics and not portal:
                    context = relative_style.position_context(context, renderer_name)
                    if 'left' not in kwargs:
                        px = _axis(state, initial, 'left', left)
                    if 'top' not in kwargs:
                        py = _axis(state, initial, 'top', top)
                # `left=None` / `top=None` on the call: that axis follows the flow, whatever position
                # the state holds (a window's, once the view is no window). Not passed, the held one stands.
                flowed = tuple(name for name in ('left', 'top') if name in raw and raw[name] is None)
                reads_cursor = bool(graphics and (parent or self.auto_layout) and (not portal or flowed))
                if reads_cursor:
                    x, y = imgui.get_cursor_screen_pos()
                else:
                    x, y = (0, 0)
                flow_x, flow_y = x, y
                if reads_cursor and not parent:
                    # The host's cursor is in surface coordinates, a root level view's in the root's space.
                    x, y = x - self.origin[0], y - self.origin[1]
                # A flow cursor includes the leading margin. Fill and wrap
                # measure from the same cursor before that translation.
                dx = dy = 0.
                if parent and graphics and now[0].spaces and not portal:
                    offset = getattr(imgui.core, '_margin_offset', None)
                    if offset is not None:
                        dx, dy = offset()
                automatic_width = automatic_height = None
                # The room a wrapping view is laid out in: its body's `width` / `height`.
                wrap_width, wrap_height = None, UNBOUNDED
                hosted = allocation is None and not portal and (parent or graphics)
                if allocation is not None:
                    ax, ay, aw, ah = allocation
                    x = _pane_position(ax, x if reads_cursor else ax, px)
                    y = _pane_position(ay, y if reads_cursor else ay, py)
                    # Tile bodies and views that fill a pane from its origin follow
                    # the solver directly. Everything else uses the remaining room.
                    pane_flow = parent not in geometry.tiles and not (
                        x == ax and y == ay and _fills(w) and _fills(h) and minimum == 0 and maximum == 8192)
                    if pane_flow:
                        wide = max(MIN_WIDTH, aw - (x - ax) + (dx if px is None else 0.))
                        tall = max(0., ah - (y - ay) + (dy if py is None else 0.))
                        if w is None: wrap_width = wide
                        elif _fills(w): w = wide
                        if h is None:
                            pane = geometry.cell_scope[0]
                            if pane.axis or not pane._wraps_across():
                                wrap_height = tall
                        elif _fills(h): h = tall
                    else:
                        x, y, w, h = allocation
                elif not hosted:
                    # Nothing to fill: a window, or a root without a host. One that wraps is laid
                    # out in what its parent has.
                    if _fills(w): w = UNSIZED[0]
                    if _fills(h): h = UNSIZED[1]
                    within = graph.constraints(parent) if parent else (UNSIZED[0], -1.)
                    if w is None: wrap_width = min(max(within[0], MIN_WIDTH), 8192.)
                    if h is None and within[1] >= 0: wrap_height = within[1]
                # FILL and WRAP are both resolved from the room the parent has: from the view's left /
                # top edge to the parent's right / bottom one. Measure from the local position
                # or the flow cursor. `automatic_*` is what the native memo
                # compares (declare.rs): the room right of / below the cursor. In a parent that is
                # as large as its content a filling view has nothing to fill: it wraps too.
                if hosted and (w is None or _fills(w)):
                    room = graph.constraints(parent)[0] if parent else imgui.get_content_region_available()[0] + x
                    automatic_width = room - x
                    span = min(max(room - (x - dx if px is None else px), MIN_WIDTH), 8192.)
                    if w is None or (parent and self.invocations[parent][1].get('width', 0.) is None):
                        wrap_width = span
                    else:
                        w = span
                if hosted and (h is None or _fills(h)):
                    room = graph.constraints(parent)[1] if parent else imgui.get_content_region_available()[1] + y
                    span = max(room - (y - dy if py is None else py), 0.)
                    if h is not None:
                        automatic_height = room - y
                        h = None if parent and room < 0 else span
                    elif not (parent and (room < 0 or graph.is_scrollable(parent))):
                        # Wrapping in a parent with a height of its own: that room. In a scroll
                        # view, or a parent that wraps too, nothing bounds it (UNBOUNDED).
                        automatic_height = room - y
                        wrap_height = span
                # Only positioned axes need a translation. The other axes follow the cursor.
                placement = None
                if graphics and not portal and (context.spaces or pane_flow):
                    l, t, _, _ = relative_style.placement(context)
                    if allocation is not None:
                        l, t = l + ax, t + ay
                    placed = (1 if px is not None else 0) | (2 if py is not None else 0)
                    placement = l, t, placed
                auto_height = h is None
                if wrap_width is not None:
                    # Until it is measured (and where it is not: no host), the width measured last.
                    w = min(state._peek('width', 0.) or wrap_width, wrap_width)
                w, h = _sized(func, state, w, h, auto_height)
                caller = {k: v for k, v in caller.items() if not (k in SIZED and v is None)}
                # The flow cursor as a caller's position: it outranks the held one.
                if 'left' in flowed: caller['left'] = float(x)
                if 'top' in flowed: caller['top'] = float(y)
                # A wrapping axis is the content's. As a caller's size it outranks what the state
                # holds for it (a size the user dragged to, or the layout wrote, while the axis was
                # a number), in the state and in what the body is given (`caller_keys`).
                if wrap_width is not None: caller['width'] = w
                if auto_height: caller['height'] = h
                # The state holds the size the view is drawn at, not an unusable one the caller computed.
                if 'width' in caller: caller['width'] = w
                if 'height' in caller: caller['height'] = h
                if popup and 'left' in caller and 'top' in caller and not flowed:
                    caller['left'], caller['top'] = self._fit(parent, caller['left'], caller['top'], w, h)
                if allocation is not None:
                    caller.update(width=w, height=h, left=px if placed & 1 else x, top=py if placed & 2 else y)
                x, y, w, h = _settle(func, state, caller, initial,
                                     float(x) if left is None else left, float(y) if top is None else top,
                                     w, h, minimum, maximum, 28. if portal and not popup else 0., placement)
                if placed and allocation is not None and (x != ax or y != ay) and parent not in geometry.tiles:
                    pane_flow = True
                arguments = {**layout, **kwargs, 'width': w, 'height': None if auto_height else h,
                             'min_height': minimum, 'max_height': maximum}
                if wrap_width is not None:
                    # Read by the executor (executor.rs): the body is laid out in `wrap_width` and the
                    # view is then as wide as what it drew.
                    arguments['width'], arguments['wrap_width'] = None, wrap_width
                if auto_height:
                    arguments['wrap_height'] = wrap_height
                if 'canvas' in parameters:
                    arguments['canvas'] = _canvas(*asked)
                if portal and not popup:
                    # Read by GuiGeometry.pinned: a window is the user's to resize along an axis the
                    # call does not size (a size on the definition is where it starts). A number on
                    # the call pins it there; None, from either, makes it as large as its content.
                    for name, size, held in (('width', asked[0], w), ('height', asked[1], h)):
                        if size is None:
                            arguments['fixed_' + name] = None
                        elif name in raw and not _fills(size):
                            arguments['fixed_' + name] = held
                if popup:
                    # Popup callers opt into movement and resizing independently.
                    arguments.setdefault('movable', False)
                    arguments.setdefault('resizable', False)
                caller_keys = tuple(caller)
                # The cursor only matters to an axis that neither the caller nor
                # a position default fixes, and to an automatic width.
                if not reads_cursor:
                    flow_x = flow_y = None
                else:
                    if (left is not None or 'left' in caller) and automatic_width is None and 'left' not in flowed: flow_x = None
                    if (top is not None or 'top' in caller) and automatic_height is None and 'top' not in flowed: flow_y = None
                # Layout cells and portals re-resolve every declaration: their
                # rectangle comes from the constraint solver, not these inputs.
                if portal or allocation is not None or (context.spaces and context.fixed_margin is None):
                    declared.forget(identity_handle)
                else:
                    # Also records the state geometry this call resolved to.
                    declared.remember(identity_handle, raw, stamp, flow_x, flow_y, automatic_width, automatic_height,
                                      (arguments, x, y, w, h, auto_height, scrollable, extras, caller_keys), state)
                node, flags = graph.declare_view(parent, 0, identity_handle, input_value, arguments,
                                                 (x, y, w, -1. if auto_height else h), portal, state, scrollable)
                if pane_flow and context.spaces and hasattr(graph, '_pane_clip'):
                    graph._pane_clip(node, (ax, ay, ax + aw, ay + ah))
                if move is not None:
                    self.scroll_handlers[node] = move
                elif self.scroll_handlers:
                    self.scroll_handlers.pop(node, None)
            if kind is not list:
                if placed:
                    levels.placed[node] = placed
                elif levels.placed:
                    levels.placed.pop(node, None)
            pending, dirty = flags & 1, flags & 2
            if ((now[0] is not root_context or node in levels.contexts or levels.lettered.get(node) != around)
                    and levels.call(node, around) and self._schedule(node)):
                dirty = True
            invocations = self.invocations
            previous = invocations.get(node)
            if previous is not None:
                old_input, old_args = previous
                # An input handler may have drawn before its caller supplied the new size.
                # A drag ending or an unrelated edit can clear geometry.frozen in this same frame.
                if (old_args is not arguments and
                        (old_args['width'] != arguments['width'] or old_args['height'] != arguments['height'])
                        and self._defer(node)):
                    self.later[node] = True
                # The graph accepts the other arguments immediately, but keeps the input until delivery.
                if pending:
                    input_value = old_input
                new_input = old_input is not input_value
                # Identity/scalar checks only; an unchanged memoized declaration
                # passes the very same arguments dictionary.
                # Inspect distinguishes an omitted primary from an equal caller value.
                if ((new_input and not _same(old_input, input_value)
                     and (not _same(graph.result(node, False)[1], input_value)
                          or (old_input is ABSENT and self._inspected is not None and self._needs_callers(node))))
                        or (old_args is not arguments and (old_args.keys() != arguments.keys()
                            or any(not _same(old_args[k], v) for k, v in arguments.items()
                                   if k not in PLACED)))):
                    # A second run for fresh arguments would overwrite an undelivered edit.
                    # A caller can also normalize the value after the input pass.
                    if pending:
                        self.wake_next(node)
                    elif not dirty:
                        dirty = self._schedule(node)
            # A remembered call (including a new placement) keeps all its other data arguments.
            if previous is None or new_input or kind is not list:
                graph.set_inputs(node, _references(input_value, arguments, caller_keys))
            elif isinstance(input_value, (str, Path)):
                # A path-like object's text can change while its identity stays the same.
                graph.associate(node, _alias(input_value))
            if previous is None or new_input or old_args is not arguments:
                invocations[node] = input_value, arguments
                if previous is not None and self.caller_keys[node] != caller_keys:
                    self.executor.set_caller_keys(node, caller_keys)
                self.caller_keys[node] = caller_keys
            record = self.records.get(node)
            if record is None or record[2] is not func:
                if record is None:
                    self.uniques[node] = binding.unique
                    self.declarations[node] = binding
                    self.states[node] = state
                    graph.associate(node, f'renderer:{renderer_id}', func)
                else:
                    # A style swapped the function (drawn). Keep the identity and forget the old capture.
                    self.inputs.pop(node, None)
                    self.cursors.pop(node, None)
                    if node in self.captures:
                        self.executor.forget_capture(node)
                        self.captures.pop(node).close()
                        self.levels.forget(node)
                    graph.invalidate_node(node)
                    dirty = True
                self.records[node] = binding.native, binding.renderer, func
                graph.lend(node, state, binding.call)
                self.executor.attach(node, binding.call, func, binding.unique, state, caller_keys)
                if listen is not None and 'event' not in parameters:
                    self.inputs[node] = QUIET
                if through:
                    self.through.add(node)
                else:
                    self.through.discard(node)
                if cursor is not None:
                    self.cursors[node] = cursor
                self.associate(func, node)
                self.associate(me[0], node)

            if popup:
                self.focus.push(identity_handle, node, parent)
            visible = flags & 8
            if portal or geometry.cell_scope is not None or geometry.bindings or node in geometry.windows:
                geometry.bind(node, parent, portal=portal, flow=pane_flow)
                # Rebinding a layout cell can invalidate this view.
                dirty = graph.dirty(node)
                if flags & 4:
                    visible = graph.visible(node)
            if parent == 0:
                self.root_ids.add(node)
                if self.frame_roots is not None:
                    self.frame_roots.add(node)
            # An independently produced return is consumed before reexecuting.
            # In particular, an old scalar caller argument cannot overwrite it.
            # Cull whole scroll tiles (flag 4: the parent scrolls). A non-scrolling
            # parent's packet needs its children's textures even outside the
            # ancestor viewport. Unmeasured auto-height tiles need one capture
            # before culling.
            # A wrapping parent may grow past its old clip. Mount new styled rows under
            # the live fill so their first paint uses the same background as later ones.
            if dirty and flags & 4 and not visible and self.hosted:
                viewport = invocations[parent][1]
                if viewport['height'] is None:
                    if self._inspected and self._needs_callers(node):
                        visible = True
                    elif now[0].fills is not None and node not in self.backgrounds:
                        visible = 0 <= y < min(viewport['max_height'], viewport['wrap_height'])
            if (dirty and not pending and node not in geometry.frozen and not self.later.get(node)
                    and (not flags & 4 or (auto_height and node not in self.backgrounds) or visible)):
                self._execute(node, independent=False)
            # Root layout settles before the immediate caller places later items.
            if not parent:
                self.flush()
            changed, value, w, h, pull = graph.conclude(node)
            if pull is not None:
                x, y, right, bottom = pull
            if popup:
                self.focus.ran(identity_handle)
            if graphics:
                if not parent:
                    x, y = x + self.origin[0], y + self.origin[1]     # back to the host's cursor space
                if parent and not portal:
                    imgui.set_cursor_screen_pos((x, y))
                    if not flags & 4:
                        self._draw_image(imgui.get_window_draw_list(),node,x,y,w,h)
                    if pull is None:
                        self.child_dummy(w, h)
                    else:
                        self.child_dummy(w, h, right, bottom)
                elif self.auto_layout and not parent and not portal:
                    imgui.set_cursor_screen_pos((x, y))
                    if pull is None:
                        imgui.dummy(w, h)
                    else:
                        self.child_dummy(w, h, right, bottom)
            if extras:
                return changed, value, self.states[node]
            return changed, value

        def update(option, value):
            nonlocal decorated_left, decorated_top, width, height, min_height, max_height
            if self.closed:
                return
            if option == 'left':
                decorated_left = value
            elif option == 'top':
                decorated_top = value
            elif option == 'width':
                width = value
            elif option == 'height':
                height = value
            elif option == 'min_height':
                min_height = value
            elif option == 'max_height':
                max_height = value
            elif option is not None:
                decoration[option] = value
                if option in layout:
                    layout[option] = value
            refresh_positions()
            if option in FILLED:
                call.generation = (call.generation + (1 << 48)) & 0xFFFFFFFFFFFFFFFF
                for node, (_, _, owner) in self.records.items():
                    if owner is func and (parent := self.graph.parent(node)):
                        self.invalidate_node(parent)
            self._edited(func)

        call = _Call(self, func, renderer_id, resolve, me)
        wrapper = _view_call(func, decoration, call)
        wrapper.__gui_update__ = update
        me.append(wrapper)
        VIEWS.add(wrapper)
        return wrapper

    @contextmanager
    def capture_frame(self):
        """Direct graph users get one host frame; hosted apps already own theirs."""
        import meltygui_imgui as imgui
        if not self.graphics or imgui.is_frame_active():
            yield
            return
        imgui.new_frame()
        imgui.set_next_window_position(0, 0)
        imgui.set_next_window_size(*imgui.get_io().display_size)
        imgui.begin(f'##retained-host-{id(self)}', flags=(imgui.WINDOW_NO_TITLE_BAR |
                    imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SCROLLBAR |
                    imgui.WINDOW_NO_SAVED_SETTINGS | imgui.WINDOW_NO_BACKGROUND))
        try:
            yield
        finally:
            imgui.end()
            imgui.render()

    def _fit(self, parent, left, top, width, height):
        """Where a popup asked for at (left, top) of its declaring view goes to stay on the surface: one
        hanging below (right of) that view with no room there goes above (left of) it, by the same gap;
        then it is moved inside, never resized."""
        if not self.graphics:
            return left, top
        wide, tall = self.imgui.get_io().display_size
        wide, tall, height = wide - self.origin[0], tall - self.origin[1], height or 0.
        if parent:
            # The declaring view's corner on the surface, as its content sees it, and its own size.
            x, y = self.graph.convert_point((0., 0.), source=parent, source_content=True)
            scroll_x, scroll_y = self.graph.state(parent)._peek('scroll_offset')
            _, _, across, down = self.graph.rect(parent)
            above, before = 2 * scroll_y + down - top - height, 2 * scroll_x + across - left - width
            if top - scroll_y >= down and y + top + height > tall and y + above >= 0:
                top = above
            if left - scroll_x >= across and x + left + width > wide and x + before >= 0:
                left = before
        else:
            x = y = 0.
        return (min(max(left, -x), max(wide - width - x, -x)),
                min(max(top, -y), max(tall - height - y, -y)))

    def _capture(self, node):
        if node not in self.captures:
            self.captures[node] = self.levels.capture(node)
        return self.captures[node]

    def _execute(self, node, *, independent):
        """Execute one dirty view. The native executor runs the capture scope,
        body, measurement, packet copy and commit; the hooks below cover what
        that straight path does not."""
        if self._inspections and node in self._inspections:
            self._inspections[node].run(self.executor.run, node, independent)
        else:
            self.executor.run(node, independent)

    def _refresh(self, node):
        # A source edit: recompile the parameter plan before the body runs.
        binding = self.declarations[node]
        binding.renderer.__gui_refresh__()
        self.graph.lend(node, binding.state, binding.call)
        # What the old body asked its Event about is forgotten: the new one asks again as it runs.
        event = self.inputs.get(node)
        if event is QUIET:
            if 'event' in inspect.signature(self.declarations[node].func).parameters:
                del self.inputs[node]
        elif event is not None:
            event.asked = 0

    def _input(self, node):
        """The Event of a view whose body takes `event`, made on its first run (lib.rs asks for it)."""
        event = self.inputs[node] = Event()
        event.growth = self.states[node]._peek('meltygui.growth', event.growth)
        event.keyboard = self.focus.keyboard == node
        return event

    def _layout_begin(self, node):
        gesture = self.geometry.gesture
        if gesture and not gesture.get('move') and self._auto_cache and self.gpu:
            # Replay changing inline views into their parent. Reallocating a
            # raster for each new size costs more than the replay it replaces.
            if 'redrawn' not in gesture:
                gesture['redrawn'] = set()
            gesture['redrawn'].add(node)
            if self.gpu.is_raster(node) and self.graph.parent(node) and not self.graph.is_portal(node):
                self.gpu.raster(node, False)
                self.raster_policy.applied(node, False)
                self.graph.request_composition(node)
                self._track_capture(node)
        return self.geometry.begin(node)

    def _ensure_gpu(self):
        if self.gpu is None:
            from meltygui.core.rendering._gui_native import TextureCache
            self.gpu = TextureCache() if self.texture_bytes is None else TextureCache(self.texture_bytes)
            self.declared.set_gpu(self.gpu)
        return self.gpu

    def melty_colors(self):
        """Give the Rust raster the host's colour pipeline (hdr_color.py):
        packed vertex colours, linear half-float targets and, per frame, the
        host's glyph treatment (_glyphs). Call before the first capture."""
        import meltygui_imgui as imgui
        from meltygui import hdr_color
        hdr_range, octaves = hdr_color._curve_params()
        matrix = hdr_color.BT2020_TO_SRGB
        self._ensure_gpu().melty_colors(
            float(hdr_range), float(octaves), [float(matrix[row][column]) for column in range(3) for row in range(3)],
            1., int(imgui.get_io().fonts.texture_id))
        self.melty = True

    def _glyphs(self):
        # The atlas is shared and replaced by any surface's font load; the
        # toggles and the window's output are live. A change repaints every raster.
        import meltygui_imgui as imgui
        import meltygui.core.windowing.window_api as window_api
        fonts = imgui.get_io().fonts
        gamma = float(self._toggles.Fonts.text_gamma)
        tap = window_api.text_subpixel() / max(1, fonts.texture_width)
        if self.gpu.glyphs(int(fonts.texture_id), gamma if gamma > 0 else 1., tap):
            for node in self.backgrounds:
                self.graph.request_composition(node)

    def _keepalive_list(self):
        # One list for the binding's lifetime; new frames clear it in place.
        return self.imgui.get_current_context()._keepalive_cache

    def _state_replaced(self, node, state):
        binding = self.declarations[node]
        binding.state = self.states[node] = state
        self.graph.lend(node, state, binding.call)
        # The remembered call was resolved against the previous state object.
        self.declared.forget(binding.handle)
        self.associate(state, node)

    def _first_capture(self, node, state):
        # A declaration has state before its first execution, including culled views.
        self.associate(state, node)

    def _background(self, state, arguments):
        tint = state.get('tint', arguments.get('tint', _CLEAR))
        background = tuple(tint) + ((1.,) if len(tint) == 3 else ())
        if len(background) != 4 or any(not math.isfinite(c) for c in background) or not 0 <= background[3] <= 1:
            raise ValueError('prototype tint must be RGB or RGBA: an extended sRGB colour, alpha in 0..1')
        return self.levels.tint(background) if relative_style.STYLES or self.levels.blocks else background

    def _commit_regions(self, node):
        # Hit regions staged by the body replace the previous execution's.
        staged = self.staged_regions.pop(node, None)
        if staged is not None:
            self.regions[node] = staged
        else:
            self.regions.pop(node, None)

    def _layout_end(self, node, resized, old_width, old_height, width, height):
        geometry = self.geometry
        if geometry.frames:
            geometry.captured(node)
        if resized:
            # A scroll view skips ordinary child resizes. When a wrapping child
            # ran alone, its caller still placed the next row at the old height.
            if old_height != height and self.invocations[node][1].get('height', 0) is None:
                parent = self.graph.parent(node)
                if parent and parent not in self.stack and self.graph.is_scrollable(parent) and not self.graph.is_portal(node):
                    self.wake_next(parent)
            self.layout_log.append((self.declarations[node].func.__name__, node,
                                    (old_width, old_height), (width, height)))
            if self.request_frame:
                self.request_frame()
        if node in geometry.transactions:
            geometry.commit(node)

    def _propagate(self, node, input_value):
        # A returned edit made in place (the value returned is the input): other views of the same
        # input repaint. An edit that returned another value changed nothing they show: the caller
        # passes the new one where it belongs. Two views of an equal number or text share no model.
        self.geometry.frozen.clear()
        if input_value is ABSENT:
            self.wake_next(node)
            return
        if _same(self.graph.result(node, False)[1], input_value):
            if type(input_value) in _SCALARS:
                return
            self._invalidate(input_value, node)
        if self.request_frame:
            self.request_frame()

    def _abort_execution(self, node, events):
        self.geometry.abort(node)
        self.graph.abort(node)
        self.staged_regions.pop(node, None)
        self.events.setdefault(node, {}).update(events)

    def _release_references(self, capture, start):
        from meltygui.core.rendering.gui_draw_capture import release_captured_references
        release_captured_references(capture, start)

    def _track_capture(self, node, parent=None, owner=None, size=None):
        """Account one capture's residency. Execution supplies what it already
        knows; a representation change looks the capture up again."""
        if size is None:
            parent, owner = self.graph.capture_owner(node)
            owner = owner or None
            size = self.gpu.capture_bytes(node)
        # Empty command captures still own draw buffers and count toward residency.
        size = max(1, size)
        old_capture = self.capture_info.get(node)
        self.capture_children[parent].add(node)
        self._scroll_tile_revision += 1
        difference = size - (old_capture[1] if old_capture else 0)
        self.capture_info[node] = parent, size, owner
        if owner is not None:
            self.scroll_tile_bytes += difference
            self.scroll_tiles[owner] = self.scroll_tiles.get(owner, 0) + difference

    def _select_rasters(self):
        enabled = self._toggles.Rust.auto_cache
        if enabled != self._auto_cache:
            self._auto_cache = enabled
            self.executor.set_auto_cache(enabled)
            # A global switch is a rare full transition. No bodies or capture buffers
            # change; ordinary policy ticks consume a bounded affected queue.
            for node in self.backgrounds:
                mandatory = not self.graph.parent(node) or self.graph.is_portal(node)
                if self.gpu.raster(node, mandatory or not enabled):
                    self.graph.request_composition(node)
                    self._track_capture(node)
            self.gpu.shared_pass(enabled)
        graph, gpu, backgrounds = self.graph, self.gpu, self.backgrounds
        if self._glass_windows or self.levels.glass:
            # Keep ordinary window rasters. Expand only windows that sample the scene.
            readers = {graph.portal_owner(node) for node in self.levels.glass} if enabled else set()
            readers.discard(None)
            for node in self._glass_windows | readers:
                if node in backgrounds and gpu.raster(node, node not in readers):
                    graph.request_composition(node)
                    self._track_capture(node)
            self._glass_windows = readers
            if not readers and self._scene is not None:
                self._scene.close()
                self._scene = self._scene_key = None
                gpu.remove(0)
        if not enabled:
            return
        # A newly transparent subtree can already have a raster, even with no policy sample due.
        levels = self.levels
        while levels.demote:
            node = levels.demote.pop()
            if gpu.is_raster(node) and gpu.raster(node, False):
                self.raster_policy.applied(node, False)
                graph.request_composition(node)
                self._track_capture(node)
        choose, costs, observed = self.raster_policy.choose, self.costs, self.calibration.views
        gesture = self.geometry.gesture
        redrawn = ()
        if gesture and not gesture.get('move'):
            # A host can flush several times. Changing representation after
            # the first replay can force a second pass over the same frame.
            if self._frame_started is not None and gesture.get('raster_frame') == self._frame_started:
                return
            gesture['raster_frame'] = self._frame_started
            redrawn = gesture.get('redrawn', ())
        for observation in gpu.take_workloads(64):
            node = observation[0]
            if node in redrawn or node not in backgrounds:
                continue
            # Only inline views participate in automatic raster selection.
            context = graph.raster_context(gpu, node)
            if context is None:
                continue
            covered, pixels, raster = context
            selected = choose(observation, costs, observed.get(node), pixels=pixels,
                              raster=raster, covered=covered)
            if selected != raster:
                if selected and node in levels.backdrops:
                    continue
                try:
                    changed = gpu.raster(node, selected)
                except RuntimeError as error:
                    if selected and str(error) == 'prototype texture budget exceeded':
                        continue
                    raise
                if changed:
                    self.raster_policy.applied(node, selected)
                    graph.request_composition(node)
                    self._track_capture(node)
                    if selected:
                        # Only a representation transition walks this subtree.
                        # A cached ancestor makes descendant raster storage
                        # redundant until that ancestor is demoted again.
                        pending = list(self.capture_children.get(node, ()))
                        while pending:
                            child = pending.pop()
                            if graph.is_portal(child):
                                continue
                            pending.extend(self.capture_children.get(child, ()))
                            if gpu.raster(child, False):
                                self.raster_policy.applied(child, False)
                                graph.request_composition(child)
                                self._track_capture(child)

    def _compose(self, waiting=()):
        if self.graphics and self.gpu:
            if self.melty:
                self._glyphs()
            self._select_rasters()
            # The complete bottom-up replay, including one save/restore of host
            # GL state for the batch, runs natively. Views still executing are
            # skipped: their packets are incomplete.
            if self._glass_windows and not self._scene_dirty and self.graph.composition_order():
                self._scene_dirty = True
            skip = self.stack
            if waiting and self._inspected and self.hosted:
                # A revealed row may be waiting for its caller to capture it for
                # the first time or after eviction. Keep its composition pending
                # up to the root or floating window that paints it.
                blocked = set()
                for node in waiting:
                    if node in self.capture_info or not self._needs_callers(node):
                        continue
                    while node and node not in blocked:
                        blocked.add(node)
                        if self.graph.is_portal(node):
                            break
                        node = self.graph.parent(node)
                if blocked:
                    skip = [*self.stack, *blocked]
            touched = self.graph.compose(self.gpu, self.backgrounds, skip)
            if len(self.levels.programs) >= self.levels.next_trim and not self.stack:
                self.levels.trim()
            tiles = self.scroll_tiles
            if tiles:
                for child in touched:
                    if child in tiles:
                        tiles.move_to_end(child)

    def _drop_capture(self, node):
        if self._scene is not None:
            self._scene_key = None  # A replacement can keep its bounds and change texture IDs.
        self.executor.forget_capture(node)
        self.levels.forget(node)
        self.raster_policy.retire(node)
        info = self.capture_info.pop(node, None)
        if info is not None:
            self._scroll_tile_revision += 1
            parent, size, owner = info
            self.capture_children[parent].discard(node)
            if not self.capture_children[parent]: self.capture_children.pop(parent, None)
            if owner is not None:
                self.scroll_tile_bytes -= size
                remaining = self.scroll_tiles.get(owner, 0) - size
                if remaining > 0: self.scroll_tiles[owner] = remaining
                else: self.scroll_tiles.pop(owner, None)
        self.capture_children.pop(node, None)
        if self.gpu: self.gpu.remove(node)
        self.imgui_input.retire(node)
        if node in self.captures:
            self.captures.pop(node).close()
        self.texture_refs.pop(node, None)
        self.backgrounds.pop(node, None)

    def _evict_scroll_tiles(self):
        """Evict offscreen captures, including nested widgets, but keep their state."""
        if not self.graphics or (len(self.scroll_tiles) <= self.max_scroll_tiles
                                and self.scroll_tile_bytes <= self.scroll_tile_budget):
            return
        inputs = (self.graph.visibility_revision(), self._scroll_tile_revision,
                  self.max_scroll_tiles, self.scroll_tile_budget,
                  frozenset(self.imgui_input.active), self.imgui_input.capture, self.imgui_input.focus)
        if inputs == self._eviction_inputs:
            return
        protected = set(self.imgui_input.active) | set(self.graph.windows())
        protected.update(n for n in (self.imgui_input.capture, self.imgui_input.focus) if n is not None)
        for node in tuple(self.scroll_tiles):
            if (len(self.scroll_tiles) <= self.max_scroll_tiles
                    and self.scroll_tile_bytes <= self.scroll_tile_budget):
                break
            if node not in self.scroll_tiles or self.graph.visible(node): continue
            pending, subtree = [node], []
            while pending:
                current = pending.pop()
                subtree.append(current)
                pending.extend(self.capture_children.get(current, ()))
            if any(n in protected for n in subtree): continue
            for current in reversed(subtree):
                self._drop_capture(current)
                self.graph.invalidate_node(current)
                self.graph.composed(current)
        # Record the remaining residency after successful eviction, including
        # over-budget sets whose only remaining captures are protected.
        self._eviction_inputs = (inputs[0], self._scroll_tile_revision, *inputs[2:])

    def _edited(self, func):
        """A source edit replaced the code of a view's function."""
        if not self.hosted:
            return self.invalidate(func)
        self.geometry.frozen.clear()
        for node, record in self.records.items():
            if record[2] is func:
                self._schedule(node)
        if self.request_frame:
            self.request_frame()

    def _wake_views(self):
        while self.woken:
            node = self.woken.popleft()
            if node in self.records and self._schedule(node):
                self.geometry.frozen.discard(node)

    def flush(self):
        """Run only dirty functions, then replay retained packets bottom-up."""
        from meltygui.core.melty import Melty
        fonts = Melty.font_mgr
        if fonts is not None and fonts.bakes != self.bakes and not self.hosted:
            # The atlas was repacked (a font was added): every packet holds glyphs of the old one.
            # (Under a host with a tree the views run with it: `_renew`.)
            self.bakes = fonts.bakes
            for node in self.records:
                self.graph.invalidate_node(node)
        if self.drain is not None:
            self.drain()
        self.levels.refresh()
        if self.woken and self.before_input is None:
            self._wake_views()
        for definition in self.renderers:
            func, old_code, refresh_positions = definition
            if func.__code__ is not old_code:
                refresh_positions()
                self._edited(func)
                definition[1] = func.__code__
        if self.graphics:
            # Representation-only replay does not submit widgets and must not
            # invent an extra host frame that would expire the active widget ID.
            if not self.imgui.is_frame_active() and self.graph.dirty_nodes():
                with self.capture_frame():
                    return self.flush()
        # A legitimate deep chain may need one upward layout wave per level.
        limit = max(64, len(self.records) * 2 + 1)
        for _ in range(limit):
            # During input the caller can still reverse a pending resize.
            pending = self.graph.dirty_nodes()
            dirty = [node for node in pending
                     if node not in self.geometry.frozen and not self.later.get(node)
                     and not (self.before_input is not None and self.due.get(node))
                     and not ((self._inspected or self._inspections) and self.hosted and self._hold_call(node))]
            if not dirty:
                if self.frame_roots is None and self.before_input is None and self._follow():
                    if self.graphics and not self.imgui.is_frame_active():
                        with self.capture_frame():
                            return self.flush()
                    continue
                break
            for node in dirty:
                if self.graph.dirty(node):
                    self._execute(node, independent=True)
            self._retire()
        else:
            pending = [(self.records[node][2].__name__, node, self.graph.rect(node))
                       for node in self.graph.dirty_nodes()]
            raise RuntimeError(f'retained invalidation did not converge in {limit} passes: {pending}; '
                               f'recent layout changes: {list(self.layout_log)[-8:]}')
        self._compose(pending)
        self._evict_scroll_tiles()
        self._retire()
        if self.hosted and self.frame_roots is None and self.before_input is None and not self.stack:
            self.since = None

    def _retire(self):
        retired = self.graph.take_retired()
        if retired and (self._inspected or self._inspections):
            if self._inspections:
                for node in retired:
                    if inspection := self._inspections.pop(node, None):
                        inspection.close()
            self._remove_callers(retired)
        for node in retired:
            self.calibration.retire(node)
            self.geometry.retire(node)
            self._last_pointer = None
            self.records.pop(node, None)
            binding = self.declarations.pop(node, None)
            if binding is not None:
                # A retired view no longer pins its last caller arguments.
                self.declared.forget(binding.handle)
            self._drop_capture(node)
            self.executor.forget(node)
            leave = self.retiring.pop(node, None)
            if leave is not None:
                leave()
            for mapping in (self.invocations, self.events, self.regions, self.states, self.uniques, self.caller_keys,
                            self.scroll_handlers,
                            self.backgrounds, self.texture_refs, self.inputs, self.cursors):
                mapping.pop(node, None)
            self.fresh.discard(node)
            self.through.discard(node)
            self.root_ids.discard(node)
            self.levels.retire(node)

    def _follow(self):
        # Compare only after layout settles. A move may replay the producer without running it.
        again = False
        for reader in self.graph.take_readers():
            if self._schedule(reader):
                again = True
        return again

    def region(self, key, rect):
        """Retain a local hit region; input is injected as view_events on wake."""
        self.staged_regions.setdefault(self.current, []).append((key, tuple(rect)))

    def send(self, node, key, value=True):
        self.events.setdefault(node, {})[key] = value
        self.invalidate_node(node)

    def _position(self, node):
        return self.graph.origin(node) if node else (0., 0.)

    def position(self, node, *, relative_to=0, content=False):
        """Convert viewport origins without executing any view bodies."""
        return self.graph.origin(node, relative_to, content)

    def _scroll_region(self, move, state):
        # Immediate calls have no node. Their hit regions live with the body that drew them.
        regions, node = (self.staged_regions, self.current) if self.stack else (self.regions, 0)
        rect = state._peek('left'), state._peek('top'), state.width, state.height
        regions.setdefault(node, []).append(_ScrollRegion(move, rect))

    def _offer_scroll(self, x, y, dx, dy):
        """Give a call first refusal over its own viewport, including one drawn inside it."""
        graph = self.graph
        portal, hits = graph.hits(x, y)
        node = next((n for n, _, _ in hits if n not in self.through), 0)
        viewport = 0
        while True:
            if node in self.regions:
                px, py = graph.local(node, x, y) if node else (x + self.origin[0], y + self.origin[1])
                for region in reversed(self.regions[node]):
                    if isinstance(region, _ScrollRegion):
                        left, top, w, h = region.rect
                        if left <= px < left + w and top <= py < top + h and region.move(dy):
                            return True
            if not node:
                break
            if graph.is_scrollable(node):
                # A nested viewport gets its usual turn before the enclosing scroller.
                if viewport and graph.scroll_by(viewport, dx, dy):
                    return True
                viewport = node
            move = self.scroll_handlers.get(node)
            if move is not None:
                if move(dy) or (viewport and graph.scroll_by(viewport, dx, dy)):
                    return True
                viewport = 0
            elif not viewport and self.inputs.get(node, QUIET).asked & WHEEL:
                return False
            if node == portal:
                break
            node = graph.parent(node)
        return False

    def scroll_at(self, position, delta):
        """Scroll the innermost viewport able to consume this content-space delta."""
        self.calibration.input()
        x, y = position[0] - self.origin[0], position[1] - self.origin[1]
        handled = delta[1] and (self.scroll_handlers or self.regions) and self._offer_scroll(x, y, *delta)
        if not handled and not self.graph.scroll_at(x, y, *delta):
            return False
        self._last_pointer = None
        if self.request_frame: self.request_frame()
        return True

    def title_height(self, node):
        """The vertical content offset sizes the title strip. Gesture flags are independent."""
        return self.graph.state(node)._peek('content_offset')[1]

    def window_rect(self, node):
        x,y=self._position(node)
        _,_,w,h=self.graph.rect(node)
        return x,y-self.title_height(node),w,h

    def _inside_clip(self, node, x, y):
        """Inline descendants respect cached ancestor boundaries; portals escape."""
        while node:
            info = self.graph.info(node)
            px, py = self._position(node)
            _, _, w, h = info['rect']
            if not (px <= x < px + w and py <= y < py + h):
                return False
            if info['portal']:
                break
            node = info['parent']
        return True

    def pointer(self, position, *, pressed=False, down=False, released=False):
        """Host calls this outside cached bodies. Movement only reexecutes a
        view when its retained hover state changes; window motion just places pixels.
        """
        # An execution since the last sample may have changed the hit geometry.
        sample = (tuple(position), self.origin, pressed, down, released, self.executor.runs)
        if sample == self._last_pointer:
            return
        self._last_pointer = sample
        self.calibration.input()
        x, y = position[0] - self.origin[0], position[1] - self.origin[1]
        if self.drag:
            node, dx, dy = self.drag
            if down and node in self.records:
                parent = self.graph.parent(node)
                px, py = self._position(parent)
                self.states[node].left = x - dx - px
                self.states[node].top = y - dy - py
            else:
                self.drag = None
            return
        target = None
        # Windows occlude underlying content even where no control is present.
        portal_hit, hits = self.graph.hits(x, y)
        if pressed and portal_hit is not None:
            self.graph.raise_window(portal_hit)
            # This press may already have opened a popup during the input pass.
            for popup in self.focus.stack:
                if self.focus.inside(popup.parent, portal_hit):
                    self.graph.raise_window(popup.node)
        for node, px, py in hits:
            for region in self.regions.get(node, ()):
                if isinstance(region, _ScrollRegion):
                    continue
                key, (rx, ry, rw, rh) = region
                if px + rx <= x < px + rx + rw and py + ry <= y < py + ry + rh:
                    target = node, key
                    break
            if target:
                break
        if target != self.hover:
            if self.hover and self.hover[0] in self.records:
                self.send(self.hover[0], 'hover', None)
            if target:
                self.send(target[0], 'hover', target[1])
            self.hover = target
        if pressed and target:
            self.send(*target)

    def process_host_input(self, *, drag_position=None, resizing=False):
        """Uncached adapter at the host boundary, never inside a cached body.

        Route raw ImGui IO and retained hit regions. Claim gestures through the host
        router so a retained control cannot also drag the outer OS window.
        `resizing`: the host's window has a new size this frame, so the pointer's moves
        run no view here (ImGuiInput.process): the tree runs them at that size.
        Returns True when nothing this woke may run ahead of the tree: the host then skips its
        own flush before it (_GuiWindow.draw).
        """
        import meltygui_imgui as imgui
        self._frame_started = time.monotonic()
        self._take_later()
        router = self.imgui_input
        old = router.sample
        router.process(imgui.get_io(), resizing)
        if self._inspections:
            press = router.presses[0] if router.sample[1][0] else None
            for inspection in self._inspections.values():
                inspection.gesture(press)
        # A frame with a new size and no button pressed or released: what the input still woke (a
        # view with a live widget ticks on every frame, a key reaches the focused one) runs with
        # the tree, at the new size. A run here would be at the old one, and the tree's a second.
        # On confirmation, deliver input through the tree so the caller supplies
        # the current value before the next key or pointer sample is consumed.
        held = self.confirming or (resizing and old is not None and old[1] == router.sample[1])
        # A new press needs this frame's rows, even when the last list was empty.
        # Portals still resolve widget ownership before starting a window drag.
        if imgui.is_mouse_clicked(0) and router.mouse_owner and not self.geometry.portal(router.mouse_owner):
            held = True
        # Resolve actual widget ownership before allowing background gestures. While the layout
        # drags an edge, its last move below may still resize what this sample woke: they run
        # once, after it, in the host's flush.
        growing = self.geometry.gesture and 'growth' in self.geometry.gesture
        if self.geometry.gesture is None and not held:
            self.flush()
        if self.geometry.gesture is None:
            self.pointer(imgui.get_mouse_pos())
        claims=self.imgui_input.pointer_claims.get(self.imgui_input.mouse_owner,(False,False))
        claims=(claims[0] or self.imgui_input.left or self.hover is not None or self.drag is not None,claims[1])
        self.geometry.pointer(imgui.get_mouse_pos(),pressed=imgui.is_mouse_clicked(0),
                              down=imgui.is_mouse_down(0),released=imgui.is_mouse_released(0),
                              right_pressed=imgui.is_mouse_clicked(1),right_down=imgui.is_mouse_down(1),
                              right_released=imgui.is_mouse_released(1),reverse=imgui.is_mouse_double_clicked(1),
                              widget_claim=claims,drag_position=(imgui.get_mouse_pos()
                                  if drag_position is None else drag_position))
        if self.geometry.gesture is None:
            self.pointer(imgui.get_mouse_pos(), pressed=imgui.is_mouse_clicked(0),
                         down=imgui.is_mouse_down(0), released=imgui.is_mouse_released(0))
        if self.geometry.native and not imgui.is_mouse_down(1) and self.geometry.gesture is None:
            self.geometry.native.release()
        return held or bool(growing)

    def register_host_pointer(self, handler, position):
        """Keep from the host's OS window gestures what is not theirs here. Over a Melty window
        both buttons are the layout's (it moves and resizes that window). Elsewhere a left drag
        is kept when a view takes it (a hit region, a view that asked about the left button, an ImGui
        item) and a right drag only when an ImGui item was activated by it: over everything
        else the right drag resizes the OS window."""
        x, y = position[0] - self.origin[0], position[1] - self.origin[1]
        window = self.drag is not None or any(wx <= x < wx + w and wy <= y < wy + h + self.title_height(node)
                                              for node in self.graph.windows()
                                              for wx, wy, w, h in (self.window_rect(node),))
        left, right = self.imgui_input.pointer_claims.get(self.imgui_input.mouse_owner, (False, False))
        subscriptions = []
        if window or left or self.imgui_input.left or self.hover is not None or self.geometry.claim[0]:
            subscriptions.extend(['left_mouse_dragged', 'left_mouse_double_dragged',
                                  'left_mouse_double_clicked'])
        if window or right or self.geometry.claim[1]:
            subscriptions.extend(['right_mouse_dragged', 'right_mouse_double_dragged'])
        if subscriptions:
            handler.register_hovered(
                ('gui-pointer', id(self)), subscriptions)

    def _layers(self, dl, origin, windows):
        for node in sorted(self.root_ids):
            if not self.graph.is_portal(node):
                self._image(dl, node, origin)
        self.geometry.paint(dl,origin)
        for node in windows:
            x, y, w, h = self.window_rect(node)
            x += origin[0]
            y += origin[1]
            title=self.title_height(node)
            if title:
                left,top,right,bottom=(math.floor(v+.5) for v in (x,y,x+w,y+title+h))
                dl.add_rect_filled(left+5,top+5,right+5,bottom+5,0x66000000,5)
                dl.add_rect_filled(left,top,right,top+title,0xFF65513B,5)
                dl.add_text(left+9,top+5,0xFFFFFFFF,'Owned @gui window (drag title)')
            self._draw_image(dl,node,x,y+title,w,h)
            self.geometry.paint(dl,origin,portal=node)

    def _stack(self, dl, origin, windows):
        # Node zero is the surface. Capture the normal presentation list, including
        # titles and dividers, so native shared replay sees each lower layer in order.
        w, h = (max(1, math.ceil(span - inset))
                for span, inset in zip(self.imgui.get_io().display_size, origin))
        roots = tuple((n, self.graph.rect(n)) for n in sorted(self.root_ids))
        panels = tuple((n, self.window_rect(n), self.title_height(n)) for n in windows)
        # Image references survive edits to the views. Only chrome paints into
        # this list directly, so a uniform change can usually just replay it.
        chrome = bool(self.geometry.layouts) or any(title for _, _, title in panels)
        key = w, h, roots, panels, chrome
        if key != self._scene_key or (self._scene_dirty and chrome):
            if self._scene is None:
                self._scene = self.imgui.DrawCapture(f'stack-{id(self)}')
            scene = self._scene
            scene.begin(w, h, *origin)
            try:
                self._layers(self.imgui.get_window_draw_list(), (0, 0), windows)
            finally:
                scene.end()
            self.gpu.capture(0, w, h, True, True, scene.buffers())
            self._scene_key = key
            self._scene_dirty = True
        if self._scene_dirty:
            self.gpu.render(0)
            self._scene_dirty = False
        self._draw_image(dl, 0, *origin, w, h)

    def present(self, origin):
        import meltygui_imgui as imgui
        self.origin = origin
        dl = imgui.get_window_draw_list()
        windows = self.graph.windows()
        if self._glass_windows:
            self._stack(dl, origin, windows)
        else:
            self._layers(dl, origin, windows)
        again = self.executor.end_frame()
        if again or self.doubled:
            self._doubles(dl, origin, again)

        if self.gpu and self._frame_started is not None:
            self.calibration.maintenance(self.gpu, frame_seconds=time.monotonic()-self._frame_started,
                pressure=bool(self.drag or self.imgui_input.active or self.imgui_input.capture is not None))
        self._frame_started = None

    def _doubles(self, dl, origin, again):
        """Outline, in red with a tag in the top right corner, every view that ran more than once
        in a frame (`again`: the ones of this frame, from Executor.end_frame), for DOUBLE_HOLD
        seconds after its last such frame. A second run draws the same pixels: this is what shows it."""
        if not self._toggles.developer_mode:
            self.doubled.clear()
            return
        now = time.monotonic()
        for node in again or ():
            self.doubled[node] = now
        imgui = self.imgui
        red, ink = DOUBLE_RED, DOUBLE_INK
        imgui.set_window_font_scale(DOUBLE_SCALE)
        wide, tall = imgui.calc_text_size(DOUBLE_TAG)
        for node, when in tuple(self.doubled.items()):
            if now - when > DOUBLE_HOLD or node not in self.records:
                del self.doubled[node]
                continue
            x, y = self._position(node)
            _, _, w, h = self.graph.rect(node)
            left, top, right, bottom = (math.floor(v + .5) for v in (x + origin[0], y + origin[1],
                                                                     x + origin[0] + w, y + origin[1] + h))
            dl.add_rect(left, top, right, bottom, red, 0., 0, DOUBLE_LINE)
            dl.add_rect_filled(right - wide - 2. * DOUBLE_PAD, top, right, top + tall + 2. * DOUBLE_PAD, red)
            dl.add_text(right - wide - DOUBLE_PAD, top + DOUBLE_PAD, ink, DOUBLE_TAG)
        imgui.set_window_font_scale(1.)
        if self.doubled and self.request_frame:
            self.request_frame()        # until the last mark has run out

    def _draw_image(self,dl,node,x,y,w,h):
        texture,tw,th=self.gpu.image(node)
        left,top,right,bottom=(math.floor(v+.5) for v in (x,y,x+w,y+h))
        dl.push_clip_rect(left,top,right,bottom,True)
        try:
            dl.add_image(texture,(left,top),(left+tw,top+th),(0,1),(1,0))
        finally:
            dl.pop_clip_rect()

    def _image(self, dl, node, origin):
        x, y, w, h = self.graph.rect(node)
        x += origin[0]
        y += origin[1]
        self._draw_image(dl,node,x,y,w,h)

    def prepare_save(self):
        self.identities.prepare_save()

    def close(self):
        if not self.closed:
            self._windows.pop(self, None)
            for pin in self.error_pins.values():
                pin.close()
            self.error_pins.clear()
            self.prepare_save()
            if self._inspections:
                for inspection in self._inspections.values():
                    inspection.close()
                self._inspections.clear()
            self.graph.clear()
            self._retire()
            self.calibration.close()
            # Released here, on the owning thread, rather than by a later collection.
            self.declared.clear()
            self.declared = None
            if self._scene is not None:
                self._scene.close()
                self._scene = None
            self.executor.clear()
            self.executor = None
            if self.gpu:
                self.gpu.close()
                self.gpu = None
            self.imgui_input.characters.clear()
            self.imgui_input.text = ()
            self.imgui_input.cache = None
            # (No cycle may outlive close(): a collector thread would drop the native objects.)
            self.focus.stack.clear()
            self.focus.open.clear()
            self.focus.cache = None
            self.geometry.axes = ()
            self.geometry.transactions.clear()
            # The shared snapshot owns solver forks; release them on this thread.
            self.geometry._snapshot_value = self.geometry._snapshot_stamp = None
            self.geometry.native = None
            self.geometry.cache = None
            self.renderers.clear()
            for binding in self.bindings.values(): binding.native.clear()
            self.bindings.clear()
            self.declarations.clear()
            self.regions.clear()
            self.scroll_handlers.clear()
            for shared in self.shared_natives: shared.clear()
            self.shared_natives.clear()
            self.identities.clear()
            self.levels.release()
            self.graph = None
            self.closed = True
