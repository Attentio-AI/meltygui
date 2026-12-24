"""Native observation/application bridge for the experimental Rust geometry.

The existing platform adapter owns asynchronous acknowledgements and capability
changes. Only this bridge writes the prototype's native constraint solution.
"""
from meltygui.core.rendering.gui_layout_prototype import FILLS


class NativeCollision:
    def __init__(self, geometry):
        self.geometry=geometry
        self.pairs=[]; self.screen=[]
        self.mode=None; self.window_id=None
        self.os_frame=None
        self.last=None
        self.drag_total=[0.,0.]
        self.drag_index=[None,None]
        self.drag_token=[0,0]
        self.token=0
        self.contact=False
        # Solver state last committed to the platform adapter.
        self.committed=None
        # The rectangle each root was last allocated by `commit`.
        self.rooted={}
        # Whether the surface's root is a view (a cached root): it fills the surface (`connect`).
        # False under an immediate root, whose body places the top-level views itself: one of
        # those is tied to the surface only along an axis it fills as placed.
        self.hosted=True
        self.pressure = {}  # (root, axis) -> span offered before styling forced growth

    def begin(self, adapter):
        self.os_frame=adapter
        self.observe(adapter.prototype_snapshot())

    def origin(self, near):
        """Where the root's (0, 0) is, given the frame's near corner in the
        same space: under the window's title bar (LayoutGeometry.inset)."""
        return near[0],near[1]+self.geometry.inset

    def observe(self, snapshot):
        geometry=self.geometry
        pairs,screen,mode,window_id,pending=snapshot
        changed_mode=(self.mode,self.window_id)!=(mode,window_id)
        for key in tuple(self.pressure):
            node, axis = key
            before = self.last[axis]
            span = pairs[axis][1] - pairs[axis][0]
            if (changed_mode or pending[axis] or node not in geometry.frames
                    or span != before[1] - before[0]
                    or geometry.frame_rect(node)[axis+2] == self.pressure[key]):
                del self.pressure[key]
        if changed_mode:
            self.cancel()
        self.mode,self.window_id=mode,window_id
        geometry.offset=self.origin(tuple(pair[0] for pair in pairs))
        if not self.pairs:
            for axis,graph in enumerate(geometry.axes):
                # Existing local declarations become screen-space geometry once.
                graph.set_positions({e:p+geometry.offset[axis] for e,p in graph.values().items()})
                self.pairs.append(tuple(graph.edge(1,str(i),p) for i,p in enumerate(pairs[axis])))
                self.screen.append(tuple(graph.edge(2,str(i),p) for i,p in enumerate(screen[axis])))
        else:
            # During an app-owned drag, native replies acknowledge our output;
            # they are not another drag of the graph. A late/clamped reply must
            # not translate the gesture baseline or cancel sticky reversal.
            # Updated display walls still constrain the next solve. Fixed-bound
            # and idle surfaces continue to adopt observed allocations below.
            dragging=mode!='walls' and (geometry.gesture is not None
                                       or any(i is not None for i in self.drag_index))
            for axis,graph in enumerate(geometry.axes):
                near,far=self.pairs[axis]
                graph.set_positions(dict(zip(self.screen[axis],screen[axis])))
                if dragging:
                    continue
                shift=pairs[axis][0]-graph.position(near)
                if shift:
                    self.cancel()
                    graph.set_positions({e:p+shift for e,p in graph.values().items()
                                         if e not in self.screen[axis]})
                    graph.end_drag()
                if abs(graph.position(far)-pairs[axis][1])>1e-6:
                    self.contacts(True)
                    graph.solve(far,pairs[axis][1],[near])
                    self.contacts(False)
                    graph.end_drag()
        for axis,graph in enumerate(geometry.axes):
            near,far=self.pairs[axis]
            graph.replace_cells(1,[(near,far,1.,8192.)])
        self.move_policy(bool(geometry.gesture and geometry.gesture['move']))
        for node in tuple(geometry.frames):self.connect(node)
        if mode=='walls' and self.hosted and (changed_mode or pairs!=self.last):
            # Resize the content from its own edge. Below its minimum the
            # surface can keep shrinking without displacing the root.
            for frame in self._roots():
                for graph,(start,end),(_,limit) in zip(geometry.axes,frame,pairs):
                    if graph.position(end)!=limit:graph.solve(end,limit,[start])
        self.last=pairs
        for axis,items in enumerate(pending):
            for index,amount in items:
                if self.drag_index[axis]!=index:
                    self.token+=1;self.drag_total[axis]=0.;self.drag_index[axis]=index
                    self.drag_token[axis]=self.token
                    if not self.contact:self.contacts(True)
                self.drag_total[axis]+=amount
                graph=geometry.axes[axis];pair=self.pairs[axis]
                graph.drag(self.drag_token[axis],pair[index],self.drag_total[axis],self.walls(axis),pair[1-index])
        geometry.apply()

    def connect(self,node):
        geometry=self.geometry
        if not self.pairs or node not in geometry.frames:return
        info=geometry.cache.graph.info(node)
        serial,pairs,_=geometry.frames[node]
        if not info['parent'] and not info['portal']:
            # The hosted root fills the surface below its native title strip. A view an immediate
            # root placed is tied along an axis only while it fills it as placed (a divider pushed
            # against its edge then moves the window's). Tied to both edges regardless, several
            # views side by side could not all hold, and each was resized against the call that
            # places it, on every frame.
            for axis,(graph,(n,f),(a,b)) in enumerate(zip(geometry.axes,self.pairs,pairs)):
                gap=0. if axis==0 else geometry.inset+geometry.cache.graph.rect(node)[1]
                fills=self.hosted or (abs(graph.position(a)-graph.position(n)-gap)<FILLS
                                      and abs(graph.position(f)-graph.position(b))<FILLS)
                cells=[(n,a,gap,gap)] if fills else []
                if fills and not (self.hosted and self.mode=='walls'):
                    cells.append((b,f,0.,0.))
                graph.replace_cells(serial+2*10**9,cells)
        elif info['portal']:
            outer=geometry.windows.get(node)
            if outer:
                for graph,(n,f),(a,b) in zip(geometry.axes,self.pairs,outer):
                    graph.replace_cells(serial+2*10**9,[(n,a,0.,None),(b,f,0.,None)])

    def loose(self,node):
        """The immediate root placed `node` anew (GuiGeometry.begin): let go of the surface, so
        its frame follows that call instead of resizing the window; `connect` ties it again
        where it fills. Not during a drag, whose solve holds the tie."""
        geometry=self.geometry
        if (self.hosted or not self.pairs or geometry.gesture is not None
                or any(index is not None for index in self.drag_index)):return
        info=geometry.cache.graph.info(node)
        if not info['parent'] and not info['portal']:
            for graph in geometry.axes:graph.replace_cells(geometry.frames[node][0]+2*10**9,[])

    def _roots(self):
        geometry=self.geometry
        for node in geometry.cache.root_ids:
            if node in geometry.frames and not geometry.cache.graph.is_portal(node):
                yield geometry.frames[node][1]

    def walls(self,axis):
        if self.mode!='walls':return list(self.screen[axis])
        held=list(self.pairs[axis])
        if self.hosted:held.extend(frame[axis][1] for frame in self._roots())
        return held

    def pointer_origin(self):
        if self.os_frame is not None:
            return self.origin(tuple(self.os_frame.applied_origin(axis) for axis in ('x','y')))
        return self.geometry.offset

    def move_policy(self,moving):
        for axis,graph in enumerate(self.geometry.axes):
            n,f=self.pairs[axis];sn,sf=self.screen[axis]
            if self.mode=='walls':cells=[]
            elif moving:cells=[(sn,n,0.,None)] if axis==1 else []
            else:cells=[(sn,n,0.,None),(f,sf,0.,None)]
            graph.replace_cells(2,cells)

    def contacts(self,enabled):
        """Only native containment adds sibling contacts, in individual-edge order."""
        self.contact=enabled
        for axis,graph in enumerate(self.geometry.axes):
            cells=[]
            if enabled:
                edges=[]
                for node,pairs in self.geometry.windows.items():
                    a,b=pairs[axis]
                    edges.extend([(graph.position(a),a,0),(graph.position(b),b,1)])
                    # Under external containment a window can shrink, not inflate
                    # merely because a neighbour's gap is being consumed.
                    cells.append((a,b,0.,graph.position(b)-graph.position(a)))
                edges.sort()
                for (pa,a,ra),(pb,b,rb) in zip(edges,edges[1:]):
                    floor=0. if (ra,rb)==(1,0) else min(12.,max(0.,pb-pa))
                    cells.append((a,b,floor,None))
            graph.replace_cells(3,cells)

    def commit(self):
        if not self.pairs:return
        geometry=self.geometry
        # Every cached view execution commits. An unchanged solver has nothing
        # new for the platform adapter; root frames below still follow it.
        stamp=(geometry.changes[0],geometry.axes[0].mutations,geometry.axes[1].mutations,self.os_frame)
        unchanged=stamp==self.committed
        if not unchanged:
            pairs=tuple(tuple(g.position(e) for e in p) for g,p in zip(geometry.axes,self.pairs))
            if self.mode=='walls' and pairs!=self.last:
                # Both a contraction and a new layout can leave content at its
                # minimum past the surface. Only the native edges stay put.
                for graph,edges,solved,bounds in zip(geometry.axes,self.pairs,pairs,self.last):
                    if solved!=bounds:graph.set_positions(dict(zip(edges,bounds)))
                pairs=self.last
                stamp=(geometry.changes[0],geometry.axes[0].mutations,geometry.axes[1].mutations,self.os_frame)
            geometry.offset=self.origin(tuple(p[0] for p in pairs))
        if geometry.frames:
            graph=geometry.cache.graph
            rooted=self.rooted
            for node in geometry.cache.root_ids:
                # This runs for every executed view. With the solver unchanged a root still has
                # the rectangle it was given here unless its caller declared it at another one.
                if unchanged and rooted.get(node)==graph.rect(node):continue
                if node in geometry.frames and not graph.is_portal(node):
                    x,y,w,h=geometry.frame_rect(node)
                    if self.mode=='walls' and self.hosted:
                        w,h=min(w,self.last[0][1]-x),min(h,self.last[1][1]-y)
                    # A style can request a new surface during the root's
                    # execution. Let the next host frame deliver the new size.
                    if self.pressure and not geometry.gesture:
                        offered = graph.rect(node)
                        if (node, 0) in self.pressure: w = offered[2]
                        if (node, 1) in self.pressure: h = offered[3]
                    rect=(x-geometry.offset[0],y-geometry.offset[1],max(1.,w),max(1.,h))
                    graph.allocate(node,rect)
                    value,args=geometry.cache.invocations[node]
                    geometry.cache.invocations[node]=(value,{**args,'width':rect[2],'height':rect[3]})
                    rooted[node]=graph.rect(node)
        if unchanged:return
        if self.os_frame is not None:self.os_frame.prototype_commit(pairs)
        self.last=pairs
        self.committed=stamp

    def cancel(self):
        for graph in self.geometry.axes:
            graph.end_drag();graph.remove(4)
        self.drag_total=[0.,0.];self.drag_index=[None,None]
        self.geometry.gesture=None
        self.geometry.frozen.clear()
        if self.contact:self.contacts(False)

    def release(self):
        self.cancel()
