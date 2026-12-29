"""Retained rows/columns for @gui. Rust owns edge identity, limits and solving.

The bridge declares relationships and translates their solved bounds into view
allocations. Cached owners keep declarations; only successful executions retire
missing layouts. A cell can mix ordinary ImGui and cached @gui children.
"""
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
import math

from meltygui.core.input.event import EXPAND, QUIET
from meltygui.core.rendering.gui_size import UNBOUNDED


# Lever: a view whose far edge is within this of its window's far edge fills the window (`anchor`).
FILLS = 0.5

# Levers: a right press within this of a cell's left / top edge resizes by that edge, else by
# the right / bottom one. BAND is the compositor's general:right_drag_resize_corner_band default.
BAND = 400          # px
BAND_SHARE = 0.3    # of the cell's span, the cap for small cells


COLUMN = (.12, .15, .18)        # fill behind each column, before the enclosing style
NESTED_COLUMN = (.16, .19, .22)

RECT = ('left', 'top', 'width', 'height')     # the fields of a view's state that are its rectangle


class _Tracked(dict):
    """A geometry table that counts its own mutations in a shared counter.

    Geometry declarations open a layout transaction. While the counter
    and the solver graphs are unchanged, consecutive transactions share one
    snapshot instead of copying every table and forking both graphs again.
    Reads stay plain dictionary operations.
    """
    __slots__ = ('changes',)

    def __init__(self, changes, *contents):
        super().__init__(*contents)
        self.changes = changes

    def __setitem__(self, key, value):
        self.changes[0] += 1
        super().__setitem__(key, value)

    def __delitem__(self, key):
        self.changes[0] += 1
        super().__delitem__(key)

    def pop(self, key, *default):
        if key in self:
            self.changes[0] += 1
        return super().pop(key, *default)

    def clear(self):
        if self:
            self.changes[0] += 1
        super().clear()

    def update(self, *contents, **entries):
        self.changes[0] += 1
        super().update(*contents, **entries)

    def setdefault(self, key, default=None):
        if key not in self:
            self.changes[0] += 1
        return super().setdefault(key, default)

    def popitem(self):
        self.changes[0] += 1
        return super().popitem()


@dataclass(slots=True)
class _Slot:
    """A reusable drawing scope for this execution of the owner."""
    layout: object
    index: int
    declaration: set
    cursor: object = None
    vertices: int = 0
    binds: int = 0

    def __enter__(self):
        layout = self.layout
        manager = layout.manager
        cache = manager.cache
        if (not cache.stack or cache.current != layout.owner or self.declaration is None
                or manager.staged.get(layout.owner) is not self.declaration
                or layout._parent is not manager.cell_scope or layout.identity not in self.declaration
                or manager.layouts.get(layout.identity) is not layout):
            raise RuntimeError('draw a pane in the owner and scope that declared it')
        x, y, w, h = manager.cell_rect(layout, self.index)
        if cache.graphics:
            import meltygui_imgui as imgui
            self.cursor = imgui.get_cursor_screen_pos()
            ox, oy = manager.position(layout.owner)
            # Setting the pane origin replaces the caller's cursor. Carry
            # its active margin with it, leaving the pane clip where it is.
            offset = getattr(imgui.core, '_margin_offset', None)
            dx, dy = offset() if offset else (0., 0.)
            imgui.set_cursor_screen_pos((x-ox+dx, y-oy+dy))
            dl = imgui.get_window_draw_list()
            imgui.begin_group()  # New lines return to the pane's left edge.
            right, bottom = x-ox+w, y-oy+h
            # Nested splits can still grow the owner's wrapping span. Leave
            # clipping at that outer edge to its final capture.
            if layout._wraps_across():
                if layout.axis == 0:
                    bottom = UNBOUNDED
                else:
                    right = UNBOUNDED
            dl.push_clip_rect(x-ox, y-oy, right, bottom, True)
            self.vertices = dl.vtx_buffer_size
            self.binds = manager.binds
        manager.cell_scope = (layout, self.index)
        return w, h

    def __exit__(self, exc_type, exc, tb):
        layout = self.layout
        manager = layout.manager
        manager.cell_scope = layout._parent
        if manager.cache.graphics:
            import meltygui_imgui as imgui
            dl = imgui.get_window_draw_list()
            imgui.end_group()
            dl.pop_clip_rect()
            if layout._cursor == self.cursor and layout.owner in manager.anchored and any(layout.wraps):
                # Restoring the post-item cursor directly would measure the
                # trailing ImGui spacing as part of a wrapping owner.
                layout._reserve()
            else:
                imgui.set_cursor_screen_pos(self.cursor)
            # Bound images and column backgrounds move without recapturing the pane.
            if not layout.raw and dl.vtx_buffer_size - self.vertices > 4 * (manager.binds - self.binds):
                layout.raw = True
                manager.changes[0] += 1


@dataclass
class Layout:
    """Unpack, iterate, index or slice the panes of one columns() or rows() call.

    Enter a pane in the scope that declared it. Its context yields the
    available (width, height) after padding. Slices return tuples of panes.
    """
    manager: object
    owner: int
    identity: tuple
    serial: int
    axis: int
    keys: tuple
    edges: list
    cross: tuple
    padding: float
    minima: tuple
    maxima: tuple
    raw: bool = False
    kept: bool = False
    children: dict = field(default_factory=dict)
    _remember: tuple | None = None
    _bounds: tuple | None = None  # enclosing edges before the cursor advances
    _parent: tuple | None = None
    _cursor: object = None
    _foreground: object = None
    _fill: tuple | None = None        # rows carry the enclosing column's shade
    _columns: tuple | None = None     # first vertex and local rectangles in the owner's drawing
    _header = False     # the fixed row above a tile, without a draggable divider

    def __len__(self):
        return len(self.keys)

    def __getitem__(self, index):
        indices = range(len(self))[index]
        if isinstance(indices, range):
            return tuple(self[i] for i in indices)
        return _Slot(self, indices, self.manager.staged.get(self.owner))

    @property
    def across(self):
        """Full span perpendicular to the dividers' motion."""
        position = self.manager.axes[1 - self.axis].position
        return position(self.cross[1]) - position(self.cross[0])

    @property
    def wraps(self):
        """Whether the owning view wraps its width and height, in that order."""
        return self.manager.wraps(self.owner)

    def _wraps_across(self):
        """The owner's content sets this span, so its previous size cannot clip it."""
        cross = 1 - self.axis
        return self.wraps[cross] and self.cross[1] == self.manager.frames[self.owner][1][cross][1]

    def move(self, divider, delta):
        """Move divider 1..n-1 relative to its current position."""
        if not 0 < divider < len(self):
            raise IndexError(divider)
        if self.manager.layouts.get(self.identity) is not self:
            raise RuntimeError('divider has retired')
        return self.manager.drag(self, divider, delta, token=None)

    def finish(self):
        """End a custom divider gesture after the last move."""
        self.manager.end_gesture()

    def sizes(self):
        """Return current widths or heights including padding.

        Reading subscribes the owner to a redraw on release if the sizes
        changed. Automatic persistence works without reading the sizes.
        """
        self.kept = True
        return self._sizes()

    def _sizes(self):
        position = self.manager.axes[self.axis].position
        return [position(b)-position(a) for a,b in zip(self.edges,self.edges[1:])]

    def cell(self, key):
        if key not in self.keys:
            raise KeyError(key)
        return self[self.keys.index(key)]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None and self._cursor is None:
            self._reserve()

    def _rects(self):
        manager = self.manager
        ox, oy = manager.projected_position(self.owner)
        left, top, width, height = manager.layout_rect(self)
        right, bottom = left + width, top + height
        inset = min(2., max(1., self.padding * .5))
        top, bottom = top + inset, bottom - inset
        # Nested splits share edges. Intersect their padding instead of adding it.
        parent = self._parent
        while parent and parent[0].owner == self.owner:
            x, y, w, h = manager.cell_rect(*parent)
            left, top = max(left, x), max(top, y)
            right, bottom = min(right, x+w), min(bottom, y+h)
            parent = parent[0]._parent
        top, bottom = math.floor(top - oy + .5), math.floor(bottom - oy + .5)
        position = manager.axes[0].position
        rects = []
        for a, b in zip(self.edges, self.edges[1:]):
            x = math.floor(max(left, position(a) + inset) - ox + .5)
            end = math.floor(min(right, position(b) - inset) - ox + .5)
            rects.append((x, top, max(x, end), max(top, bottom)))
        return rects

    def _paint_columns(self):
        import meltygui_imgui as imgui
        from meltygui.core.styling.relative_style import NOW

        draw = imgui.get_window_draw_list()
        rects = self._rects()
        first = draw.vtx_buffer_size
        # Don't bake a moving parent pane's scissor into the cached fills.
        nested = self.owner in self.manager.tiles or (self._parent and self._parent[0].owner == self.owner)
        if nested:
            draw.push_clip_rect(0, 0, UNBOUNDED, UNBOUNDED, False)
        try:
            for rect in rects:
                draw.add_rect_filled(*rect, self._fill)
        finally:
            if nested:
                draw.pop_clip_rect()
        self._columns = None
        if (draw.vtx_buffer_size - first == 4 * len(self) and not NOW[0].effect
                and not NOW[0].spaces and hasattr(self.manager.cache.gpu, '_place_columns')):
            self._columns = first, rects
            self.manager.binds += len(self)
        else:
            # Rounded or transformed fills need their original drawing call on resize.
            self.raw = True

    def _reserve(self):
        self.manager.wrap(self)
        if self.manager.cache.graphics:
            import meltygui_imgui as imgui
            x, y, w, h = self.manager.layout_rect(self)
            ox, oy = self.manager.position(self.owner)
            imgui.set_cursor_screen_pos((x-ox, y-oy))
            imgui.dummy(w, h)
            self._cursor = imgui.get_cursor_screen_pos()


class _Growth:
    """Measure travel against the box at press, in the host's stable drag coordinates."""

    def __init__(self, cache, node, event, pointer):
        self.node, self.event = node, event
        self.parent = cache.graph.parent(node)
        self.start = event.growth
        self.size = cache.graph.rect(node)[2:]
        self.origin = pointer[0] - event.x, pointer[1] - event.y
        self.slack = 0.
        self.container = None
        if self.parent and cache.graph.is_scrollable(self.parent):
            height = cache.graph.rect(self.parent)[3]
            self.slack = max(0., height - cache.states[self.parent]._peek('content_height', height))
            self.container = cache.inputs.get(self.parent)
            if self.container is QUIET:
                self.container = None
            if self.container:
                self.outer = self.container.growth

    def move(self, geometry, gesture, pointer):
        event = self.event
        local = [p - o for p, o in zip(pointer, self.origin)]
        travel = []
        for at, size in zip(local, self.size):
            margin = min(event.margin, size / 2)
            travel.append(at - min(max(at, margin), size - margin))

        # Trailing space below a scroll list can take the edit before the pane has to grow.
        free = min(self.slack, max(0., travel[1]))
        travel[1] -= free
        for axis, delta in enumerate(travel):
            if delta and axis in gesture['targets']:
                pair = gesture['paths'][axis][0]
                gesture['targets'][axis] = pair[int(delta > 0)], None, pair[2]
        travel = tuple(travel)
        if travel != gesture['last']:
            geometry.drive(gesture, travel)

        # Only the distance the solver granted belongs in the new bounds.
        added = [0.] * 4
        for axis, (edge, _, _) in gesture['targets'].items():
            amount = geometry.axes[axis].position(edge) - gesture['base'][axis][edge]
            added[axis if amount < 0 else axis + 2] = abs(amount)
        event.x, event.y = local[0] + added[0], local[1] + added[1]
        if self.container:
            self.container.growth = tuple(a + b for a, b in zip(self.outer, added))
        added[3] += free
        growth = tuple(a + b for a, b in zip(self.start, added))
        if event.growth != growth:
            event.growth = growth
            if self.parent:
                geometry.cache.graph.invalidate_node(self.parent)
            geometry.cache.graph.invalidate_node(self.node)

    def finish(self, cache):
        for node, event in ((self.node, self.event), (self.parent, self.container)):
            if event and node in cache.states:
                cache.states[node].configure({'meltygui.growth': event.growth}, {}, {})


class GuiGeometry:
    def __init__(self, cache):
        from meltygui.core.rendering._gui_native import EdgeGraph
        self.cache = cache
        self.axes = (EdgeGraph(), EdgeGraph())
        # Counts mutations of the tables below and of Layout fields; with the
        # solver graphs' own counters it tells when a snapshot is still current.
        self.changes = [0]
        self.layouts = _Tracked(self.changes)
        self.owner_layouts = {}
        self.tiles = {}         # tile layout owner -> its corners and active drag
        self.frames = _Tracked(self.changes)
        self.bindings = _Tracked(self.changes)
        self.staged = {}
        self.transactions = {}
        self._snapshot_stamp = None
        self._snapshot_value = None
        self.cell_scope = None
        self.page_scope = None
        self.serial = 1000000
        self.gesture = None
        self.retired_dividers = {}  # only for the duration of a drag
        self.sequence = 0
        self.last_error = None
        self.offset = (0.,0.)
        # Height of the window's title bar: the root's space starts under it
        # (gui_window_prototype.title_bar). 0 without one.
        self.inset = 0.
        self.native = None
        self.windows = _Tracked(self.changes)
        self.claim = (False,False)
        self.frozen = set()
        # Views whose frame is tied to their window's (`anchor`): the solver places them. Each with
        # the views whose commit can move it (itself and its ancestors); `loose` are not placed yet.
        self.anchored = {}
        self.loose = set()
        self.snug = set()           # (wrapping view, axis) as small as its cells allow: `shrink`
        # What `apply` last placed, so that it visits only the cells that changed since: the edge
        # positions of each axis with the solver stamp they were read at, each layout owner's
        # origin and scroll, and the bound views still to place (`stale`).
        # Number of quads bound to edges so far, including column backgrounds.
        self.binds = 0
        self.placed_edges = ({}, {})
        self.placed_stamps = [None, None]
        self.placed_owners = {}
        self.placed = {}            # bound view -> (what its place was worked out from, rect, clip)
        self.stale = set()

    def position(self, node):
        x,y=self.cache._position(node)
        return x+self.offset[0],y+self.offset[1]

    def projected_position(self,node):
        if not node:
            if self.native and self.native.pairs:
                return self.native.origin(tuple(g.position(pair[0]) for g,pair in zip(self.axes,self.native.pairs)))
            return self.offset
        if node in self.frames:return self.frame_rect(node)[:2]
        if node in self.bindings:return self.cell_rect(*self.bindings[node])[:2]
        graph=self.cache.graph
        parent=graph.parent(node)
        x,y=self.projected_position(parent)
        if parent:
            sx,sy=graph.state(parent)._peek('scroll_offset')
            x,y=x-sx,y-sy
        state=graph.state(node)
        px,py=state._peek('left'),state._peek('top');ox,oy=state._peek('content_offset')
        return x+px+ox,y+py+oy

    def carry_origin(self,node):
        parent=self.cache.graph.parent(node)
        position=self.projected_position(parent)
        if self.portal(parent) is None:
            # Native near-edge resize rebases local coordinates; the Rust
            # solver already owns the windows' screen positions. Carry only
            # actual layout reflow here, not the native frame's translation.
            origin=self.projected_position(0)
            return tuple(p-o for p,o in zip(position,origin))
        return position

    def translate_window(self,node,axis,delta):
        if not delta:return
        graph=self.axes[axis]
        owned=set()
        for child,(serial,_,_) in self.frames.items():
            if self.portal(child)==node:owned.update(graph.owner_edges(serial))
        for layout in self.layouts.values():
            if self.portal(layout.owner)==node:owned.update(graph.owner_edges(layout.serial))
        graph.set_positions({e:graph.position(e)+delta for e in owned})

    def carry_windows(self,baseline):
        for node in sorted(self.windows,key=self.depth):
            parent=self.cache.graph.parent(node)
            if not parent:continue
            new=self.carry_origin(node)
            old=baseline.setdefault(node,new)
            for axis in range(2):
                delta=new[axis]-old[axis]
                self.translate_window(node,axis,delta)
                self.contain_carried(node,axis,delta)

    def contain_carried(self,node,axis,delta):
        if not delta or self.native is None:return
        graph=self.axes[axis]
        edge=self.windows[node][axis][1 if delta>0 else 0]
        target=graph.position(edge)
        graph.set_positions({edge:target-delta})
        graph.solve(edge,target,self.native.walls(axis))

    def _id(self):
        self.serial += 1
        return self.serial

    def pinned(self,node,axis):
        """A pixel size on the call pins that axis. A pixel size on the definition
        sets its initial size. None on either wraps to content. RetainedGui marks
        fixed and wrapped axes with fixed_width or fixed_height so a drag carries
        the opposite edge along (see span and docs/WINDOW_COLLISION_COLUMNS.md).
        """
        return ('fixed_width','fixed_height')[axis] in self.cache.invocations[node][1]

    def span(self,node):
        """The sizes a window's frame may take, per axis: its minimum to its maximum, or the one
        size of a pinned axis (the size its content measured where it wraps)."""
        pairs=self.bounds(node)
        serial=self.frames[node][0]
        args=self.cache.invocations[node][1]
        size=self.cache.graph.rect(node)[2:]
        for axis,(graph,(near,far)) in enumerate(zip(self.axes,pairs)):
            # A window is never under 1x1, whatever minimum it declares.
            lo=max(1.,args.get('min_width' if axis==0 else 'min_height',0.))
            hi=args.get('max_width' if axis==0 else 'max_height',8192.)
            if self.pinned(node,axis):
                fixed=args[('fixed_width','fixed_height')[axis]]
                lo=hi=max(1.,size[axis] if fixed is None else fixed)
            try:
                graph.replace_cells(serial,[(near,far,float(lo),float(hi))])
            except ValueError:
                # What surrounds the window leaves no room for that size: the previous span stands.
                pass

    def window(self,node):
        self._open_transactions()
        pairs=self.bounds(node)
        serial=self.frames[node][0]
        self.span(node)
        if node not in self.windows:
            graph=self.axes[1]
            # The title strip is the window's content offset (0 for a popover).
            title=float(self.cache.title_height(node))
            top=graph.edge(serial,'title',graph.position(pairs[1][0])-title)
            graph.replace_cells(serial+10**9,[(top,pairs[1][0],title,title)])
            self.windows[node]=(pairs[0],(top,pairs[1][1]))
        if self.native is not None:self.native.connect(node)
        return self.windows[node]

    def walls(self,axis,node):
        if self.native is not None:
            return self.native.walls(axis)
        owner=self._frame_owner(node)
        while owner in self.anchored:               # a tied view pushes its window: the walls are that window's
            owner=self._frame_owner(self.holder(owner))
            if self.cache.graph.parent(owner):
                owner=self._frame_owner(self.holder(owner))
        return list(self.bounds(owner)[axis])

    def frame_rect(self,node):
        pairs=self.frames[node][1]
        values=[tuple(g.position(e) for e in pair) for g,pair in zip(self.axes,pairs)]
        return values[0][0],values[1][0],values[0][1]-values[0][0],values[1][1]-values[1][0]

    def bounds(self, node):
        self._open_transactions()
        binding = self.bindings.get(node)
        if node not in self.frames:
            x, y = self.position(node)
            _, _, w, h = self.cache.graph.rect(node)
            serial = self._id()
            pairs = tuple((g.edge(serial, 'near', p), g.edge(serial, 'far', p+s))
                          for g, p, s in zip(self.axes, (x,y), (w,h)))
            self.frames[node] = (serial, pairs, (x,y,w,h))
            if binding:
                layout, index = binding
                along = (layout.edges[index], layout.edges[index+1])
                outer = (along,layout.cross) if layout.axis==0 else (layout.cross,along)
                for graph, (a,b), (c,d) in zip(self.axes, outer, pairs):
                    p=layout.padding
                    graph.replace_cells(serial, [(a,c,p,p),(d,b,p,p),(c,d,0.,None)])
        if self.native is not None:
            self.native.connect(node)
        return self.frames[node][1]

    def sync_projection(self, node):
        owner=self._frame_owner(node)
        if owner not in self.frames:return
        current=self.frame_rect(owner)
        desired=self.position(owner)
        if current[:2] != desired:
            self.translate_frame(owner, desired)
            if owner in self.anchored:
                self.anchor(owner)

    def translate_frame(self, owner, position):
        """Move bound frames and splits together, keeping their local offsets."""
        for axis, graph in enumerate(self.axes):
            near = self.frames[owner][1][axis][0]
            shift = position[axis] - graph.position(near)
            if not shift:
                continue
            ids = {e for child, (serial, _, _) in self.frames.items() if self._frame_owner(child) == owner
                   for e in graph.owner_edges(serial)}
            ids.update(e for layout in self.layouts.values() if self._frame_owner(layout.owner) == owner
                       for e in graph.owner_edges(layout.serial))
            base = self.gesture['base'][axis] if self.gesture and owner in self.anchored else {}
            graph.set_positions({e: position[axis] + (base[e] - base[near]) if e in base and near in base
                                 else graph.position(e) + shift for e in ids})

    def projection_delta(self, node):
        live=self.position(node);projected=self.projected_position(node)
        return live[0]-projected[0],live[1]-projected[1]

    def _snapshot(self):
        """The current geometry, copied only when it changed since the last copy."""
        stamp = (self.changes[0], self.axes[0].mutations, self.axes[1].mutations)
        if stamp != self._snapshot_stamp:
            saved = {}
            for key, layout in self.layouts.items():
                state = layout.__dict__.copy()
                state['children'] = dict(layout.children)
                saved[key] = (layout,state)
            self._snapshot_value = (tuple(g.fork() for g in self.axes), saved,
                                    dict(self.frames), dict(self.bindings), dict(self.windows))
            self._snapshot_stamp = stamp
        return self._snapshot_value

    def _open_transactions(self):
        """Take deferred snapshots before the first declaration changes geometry."""
        transactions = self.transactions
        for owner in self.cache.stack:
            if transactions.get(owner) is None:
                transactions[owner] = self._snapshot()
                self.staged[owner] = set()

    def begin(self, node):
        """Open the owner's layout transaction. Returns True when reconciling
        its frame moved views, so the caller re-reads the node's origin."""
        if not self.transactions and self.gesture is None:
            for window in self.windows:self.sync_projection(window)
        # A leaf only needs rollback if it starts declaring geometry. Bindings
        # still need apply() at commit to place their newly captured images.
        if not self.windows and node not in self.frames and node not in self.owner_layouts:
            if node in self.bindings:
                self.transactions[node] = None
            return False
        # Geometry commits with the declaration owner. An unchanged layout
        # shares its snapshot between owners.
        self.transactions[node] = self._snapshot()
        self.staged[node] = set()
        moved = False
        if node in self.frames and node not in self.bindings:
            serial, pairs, old = self.frames[node]
            old=self.frame_rect(node)
            x, y = self.position(node)
            _, _, w, h = self.cache.graph.rect(node)
            if node in self.anchored:
                # A wrapping axis has the size its cells gave it, not one a caller could place anew.
                wraps = self.wraps(node)
                if wraps[0]: w = old[2]
                if wraps[1]: h = old[3]
            rect = (x,y,w,h)
            if rect != old:
                if node in self.anchored:
                    # The caller placed the view anew: let go, `anchor` ties it again at the new gaps.
                    for graph in self.axes:graph.replace_cells(serial,[])
                if self.native is not None:self.native.loose(node)
                self.translate_frame(node, rect)
                for axis, (graph, (near, far)) in enumerate(zip(self.axes, pairs)):
                    graph.solve(far, rect[axis]+rect[axis+2], [near])
                self.frames[node] = (serial,pairs,rect)
                if self.native is not None:self.native.connect(node)
                self.apply()
                moved = True
        return moved

    def captured(self,node):
        if node not in self.frames:return
        if node in self.windows:self.span(node)     # a window that wraps: its content's new size
        _,_,w,h=self.cache.graph.rect(node)
        wraps=self.wraps(node) if node in self.anchored else (False,False)
        for axis,(graph,(near,far),size) in enumerate(zip(self.axes,self.frames[node][1],(w,h))):
            if wraps[axis]:continue                 # its cells gave it its size (`wrap`)
            graph.solve(far,graph.position(near)+size,[near])

    def commit(self, node):
        fresh = self.staged.pop(node, set())
        # Only an owner of layouts can have stale layouts or cell bindings.
        owned = self.owner_layouts.get(node)
        if owned:
            for key in sorted(owned-fresh, key=lambda key:self.layouts[key].serial):
                self.remove_layout(key)
            if node in self.owner_layouts:
                for child,(layout,index) in tuple(self.bindings.items()):
                    if layout.owner==node and child not in layout.children:
                        self.bindings.pop(child)
            elif node in self.anchored:
                self.release(node)
                self.drop_frame(node)
        if self.windows:
            graph = self.cache.graph
            for window in sorted((w for w in self.windows if graph.contains(w)),key=self.depth):
                parent=self.cache.graph.parent(window)
                if window!=node and self.descendant(parent,node):
                    desired=self.position(window)
                    current=self.frame_rect(window)
                    for axis in range(2):
                        delta=desired[axis]-current[axis]
                        self.translate_window(window,axis,delta)
                        self.contain_carried(window,axis,delta)
        self.apply(node)
        self.transactions.pop(node, None)

    def abort(self, node):
        self.staged.pop(node, None)
        snapshot = self.transactions.pop(node, None)
        if snapshot:
            # Enclosing transactions can share this snapshot: restore copies.
            axes, saved, frames, bindings, windows = snapshot
            changes = self.changes
            self.axes = tuple(g.fork() for g in axes)
            self.frames, self.bindings = _Tracked(changes, frames), _Tracked(changes, bindings)
            self.windows = _Tracked(changes, windows)
            self.layouts = _Tracked(changes, {key:layout for key,(layout,state) in saved.items()})
            self.owner_layouts = {}
            for key,layout in self.layouts.items():self.owner_layouts.setdefault(layout.owner,set()).add(key)
            for layout,state in saved.values():
                layout.__dict__.update(state)
                layout.children = _Tracked(changes, state['children'])
            changes[0] += 1
            self.snug.clear()
            # The graphs are other objects now: place every cell again.
            self.placed_stamps = [None, None]
            self.placed_edges = ({}, {})
            self.placed.clear()
            self.stale.update(self.bindings)

    def _frame_owner(self, node):
        while node in self.bindings:
            node = self.bindings[node][0].owner
        return node

    def _cursor_gap(self, owner, bounds):
        """Space already used in the owner, or in the pane containing this split."""
        if not self.cache.graphics or owner in self.tiles:
            return 0., 0.
        import meltygui_imgui as imgui
        x, y = imgui.get_cursor_screen_pos()
        # _Slot carries the active margin into each pane.
        offset = getattr(imgui.core, '_margin_offset', None)
        if offset:
            dx, dy = offset()
            x -= dx
            y -= dy
        padding = 0.
        if self.cell_scope and self.cell_scope[0].owner == owner:
            ox, oy = self.position(owner)
            x -= self.axes[0].position(bounds[0][0]) - ox
            y -= self.axes[1].position(bounds[1][0]) - oy
            padding = self.cell_scope[0].padding
        # A directly nested split shares the original edges. Ignore float32
        # cursor rounding at fractional dividers.
        return (0. if abs(x - padding) < .001 else max(0., x),
                0. if abs(y - padding) < .001 else max(0., y))

    def _constraints(self, layout, axis, cells, gap):
        """Tie the start to the parent with a fixed gap. A wrapping header
        can change that gap without replacing the dividers being dragged."""
        graph = self.axes[axis]
        near = layout._bounds[axis][0]
        start = cells[0][0]
        if start != near:
            cells.append((near, start, gap, gap))
        try:
            changed = graph.replace_cells(layout.serial, cells)
        except ValueError:
            if not self.loosen(layout.owner, axis): raise
            changed = graph.replace_cells(layout.serial, cells)
        if changed:
            self.snug.discard((self._frame_owner(layout.owner), axis))
            if start != near:
                graph.solve(start, graph.position(near) + gap, [near])
        return changed

    def declare(self, keys, *, axis, key, sizes=None, mins=None, maxes=None, fixed=None, padding=4.):
        if not self.cache.stack:
            raise RuntimeError('rows/columns require a cached @gui owner')
        self._open_transactions()
        owner = self.cache.current
        keys = tuple(range(keys)) if isinstance(keys, int) else tuple(keys)
        if not keys or len(set(keys)) != len(keys):
            raise ValueError('layout cell keys must be nonempty and unique')
        def values(value, default):
            if value is None: return (default,)*len(keys)
            if isinstance(value,(int,float)): return (value,)*len(keys)
            value = tuple(value)
            if len(value)!=len(keys): raise ValueError('one span value per cell required')
            return value
        minima = values(mins, 60. if axis==0 else 40.)
        maxima = values(maxes, None)
        fixed_spans=values(fixed,None)
        minima=tuple(lo if span is None else span for lo,span in zip(minima,fixed_spans))
        maxima=tuple(hi if span is None else span for hi,span in zip(maxima,fixed_spans))
        if any(not math.isfinite(lo) or lo<0 or (hi is not None and (not math.isfinite(hi) or hi<lo))
               for lo,hi in zip(minima,maxima)):
            raise ValueError('cell limits must be finite, nonnegative, and minimum <= maximum')
        if not math.isfinite(padding) or padding<0:
            raise ValueError('padding must be finite and nonnegative')
        identity = (owner, axis, key)
        if identity in self.staged[owner]:
            raise ValueError('layout keys must be unique within their owner')
        self.staged[owner].add(identity)
        if self.cell_scope is not None and self.cell_scope[0].owner==owner:
            outer,index = self.cell_scope
            along = (outer.edges[index],outer.edges[index+1])
            bounds = (along,outer.cross) if outer.axis==0 else (outer.cross,along)
        else:
            bounds = self.bounds(owner)
        gap = self._cursor_gap(owner, bounds)
        pair, cross = bounds[axis], bounds[1-axis]
        graph = self.axes[axis]
        layout = self.layouts.get(identity)
        if layout is None or layout.keys != keys or layout._bounds != bounds:
            if layout is not None:
                self.remove_layout(identity)
                # Refit a clipped root before seeding the replacement split
                # from space that only the old minima required.
                if self.native and self.native.hosted and self.native.mode=='walls':
                    root=self._frame_owner(owner)
                    if root in self.cache.root_ids:
                        start,end=self.frames[root][1][axis]
                        limit=self.native.last[axis][1]
                        if graph.position(end)>limit:graph.solve(end,limit,[start])
            serial = self._id()
            a, b = map(graph.position,pair)
            a += gap[axis]
            weights = values(sizes, None)
            explicit = sum(v for v in weights if v is not None)
            missing = sum(v is None for v in weights)
            widths = [max(0.,(b-a-explicit)/missing) if v is None else float(v) for v in weights]
            if any(not math.isfinite(v) or v<0 for v in widths):
                raise ValueError('initial sizes must be finite and nonnegative')
            if not missing and sum(widths)>0:
                widths = [v*(b-a)/sum(widths) for v in widths]
            edges = [pair[0]]
            previous = self.retired_dividers.get((self.cache.uniques[owner], axis, key, keys))
            at = a
            for index, width in enumerate(widths[:-1]):
                at += width
                prior = previous and previous[index]
                edges.append(graph.edge(serial, f'divider:{index}', at, pair[0], prior))
            edges.append(pair[1])
            layout = Layout(self,owner,identity,serial,axis,keys,edges,cross,float(padding),minima,maxima,
                            children=_Tracked(self.changes), _bounds=bounds)
            self.layouts[identity] = layout
            self.owner_layouts.setdefault(owner,set()).add(identity)
        # Untouched axes still share the original edge, including nested tiles.
        along_start = gap[axis] and layout.edges[0] == pair[0]
        cross_start = gap[1-axis] and layout.cross == cross
        if along_start or cross_start:
            # A cached child frame may still be tied to the old near edge.
            # Let bind reconnect it when this split first gains a header.
            for child in layout.children:
                if child in self.frames:
                    self.bindings.pop(child, None)
        if along_start:
            start = graph.edge(layout.serial, 'start', graph.position(pair[0]) + gap[axis])
            layout.edges = [start, *layout.edges[1:]]
        if cross_start:
            across = self.axes[1-axis]
            start = across.edge(layout.serial, 'start', across.position(cross[0]) + gap[1-axis])
            layout.cross = start, cross[1]
        if layout.cross != cross:
            self._constraints(layout, 1-axis, [(*layout.cross, 0., None)], gap[1-axis])
        cells = [(a,b,float(lo),None if hi is None else float(hi))
                 for a,b,lo,hi in zip(layout.edges,layout.edges[1:],minima,maxima)]
        changed = self._constraints(layout, axis, cells, gap[axis])
        layout.padding = float(padding)
        layout.minima, layout.maxima, layout.raw, layout.kept = minima, maxima, False, False
        layout._parent = self.cell_scope
        parent = self.cell_scope if self.cell_scope and self.cell_scope[0].owner == owner else self.bindings.get(owner)
        layout._fill = parent[0]._fill if parent else None
        if axis == 0:
            layout._fill = NESTED_COLUMN if layout._fill == COLUMN else COLUMN
        else:
            layout._foreground = getattr(self.cache.captures.get(owner), 'foreground', None)
        layout._cursor = None
        layout.children.clear()
        self.changes[0] += 1
        # The drag already solved the shared edges. A window resize redeclares
        # every split, but only a changed or unsatisfied layout needs projection.
        if not changed and graph._satisfied():
            return layout
        # Normalize initial dividers with BOTH frame edges held. The requested
        # minima are never silently lowered to fit an impossible allocation.
        near, far = layout.edges[0], layout.edges[-1]
        available = graph.position(far)-graph.position(near)
        required = graph.span(near,far) or 0
        cap = graph.span(near,far,True)
        if available+1e-6 < required:
            # Less room than the cells need (a window opened smaller than its saved layout): make
            # it as a resize would. Push the far edge out, then the near one back, each squeezing
            # its neighbours inside the walls; what is still missing grows the owner's frame past
            # its rectangle, where shrinking a window under its layout's minimum leaves it too.
            walls=self.walls(axis,owner)
            start=self.bounds(self._frame_owner(owner))[axis][0]
            for edge,held in ((far,walls),(near,walls),(far,[start])):
                if graph.position(far)-graph.position(near)+1e-6 >= required or edge in held:continue
                target=graph.position(near)+required if edge==far else graph.position(far)-required
                graph.solve(edge,target,held)
        elif cap is not None and available-1e-6>cap:
            graph.solve(far,graph.position(near)+cap,self.walls(axis,owner))
        available=graph.position(far)-graph.position(near)
        if available+1e-6 < required or (cap is not None and available-1e-6>cap):
            raise ValueError(f'unsatisfied layout span: available={available:g}, minimum={required:g}, maximum={cap}')
        # Project the initial/requested widths into their allowed intervals.
        # Starting sizes are preferences; fixed spans and limits are contracts.
        lows=[graph.span(a,b) or 0. for a,b in zip(layout.edges,layout.edges[1:])]
        highs=[graph.span(a,b,True) for a,b in zip(layout.edges,layout.edges[1:])]
        widths=[max(lo,min(float('inf') if hi is None else hi,graph.position(b)-graph.position(a)))
                for a,b,lo,hi in zip(layout.edges,layout.edges[1:],lows,highs)]
        for _ in range(len(widths)+1):
            delta=available-sum(widths)
            if abs(delta)<1e-6:break
            eligible=[i for i,w in enumerate(widths) if w>lows[i]+1e-6] if delta<0 else [
                i for i,w in enumerate(widths) if highs[i] is None or w<highs[i]-1e-6]
            if not eligible:raise ValueError('unsatisfied shared layout constraints')
            for i in eligible:
                widths[i]=max(lows[i],min(float('inf') if highs[i] is None else highs[i],widths[i]+delta/len(eligible)))
        at=graph.position(near)
        for edge,size in zip(layout.edges[1:-1],widths):
            at+=size
            graph.solve(edge,at,[near,far])
        for i, edge in enumerate(layout.edges[1:-1],1):
            low = graph.position(near)+(graph.span(near,edge) or 0.)
            high = graph.position(far)-(graph.span(edge,far) or 0.)
            graph.solve(edge, max(low,min(high,graph.position(edge))), [near,far])
        return layout

    def holder(self, node):
        """The window a view is in: its nearest window ancestor, or the root view."""
        graph=self.cache.graph
        window=node
        while graph.parent(window) and (window==node or not graph.is_portal(window)):
            window=graph.parent(window)
        return window

    def release(self, node):
        """Forget a view `anchor` constrained: it is gone, or in a cell now."""
        self.anchored.pop(node,None)
        self.loose.discard(node)
        self.snug.discard((node,0))
        self.snug.discard((node,1))

    def put(self, node, width, height):
        """Only the size comes from the solver. Keep the caller's local origin
        so a moving pane carries its cached descendants exactly once."""
        graph=self.cache.graph
        if graph.rect(node)[2:]==(width,height):return
        fields={}
        wraps=self.wraps(node)
        if not wraps[0]:fields['width']=width
        if not wraps[1]:fields['height']=height
        graph.state(node).configure(fields,fields,{})

    def disown(self, node):
        """A view about to be constrained by `anchor`: drop the place and size a session saved
        as authored for it (written by `graph.allocate` before `put` was), keeping the
        values, and run its caller again so that the call's own resolve."""
        graph=self.cache.graph
        state=graph.state(node)
        authored=state.save_state()[2]
        stale={name:getattr(state,name) for name in RECT if name in authored}
        if not stale:return
        for name in stale:delattr(state,name)
        state.configure(stale,stale,{})
        # The call was remembered as resolved to the authored rectangle: resolve it again.
        self.cache.declared.forget(self.cache.declarations[node].handle)
        graph.invalidate_node(graph.parent(node))

    def gap(self, node, axis, a=None):
        """Keep the offset to the containing near edge, unless already outside it."""
        graph=self.axes[axis]
        if a is None:a=self.bounds(self.holder(node))[axis][0]
        c=self.frames[node][1][axis][0]
        near=graph.position(c)-graph.position(a)
        return [(a,c,near,near)] if near>=0. else []

    def wraps(self, node):
        """Per axis, whether the view is as large as its content (`width=None` / `height=None`)."""
        arguments=self.cache.invocations[node][1]
        return arguments.get('width',0.) is None, arguments.get('height',0.) is None

    def enclosing_pane(self,node):
        """Find the containing cell through ordinary views, stopping at a window."""
        graph=self.cache.graph
        while node and not graph.is_portal(node):
            if node in self.bindings:return self.bindings[node]
            node=graph.parent(node)
        return None

    def fill_edges(self,node,index,pane):
        """Return the actual enclosing edges for a fill, including the pane inset."""
        if pane:
            layout,cell=pane
            a,b=layout.edges[cell:cell+2] if layout.axis==index else layout.cross
            padding=layout.padding
        else:
            a,b=self.frames[self.holder(node)][1][index]
            padding=0.
        position=self.axes[index].position
        far=position(b)-position(self.frames[node][1][index][1])
        if 0.<=far-padding<FILLS:return a,b,far

    def anchor(self, node):
        """Constrain each axis to the enclosing pane or window.
        - fill: both edges follow the pane, including its padding. Divider pressure
          passes through that pane's neighbors before reaching the window.
        - a number: a span that cannot change. To move one of its edges the solver has to move
          the other, and through the gap the window's near edge: a divider pushed against the
          right edge of a view at left=100, width=400 moves the window's left edge.
        - wrap (None): a span that cannot change either, as small as the view's rows and columns
          can be made. It is found as they are declared (`wrap`).
        Rows and columns call this automatically. A parent cell already constrains its
        children. See "Views placed in a window" in docs/WINDOW_COLLISION_COLUMNS.md."""
        graph=self.cache.graph
        if node in self.bindings or graph.is_portal(node):return
        window=self.holder(node)
        if window==node:return
        outer,inner=self.bounds(window),self.bounds(node)
        if self.native is None and graph.parent(window):
            self.bounds(self.holder(window))        # what `walls` holds a drag in this view with: made now, not mid drag
        serial=self.frames[node][0]
        wraps=self.wraps(node)
        pane=self.enclosing_pane(node)
        for index,(axis,(c,d)) in enumerate(zip(self.axes,inner)):
            fill=None if wraps[index] else self.fill_edges(node,index,pane)
            if fill:
                a,b,far=fill
                span=(d,b,far,far)
            else:
                a=outer[index][0]
                size=axis.position(d)-axis.position(c)
                span=(c,d,size,size)
            axis.replace_cells(serial,self.gap(node,index,a)+[span])
        if node not in self.anchored:
            self.disown(node)
            above={node}
            parent=graph.parent(node)
            while parent:
                above.add(parent)
                parent=graph.parent(parent)
            self.anchored[node]=frozenset(above)
            self.loose.add(node)

    def loosen(self, node, axis):
        """Drop the fixed size `anchor` gave the frame `node` is laid out in, along `axis`: its
        cells need more room than it has, and it grows past its rectangle as a window under its
        layout's minimum does. Returns whether there was one to drop."""
        node=self._frame_owner(node)
        if node not in self.anchored:return False
        self.axes[axis].replace_cells(self.frames[node][0],self.gap(node,axis))
        return True

    def wrap(self, layout):
        """Reserve the compressed span before drawing. A nested split can revise it."""
        node=layout.owner
        if node not in self.anchored:return
        for axis,wrapping in enumerate(self.wraps(node)):
            if wrapping:self.shrink(node,axis)

    def shrink(self, node, axis):
        """Make a wrapping view as small along `axis` as its rows and columns allow, and hold it
        there: the far edge is pulled to the near one until every cell is at its minimum."""
        graph=self.axes[axis]
        # No layout in it changed since it was made small (`declare`, `remove_layout`): it still
        # is. Letting the span go to measure again would end the drag in progress.
        if (node,axis) in self.snug:return
        serial,pairs,_=self.frames[node]
        near,far=pairs[axis]
        cells=self.gap(node,axis)
        graph.replace_cells(serial,cells)
        least=graph.span(near,far) or 0.
        if node in self.tiles:
            # A single row has no column constraint, and a single column has no row constraint.
            least = max(least, self.tiles[node].minimum[axis])
        graph.solve(far,graph.position(near)+least,[near])
        graph.replace_cells(serial,cells+[(near,far,least,least)])
        self.snug.add((node,axis))

    def cell_rect(self, layout, index):
        along = self.axes[layout.axis]
        cross = self.axes[1-layout.axis]
        a,b = along.position(layout.edges[index]), along.position(layout.edges[index+1])
        c,d = cross.position(layout.cross[0]), cross.position(layout.cross[1])
        # A nested split can overflow the root. Sibling rows or columns
        # spanning the surface still fill just the visible cross axis.
        if (self.native and self.native.hosted and self.native.mode=='walls'
                and layout.owner in self.cache.root_ids
                and layout._bounds[1-layout.axis]==self.frames[layout.owner][1][1-layout.axis]):
            d=min(d,self.native.last[1-layout.axis][1])
        x,y,w,h = (a,c,b-a,d-c) if layout.axis==0 else (c,a,d-c,b-a)
        p=layout.padding
        return x+p,y+p,max(0.,w-2*p),max(0.,h-2*p)

    def layout_rect(self, layout):
        a,b = (self.axes[layout.axis].position(e) for e in (layout.edges[0],layout.edges[-1]))
        c,d = (self.axes[1-layout.axis].position(e) for e in layout.cross)
        # After capture the tallest column sets the bottom of the fill and divider.
        if layout.owner in self.anchored and layout.owner not in self.staged and layout._wraps_across():
            cross = 1 - layout.axis
            d = self.projected_position(layout.owner)[cross] + self.cache.graph.rect(layout.owner)[2 + cross]
        return (a,c,b-a,d-c) if layout.axis==0 else (c,a,d-c,b-a)

    def allocation(self, parent):
        scope = self.cell_scope
        if scope and scope[0].owner==parent:
            x,y,w,h=self.cell_rect(*scope)
            ox,oy=self.position(parent)
            return x-ox,y-oy,w,h
        return None

    def bind(self, node, parent, *, portal=False, flow=False):
        scope=self.cell_scope
        if flow:
            # The owner's cursor placed this child. Reflow on divider motion
            # just like ImGui items, leaving the measured rectangle intact.
            layout = scope[0]
            if not layout.raw:
                layout.raw = True
                self.changes[0] += 1
        cell=scope if scope and scope[0].owner==parent and not portal and not flow else None
        previous=self.bindings.get(node)
        if cell or previous:
            self._open_transactions()
            # Detach the old frame before drawing, including when leaving a pane.
            # Retiring it at the parent's commit would run the child twice.
            if not cell or not previous or previous[0] is not cell[0] or previous[1]!=cell[1]:
                if cell:self.stale.add(node)
                if node in self.frames:
                    self.drop_frame(node)
                    self.cache.graph.invalidate_node(node)
            if cell:
                self.bindings[node]=cell
                cell[0].children[node]=cell[1]
                self.binds+=1
            else:
                self.bindings.pop(node)
        if portal:
            self.window(node)
        elif node in self.windows:
            # No window any more (`melty_window` was removed): its frame goes, or the layout would
            # keep placing the view where the window was.
            self._open_transactions()
            self.windows.pop(node)
            self.drop_frame(node)

    def moved(self):
        """The edges of each axis that are not where the last `apply` read them. A graph is asked
        for its positions only when it was mutated since."""
        moved = [(), ()]
        for axis, graph in enumerate(self.axes):
            stamp = graph.mutations
            if stamp == self.placed_stamps[axis]:
                continue
            self.placed_stamps[axis] = stamp
            values = graph.values()
            old = self.placed_edges[axis]
            moved[axis] = {edge for edge, at in values.items() if old.get(edge) != at}
            self.placed_edges = (values, self.placed_edges[1]) if axis == 0 else (self.placed_edges[0], values)
        return moved

    def shifted(self, owner, seen):
        """Whether a layout owner's origin or scroll is not what its cells were last placed with.
        `seen` keeps the answer for the other cells of this `apply`."""
        answer = seen.get(owner)
        if answer is None:
            now = (self.projected_position(owner), self.cache.graph.state(owner)._peek('scroll_offset'))
            answer = seen[owner] = self.placed_owners.get(owner) != now
            self.placed_owners[owner] = now
        return answer

    def allocate(self, node, rect):
        """During a drag a tile tree of just bound images and fills can replay at its solved size."""
        cache = self.cache
        graph = cache.graph
        if (node not in self.tiles or not self.gesture or self.gesture['move']
                or node in self.staged or graph.dirty(node) or any(self.wraps(node))
                or any(self.layouts[k].raw for k in self.owner_layouts.get(node, ()))):
            return graph.allocate(node, rect)
        if not graph.allocate(node, rect, replay=True):
            return False
        if cache.graphics:
            gpu = cache.gpu
            resize = gpu.target if gpu.is_raster(node) else gpu.reference
            resize(node, math.ceil(rect[2]), max(1, math.ceil(rect[3])))
        return True

    def apply(self, owner=None):
        """Write the solved rectangles to the views. A bound view is visited only when it is
        `stale`: an edge of its cell or its layout owner's origin moved since the last call, it was
        bound to another cell, or `owner`, the view whose execution is being committed, is that
        view or the owner of its layout (its scroll or the view's own content offset may be new).
        Every other cell has the allocation it would be given again."""
        cache = self.cache
        if self.native is not None:
            self.native.commit()
        if not self.windows and not self.bindings and not self.anchored:
            return
        # This runs for every executed view: with no edge moved and nothing of `owner`'s to
        # place, it ends here.
        graph = cache.graph
        along = self.moved()
        shifted = bool(along[0] or along[1])
        # Commit placement parents before their descendants. Portal rectangles
        # remain parent-relative even across ordinary intermediate views.
        if self.windows:
            for node in sorted((n for n in self.windows if graph.contains(n)),key=lambda n:self.depth(n)):
                if node not in cache.records:continue
                x,y,w,h=self.frame_rect(node)
                parent=cache.graph.parent(node)
                ox,oy=self.position(parent) if parent else self.offset
                sx,sy=cache.graph.state(parent)._peek('scroll_offset') if parent else (0.,0.)
                cx,cy=cache.graph.state(node)._peek('content_offset')
                rect=(x-ox+sx-cx,y-oy+sy-cy,max(1.,w),max(1.,h))
                cache.graph.allocate(node,rect)
        loose = self.loose
        for node,above in tuple(self.anchored.items()):
            if not (shifted or owner in above or node in loose):continue
            if node not in self.frames or not graph.contains(node):
                self.release(node);continue
            loose.discard(node)
            _,_,w,h=self.frame_rect(node)
            self.put(node,max(1.,w),max(0.,h))
        stale, bindings = self.stale, self.bindings
        if owner is not None:
            if owner in bindings:
                stale.add(owner)
            owned = self.owner_layouts.get(owner)
            if owned:
                for key in owned:
                    stale.update(self.layouts[key].children)
        if shifted:
            seen = {}
            for node,(layout,index) in bindings.items():
                if node in stale: continue
                edges, cross = along[layout.axis], along[1-layout.axis]
                if (self.shifted(layout.owner, seen)
                        or layout.edges[index] in edges or layout.edges[index+1] in edges
                        or layout.cross[0] in cross or layout.cross[1] in cross):
                    stale.add(node)
        if cache.graphics and (shifted or owner in self.owner_layouts):
            # A later split can grow a wrapping owner before its capture is committed.
            keys = self.layouts if shifted else self.owner_layouts[owner]
            for key in keys:
                layout = self.layouts[key]
                if layout._columns is None or layout.owner in self.staged or layout.owner not in cache.backgrounds:
                    continue
                # An origin change moves even a fill whose screen edges stayed put.
                if (layout.owner != owner and not self.shifted(layout.owner, seen)
                        and not any(e in along[0] for e in layout.edges)
                        and not any(e in along[1] for e in layout.cross)):
                    continue
                first, previous = layout._columns
                rects = layout._rects()
                if rects != previous:
                    cache.gpu._place_columns(layout.owner, first, rects)
                    layout._columns = first, rects
                    graph.request_composition(layout.owner)
        if not stale:
            return
        waiting = set()
        seen = {}
        placed, stamps = self.placed, self.placed_stamps
        for node in tuple(stale):                   # in no order: a cell's place does not depend on another's
            binding = bindings.get(node)
            if binding is None: continue            # not bound any more
            layout,index = binding
            if not graph.contains(node) or not graph.contains(layout.owner):
                waiting.add(node)       # placed once both exist
                continue
            sx,sy=graph.state(layout.owner)._peek('scroll_offset')
            cx,cy=graph.state(node)._peek('content_offset')
            # A view that ran is placed again for its new image (`place_child`): with no edge
            # moved since, the rectangle is the one worked out last time.
            key=(stamps[0],stamps[1],sx,sy,cx,cy,layout.serial,index)
            kept=placed.get(node)
            if kept is not None and kept[0]==key:
                rect,clip=kept[1],kept[2]
            else:
                self.shifted(layout.owner, seen)    # remembers what this cell is placed with
                x,y,w,h=self.cell_rect(layout,index)
                # Place in the solved frame. The live origin cancels out of the
                # projection delta, and shifted already read the solved origin.
                (ox,oy),_ = self.placed_owners[layout.owner]
                rect=(x-ox+sx-cx,y-oy+sy-cy,max(1.,w),h)
                clip=(x-ox,y-oy,x-ox+w,y-oy+h)
                placed[node]=(key,rect,clip)
            if self.tiles and layout.owner in self.tiles:
                self.tiles[layout.owner].place(layout, index, clip)
            freeze=(self.gesture and cache.invocations[node][1].get('freeze_resize',False)
                    and (node in self.frozen or not cache.graph.dirty(node))
                    and not cache.graph.pending(node) and node not in cache.events
                    and node not in cache.fresh)
            if self.allocate(node, rect):
                if freeze:self.frozen.add(node)
                cache._last_pointer=None
            if cache.graphics and cache.gpu and node in cache.backgrounds:
                cache.gpu.place_child(layout.owner,node,rect,clip)
        self.stale = waiting

    def depth(self,node):
        depth=0
        while node:
            depth+=1
            node=self.cache.graph.parent(node)
        return depth

    def start_gesture(self, targets, button, pointer=(0., 0.), *, paths=None, move=False):
        self.sequence += 1
        if not move:
            self.cache.graph.resize_targets([owner for _, _, owner in targets.values() if owner])
        self.gesture = {
            'targets': targets, 'paths': paths or {}, 'button': button, 'move': move,
            'token': self.sequence, 'start': list(pointer), 'last': pointer,
            'versions': [g.stats()[2] for g in self.axes],
            'base': tuple(g.values() for g in self.axes),
            'parents': {node: self.carry_origin(node) for node in self.windows},
        }
        return self.gesture

    def drag(self, layout, index, displacement, *, token=1):
        """Direct samples are absolute. Layout.move supplies a delta from the live divider."""
        axis, edge = layout.axis, layout.edges[index]
        targets = {axis: (edge, None, layout.owner)}
        gesture = self.gesture
        if gesture and (gesture['targets'] != targets or gesture.get('custom') != token
                        or gesture['button'] is not None):
            self.end_gesture()
            gesture = None
        if not gesture:
            for window in self.windows:
                self.sync_projection(window)
            self.sync_projection(layout.owner)
            gesture = self.start_gesture(targets, None)
            gesture['custom'] = token
        if token is None:
            displacement += self.axes[axis].position(edge) - gesture['base'][axis][edge]
        point = [0., 0.]
        point[axis] = displacement
        return self.drive(gesture, point)

    def portal(self,node):
        return self.cache.graph.portal_owner(node)

    def hit(self,x,y):
        portal,hits=self.cache.graph.hits(x-self.offset[0],y-self.offset[1])
        layouts=[]
        for node,_,_ in hits:
            for key in reversed(sorted(self.owner_layouts.get(node,()),key=lambda k:self.layouts[k].serial)):
                layout=self.layouts[key]
                if layout._header:continue
                dx,dy=self.projection_delta(node)
                rx,ry,w,h=self.layout_rect(layout)
                if rx+dx<=x<rx+dx+w and ry+dy<=y<ry+dy+h:layouts.append(layout)
        return portal,layouts

    def pointer(self, position, *, down=False, pressed=False, released=False,
                right_down=False, right_pressed=False, right_released=False,
                reverse=False, widget_claim=(False,False), drag_position=None):
        point=tuple(position[i]-self.cache.origin[i]+self.offset[i] for i in range(2))
        # Hit testing uses proposed local allocations; drag displacement uses
        # the actually applied OS origin so delayed moves cannot add motion.
        if drag_position is None:
            pointer_origin=self.native.pointer_origin() if self.native else self.offset
            pointer=tuple(position[i]-self.cache.origin[i]+pointer_origin[i] for i in range(2))
        else:
            # The surface input adapter already removes native window movement.
            # Adding the moving OS origin again feeds our resize back into itself.
            pointer=tuple(drag_position)
        if self.gesture:
            self.resume_gesture()
            if self.gesture and self.gesture['button'] is None:
                # The caller supplies motion and release through move/finish.
                return False
        if pressed and self.tiles and self.cache.imgui_input.corner is not None:
            self.claim = (True, False)
            return True
        # A held gesture keeps its original targets even when it crosses another divider.
        portal,layouts=(None, ()) if self.gesture else self.hit(*point)
        if not self.gesture and (pressed or right_pressed):
            for window in self.windows:self.sync_projection(window)
            for layout in layouts:self.sync_projection(layout.owner)
        # Unclaimed native background belongs to the host's WM move gesture.
        # Driving it through os_frame queues a next-frame surface move and mixes
        # asynchronous native origins with local pointer samples. Only retained
        # portals/dividers own app-driven left drags here.
        targets={}; divider=None
        for layout in layouts:
            graph=self.axes[layout.axis]
            for index,edge in enumerate(layout.edges[1:-1],1):
                if abs(point[layout.axis]-graph.position(edge))<=4:
                    divider=(layout,index);break
            if divider:break
        self.claim=(bool(divider) or portal is not None,
                    bool(layouts) or portal is not None)
        if not self.gesture:
            move=False
            paths={}
            grab = self.cache.imgui_input.grab if pressed else None
            expanding = grab and self.cache.inputs[grab].asked & EXPAND
            if pressed and divider:
                layout,index=divider
                targets[layout.axis]=(layout.edges[index],None,layout.owner)
            elif pressed and portal and not widget_claim[0] and self.cache.invocations[portal][1].get('movable',True):
                move=True
                targets={axis:(pair[0],pair[1],portal) for axis,pair in enumerate(self.windows[portal])}
            elif expanding or (right_pressed and not widget_claim[1] and (layouts or portal) and (
                    not portal or self.cache.invocations[portal][1].get('resizable',True))):
                for axis in range(2):
                    path = self.resize_path(axis, point[axis], layouts, portal, expanding or reverse)
                    if path:
                        paths[axis] = path
                        targets[axis] = path[0]
                if expanding:
                    gesture = self.start_gesture(targets, 0, paths=paths)
                    gesture['growth'] = _Growth(self.cache, grab, self.cache.inputs[grab], pointer)
                    self.cache.graph.resize_targets([grab])
                    return True
            if targets:
                self.start_gesture(targets, int(right_pressed), pointer, paths=paths, move=move)
                if portal:
                    for node in self.cache.graph.windows():
                        if self.descendant(node,portal):self.cache.graph.raise_window(node)
                if move:
                    for axis,(a,b,owner) in targets.items():
                        graph=self.axes[axis];span=graph.position(b)-graph.position(a)
                        graph.replace_cells(4,[(a,b,span,span)])
                    if self.native:self.native.move_policy(True)
                    self.gesture['versions']=[g.stats()[2] for g in self.axes]
        if not self.gesture:return any(self.claim)
        gesture=self.gesture
        self.claim=(gesture['button']==0,gesture['button']==1)
        if growth := gesture.get('growth'):
            growth.move(self, gesture, pointer)
        else:
            self.drive(gesture, pointer)
        button_down=right_down if gesture['button'] else down
        button_up=right_released if gesture['button'] else released
        if button_up or not button_down:self.end_gesture()
        return True

    def drive(self, gesture, pointer):
        gesture['last'] = pointer
        before = tuple(g.values() for g in self.axes)
        changed = []
        for axis,(edge,opposite,owner) in gesture['targets'].items():
            graph=self.axes[axis]
            delta=pointer[axis]-gesture['start'][axis]
            walls=self.walls(axis,owner) if owner else self.native.walls(axis)
            if gesture['move']:
                graph.set_positions(gesture['base'][axis])
                # Move each placement descendant exactly once. Shared/borrowed
                # boundaries are represented by their original edge identity.
                owned=set()
                for node,(serial,pairs,_) in self.frames.items():
                    if self.descendant(node,owner):owned.update(graph.owner_edges(serial))
                for layout in self.layouts.values():
                    if self.descendant(layout.owner,owner):owned.update(graph.owner_edges(layout.serial))
                owned.discard(edge);owned.discard(opposite)
                graph.set_positions({e:gesture['base'][axis][e]+delta for e in owned})
                graph.solve(edge,gesture['base'][axis][edge]+delta,walls)
                actual=graph.position(edge)-gesture['base'][axis][edge]
                graph.set_positions({e:gesture['base'][axis][e]+actual for e in owned})
                for node in sorted(self.windows,key=self.depth):
                    if node!=owner and self.descendant(node,owner):self.contain_carried(node,axis,actual)
            else:
                changed.extend(graph.drag(gesture['token'], edge, delta, walls, opposite))
        if not gesture['move']:
            self.carry_windows(gesture['parents'])
        after = tuple(g.values() for g in self.axes)
        if before != after:
            self.invalidate_raw(before, after)
            self.apply()
        return changed

    def resize_path(self,axis,at,layouts,portal,reverse):
        """Capture the pressed cell and its enclosing spans, innermost first."""
        position=self.axes[axis].position
        spans=[]
        for layout in layouts:
            if layout.axis!=axis:continue
            for a,b in zip(layout.edges,layout.edges[1:]):
                if position(a)<=at<position(b):
                    spans.append((a,b,layout.owner))
                    break
            if not spans:continue
            while True:
                spans.append((*layout._bounds[axis],layout.owner))
                parent=layout._parent
                if not parent or parent[0].owner!=layout.owner:
                    parent=self.enclosing_pane(layout.owner)
                if not parent:break
                layout,index=parent
                if layout.axis==axis:
                    spans.append((layout.edges[index],layout.edges[index+1],layout.owner))
            break
        if portal or self.native:
            pair=self.windows[portal][axis] if portal else self.native.pairs[axis]
            spans.append((*pair,portal))
        if spans:
            a,b,_=spans[0]
            low=position(a)
            if not reverse and at-low>=min(BAND,(position(b)-low)*BAND_SHARE):
                return [(b,a,owner) for a,b,owner in spans]
        return spans

    def resume_gesture(self):
        """Retarget only a retired edge. Surviving dividers retain all hand travel."""
        gesture = self.gesture
        for axis, (edge, other, owner) in tuple(gesture['targets'].items()):
            graph = self.axes[axis]
            version = graph.stats()[2]
            if gesture['versions'][axis] == version:
                continue
            gesture['versions'][axis] = version
            if 'growth' in gesture:
                gesture['last'] = None
            live = graph.values()
            if gesture['move']:
                self.end_gesture()
                return
            if edge in live:
                if other is not None and other not in live:
                    # A shared outer edge can outlive the cell on its inside.
                    opposite = next((b for a, b, _ in gesture['paths'][axis]
                                     if a == edge and b in live), None)
                    gesture['targets'][axis] = edge, opposite, owner
            else:
                path = gesture['paths'].get(axis, ())
                for i, target in enumerate(path):
                    if target[0] in live and target[1] in live:
                        gesture['paths'][axis] = path[i:]
                        gesture['targets'][axis] = target
                        if 'growth' not in gesture:
                            gesture['start'][axis] = gesture['last'][axis]
                        break
                else:
                    del gesture['targets'][axis]
        if not gesture['targets'] and 'growth' not in gesture:
            self.end_gesture()

    def descendant(self,node,ancestor):
        while node:
            if node==ancestor:return True
            node=self.cache.graph.parent(node)
        return False

    def invalidate_raw(self, before, after):
        # Moving a floating window leaves the panes behind it unchanged.
        for layout in self.layouts.values():
            if not layout.raw:continue
            axis=layout.axis
            if (any(before[axis].get(e)!=after[axis].get(e) for e in layout.edges)
                    or any(before[1-axis].get(e)!=after[1-axis].get(e) for e in layout.cross)):
                self.cache.graph.invalidate_node(layout.owner)

    def end_gesture(self):
        gesture = self.gesture
        hidden = self.cancel_gesture()
        if gesture and (growth := gesture.get('growth')):
            growth.finish(self.cache)
        if self.native:
            self.native.move_policy(False)
        if gesture:
            self.settle(gesture, hidden)

    def cancel_gesture(self):
        for graph in self.axes:
            graph.end_drag()
            graph.remove(4)
        hidden = self.cache.graph.resize_targets([]) if self.gesture else ()
        self.gesture = None
        self.retired_dividers.clear()
        self.frozen.clear()
        if self.native and self.native.contact:
            self.native.contacts(False)
        return hidden

    def settle(self, gesture, hidden):
        """Save changed sizes on release and wake owners that read them."""
        graph=self.cache.graph
        owners=set()
        for layout in self.layouts.values():
            if not (layout.kept or layout._remember is not None) or not graph.contains(layout.owner):continue
            was=gesture['base'][layout.axis]
            now=self.axes[layout.axis].position
            for a,b in zip(layout.edges,layout.edges[1:]):
                if a not in was or b not in was or was[b]-was[a]!=now(b)-now(a):
                    if layout.kept:
                        owners.add(layout.owner)
                    if layout._remember is not None:
                        saved, key = layout._remember
                        saved[key] = (layout.keys, layout._sizes())
                    break
        for owner in owners:
            if owner in self.cache.stack:
                self.cache.wake_next(owner)
            elif hidden and any(self.descendant(owner, row) for row in hidden):
                # An ordinary wake waits for visibility. Let the reader take
                # its final sizes before the list drops this row.
                if not self.cache._defer(owner):
                    with self.cache.capture_frame():
                        self.cache._execute(owner, independent=True)
            else:
                self.cache.invalidate_node(owner)

    def paint(self, draw_list, origin, portal=None, line_tint=(1.0, 1.0, 1.0, 0.0)):
        shift=[origin[i]-self.offset[i] for i in range(2)]
        if portal:
            position=self.cache.window_rect(portal)[:2]
            for axis in range(2):
                at=position[axis]+origin[axis]
                shift[axis]+=math.floor(at+.5)-at
        if not self.layouts:return
        from meltygui_imgui import core
        foreground = getattr(core, '_foreground', None)
        for node in self.cache.graph.visible_nodes():
            keys=self.owner_layouts.get(node)
            if not keys or self.portal(node)!=portal:continue
            clip=self.cache.graph.clip_rect(node)
            if clip[2]<=clip[0] or clip[3]<=clip[1]:continue
            x, y = self.position(node)
            x, y = x + shift[0], y + shift[1]
            px, py = self.projected_position(node)
            delta = x - px, y - py
            capture = self.cache.captures.get(node)
            with foreground(capture, x, y) if foreground else nullcontext():
                draw_list.push_clip_rect(clip[0]+origin[0],clip[1]+origin[1],clip[2]+origin[0],clip[3]+origin[1],True)
                try:
                    for key in keys:
                        layout=self.layouts[key]
                        if layout.axis == 0 or layout._header:
                            continue
                        rx, _, w, _ = self.layout_rect(layout)
                        left, right = (math.floor(v + delta[0] + .5) for v in (rx, rx+w))
                        with layout._foreground(capture, x, y) if layout._foreground else nullcontext():
                            for edge in layout.edges[1:-1]:
                                at = math.floor(self.axes[1].position(edge) + delta[1] + .5)
                                draw_list.add_rect_filled(left, at-1, right, at+1, line_tint)
                    tiles = self.tiles.get(node)
                    if tiles is not None:
                        tiles.paint(draw_list, x, y)
                finally:draw_list.pop_clip_rect()

    def remove_layout(self, identity):
        layout=self.layouts.pop(identity,None)
        if layout is None:return
        if len(layout) > 1 and (self.gesture or self.native and self.native.contact):
            self.retired_dividers[self.cache.uniques[layout.owner], *identity[1:], layout.keys] = layout.edges[1:-1]
        self.owner_layouts[layout.owner].discard(identity)
        if not self.owner_layouts[layout.owner]:self.owner_layouts.pop(layout.owner)
        dependents = self.axes[layout.axis].remove(layout.serial)
        cross = 1 - layout.axis
        if layout.cross != layout._bounds[cross]:
            dependents.extend(self.axes[cross].remove(layout.serial))
            self.snug.discard((self._frame_owner(layout.owner), cross))
        self.snug.discard((self._frame_owner(layout.owner), layout.axis))
        # Directly nested splits can also borrow edges on their cross axis
        # without registering any constraints there.
        for key, other in tuple(self.layouts.items()):
            if other.serial in dependents or (other.owner == layout.owner and other._parent
                                             and other._parent[0] is layout):
                self.remove_layout(key)
        for node,frame in tuple(self.frames.items()):
            if frame[0] in dependents:
                self.drop_frame(node)
                if node in self.cache.graph.nodes():self.cache.graph.invalidate_node(node)
        for node,binding in tuple(self.bindings.items()):
            if binding[0] is layout:self.bindings.pop(node,None)

    def retire(self,node):
        if self.gesture and (growth := self.gesture.get('growth')) and growth.node == node:
            self.cancel_gesture()
        self.tiles.pop(node, None)
        self.frozen.discard(node)
        self.release(node)
        self.loose.discard(node)
        self.stale.discard(node)
        self.placed.pop(node, None)
        self.placed_owners.pop(node, None)
        for key,l in tuple(self.layouts.items()):
            if l.owner==node:self.remove_layout(key)
        self.bindings.pop(node,None)
        self.windows.pop(node,None)
        self.drop_frame(node)

    def drop_frame(self,node):
        for key,layout in tuple(self.layouts.items()):
            if layout.owner==node:self.remove_layout(key)
        frame=self.frames.pop(node,None)
        if frame:
            for graph in self.axes:
                graph.remove(frame[0]+2*10**9)
                graph.remove(frame[0]+10**9)
                graph.remove(frame[0])


@contextmanager
def _page(strip, selected):
    """Give the page its own child identities and dividers in the current flow."""
    import meltygui_imgui as imgui

    from meltygui.core.rendering.gui_prototype import _window

    cache = _window.get().cache
    ids = cache.identities
    page = ids.resolve(strip._peek('unique'), key=selected, keyed=True)
    geometry = cache.geometry
    parent = geometry.page_scope
    geometry.page_scope = (cache.current if cache.stack else None, page)
    imgui.push_id(str(page))
    ids.enter(page)
    success = False
    try:
        yield
        success = True
    finally:
        ids.leave(success)
        imgui.pop_id()
        geometry.page_scope = parent


def _panes(axis, keys, specs, key, sizes, mins, maxes, fixed, padding):
    from meltygui.core.rendering.gui_prototype import _window
    window = _window.get()
    if window is None:
        raise RuntimeError('columns and rows require a @gui window')
    manager = window.cache.geometry
    cache = manager.cache
    if not cache.stack:
        raise RuntimeError('rows/columns require a cached @gui owner')
    owner = cache.current
    remember = sizes is None
    if specs or keys is ... or isinstance(keys, (float, str)):
        if sizes is not None:
            raise TypeError('give starting sizes positionally or with sizes=')
        spans = (keys, *specs)
        if any(v is not ... and (isinstance(v, bool) or not isinstance(v, (int, float))) for v in spans):
            raise TypeError('use a number or ... for each span')
        sizes = tuple(None if v is ... else v for v in spans)
        keys = len(spans)
    keys = tuple(range(keys)) if isinstance(keys, int) else tuple(keys)
    scope = manager.cell_scope
    if scope is None or scope[0].owner != owner:
        manager.anchor(owner)
    elif key is None:
        parent, index = scope
        key = (parent.identity[1:], parent.keys[index])
    if key is None:
        key = ('columns', 'rows')[axis]
    if manager.page_scope and manager.page_scope[0] == owner:
        key = (manager.page_scope[1], key)
    storage = None
    if remember:
        # Hidden tabs are pruned at save time. Keep their divider positions
        # on the window, keyed by the declaring view's persistent identity.
        window = owner if owner in manager.windows else manager.holder(owner)
        state = cache.graph.state(window)
        saved = state._peek('meltygui.dividers')
        if saved is None:
            saved = {}
            state.configure({'meltygui.dividers': saved}, {}, {})
        slot = (axis, key) if window == owner else (cache.uniques[owner], axis, key)
        storage = saved, slot
        entry = saved.get(slot)
        if entry is None and window != owner:
            previous = cache.graph.state(owner)._peek('meltygui.dividers')
            if previous and (axis, key) in previous:
                entry = saved[slot] = previous[axis, key]
        if entry and entry[0] == keys:
            sizes = entry[1]
    layout = manager.declare(keys, axis=axis, key=key, sizes=sizes, mins=mins,
                             maxes=maxes, fixed=fixed, padding=padding)
    layout._remember = storage
    # Reserve even empty panes now. Drawing each one restores the caller's cursor.
    layout._reserve()
    if axis == 0 and cache.graphics:
        layout._paint_columns()
    return layout


def columns(keys, *specs, key=None, sizes=None, mins=None, maxes=None, fixed=None, padding=4.):
    """Unpack or iterate over side-by-side panes. Enter each with `with`.

    columns(2) starts equal, columns(1, 2) uses proportional widths and
    columns(220, ...) gives the first column 220 px and the second the rest.
    Dragged widths persist unless the caller provides sizes= with a count or keys.
    """
    return _panes(0, keys, specs, key, sizes, mins, maxes, fixed, padding)


def anchor():
    """Tie a view to its window explicitly. Rows and columns already do this."""
    from meltygui.core.rendering.gui_prototype import _window
    window=_window.get()
    if window is None:raise RuntimeError('anchor requires a @gui window')
    cache=window.cache
    cache.geometry.anchor(cache.current)


def rows(keys, *specs, key=None, sizes=None, mins=None, maxes=None, fixed=None, padding=4.):
    """Unpack or iterate over stacked panes. Enter each with `with`.

    rows(2) starts equal, rows(1, 2) uses proportional heights and
    rows(..., 120) gives the last row 120 px and the first the rest.
    Dragged heights persist unless the caller provides sizes= with a count or keys.
    """
    return _panes(1, keys, specs, key, sizes, mins, maxes, fixed, padding)
