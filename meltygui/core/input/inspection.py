"""`meltygui.inspection_gui`: right click any `@gui` view to see and edit what it is called with.

    @gui(width=None, height=None)
    def draw_inspection_popover(input_value: dict):
        return draw_any(input_value, expand=1, width=None, height=None)

    meltygui.inspection_gui(draw_inspection_popover)        # once, at module level

The registered view is handed a dict (`Inputs`) of the clicked view's inputs. A write to it is a
write to the code that decides the value, and the views that use it show it at once:

    inputs['level = Mix.gain'] = 40.0       # the field in its class: Source.tree, the live class follows
    inputs['accent'] = (1.0, 0.5, 0.2)      # a literal at the call: spliced, the caller's code swapped
    inputs['level'] = 70.0                  # a derived value: solved for the origin it comes from

The keys: `name` for a parameter written out at the call (or held by the view's state),
`name = Owner.field` for one passed straight from a field, and for a derived one `name` followed
by a row for each origin it was computed from (`Mix.gain`, `boost #1`: the first literal of `boost`).

The clicked view owns all of it (`Inspection`), for as long as the popover is open:

- A right click (`context_menu.click`) gives the view, and each view around it, a body of its
  own for this one view (`rebody`: `Executor.rebody`, no other view of the definition is
  touched): the views around it run their traced body (core/styling/input_trace.py), the clicked
  one a step after its body, unless `@context_menu` gave it one already. All are invalidated, so
  the frame that follows runs them once, as it runs any dirty view: that run is the trace.
- After its body the clicked view declares the popover as its popup (`show`): placed from its
  corner, closed with it, under the popup rules of core/input/focus.py. The popup is
  `inspection_popup` (view/common/inspection_view.py): the registered view, and above it, where
  the pointer is, the menu of the click (the `@context_menu` options of the view and the views
  around it): a pick closes both, a press in the inputs the menu.
- While it is open every real run of those views is traced again, so the dict follows the view:
  other arguments, another caller, a source edit (`refreshed`). A derived value that was asked
  for is pursued over those runs until it holds (`pursue`: Newton steps on the traced rate).
- Closing gives every view its own body back (`close`).

Nothing of this is on a view's path while no popover is open: a registered inspector costs a frame
the truth test of `context_menu.INSPECT` beside the one of `MENUS`.

Levers: `GAP`, `place` (where the menu and the inputs go), `WIDTH` / `WIDEST` / `LABEL` (`wide`: a popup has no room of its own to wrap in, so
the popover is given a width its keys fit in), `SOLVES`, `Inspection.rows` (what the dict holds
and how its keys are spelled), `rank` (which origin a derived value is solved for).
"""
from functools import wraps

from meltygui.core.input import context_menu as menus
from meltygui.core.rendering.gui_prototype import ABSENT, AFTER, FILLED, _renderer_name, positional

GAP = 4.0           # between the menu of the click and the inputs under it
WIDTH, WIDEST = 280.0, 520.0    # the popover's width: at least, at most
LABEL = 0.42        # the share of it the longest key is given (a dict's label column: dict_view.SPLIT)
SOLVES = 8          # steps a derived value may take to reach what was asked for
CLOSE = 1e-9        # how near, relative to the value, is reached
MISSES = 64         # caller runs an inspection may ask for to find a call (a view declared in a way no trace sees)


def inspection_gui(view):
    """Register `view`, an `@gui` view of a dict, as what a right click on any view shows of that view's inputs."""
    definition = getattr(view, '__dict__', {}).get('__gui_definition__')
    if definition is None:
        raise TypeError('inspection_gui takes an @gui view: def draw_inspection(input_value: dict)')
    from meltygui.core.rendering.gui_prototype import gui
    from meltygui.view.common.inspection_view import inspection_popup
    body, decoration = definition

    @wraps(body)
    def quiet(**arguments):
        # What the view returns is its `draw_any`'s: an edit made in place in the dict it was
        # handed. Handed on, every view of that dict would run again in the frame of the edit.
        body(**arguments)

    menus.INSPECT[:] = [gui(quiet, **decoration), inspection_popup.__gui_definition__[0]]
    return view


class Row:
    """One key of `Inputs`: its value, where a write goes (`origin`, or None) and, for a value
    that was computed, the rate of each origin it came from (`grad`)."""
    __slots__ = ('value', 'origin', 'grad')

    def __init__(self, value, origin=None, grad=None):
        self.value, self.origin, self.grad = value, origin, grad


class Inputs(dict):
    """The inputs of the inspected view. Read like any dict; an assignment writes the code that
    decides the value (`Inspection.write`) and is kept only when that write was made."""

    def __init__(self, owner):
        dict.__init__(self)
        self.owner = owner
        self.rows = {}

    def __setitem__(self, key, value):
        if self.owner.write(key, value):
            dict.__setitem__(self, key, value)

    def where(self, key):
        """The origin a write to `key` goes to: for code that wants to say so."""
        row = self.rows.get(key)
        return None if row is None else row.origin


def rank(origin):
    """Which origin a derived value is solved for, lowest first: a field, a literal, a view's state."""
    return ('Field', 'Literal', 'Param').index(origin.__class__.__name__)


class Inspection:
    def __init__(self, cache, node):
        from meltygui.core.styling import input_trace
        self.model = input_trace
        self.cache, self.node = cache, node
        # node -> (the renderer it had, the one it runs now, its step after the body or None)
        self.bodies = {}
        self.inputs = Inputs(self)
        self.goals = {}             # key of a derived value -> [what was asked for, steps taken, its value before the last step]
        self.host = 0               # the popover's node, once it ran
        self.start = {}             # the popover's place in this opening, in the inspected view's coordinates (`show`)
        self.menu_fresh, self.menu_done = True, False
        graph = cache.graph
        chain = [node]
        parent = graph.parent(node)
        while parent:
            chain.append(parent)
            parent = graph.parent(parent)
        self.trace = input_trace.Trace(cache, chain)
        self.trace.landed = self.landed
        self.trace.missed = self.missed
        self.misses = 0             # times a caller was run again to find a call (`missed`)
        input_trace.ACTIVE = self.trace
        for outer in chain[1:]:
            self.rebody(outer)
        name = _renderer_name(cache.records[node][2])
        if AFTER.get(name) is None:
            self.rebody(node, menus.attached(name))
        for each in chain:
            cache.invalidate_id(each)

    def plan(self, node, after):
        """The renderer `node` runs while it is inspected: its traced body, or its own with `after`."""
        _, renderer, func = self.cache.records[node]
        inner = None
        if after is None:
            traced = self.model.build(func, helper=True)
            if traced is None:
                return None
            inner = traced.function
        return renderer.__gui_plan__(inner, after)

    def rebody(self, node, after=None):
        renderer = self.cache.records[node][1]
        if not hasattr(renderer, '__gui_plan__'):
            return
        made = self.plan(node, after)
        if made is not None:
            self.bodies[node] = (renderer.__gui_native__, made, after)
            self.cache.executor.rebody(node, made)

    def refreshed(self, node):
        """A source edit replaced the code of `node`'s view (RetainedGui._refresh): its body here is made from the new one."""
        self.trace.resolved.clear()             # a helper may be the function that was edited
        kept = self.bodies.get(node)
        if kept is None:
            return
        _, made, after = kept
        again = self.plan(node, after)
        if again is None:
            again = self.cache.records[node][1].__gui_plan__()
        made.reconfigure(again)

    def close(self):
        """Every view runs its own body again from its next run on."""
        cache = self.cache
        for node, (original, _, _) in self.bodies.items():
            if node in cache.records:
                cache.executor.rebody(node, original)
        self.bodies.clear()
        self.goals.clear()
        if self.model.ACTIVE is self.trace:
            self.model.ACTIVE = None

    def rows(self):
        """{key: Row} of the inspected view, in the order its caller wrote them, then the
        parameters nobody passed."""
        cache, node, trace, model = self.cache, self.node, self.trace, self.model
        func = cache.records[node][2]
        record = trace.calls.get(node)
        passed = record.args if record is not None else {}
        rows = {}
        for name, value in passed.items():
            grad = getattr(value, 'grad', None)
            shown = model.plain(value)
            if not grad:
                rows[name] = Row(shown)
                continue
            grad = trace.expand(grad)
            first = next(iter(grad))
            if len(grad) == 1 and grad[first] in (1.0, None) and model._same(first.read(), shown):
                # Passed as it is: the place itself.
                key = f'{name} = {first.label}' if first.__class__ is model.Field else name
                rows[key] = Row(shown, first)
                continue
            rows[name] = Row(shown, None, grad)
            for origin in sorted(grad, key=rank):
                key = origin.label
                while key in rows and rows[key].origin != origin:
                    key += "'"
                if key not in rows:
                    rows[key] = Row(origin.read(), origin)
        value, arguments = cache.invocations[node]
        state = cache.states.get(node)
        names, first = positional(func)
        for name in names:
            if name in passed or name in FILLED:
                continue
            if name == first and value is not ABSENT:
                rows[name] = Row(value)                 # passed by a caller that was not traced
            elif name in arguments and name != first:
                rows[name] = Row(arguments[name])
            else:
                rows[name] = Row(getattr(state, name, None), model.Param(trace, node, name, name))
        return rows

    def update(self):
        """`inputs` as the last runs say: the same dict while its keys are the same (its values
        written in place, its views run again), another one when they are not."""
        rows = self.rows()
        inputs = self.inputs
        if list(rows) != list(inputs):
            inputs = self.inputs = Inputs(self)
            for key, row in rows.items():
                dict.__setitem__(inputs, key, row.value)
            if self.host:
                self.rerun([self.host])         # the popup hands the registered view the new dict
        else:
            moved = False
            for key, row in rows.items():
                held = dict.__getitem__(inputs, key)
                if held is not row.value and not (held.__class__ is row.value.__class__ and held == row.value):
                    dict.__setitem__(inputs, key, row.value)
                    moved = True
            if moved:
                # The views that draw the dict show the new values: in the next frame when they
                # ran in this one already (an edit made in the popover ran them: no body runs twice).
                self.rerun([node for node, (value, _) in self.cache.invocations.items() if value is inputs])
        inputs.rows = rows
        if self.goals:
            self.pursue(rows)
        return inputs

    def write(self, key, value):
        """`inputs[key] = value`: to the place that decides it, or solved for one when it is derived."""
        row = self.inputs.rows.get(key)
        if row is None:
            return False
        held = dict.get(self.inputs, key)
        if held.__class__ is value.__class__ and held == value:
            return True                         # a view handing back the value it was given writes nothing
        if row.origin is not None:
            self.goals.clear()
            done = row.origin.write(value)
            own = row.origin.__class__ is self.model.Param
        elif row.grad:
            self.goals = {key: [value, 1, row.value]}
            done, own = self.step(row, value), False
        else:
            return False
        if done:
            self.changed(own)
        return done

    def step(self, row, target):
        """Move the origin `row` is most directly computed from so that it becomes `target`,
        as far as its rate here says."""
        best = None
        for origin, rate in row.grad.items():
            if rate and (best is None or rank(origin) < rank(best[0])):
                best = origin, rate
        if best is None or isinstance(target, bool) or not isinstance(target, (int, float)):
            return False
        origin, rate = best
        held = origin.read()
        if isinstance(held, bool) or not isinstance(held, (int, float)):
            return False
        new = held + (target - row.value) / rate
        return origin.write(round(new) if held.__class__ is int else new)

    def pursue(self, rows):
        """After a run: a derived value that is not yet what was asked for takes another step from
        where the last one brought it. (A run that shows the value the step started from has no
        news: the views around have not run since.)"""
        for key, goal in tuple(self.goals.items()):
            row = rows.get(key)
            target, steps, start = goal
            if row is not None and row.grad and row.value == start:
                continue
            if (row is None or not row.grad or steps >= SOLVES
                    or abs(row.value - target) <= CLOSE * max(1.0, abs(target))):
                del self.goals[key]
                continue
            goal[1:] = steps + 1, row.value
            if self.step(row, target):
                self.changed()

    def changed(self, own=False):
        """A write was made: the views around the inspected one run again. Their calls say what it
        is given now, and it runs for that as any view does (`landed`). `own`: the write went to
        a view's state, which no caller passes: the inspected view runs too."""
        chain = self.trace.chain
        # Outermost first: a caller that runs before the view it calls hands it its new value in
        # that same run (the other way round the view has run already, and takes it a frame later).
        self.rerun((chain if own or len(chain) == 1 else chain[1:])[::-1])

    def missed(self, node):
        """`node` ran by itself with other values than its known call passes (the frame put its run
        off until after its caller's): the caller runs once more, and its call is found there."""
        chain = self.trace.chain
        at = chain.index(node) + 1
        if at < len(chain) and chain[at] in self.bodies and self.misses < MISSES:
            self.misses += 1
            self.rerun([chain[at]])

    def landed(self):
        """A caller's run made the inspected view's call again (input_trace.Trace.view): the dict
        follows, also when the view itself has no reason to run."""
        self.misses = 0
        held = self.inputs
        if self.update() is not held:
            self.rerun([self.node])             # other keys: the view declares the popup with the new dict

    def rerun(self, nodes):
        """Run `nodes` again, each once a frame (RetainedGui._edited does the same for a source edit)."""
        cache = self.cache
        ran, since = cache.executor.ran_since, cache.since
        for node in nodes:
            if node not in cache.records:
                continue
            if cache.hosted and ran(node, since):
                cache.wake_next(node)
            else:
                cache.invalidate_id(node)


def wide(inputs):
    """The popover's width: its longest key fits the label column, at the font in force."""
    import meltygui_imgui as imgui
    longest = max(imgui.calc_text_size(str(key)).x for key in inputs)
    return min(max(WIDTH, (longest + 40.0) / LABEL), WIDEST)


def place(click, menu, popover, room, gap=GAP):
    """Where the menu of a click and the inputs go, both inside `room` and never one over the other:
    ((menu left, top), (inputs left, top)). `click`, the results and `room` (width, height) are in
    one space; `menu` and `popover` are sizes, the menu's (0, 0) when there is none.
    - The menu at the click with the inputs under it: one column, options first.
    - Too near the bottom for that: the column is moved up, still stacked.
    - A room too low for the column: side by side, the inputs right of the menu, or left of it."""
    (x, y), (across, down), (wide, tall), (width, height) = click, menu, popover, room
    gap = gap if down else 0.0
    left = min(max(x, 0.0), max(width - across, 0.0))
    under = min(max(x, 0.0), max(width - wide, 0.0))
    column = down + gap + tall
    if column <= height or not down:
        top = min(max(y, 0.0), max(height - column, 0.0))
        return (left, top), (under, top + down + gap)
    top = min(max(y, 0.0), max(height - down, 0.0))
    beside = min(max(y, 0.0), max(height - tall, 0.0))
    if left + across + gap + wide <= width:
        return (left, top), (left + across + gap, beside)
    if left - gap - wide >= 0.0:
        return (left, top), (left - gap - wide, beside)
    # No room beside either: the inputs take the wider side, the menu stays at the click.
    return (left, top), (max(width - wide, 0.0) if left < width - left - across else 0.0, beside)


def show(cache, node, menu):
    """From the inspected view's run, after its body: declare the popover as its popup."""
    router = cache.imgui_input
    inspection = menu.inspect
    inspection.trace.arrived(node)
    inputs = inspection.update()
    if menu.fresh and menu.sections:
        # Measured where it is declared: with the font in force there.
        from meltygui.view.common.context_menu_view import extent
        menu.width, menu.height = extent(menu.sections)
    if not inputs:
        # Nothing to inspect (a root that takes no value): the menu alone, as without an inspector.
        state = None
        if menu.sections:
            from meltygui.view.common.context_menu_view import draw_context_menu
            _, _, state = draw_context_menu(menu.sections, name='context menu', popup=menu.fresh, return_extras=True,
                                            left=menu.left, top=menu.top, width=menu.width, height=menu.height)
    else:
        size = cache.imgui.get_io().display_size
        room = size[0] - cache.origin[0], size[1] - cache.origin[1]
        across = min(wide(inputs), max(room[0], 1.0))      # (a window narrower than its keys ask for: all of it)
        arguments = {'name': 'inspection', 'popup': menu.fresh, 'return_extras': True, 'width': across}
        if menu.fresh:
            # Both are placed here, in the surface (`place`), and handed on in this view's own
            # coordinates: the popover's as its position, the menu's for the popup to declare it at.
            from meltygui.view.common.dict_view import pitch
            x, y = cache.graph.convert_point((0.0, 0.0), source=node, source_content=True)
            # (Its height before it has run: a row of a dict a key. Another kind of popover is fitted in by the popup rules.)
            (left, top), (under, below) = place((x + menu.left, y + menu.top), (menu.width, menu.height),
                                                (across, len(inputs) * pitch()), room)
            menu.left, menu.top = left - x, top - y
            inspection.start = {'left': under - x, 'top': below - y}
        # Its place in this opening, on every declaration: one passed only in the first is gone with
        # the view's next run (a pointer move over the view runs it), and `initial=` is the place of
        # the first opening ever. So it stays where it opened, as a dropdown's list does.
        arguments.update(inspection.start)
        from meltygui.view.common.inspection_view import inspection_popup
        _, _, state = inspection_popup(**arguments)
    menu.fresh = False
    if state is None and router.menu is menu:
        router.menu = None                  # it closed: a pick, Escape or a press outside
        inspection.close()
