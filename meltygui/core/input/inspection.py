"""`inspection_gui`: a right click on any `@gui` view shows the arguments it was called with, in the
context menu, and an edit there is written into the code that determines them.

    @gui(width=None, height=None)
    def draw_inputs(input_value: dict):
        return draw_any(input_value, expand=1, width=None, height=None)

    meltygui.inspection_gui(draw_inputs)            # once, at module level

The registered view is the first section of the standard context menu (view/common/context_menu_view.py),
above the options of `@context_menu`; with no options anywhere it is the whole menu. Its value is an
`Inputs` (model/inputs_model.py): {parameter: value} of the call that drew the view under the pointer.

Nothing is recorded while no menu is open. A view's call site is found when the menu asks:
- `click` (core/input/context_menu.py) makes an `Inspection` for the view under the pointer. It
  watches that view's body with `sys.monitoring` (one code object, one event) and has the view and
  the views around it run again in the same frame.
- When the body begins, the Python stack is the whole path to it: the frame that called the view,
  the helper that frame is in, the view around it. `take` keeps it (`input_trace.capture`).
- The menu's first run reads the arguments from that (`inputs`); what an argument is computed from
  is read when its row is looked at.
- While the menu is open every run of the view is taken, so the values follow the app. Closed, the
  watch is removed: a frame pays the router's one test of `context_menu.WATCH`, as it did for `MENUS`.
- Under an immediate root (`use_cache=False`) a view that is run again runs before the root's body,
  with no caller on the stack. The root's body is watched too then: the path is run again from
  its start (`want`), so the views run where the root calls them.

A write (`written`) runs the views again: all of them for a value an object holds (anyone may read
`Mix.gain`), the path to the view for a literal (the function that holds it was recompiled, and
`RetainedGui` runs its views for that itself).

After the first write the menu has one more option, `Revert`: it writes back what every place
written through this menu held when the menu opened (`Inspection.edits`), so an edit can be pushed
as far as it goes and taken back in one pick.

Levers: `TOOLS` (the monitoring tool ids tried), `Inspection.written` (who runs after a write), `REVERT`.
"""
import sys

from meltygui.core.input import context_menu
from meltygui.core.styling import input_trace

TOOLS = (4, 3)              # sys.monitoring tool ids nobody names (0 debugger, 1 coverage, 2 profiler, 5 optimizer): the first free one
REVERT = 'Revert'           # the label of the option that takes this menu's writes back
# id of a code object -> [Inspection]: the bodies watched now. (By identity: two views with the same
# text are equal as code. An Inspection holds its code, so the id stays that code's.)
WATCHED = {}
_state = {'tool': None}


def inspection_gui(view):
    """Register `view`, an `@gui` view of a dict, as what a right click shows of the view under it."""
    if not getattr(view, '__gui__', False):
        raise TypeError('inspection_gui takes an @gui view of a dict')
    context_menu.INSPECT = view
    context_menu.WATCH = True
    return view


def began(code, offset):
    """sys.monitoring: a watched body began."""
    found = WATCHED.get(id(code))
    if found:
        took(found, sys._getframe(1))


def profiled(frame, event, argument):
    """Python 3.11 has no sys.monitoring: every call is looked at while a menu is open."""
    if event == 'call' and id(frame.f_code) in WATCHED:
        took(WATCHED[id(frame.f_code)], frame)


def took(found, frame):
    """Hand `frame` to the inspections of its code. This runs inside the app's own view: nothing
    that fails here may reach it."""
    for inspection in list(found):
        try:
            inspection.take(frame)
        except Exception:
            import traceback
            traceback.print_exc()
            inspection.close()


def claim():
    """The sys.monitoring tool id the watch uses, claimed while anything is watched; None where there
    is no sys.monitoring (Python 3.11) or every id of `TOOLS` is someone's: the watch is a profile function then."""
    monitoring = getattr(sys, 'monitoring', None)
    if monitoring is not None and _state['tool'] is None:
        for tool in TOOLS:
            if monitoring.get_tool(tool) is None:
                monitoring.use_tool_id(tool, 'meltygui inspection')
                monitoring.register_callback(tool, monitoring.events.PY_START, began)
                _state['tool'] = tool
                break
    return _state['tool']


def watch(code, inspection):
    first = id(code) not in WATCHED
    WATCHED.setdefault(id(code), []).append(inspection)
    tool = claim()
    if tool is None:
        sys.setprofile(profiled)
    elif first:
        sys.monitoring.set_local_events(tool, code, sys.monitoring.events.PY_START)


def unwatch(code, inspection):
    found = WATCHED.get(id(code))
    if not found or inspection not in found:
        return
    found.remove(inspection)
    if found:
        return
    del WATCHED[id(code)]
    tool = _state['tool']
    if tool is None:
        if not WATCHED:
            sys.setprofile(None)
    else:
        monitoring = sys.monitoring
        monitoring.set_local_events(tool, code, 0)
        if not WATCHED:
            monitoring.register_callback(tool, monitoring.events.PY_START, None)
            monitoring.free_tool_id(tool)
            _state['tool'] = None


class Inspection:
    """What one open menu inspects: the view `node`, the stack as its body last began, and the
    `Inputs` the registered view draws."""
    __slots__ = ('cache', 'node', 'code', 'top', 'want', 'scene', 'fresh', 'stale', 'shown', 'open', 'edits', 'options')

    def __init__(self, cache, node):
        self.cache, self.node = cache, node
        self.code = None
        self.top = None             # the code of the window's root body when that is immediate
        self.want = False           # the path is to run again from the root body's next start
        self.scene = None           # the stack as the view's body last began
        self.fresh = False          # a stack was taken that `inputs` has not read
        self.stale = True           # what is shown is to be read again whatever the next stack holds (a write)
        self.shown = None           # the Inputs, once a stack with the view's caller was read
        self.open = True
        self.edits = []             # (origin, the value it had) of each place written through the Inputs
        self.options = {REVERT: self.revert}
        self.follow()
        if self.top is None:
            self.rerun()
        else:
            self.want = True

    def follow(self):
        """Watch the code the view's body runs now, and the root's: a source edit gives a function another."""
        record = self.cache.records.get(self.node)
        root = self.cache.imgui_input.body
        for name, code in (('code', record[2].__code__ if record is not None else None),
                           ('top', root.__code__ if root is not None else None)):
            old = getattr(self, name)
            if code is not old:
                if old is not None:
                    unwatch(old, self)
                setattr(self, name, code)
                if code is not None and self.open:
                    watch(code, self)

    def close(self):
        self.open = False
        for name in ('code', 'top'):
            if getattr(self, name) is not None:
                unwatch(getattr(self, name), self)
                setattr(self, name, None)

    def take(self, frame):
        cache = self.cache
        if not self.open:
            return
        router = cache.imgui_input
        if router.menu is None or router.menu.inspection is not self:
            return self.close()     # the menu went without telling
        if frame.f_code is self.top:
            # Inside the root's body each view of the path runs where it is called. Not in a frame
            # one of them already ran in (a write): no body runs twice in a frame.
            ran, since = cache.executor.ran_since, cache.since
            if self.want and not any(ran(node, since) for node in self.path()):
                self.want = False
                self.rerun()
            return
        if not cache.stack or cache.stack[-1] != self.node:
            return
        scene = input_trace.capture(frame)
        if scene is None:
            return
        old = self.scene
        if old is not None and old.code is scene.code:
            passed = old.bound if isinstance(old.bound, dict) else None
            if (not self.stale and passed is not None and (scene.back is None or old.back is not None)
                    and all(input_trace.same(scene.locals.get(name, self), old.locals.get(name, self)) for name in passed)):
                return              # it was passed what it was passed before: what is shown stands
            if scene.back is None:
                # The view ran alone: its caller's frame is as it was, what the view was passed is new.
                scene.back, scene.bound = old.back, old.bound
        self.scene, self.fresh, self.stale = scene, True, scene.back is None and self.stale
        if self.shown is not None:
            self.again(self.shown)

    def path(self):
        """The view and the views around it, innermost first."""
        node, parent = self.node, self.cache.graph.parent
        while node:
            yield node
            node = parent(node)

    def again(self, value):
        """Run the views that draw `value`, or an Inputs under it, again: in this frame when they have
        not run in it yet."""
        kind = type(value)
        for node, (given, _) in list(self.cache.invocations.items()):
            if type(given) is kind:
                self.run(node)

    def run(self, node):
        cache = self.cache
        if node not in cache.records:
            return
        if node in cache.stack or cache.executor.ran_since(node, cache.since):
            cache.wake_next(node)
        else:
            cache.geometry.frozen.discard(node)
            cache.graph.invalidate_node(node)
            if cache.request_frame:
                cache.request_frame()

    def inside(self, node):
        """Whether `node` is a view of the menu itself: the menu, the registered view, what that draws."""
        from meltygui.view.common.context_menu_view import draw_context_menu
        body = draw_context_menu.__gui_definition__[0]
        records, parent = self.cache.records, self.cache.graph.parent
        while node:
            record = records.get(node)
            if record is not None and record[2] is body:
                return True
            node = parent(node)
        return False

    def rerun(self, everything=False):
        """Have the path to the view run again (`everything`: every view): the body's start is taken.
        In this frame, unless a view of the app already ran in it (the view that lost the pointer's
        focus to the menu runs once for that): its caller, run again now, may pass it a new value, and
        it would run twice. The whole pass is the next frame's then."""
        cache = self.cache
        nodes = list(cache.records) if everything else list(self.path())
        ran, since = cache.executor.ran_since, cache.since
        if any(ran(node, since) and not self.inside(node) for node in nodes):
            for node in nodes:
                if node in cache.records:
                    cache.wake_next(node)
            return
        for node in nodes:
            self.run(node)

    def written(self, origin):
        """A write through the Inputs landed. A value an object holds may be read by any view."""
        self.follow()
        self.rerun(everything=not isinstance(origin, input_trace.Literal))
        self.want, self.stale = self.top is not None, True
        menu = self.cache.imgui_input.menu
        if self.edits and menu is not None and menu.inspection is self and not any(options is self.options for _, options in menu.sections):
            menu.sections.append((self.node, self.options))     # the menu's own option, under the views'

    def revert(self):
        """Write back what each place written through this menu held before."""
        with input_trace.aside():
            for origin, before in reversed(self.edits):
                try:
                    origin.write(before)
                except Exception:
                    import traceback
                    traceback.print_exc()
        self.edits.clear()
        self.follow()
        self.rerun(everything=True)
        self.want, self.stale = self.top is not None, True

    def inputs(self):
        """The Inputs of the stack last taken, or None while there is no call to show."""
        if self.fresh:
            self.fresh = False
            from meltygui.model import inputs_model
            with input_trace.aside():
                found = inputs_model.of(input_trace.calls(self.scene))
            if found is None:
                pass
            elif self.shown is None:
                self.shown = found
                found.after, found.notes = self.written, self.edits
            else:
                self.shown.renew(found.fill, found.guess)
        return self.shown
