//! Explicit invalidation and ownership, independent of rasterization.
use pyo3::class::gc::{PyTraverseError, PyVisit};
use pyo3::exceptions::PyRuntimeError;
use pyo3::intern;
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyString, PyTuple};
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::rc::Rc;
use crate::hash::{Map as HashMap, Set as HashSet};
use crate::geometry::{intersects, Geometry, Rect, POSITION, SIZE, SCROLL, CONTENT};
use crate::{absent, NativeState, Value};

#[path = "reads.rs"]
pub(crate) mod reads;

/// Lever: host frames a returned edit stays a view's live input while its
/// caller still passes the value from before it. Then the caller is run
/// again and what it passes is shown: a view follows its caller, as an
/// immediate mode widget does, within this many frames.
const SETTLE: u8 = 3;
/// Lever: pixels under which an allocated rectangle is the one a view already has (`allocate`).
const NOISE: f64 = 1e-6;

pub(crate) struct Inputs {
    pub(crate) value: RefCell<Py<PyAny>>,
    pub(crate) kwargs: RefCell<Py<PyDict>>,
}

struct Node {
    identity: Py<PyAny>,
    parent: u64,
    children: Vec<u64>,
    declared: Option<Vec<u64>>,
    // Only a match in the parent's current list counts, even after an aborted draw.
    declared_at: usize,
    // A flowing view may extend past its pane. The clip stays in parent coordinates.
    pane_clip: Option<Rect>,
    // The call owns supplied arguments. Its state only borrows them.
    inputs: Rc<Inputs>,
    caller_input: Py<PyAny>,
    value: Py<PyAny>,
    pending: bool,
    // Frames left before the caller is asked again whether it took the
    // returned edit (`settle`), and whether its next declaration answers that.
    settle: u8,
    verify: bool,
    dirty: bool,
    // Caller-bound (bind): this body only runs where its caller declares it.
    bound: bool,
    compose: bool,
    portal: bool,
    // Keep logical geometry at collision-solver precision: rounded captures
    // would otherwise feed changed spans back into shared layout edges.
    auto_height: bool,
    rendered_size: (f64,f64),
    depth: usize,
    scrollable: bool,
    in_scroll: bool,
    layout_changes: u64,
    z: u64,
    executions: u64,
    // Arguments are held by the call. An explicit association owns its anchor until retirement.
    aliases: Vec<(String, Option<Py<PyAny>>)>,
}

fn intersect(a: Rect, b: Rect) -> Rect {
    (a.0.max(b.0), a.1.max(b.1), a.2.min(b.2), a.3.min(b.3))
}
pub(crate) fn scalar(value: &Bound<'_, PyAny>) -> bool {
    value.is_exact_instance_of::<PyInt>() || value.is_exact_instance_of::<PyBool>()
        || value.is_exact_instance_of::<PyFloat>() || value.is_exact_instance_of::<PyString>()
}
pub(crate) fn same_argument(a: &Bound<'_, PyAny>, b: &Bound<'_, PyAny>) -> PyResult<bool> {
    if a.is(b) {
        return Ok(true);
    }
    if !a.get_type().is(&b.get_type()) {
        // A text that carries more (a subclass of str: core/rendering/keyed.py, KeyPath) is the text it
        // is: a view is remembered under the plain one, and called again with one that says the same.
        return Ok(a.is_instance_of::<PyString>() && b.is_instance_of::<PyString>() && a.eq(b)?);
    }
    if a.is_exact_instance_of::<PyInt>()
        || a.is_exact_instance_of::<PyFloat>()
        || a.is_exact_instance_of::<PyBool>()
        || a.is_instance_of::<PyString>()
    {
        return a.eq(b);
    }
    Ok(false)
}

/// Parent capture and the range of translations in its last completed layout.
/// A row can move into the viewport from either side, even with zero net growth.
struct Cascade {
    capture: Py<PyAny>,
    displacement: Rect,
    growth: f64,
}

impl Cascade {
    fn update(&mut self, py: Python<'_>) -> PyResult<bool> {
        let bounds = self.capture.bind(py).getattr(intern!(py, "displacement"))?.extract::<Rect>()?;
        let changed = bounds != self.displacement;
        self.displacement = bounds;
        self.growth = self.capture.bind(py).getattr(intern!(py, "grown"))?.extract()?;
        Ok(changed)
    }

    fn candidates(&self, (x, y, w, h): Rect) -> Rect {
        let (left, top, right, bottom) = self.displacement;
        (x - right, y - bottom, w + right - left, h + bottom - top)
    }

    fn remap(&self, py: Python<'_>, rect: Rect) -> Rect {
        self.capture.bind(py).call_method1(intern!(py, "remap"), rect)
            .and_then(|r| r.extract()).unwrap_or(rect)
    }

    fn unmap(&self, py: Python<'_>, point: (f64, f64)) -> (f64, f64) {
        self.capture.bind(py).call_method1(intern!(py, "unmap"), point)
            .and_then(|p| p.extract::<Option<_>>()).ok().flatten().unwrap_or(point)
    }
}

#[pyclass(unsendable)]
pub struct RetainedGraph {
    reads: reads::Reads,
    identities: Py<PyDict>,
    nodes: HashMap<u64, Node>,
    serial: u64,
    rank: u64,
    aliases: HashMap<String, HashSet<u64>>,
    retired: Vec<u64>,
    // Scroll rows containing a resize target, and whether the viewport omitted them.
    resize_rows: HashMap<u64, bool>,
    geometry: Geometry,
    dirty_set: HashSet<u64>,
    unclipped_dirty: HashSet<u64>,
    compose_set: HashSet<u64>,
    portals: BTreeSet<(u64,u64)>,
    placements: HashMap<u64, HashSet<u64>>,
    visibility_revision: u64,
    // Caller-bound nodes dirtied by the graph itself, for their host (take_woken).
    woken: Vec<u64>,
    // Views whose returned edit their caller has not passed back yet (`settle`).
    settling: HashSet<u64>,
    // Results already received by a caller. Confirm on its next frame.
    delivered: HashSet<u64>,
    // Views whose drawing moved what they laid out (a margin's containers), each with its capture
    // (`cascade`): `remap` says where a layout rectangle is drawn, `unmap` what is drawn at a point.
    cascades: HashMap<u64, Cascade>,
}

fn unlink(aliases: &mut HashMap<String, HashSet<u64>>, id: u64, key: &str) {
    if let Some(ids) = aliases.get_mut(key) {
        ids.remove(&id);
        if ids.is_empty() { aliases.remove(key); }
    }
}

impl RetainedGraph {
    /// `declare` plus its scheduling flags. `visibility` evaluates flag 8;
    /// a caller that already knows the view is clean has no use for it.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn declare_flags(&mut self, py: Python<'_>, parent: u64, renderer: u64, key: Py<PyAny>, input: Py<PyAny>,
                                kwargs: Py<PyDict>, rect: (f64, f64, f64, f64), portal: bool,
                                state: Option<Py<NativeState>>, scrollable: bool, visibility: bool) -> PyResult<(u64, u8)> {
        let id = self.declare(py, parent, renderer, key, input, kwargs, rect, portal, state, scrollable)?;
        let node = &self.nodes[&id];
        let mut flags = 0_u8;
        if node.pending {flags |= 1;}
        if node.dirty {flags |= 2;}
        if parent != 0 && self.nodes[&parent].scrollable {
            flags |= 4;
            if visibility && self.visible(py, id) {flags |= 8;}
        }
        Ok((id, flags))
    }
    pub(crate) fn is_visible(&mut self, py: Python<'_>, id: u64) -> bool { self.visible(py, id) }
    /// Whether `id` is a live, inline child of `parent`.
    pub(crate) fn known_child(&self, id: u64, parent: u64) -> bool {
        self.nodes.get(&id).is_some_and(|node| node.parent == parent && !node.portal)
    }
    /// Whether `id` is a live child of `parent` with nothing to execute or return.
    pub(crate) fn clean_child(&self, id: u64, parent: u64) -> bool {
        self.nodes.get(&id).is_some_and(|node| node.parent == parent && !node.dirty && !node.pending && !node.portal)
    }
    // Match _alias in retained_gui_prototype.py. Equal short strings keep their path alias.
    // Only the primary input can contribute an object alias for an exact scalar.
    pub(crate) fn replace_scalar_alias(&mut self, id: u64, previous: &Py<PyAny>, input: &Bound<'_, PyAny>) {
        let object = |value: &Py<PyAny>| format!("object:{}", value.as_ptr() as usize);
        let old = object(previous);
        let aliases = &mut self.nodes.get_mut(&id).unwrap().aliases;
        let Some(at) = aliases.iter().position(|(key, _)| *key == old) else { return };
        if aliases[at].1.is_none() {
            aliases.swap_remove(at);
            unlink(&mut self.aliases, id, &old);
        }
        self.associate(id, object(input.as_unbound()), None);
    }
    /// An outset pulls a child into its neighbours without shrinking its texture.
    /// Keep the state and saved positions as declared, so it applies only once.
    pub(crate) fn outset(&mut self, py: Python<'_>, id: u64, sides: Option<Rect>) {
        if self.geometry.outsets.get(&id).copied() == sides { return; }
        match sides {
            Some(sides) => { self.geometry.outsets.insert(id, sides); }
            None => { self.geometry.outsets.remove(&id); }
        }
        self.geometry.refresh(py, id);
        self.reads.moved(id);
        self.visibility_revision += 1;
        let parent = self.nodes[&id].parent;
        if self.nodes.get(&parent).is_some_and(|p| p.declared.is_none()) {
            self.mark(parent);
        }
    }
    /// The final two margins change only the advance after the full image.
    pub(crate) fn conclude(&mut self, py: Python<'_>, id: u64) -> PyResult<(bool, Py<PyAny>, f64, f64, Option<Rect>)> {
        let rect = self.rect(py, id);
        let (pending, value) = self.result(py, id, true)?;
        let pull = self.geometry.outsets.get(&id).map(|s| (rect.0, rect.1, s.2, s.3));
        Ok((pending, value, rect.2, rect.3, pull))
    }
    pub(crate) fn constraints(&mut self,py:Python<'_>,id:u64)->(f64,f64) {
        self.sync(py);let r=self.geometry.rect(py,id);
        (r.2,if self.nodes[&id].auto_height {-1.}else{r.3})
    }
    /// Dirty one node. A caller-bound node is also reported to its host,
    /// which runs it by executing the caller again.
    fn mark(&mut self, id: u64) {
        if let Some(n) = self.nodes.get_mut(&id) {
            if n.bound && !n.dirty { self.woken.push(id); }
            n.dirty = true;self.dirty_set.insert(id);if !n.in_scroll {self.unclipped_dirty.insert(id);}
        }
    }
    fn composition(&mut self, mut id: u64) {
        while let Some(node) = self.nodes.get_mut(&id) {
            node.compose = true;
            if node.executions>0 {self.compose_set.insert(id);}
            if node.portal {
                break;
            }
            id = node.parent;
        }
    }
    fn remove_node(&mut self, py: Python<'_>, id: u64) -> PyResult<()> {
        if let Some(n) = self.nodes.remove(&id) {
            self.reads.forget(id);
            self.reads.changed(id);
            self.visibility_revision += 1;
            self.delivered.remove(&id);
            self.placements.remove(&id);
            self.cascades.remove(&id);
            if let Some(children)=self.placements.get_mut(&n.parent) {children.remove(&id);}
            self.geometry.remove(py,id);
            self.dirty_set.remove(&id);self.unclipped_dirty.remove(&id);self.compose_set.remove(&id);self.portals.remove(&(n.z,id));
            for child in n.children {
                self.remove_node(py, child)?;
            }
            self.identities.bind(py).del_item(n.identity)?;
            for (alias, _) in n.aliases {
                unlink(&mut self.aliases, id, &alias);
            }
            self.resize_rows.remove(&id);
            self.retired.push(id);
        }
        Ok(())
    }
    fn depth(&self, id:u64) -> usize { self.nodes.get(&id).map_or(0,|n|n.depth) }
    fn sync(&mut self, py: Python<'_>) {
        self.sync_layout(py, None);
    }
    fn sync_layout(&mut self, py: Python<'_>, replay: Option<u64>) {
        for (id, flags) in self.geometry.sync(py) {
            if !self.nodes.contains_key(&id) {continue;}
            if flags != 0 {self.visibility_revision += 1;}
            if flags & (POSITION | SIZE | SCROLL) != 0 { self.reads.moved(id); }
            let parent=self.nodes[&id].parent;
            if parent!=0 && !self.nodes[&id].portal && flags & (POSITION|SIZE)!=0 {
                self.placements.entry(parent).or_default().insert(id);
            }
            // A solved tile tree can place all its drawing at the new size.
            // Preserve other invalidations, geometry readers and composition.
            let redraw = flags & CONTENT != 0 || (flags & SIZE != 0 && replay != Some(id));
            if redraw && self.nodes[&id].declared.is_none() {self.invalidate_node(id);}
            if flags & (SIZE|SCROLL|CONTENT)!=0 {self.composition(id);}
            if flags & POSITION!=0 && !self.nodes[&id].portal {self.composition(parent);}
        }
    }
    /// Whether a walk from the roots and windows through `visible_children` reaches `id`: each
    /// view on the way up lies in its parent's viewport. Roots and windows are always reached.
    fn in_sight(&mut self, py: Python<'_>, id:u64) -> bool {
        let mut current=id;
        loop {
            let Some(n)=self.nodes.get(&current) else {return false;};
            if n.portal || n.parent==0 {return true;}
            let parent=n.parent;
            let sight=self.sight(py,parent);
            if !intersects(self.geometry.rect(py,current),sight) {return false;}
            current=parent;
        }
    }
    fn collect_visible(&mut self, py: Python<'_>, id:u64, out:&mut Vec<u64>) {
        out.push(id);
        let sight=self.sight(py,id);
        for child in self.geometry.children(py,id,sight) {
            if !self.nodes[&child].portal {self.collect_visible(py,child,out);}
        }
    }
    /// Query the original layout index using the range of possible displacements.
    fn sight(&self, py: Python<'_>, id: u64) -> Rect {
        let view = self.geometry.rect(py, id);
        let scroll = self.geometry.scroll(py, id);
        let area = (scroll.0, scroll.1, view.2, view.3);
        self.cascades.get(&id).map_or(area, |c| c.candidates(area))
    }

    /// A child in its parent's viewport. Use the same clipped width for drawing and input.
    fn drawn(&self, py: Python<'_>, parent: u64, child: u64, scroll: (f64, f64)) -> Rect {
        let (x, y, w, h) = self.geometry.rect(py, child);
        let laid = (x - scroll.0, y - scroll.1, w, h);
        self.cascades.get(&parent).map_or(laid, |c| c.remap(py, laid))
    }

    /// Walk from the target outward, keeping its own transform even when a drag
    /// crosses a sibling painted over it. The clip is relative until the root.
    fn placement(&mut self, py: Python<'_>, mut id: u64) -> ((f64, f64), Rect) {
        let r = self.geometry.rect(py, id);
        let mut origin = (0., 0.);
        let mut clip = (0., 0., r.2, r.3);
        while let Some(n) = self.nodes.get(&id) {
            if n.portal || n.parent == 0 { break; }
            let parent = n.parent;
            let (x, y, w, h) = self.drawn(py, parent, id, self.geometry.scroll(py, parent));
            let offset = self.geometry.offset(py, id);
            let (x, y) = (x + offset.0, y + offset.1);
            let p = self.geometry.rect(py, parent);
            origin = (origin.0 + x, origin.1 + y);
            clip = ((clip.0 + x).max(0.), (clip.1 + y).max(0.),
                    (clip.2.min(w) + x).min(p.2), (clip.3.min(h) + y).min(p.3));
            if let Some(pane) = n.pane_clip { clip = intersect(clip, pane); }
            id = parent;
        }
        let (x, y) = self.geometry.origin(py, id);
        ((origin.0 + x, origin.1 + y), (clip.0 + x, clip.1 + y, clip.2 + x, clip.3 + y))
    }

    /// Several overlapping rows can map to the same point. Test their painted
    /// rectangles front to back. Only the parent's own items need its inverse.
    fn hit_branch(&mut self, py: Python<'_>, id: u64, x: f64, y: f64, origin: (f64, f64),
                  out: &mut Vec<(u64, f64, f64)>) {
        let r = self.geometry.rect(py, id);
        let point = (x - origin.0, y - origin.1);
        if point.0 < 0. || point.1 < 0. || point.0 >= r.2 || point.1 >= r.3 { return; }
        let scroll = self.geometry.scroll(py, id);
        let area = (point.0 + scroll.0, point.1 + scroll.1, NOISE, NOISE);
        let area = self.cascades.get(&id).map_or(area, |c| c.candidates(area));
        for child in self.geometry.children(py, id, area).into_iter().rev() {
            let node = &self.nodes[&child];
            if node.portal { continue; }
            if let Some((l,t,r,b)) = node.pane_clip {
                if point.0 < l || point.1 < t || point.0 >= r || point.1 >= b { continue; }
            }
            let (left, top, w, h) = self.drawn(py, id, child, scroll);
            let offset = self.geometry.offset(py, child);
            let (left, top) = (left + offset.0, top + offset.1);
            if point.0 >= left && point.0 < left + w && point.1 >= top && point.1 < top + h {
                self.hit_branch(py, child, x, y, (origin.0 + left, origin.1 + top), out);
            }
        }
        let local = self.cascades.get(&id).map_or(point, |c| c.unmap(py, point));
        out.push((id, x - local.0, y - local.1));
    }
    fn set_scroll(&self, py: Python<'_>, id: u64, (x, y): (f64, f64)) {
        let state = self.geometry.state(py, id);
        let mut state = state.borrow_mut(py);
        let slot = state.shape.borrow_mut().slot("scroll_offset");
        state.put_slot(slot, Value::Point(x, y));
        state.overrides.insert(slot, Value::Point(x, y));
    }
    // A smaller font or a collapsed branch can leave the old offset past the last row.
    pub(crate) fn clamp_scroll(&self, py: Python<'_>, id: u64) -> bool {
        if !self.nodes[&id].scrollable { return false; }
        let (x, y) = self.geometry.scroll(py, id);
        let bottom = self.geometry.scroll_limit(py, id, self.grown(id)).1;
        if y <= bottom { return false; }
        self.set_scroll(py, id, (x, bottom));
        true
    }
    fn grown(&self, id: u64) -> f64 {
        self.cascades.get(&id).map_or(0., |c| c.growth)
    }
}

#[pymethods]
impl RetainedGraph {
    #[new]
    fn new(py: Python<'_>) -> Self {
        Self {
            reads: reads::Reads::default(),
            identities: PyDict::new(py).unbind(),
            nodes: HashMap::default(),
            serial: 0,
            rank: 0,
            aliases: HashMap::default(),
            retired: vec![],
            resize_rows: HashMap::default(),
            geometry: Geometry::default(),
            dirty_set: HashSet::default(),
            unclipped_dirty: HashSet::default(),
            compose_set: HashSet::default(),
            portals: BTreeSet::new(),
            placements: HashMap::default(),
            visibility_revision: 0,
            woken: Vec::new(),
            settling: HashSet::default(),
            delivered: HashSet::default(),
            cascades: HashMap::default(),
        }
    }
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (parent, renderer, key, input, kwargs, rect, portal, state=None, scrollable=false))]
    fn declare(
        &mut self,
        py: Python<'_>,
        parent: u64,
        renderer: u64,
        key: Py<PyAny>,
        input: Py<PyAny>,
        kwargs: Py<PyDict>,
        rect: (f64, f64, f64, f64),
        portal: bool,
        state: Option<Py<NativeState>>,
        scrollable: bool,
    ) -> PyResult<u64> {
        self.sync(py);
        let supplied_state=state.is_some();
        let in_scroll = if parent == 0 {
            scrollable
        } else {
            let owner = self.nodes.get(&parent).ok_or_else(|| PyRuntimeError::new_err("missing owner"))?;
            owner.in_scroll || scrollable
        };
        let identity = (parent, renderer, key).into_pyobject(py)?.into_any();
        let id = if let Some(id) = self.identities.bind(py).get_item(&identity)? {
            id.extract()?
        } else {
            self.serial += 1;
            self.visibility_revision += 1;
            self.rank += 1;
            let id = self.serial;
            self.identities.bind(py).set_item(&identity, id)?;
            let state=match state {Some(s)=>s,None=>Py::new(py,NativeState::py_new())?};
            {
                let mut state=state.borrow_mut(py);
                if !supplied_state {
                    state.put("left",Value::Float(rect.0));state.put("top",Value::Float(rect.1));
                    state.put("width",Value::Float(rect.2));state.put("height",Value::Float(rect.3.max(0.)));
                }
                if state.lookup("scroll_offset").is_none() {state.put("scroll_offset",Value::Point(0.,0.));}
                if state.lookup("content_offset").is_none() {state.put("content_offset",Value::Point(0.,if portal {28.}else{0.}));}
            }
            if let Some(readers) = self.reads.absent.remove(&(state.as_ptr() as u64)) {
                for reader in readers { self.mark(reader); }
            }
            self.geometry.attach(py,id,parent,state);
            self.dirty_set.insert(id);
            if !in_scroll {self.unclipped_dirty.insert(id);}
            if portal {self.portals.insert((self.rank,id));}
            self.nodes.insert(
                id,
                Node {
                    identity: identity.unbind(),
                    parent,
                    children: vec![],
                    declared: None,
                    declared_at: 0,
                    pane_clip: None,
                    inputs: Rc::new(Inputs {
                        value: RefCell::new(input.clone_ref(py)),
                        kwargs: RefCell::new(kwargs.clone_ref(py)),
                    }),
                    caller_input: input.clone_ref(py),
                    // Never handed to a caller: a view that was passed nothing returns None until it ran.
                    value: if input.bind(py).is(absent(py)) { py.None() } else { input.clone_ref(py) },
                    pending: false,
                    settle: 0,
                    verify: false,
                    dirty: true,
                    bound: false,
                    compose: true,
                    portal,
                    auto_height: rect.3<0.,
                    rendered_size: (rect.2,rect.3.max(0.)),
                    depth: self.depth(parent)+1,
                    scrollable,
                    in_scroll,
                    layout_changes: 0,
                    z: self.rank,
                    executions: 0,
                    aliases: vec![],
                },
            );
            id
        };
        let mut declared_at = 0;
        if parent != 0 {
            let previous = self.nodes[&id].declared_at;
            let owner = self.nodes.get_mut(&parent).unwrap();
            let children = owner
                .declared
                .as_mut()
                .ok_or_else(|| PyRuntimeError::new_err("declare outside owner execution"))?;
            if children.get(previous) == Some(&id) {
                return Err(PyRuntimeError::new_err(
                    "duplicate @gui key in one owner execution",
                ));
            }
            declared_at = children.len();
            children.push(id);
        }
        // Argument change detection is supplied by the bridge: identity/scalar checks,
        // never content hashing or inspection of arbitrary mutable Python objects.
        let node = self.nodes.get_mut(&id).unwrap();
        node.declared_at = declared_at;
        node.pane_clip = None;
        if node.portal != portal || node.scrollable != scrollable || node.auto_height != (rect.3<0.) {
            self.visibility_revision += 1;
            node.dirty = true;self.dirty_set.insert(id);if !in_scroll {self.unclipped_dirty.insert(id);}
        }
        if node.portal != portal {
            if portal {self.portals.insert((node.z,id));} else {self.portals.remove(&(node.z,id));}
        }
        node.auto_height = rect.3<0.;
        node.portal = portal;node.scrollable=scrollable;node.in_scroll=in_scroll;
        if !supplied_state {
            let state=self.geometry.state(py,id);let mut state=state.borrow_mut(py);
            if !portal {state.put("left",Value::Float(rect.0));state.put("top",Value::Float(rect.1));}
            state.put("width",Value::Float(rect.2));
            if rect.3>=0. {state.put("height",Value::Float(rect.3));}
        }
        if node.pending {
            // The caller only now receives the edit: it gets the frames again.
            if node.verify {
                node.verify = false;
                node.settle = SETTLE;
                self.settling.insert(id);
            }
        } else if !same_argument(input.bind(py), node.caller_input.bind(py))? {
            // (`replace`: the value let go of is dropped once the cell is free again.)
            drop(node.inputs.value.replace(input.clone_ref(py)));
            node.caller_input = input;
            (node.settle, node.verify) = (0, false);
        } else if node.verify {
            // A caller can echo its pre-edit value while processing a returned
            // edit, so the live value is kept through `SETTLE` frames and
            // pixel-only redraws. This declaration was asked for after them
            // (`settle`): what the caller passes now is the value.
            node.verify = false;
            let shown = node.inputs.value.borrow().clone_ref(py);
            if !same_argument(shown.bind(py), input.bind(py))? {
                drop(node.inputs.value.replace(input));
                node.dirty = true;self.dirty_set.insert(id);if !in_scroll {self.unclipped_dirty.insert(id);}
            }
        }
        // A pending returned edit protects the value, not current layout/style
        // arguments. Resizing while consuming an edit must use the new width.
        drop(node.inputs.kwargs.replace(kwargs));
        Ok(id)
    }
    /// `declare` plus the scheduling facts its caller needs, in one crossing.
    /// Flags: 1 pending returned edit, 2 dirty, 4 scrollable parent, 8 visible
    /// (only evaluated under a scrollable parent, where it decides culling).
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (parent, renderer, key, input, kwargs, rect, portal, state=None, scrollable=false))]
    fn declare_view(
        &mut self,
        py: Python<'_>,
        parent: u64,
        renderer: u64,
        key: Py<PyAny>,
        input: Py<PyAny>,
        kwargs: Py<PyDict>,
        rect: (f64, f64, f64, f64),
        portal: bool,
        state: Option<Py<NativeState>>,
        scrollable: bool,
    ) -> PyResult<(u64, u8)> {
        self.declare_flags(py, parent, renderer, key, input, kwargs, rect, portal, state, scrollable, true)
    }
    fn _pane_clip(&mut self, id: u64, clip: Rect) {
        if let Some(node) = self.nodes.get_mut(&id) { node.pane_clip = Some(clip); }
    }
    /// A consumed result plus the current extent; see `conclude`.
    #[pyo3(name = "conclude")]
    fn py_conclude(&mut self, py: Python<'_>, id: u64) -> PyResult<(bool, Py<PyAny>, f64, f64, Option<Rect>)> {
        self.conclude(py, id)
    }
    #[pyo3(name = "constraints")]
    fn py_constraints(&mut self, py: Python<'_>, id: u64) -> (f64, f64) {
        self.constraints(py, id)
    }
    /// Start one execution. Returns the live input, the declaration's
    /// arguments (shared, not copied: read only), the pre-execution rectangle,
    /// origin, parent, portal flag, automatic-height flag and scroll offset.
    /// `invocation` materializes the same data as one keyword dictionary.
    #[allow(clippy::type_complexity)]
    pub(crate) fn begin_execution(&mut self, py: Python<'_>, id: u64)
        -> PyResult<(Py<PyAny>, Py<PyDict>, (f64,f64,f64,f64), (f64,f64), u64, bool, bool, (f64,f64))> {
        let node = self.nodes.get(&id).ok_or_else(|| PyRuntimeError::new_err("retired view"))?;
        let input = node.inputs.value.borrow().clone_ref(py);
        let args = node.inputs.kwargs.borrow().clone_ref(py);
        self.sync(py);
        let rect = self.geometry.declared(py, id);
        self.begin(py, id)?;
        let origin = self.geometry.origin(py, id);
        let scroll = self.geometry.scroll(py, id);
        let node = &self.nodes[&id];
        Ok((input, args, rect, origin, node.parent, node.portal, node.auto_height, scroll))
    }
    /// Commit one execution and its measured extent. Returns whether the extent
    /// changed, whether nodes await retirement, the parent, and the capture's
    /// residency owner (the ancestor directly below a scroll viewport, or 0).
    pub(crate) fn finish_execution(&mut self, py: Python<'_>, id: u64, result: &Bound<'_, PyTuple>, independent: bool,
                        width: f64, height: f64) -> PyResult<(bool, bool, u64, u64)> {
        self.commit(py, id, result, independent)?;
        let resized = self.measured(py, id, width, height)?;
        let (parent, owner) = self.capture_owner(id);
        Ok((resized, !self.retired.is_empty(), parent, owner))
    }
    /// A capture's parent and its residency owner: the ancestor directly below
    /// the nearest scroll viewport, or 0 when no viewport contains it.
    fn capture_owner(&self, id: u64) -> (u64, u64) {
        let parent = self.nodes[&id].parent;
        let (mut owner, mut ancestor) = (id, parent);
        while ancestor != 0 && !self.nodes[&ancestor].scrollable {
            owner = ancestor;
            ancestor = self.nodes[&ancestor].parent;
        }
        (parent, if ancestor != 0 {owner} else {0})
    }
    /// Hold only the branches from the pressed splits through their scroll viewports.
    fn resize_targets(&mut self, targets: Vec<u64>) -> Vec<u64> {
        let mut rows = HashMap::default();
        for mut node in targets {
            while self.nodes.get(&node).is_some_and(|n| n.in_scroll && !n.portal) {
                let (_, row) = self.capture_owner(node);
                if row == 0 || self.nodes[&row].portal { break; }
                rows.entry(row).or_insert_with(|| self.resize_rows.remove(&row).unwrap_or(false));
                node = self.nodes[&row].parent;
            }
        }
        let mut hidden = Vec::new();
        for (row, omitted) in std::mem::replace(&mut self.resize_rows, rows) {
            if omitted {
                self.mark(self.nodes[&row].parent);
                hidden.push(row);
            }
        }
        hidden
    }
    /// What automatic raster selection needs for one observed view: whether a
    /// rasterized ancestor already covers it, its pixel count and whether it is
    /// a raster now. The surface chooses how roots and portals render.
    fn raster_context(&mut self, py: Python<'_>, gpu: &Bound<'_, crate::texture::TextureCache>, id: u64)
        -> Option<(bool, i64, bool)> {
        let node = self.nodes.get(&id)?;
        if node.parent == 0 || node.portal {return None;}
        let cache = gpu.borrow();
        let (mut ancestor, mut covered) = (node.parent, false);
        while ancestor != 0 {
            let owner = &self.nodes[&ancestor];
            if owner.portal {break;}
            if owner.parent != 0 && cache.is_raster(ancestor) {covered = true; break;}
            ancestor = owner.parent;
        }
        let raster = cache.is_raster(id);
        drop(cache);
        let rect = self.rect(py, id);
        Some((covered, (rect.2.ceil() as i64) * (rect.3.ceil() as i64), raster))
    }

    /// Replay every pending composition bottom-up in one crossing. `stack`
    /// holds views still executing, whose packets are incomplete. Returns the
    /// visible scroll children, for the caller's residency ordering.
    fn compose(&mut self, py: Python<'_>, gpu: &Bound<'_, crate::texture::TextureCache>,
               backgrounds: &Bound<'_, PyDict>, stack: Vec<u64>) -> PyResult<Vec<u64>> {
        let nodes: Vec<u64> = self.composition_order(py).into_iter().filter(|id| !stack.contains(id)).collect();
        let mut touched = vec![];
        if nodes.is_empty() {return Ok(touched);}
        let mut cache = gpu.borrow_mut();
        for node in &nodes {
            let placements = self.take_placements(py, *node);
            if self.nodes[node].scrollable {
                let children = self.visible_children(py, *node);
                touched.extend(children.iter().map(|child| child.0));
                cache.children(*node, children.into_iter()
                    .map(|(child,x,y,w,h)| (child, x as f32, y as f32, w as f32, h as f32)).collect());
            } else {
                // A view that scrolled until now has no rows from here on (another view draws its
                // identity, or a call gave it `scroll=`): the raster would replay the ones it kept,
                // which went with the view that held them.
                cache.unscrolled(*node);
                for (child,x,y,w,h) in placements {
                    if backgrounds.contains(child)? {
                        let rect = (x, y, w, h);
                        let (x, y, w, h) = self.cascades.get(node).map_or(rect, |c| c.remap(py, rect));
                        let bounds = (x, y, x+w, y+h);
                        let clip = self.nodes[&child].pane_clip.map_or(bounds, |pane| intersect(bounds, pane));
                        cache.place_child(*node, child, (x as f32, y as f32, w as f32, h as f32),
                                          (clip.0 as f32, clip.1 as f32, clip.2 as f32, clip.3 as f32))?;
                    }
                }
            }
        }
        let mut views = Vec::with_capacity(nodes.len());
        for node in &nodes {
            let background = backgrounds.get_item(*node)?
                .ok_or_else(|| pyo3::exceptions::PyKeyError::new_err(*node))?;
            views.push((*node, background.extract::<(f32,f32,f32,f32)>()?));
        }
        cache.render_many(views)?;
        drop(cache);
        for node in &nodes {self.composed(*node);}
        Ok(touched)
    }
    fn invocation(&mut self, py: Python<'_>, id: u64) -> PyResult<(Py<PyAny>, Py<PyDict>)> {
        let n = self
            .nodes
            .get(&id)
            .ok_or_else(|| PyRuntimeError::new_err("retired view"))?;
        let args=n.inputs.kwargs.borrow().bind(py).copy()?;
        let r=self.geometry.rect(py,id);
        args.set_item(intern!(py,"width"),r.2)?;
        if n.auto_height {args.set_item(intern!(py,"height"),py.None())?;} else {args.set_item(intern!(py,"height"),r.3)?;}
        args.set_item(intern!(py,"left"),r.0)?;args.set_item(intern!(py,"top"),r.1)?;
        args.set_item(intern!(py,"scroll_offset"),self.geometry.scroll(py,id))?;
        Ok((n.inputs.value.borrow().clone_ref(py),args.unbind()))
    }
    fn begin(&mut self, py:Python<'_>, id: u64) -> PyResult<()> {
        let n = self
            .nodes
            .get_mut(&id)
            .ok_or_else(|| PyRuntimeError::new_err("retired view"))?;
        if n.declared.is_some() {
            return Err(PyRuntimeError::new_err("recursive retained-node execution"));
        }
        n.declared = Some(vec![]);
        let rect=self.geometry.rect(py,id);
        n.rendered_size=(rect.2,rect.3);
        n.dirty = false;
        self.dirty_set.remove(&id);self.unclipped_dirty.remove(&id);
        self.geometry.state(py,id).borrow_mut(py).rendering=true;
        Ok(())
    }
    fn abort(&mut self, py: Python<'_>, id: u64) -> PyResult<()> {
        if let Some(n) = self.nodes.get_mut(&id) {
            n.dirty = true;self.dirty_set.insert(id);if !n.in_scroll {self.unclipped_dirty.insert(id);}
            self.geometry.state(py,id).borrow_mut(py).rendering=false;
            let staged = n.declared.take().unwrap_or_default();
            let abandoned: Vec<_> = staged
                .into_iter()
                .filter(|c| !n.children.contains(c))
                .collect();
            for child in abandoned {
                self.remove_node(py, child)?;
            }
        }
        Ok(())
    }
    fn commit(
        &mut self,
        py: Python<'_>,
        id: u64,
        result: &Bound<'_, PyTuple>,
        independent: bool,
    ) -> PyResult<()> {
        let changed = result.get_item(0)?.is_truthy()?;
        let mut fresh = self.nodes.get_mut(&id)
            .ok_or_else(|| PyRuntimeError::new_err("retired view"))?
            .declared.take()
            .ok_or_else(|| PyRuntimeError::new_err("commit without begin"))?;
        // Virtual lists may omit rows beyond the clip. A missing row still
        // inside the viewport was removed and should retire normally.
        if !self.resize_rows.is_empty() && self.nodes[&id].scrollable {
            let sight = self.sight(py, id);
            for (&row, omitted) in &mut self.resize_rows {
                if self.nodes[&row].parent != id { continue; }
                *omitted = !fresh.contains(&row) && !intersects(self.geometry.rect(py, row), sight);
                if *omitted { fresh.push(row); }
            }
        }
        let n = self.nodes.get_mut(&id).unwrap();
        // The same children in the same order is the common run: nothing was removed, and the
        // scan below (quadratic in the children) is skipped.
        let removed: Vec<_> = if n.children == fresh { Vec::new() } else {
            self.geometry.paint_order(&fresh);
            n.children.iter().filter(|c| !fresh.contains(c)).copied().collect()
        };
        n.children = fresh;
        self.geometry.state(py,id).borrow_mut(py).rendering=false;
        let extent = self.geometry.extent(py, id, &n.children);
        if let Some(cascade) = self.cascades.get_mut(&id) {
            if cascade.update(py)? { self.visibility_revision += 1; }
            if n.scrollable && cascade.growth < cascade.displacement.3 {
                // A negative trailing margin can pull the next row up, but
                // scrolling must still reveal the bottom of the last child.
                // Only rows near the end can extend past the adjusted limit.
                let scroll = self.geometry.scroll(py, id);
                let reach = cascade.displacement.3 - cascade.growth;
                let strip = (0., extent.1 - reach, extent.0, reach);
                for child in self.geometry.children(py, id, strip) {
                    let (x, y, w, h) = self.geometry.rect(py, child);
                    let r = cascade.remap(py, (x - scroll.0, y - scroll.1, w, h));
                    cascade.growth = cascade.growth.max(scroll.1 + r.1 + r.3 - extent.1);
                }
            }
        }
        n.executions += 1;
        self.reads.changed(id);
        n.value = result.get_item(1)?.unbind();
        // Keep a scalar edit live through a late caller's echo. In particular,
        // never substitute a menu command for the dictionary that produced it.
        if changed {
            let input = n.caller_input.bind(py);
            let value = n.value.bind(py);
            if input.get_type().is(&value.get_type()) && scalar(value)
                && !same_argument(n.inputs.value.borrow().bind(py), value)? {
                drop(n.inputs.value.replace(n.value.clone_ref(py)));
                (n.settle, n.verify) = (SETTLE, false);
                self.settling.insert(id);
            }
            n.pending = true;
        }
        let parent = n.parent;
        for child in removed {
            self.remove_node(py, child)?;
        }
        self.composition(id);
        // Replay returned edits through the actual caller. Pixel-only invalidation
        // does not execute ancestors; data return propagation deliberately can.
        if changed && independent { self.mark(parent); }
        Ok(())
    }
    fn result(&mut self, py: Python<'_>, id: u64, consume: bool) -> PyResult<(bool, Py<PyAny>)> {
        let n = self
            .nodes
            .get_mut(&id)
            .ok_or_else(|| PyRuntimeError::new_err("retired view"))?;
        let result = (n.pending, n.value.clone_ref(py));
        if consume && n.pending {
            let input = n.caller_input.bind(py);
            let press = n.settle == 0 && (scalar(input) || input.is_none())
                && same_argument(input, n.value.bind(py))?;
            if !input.is(absent(py)) && !press {
                self.delivered.insert(id);
            }
            n.pending = false;
        }
        Ok(result)
    }
    /// The declaration receiving a result still has the old arguments.
    /// The next declaration can tell us what the caller actually kept.
    fn confirm(&mut self, py: Python<'_>, graphics: bool) -> PyResult<bool> {
        if self.delivered.is_empty() { return Ok(false); }
        for id in std::mem::take(&mut self.delivered) {
            let Some(node) = self.nodes.get(&id) else { continue };
            let parent = node.parent;
            // Only a headless leaf with its result already live has nothing to refresh.
            let redraw = graphics || !node.children.is_empty()
                || !same_argument(node.inputs.value.borrow().bind(py), node.value.bind(py))?;
            if redraw {
                self.mark(parent);
                self.mark(id);
            }
        }
        Ok(true)
    }
    fn dirty(&self, id: u64) -> bool {
        self.nodes.get(&id).is_some_and(|n| n.dirty)
    }
    fn measured(&mut self, py:Python<'_>, id:u64, width:f64,height:f64)->PyResult<bool> {
        if !width.is_finite() || !height.is_finite() || width<=0. || height<0. {return Err(PyRuntimeError::new_err("invalid measured extent"));}
        let n=self.nodes.get_mut(&id).ok_or_else(||PyRuntimeError::new_err("retired view"))?;
        let changed=n.rendered_size!=(width,height);
        n.rendered_size=(width,height);
        let parent=n.parent;let portal=n.portal;
        let state=self.geometry.state(py,id);let mut state=state.borrow_mut(py);
        state.put("width",Value::Float(width));state.put("height",Value::Float(height));drop(state);
        if let Some(flags)=self.geometry.changes.borrow_mut().get_mut(&id) {*flags &= !SIZE;}
        if changed {
            self.visibility_revision += 1;
            n.layout_changes+=1;self.geometry.refresh(py,id);self.composition(id);
            if !portal && self.nodes.get(&parent).is_some_and(|owner| owner.declared.is_none() && !owner.scrollable) {
                self.mark(parent);
            }
        }
        Ok(changed)
    }
    fn pending(&self, id: u64) -> bool {
        self.nodes.get(&id).is_some_and(|n| n.pending)
    }
    /// One host frame went by. A view whose caller still passes the value
    /// from before its returned edit, `SETTLE` frames on, has that caller
    /// run again: its declaration then decides the value (`declare`). A root
    /// is declared by its host every frame. Returns whether the host owes
    /// another frame: a view still waits, or a caller was asked.
    fn settle(&mut self, py: Python<'_>) -> PyResult<bool> {
        if self.settling.is_empty() { return Ok(false); }
        let mut asked = false;
        for id in std::mem::take(&mut self.settling) {
            let Some(node) = self.nodes.get_mut(&id) else { continue };
            node.settle = node.settle.saturating_sub(1);
            if node.settle > 0 {
                self.settling.insert(id);
            } else if !same_argument(node.inputs.value.borrow().clone_ref(py).bind(py), node.caller_input.bind(py))? {
                node.verify = true;
                asked = true;
                let parent = node.parent;
                self.mark(parent);
            }
        }
        Ok(asked || !self.settling.is_empty())
    }
    /// The frames `settle` waits (the lever `SETTLE`).
    #[classattr]
    #[pyo3(name = "SETTLE")]
    fn settle_frames() -> u8 { SETTLE }
    fn in_scroll(&self, id:u64)->bool {self.nodes.get(&id).is_some_and(|n|n.in_scroll)}
    pub(crate) fn invalidate_node(&mut self, id: u64) { self.mark(id); }
    /// A culled view can be inspected before its first execution.
    fn lend(&mut self, py: Python<'_>, id: u64, state: Py<NativeState>, renderer: &crate::Renderer) -> PyResult<()> {
        let node = self.nodes.get(&id).ok_or_else(|| PyRuntimeError::new_err("retired view"))?;
        if !self.geometry.state_ref(id).is(&state) {
            self.geometry.replace_state(py, id, state.clone_ref(py));
        }
        let mut state = state.borrow_mut(py);
        renderer.bind(py, &mut state);
        state.caller = crate::Caller::Retained(Rc::downgrade(&node.inputs), renderer.primary);
        state.arguments.clear();
        state.arguments.extend(renderer.parameters.iter().filter(|p| p.data).map(|p| p.slot));
        Ok(())
    }
    /// Make a node caller-bound: flush never runs it on its own (its body
    /// needs state only its caller sets up). It runs when its caller declares
    /// it dirty; the graph's own invalidations are reported by take_woken.
    fn bind(&mut self, id: u64) {
        if let Some(n) = self.nodes.get_mut(&id) { n.bound = true; }
    }
    /// The host's own invalidation of a caller-bound node, at its call site.
    fn invalidate_bound(&mut self, id: u64) {
        if let Some(n) = self.nodes.get_mut(&id) {
            n.dirty = true;self.dirty_set.insert(id);if !n.in_scroll {self.unclipped_dirty.insert(id);}
        }
    }
    /// Caller-bound nodes the graph dirtied since the last call.
    fn take_woken(&mut self) -> Vec<u64> { std::mem::take(&mut self.woken) }
    #[pyo3(signature = (id, key, anchor=None))]
    fn associate(&mut self, id: u64, key: String, anchor: Option<Py<PyAny>>) {
        let Some(n) = self.nodes.get_mut(&id) else { return };
        if let Some((_, held)) = n.aliases.iter_mut().find(|(alias, _)| *alias == key) {
            if held.is_none() { *held = anchor; }
        } else {
            n.aliases.push((key.clone(), anchor));
            self.aliases.entry(key).or_default().insert(id);
        }
    }
    /// Replace the call's dependencies, keeping explicit associations for the life of the view.
    fn set_inputs(&mut self, id: u64, keys: Vec<String>) {
        let Some(n) = self.nodes.get_mut(&id) else { return };
        n.aliases.retain(|(key, anchor)| {
            if anchor.is_some() || keys.contains(key) { return true; }
            unlink(&mut self.aliases, id, key);
            false
        });
        for key in keys { self.associate(id, key, None); }
    }
    fn peers(&self, key: &str) -> Vec<u64> {
        self.aliases.get(key).into_iter().flatten().copied().collect()
    }
    #[pyo3(signature=(key,exclude=0))]
    fn invalidate(&mut self, key: &str, exclude: u64) -> usize {
        let ids = self.aliases.get(key).cloned().unwrap_or_default();
        let mut count = 0;
        for id in ids {
            if id != exclude {
                self.invalidate_node(id);
                count += 1;
            }
        }
        count
    }
    fn take_readers(&mut self, py: Python<'_>) -> Vec<u64> {
        self.reads.drain(py, &self.nodes, &mut self.geometry)
    }
    fn dirty_nodes(&mut self,py:Python<'_>) -> Vec<u64> {
        self.sync(py);
        if self.dirty_set.is_empty() {return vec![];}
        let mut visible=vec![];
        // A dirty view inside a scroll view waits until it is in sight; the others
        // (`unclipped_dirty`, a subset) run wherever they are. Rows that were never in sight stay
        // dirty for good, so each of them is tested on its own: the walk over every visible view
        // of the window that this replaces cost the same on every flush, idle frames included.
        if self.dirty_set.len()!=self.unclipped_dirty.len() {
            let waiting:Vec<u64>=self.dirty_set.iter().copied().filter(|id|!self.unclipped_dirty.contains(id)).collect();
            for id in waiting {if self.in_sight(py,id) {visible.push(id);}}
        }
        visible.extend(self.unclipped_dirty.iter().copied());
        visible.retain(|id|self.nodes.get(id).is_some_and(|n|!n.bound));
        visible.sort_unstable();visible.dedup();
        visible.sort_by_key(|id|(self.depth(*id),*id));visible
    }
    fn composition_order(&mut self,py:Python<'_>) -> Vec<u64> {
        self.sync(py);
        let mut ids:Vec<_>=self.compose_set.iter().copied().filter(|id| self.nodes[id].executions>0).collect();
        ids.sort_by_key(|id|(std::cmp::Reverse(self.depth(*id)),*id));ids
    }
    fn request_composition(&mut self, id: u64) { self.composition(id); }
    fn composed(&mut self, id: u64) {
        if let Some(n) = self.nodes.get_mut(&id) {
            n.compose = false;self.compose_set.remove(&id);
        }
    }
    fn take_placements(&mut self,py:Python<'_>,parent:u64)->Vec<(u64,f64,f64,f64,f64)> {
        self.sync(py);
        self.placements.remove(&parent).unwrap_or_default().into_iter()
            .filter(|id|self.nodes.contains_key(id)).map(|id|{
                let r=self.geometry.rect(py,id);
                (id,r.0,r.1,r.2,r.3)
            }).collect()
    }
    pub(crate) fn state(&self,py:Python<'_>,id:u64) -> Py<NativeState> {self.geometry.state(py,id)}
    #[pyo3(signature = (id, **parameters))]
    fn set_parameters(&mut self,py:Python<'_>,id:u64,parameters:Option<&Bound<'_,PyDict>>)->PyResult<()> {
        if !self.nodes.contains_key(&id) {return Err(PyRuntimeError::new_err("retired view"));}
        if let Some(parameters)=parameters {
            let state=self.geometry.state(py,id);let mut state=state.borrow_mut(py);
            for (name,value) in parameters.iter() {state.__setattr__(&name.extract::<String>()?,&value)?;}
        }
        self.sync(py);Ok(())
    }
    #[pyo3(signature = (id, relative_to=0, content=false))]
    pub(crate) fn origin(&mut self,py:Python<'_>,id:u64,relative_to:u64,content:bool)->PyResult<(f64,f64)> {
        if !self.nodes.contains_key(&id) || (relative_to!=0 && !self.nodes.contains_key(&relative_to)) {return Err(PyRuntimeError::new_err("unknown coordinate space"));}
        self.sync(py);
        let a=self.geometry.origin(py,id);let mut b=self.geometry.origin(py,relative_to);
        if content && relative_to!=0 {let s=self.geometry.scroll(py,relative_to);b.0-=s.0;b.1-=s.1;}
        Ok((a.0-b.0,a.1-b.1))
    }
    /// The children of a scrolling view that are in sight, each with where it is drawn in the view.
    /// Composition and input share the same transform, including moves into the viewport.
    fn visible_children(&mut self, py: Python<'_>, id: u64) -> Vec<(u64, f64, f64, f64, f64)> {
        self.sync(py);
        let scroll = self.geometry.scroll(py, id);
        let sight = self.sight(py, id);
        self.geometry.children(py, id, sight).into_iter().filter(|c| !self.nodes[c].portal).map(|child| {
            let r = self.drawn(py, id, child, scroll);
            (child, r.0, r.1, r.2, r.3)
        }).collect()
    }
    /// The pointer in the layout of the target that received the press.
    fn local(&mut self, py: Python<'_>, id: u64, x: f64, y: f64) -> (f64, f64) {
        self.sync(py);
        let origin = if self.cascades.is_empty() { self.geometry.origin(py, id) }
                     else { self.placement(py, id).0 };
        let point = (x - origin.0, y - origin.1);
        self.cascades.get(&id).map_or(point, |c| c.unmap(py, point))
    }
    #[pyo3(signature=(id,capture))]
    fn cascade(&mut self, py: Python<'_>, id: u64, capture: Option<Py<PyAny>>) -> PyResult<()> {
        if !self.nodes.contains_key(&id) { return Ok(()); }
        if let Some(capture) = capture {
            let mut cascade = Cascade { capture, displacement: Rect::default(), growth: 0. };
            cascade.update(py)?;
            self.cascades.insert(id, cascade);
        } else {
            self.cascades.remove(&id);
        }
        self.visibility_revision += 1;
        self.composition(id);
        Ok(())
    }
    /// Changes to geometry, topology or portal protection invalidate eviction eligibility.
    fn visibility_revision(&mut self,py:Python<'_>)->u64 {
        self.sync(py);
        self.visibility_revision
    }
    fn visible(&mut self, py: Python<'_>, id: u64) -> bool {
        let clip = self.clip_rect(py, id);
        clip.2 > clip.0 && clip.3 > clip.1
    }
    fn scroll_at(&mut self, py: Python<'_>, x: f64, y: f64, dx: f64, dy: f64) -> bool {
        let (_, hits) = self.hits(py, x, y);
        hits.into_iter().any(|(id, _, _)| self.nodes[&id].scrollable && self.scroll_by(py, id, dx, dy))
    }
    fn scroll_by(&mut self, py: Python<'_>, id: u64, dx: f64, dy: f64) -> bool {
        let old = self.geometry.scroll(py, id);
        let max = self.geometry.scroll_limit(py, id, self.grown(id));
        let next = ((old.0 + dx).clamp(0., max.0), (old.1 + dy).clamp(0., max.1));
        if old == next { return false; }
        self.set_scroll(py, id, next);
        self.sync(py);
        true
    }
    fn geometry_stats(&self)->(u64,u64) {(self.geometry.candidates,self.geometry.transforms)}
    #[pyo3(signature = (point, source=0, target=0, source_content=false, target_content=false))]
    fn convert_point(&mut self,py:Python<'_>,point:(f64,f64),source:u64,target:u64,source_content:bool,target_content:bool)->PyResult<(f64,f64)> {
        if (source!=0 && !self.nodes.contains_key(&source)) || (target!=0 && !self.nodes.contains_key(&target)) {return Err(PyRuntimeError::new_err("unknown coordinate space"));}
        self.sync(py);
        let mut a=self.geometry.origin(py,source);let mut b=self.geometry.origin(py,target);
        if source_content && source!=0 {let s=self.geometry.scroll(py,source);a.0-=s.0;a.1-=s.1;}
        if target_content && target!=0 {let s=self.geometry.scroll(py,target);b.0-=s.0;b.1-=s.1;}
        Ok((point.0+a.0-b.0,point.1+a.1-b.1))
    }
    #[pyo3(signature=(id, rect, *, replay=false))]
    fn allocate(&mut self,py:Python<'_>,id:u64,rect:Rect,replay:bool)->PyResult<bool> {
        if ![rect.0,rect.1,rect.2,rect.3].iter().all(|v|v.is_finite()) || rect.2<=0. || rect.3<0. {return Err(PyRuntimeError::new_err("invalid layout allocation"));}
        if !self.nodes.contains_key(&id) {return Err(PyRuntimeError::new_err("retired layout child"));}
        // A layout frame is two edges on the surface, so its size comes back with float noise
        // (266.72 as 266.72000000000116): closer than `NOISE` is the place the view has.
        let had=self.geometry.rect(py,id);
        if [had.0-rect.0,had.1-rect.1,had.2-rect.2,had.3-rect.3].iter().all(|gap|gap.abs()<NOISE) {return Ok(false);}
        // An axis that is as large as the view's content is not the layout's to set: a window that
        // wraps keeps measuring after it was moved (its place is allocated, its size is not).
        let node=&self.nodes[&id];
        let wraps=(node.inputs.kwargs.borrow().bind(py).get_item(intern!(py,"width"))?.is_some_and(|width|width.is_none()),node.auto_height);
        let s=self.geometry.state(py,id);let mut s=s.borrow_mut(py);
        for (name,value,wrapped) in [("left",Value::Float(rect.0),false),("top",Value::Float(rect.1),false),
                                     ("width",Value::Float(rect.2),wraps.0),("height",Value::Float(rect.3),wraps.1)] {
            if wrapped {continue;}
            // A pane's solved edges are already in the parent's coordinates.
            // Only a movable window owns its position across declarations.
            if node.parent != 0 && !node.portal {
                s.put(name, value);
            } else {
                s.__setattr__(name, value.to_py(py).bind(py))?;
            }
        }
        drop(s);
        if replay {
            self.nodes.get_mut(&id).unwrap().rendered_size = (rect.2, rect.3);
        }
        self.sync_layout(py, replay.then_some(id));
        Ok(true)
    }
    fn raise_window(&mut self, id: u64) {
        self.rank += 1;
        if let Some(n) = self.nodes.get_mut(&id) {
            self.visibility_revision += 1;
            self.portals.remove(&(n.z,id));n.z = self.rank;self.portals.insert((n.z,id));
        }
    }
    fn info(&mut self, py: Python<'_>, id: u64) -> PyResult<Py<PyDict>> {
        self.sync(py);
        let n = self.nodes.get(&id).ok_or_else(|| PyRuntimeError::new_err("retired view"))?;
        let d = PyDict::new(py);
        d.set_item("parent", n.parent)?;
        let r=self.geometry.rect(py,id);
        d.set_item("rect",r)?;
        d.set_item("scrollable",n.scrollable)?;
        d.set_item("portal", n.portal)?;
        d.set_item("executions", n.executions)?;
        d.set_item("constraints",(r.2,if n.auto_height {-1.}else{r.3}))?;
        d.set_item("layout_changes", n.layout_changes)?;
        d.set_item("children", &n.children)?;
        d.set_item("z", n.z)?;
        Ok(d.unbind())
    }
    fn contains(&self, id: u64) -> bool {
        self.nodes.contains_key(&id)
    }
    fn rect(&mut self,py:Python<'_>,id:u64)->(f64,f64,f64,f64) {self.sync(py);self.geometry.rect(py,id)}
    fn parent(&self,id:u64)->u64 {self.nodes[&id].parent}
    fn is_portal(&self,id:u64)->bool {self.nodes[&id].portal}
    fn is_scrollable(&self,id:u64)->bool {self.nodes[&id].scrollable}
    fn has_children(&self,id:u64)->bool {!self.nodes[&id].children.is_empty()}
    fn portal_owner(&self,mut id:u64)->Option<u64> {
        while let Some(n)=self.nodes.get(&id) {if n.portal {return Some(id);} id=n.parent;}
        None
    }
    fn visible_nodes(&mut self,py:Python<'_>)->Vec<u64> {
        self.sync(py);let mut out=vec![];
        for id in self.geometry.roots() {if !self.nodes[&id].portal {self.collect_visible(py,id,&mut out);}}
        for id in self.windows() {self.collect_visible(py,id,&mut out);}
        out
    }
    fn clip_rect(&mut self,py:Python<'_>,id:u64)->Rect {
        self.sync(py);
        if !self.cascades.is_empty() { return self.placement(py, id).1; }
        let p=self.geometry.origin(py,id);let r=self.geometry.rect(py,id);
        let mut clip=(p.0,p.1,p.0+r.2,p.1+r.3);let mut current=id;
        while let Some(n)=self.nodes.get(&current) {
            if n.portal || n.parent==0 {break;}
            current=n.parent;let p=self.geometry.origin(py,current);let r=self.geometry.rect(py,current);
            clip = intersect(clip, (p.0,p.1,p.0+r.2,p.1+r.3));
            if let Some((l,t,r,b)) = n.pane_clip {
                clip = intersect(clip, (p.0+l,p.1+t,p.0+r,p.1+b));
            }
        }
        clip
    }

    /// One native query for ImGui and retained regions. Portals escape ancestor
    /// clips and occlude lower windows even when their body has no hit region.
    fn hits(&mut self,py:Python<'_>,x:f64,y:f64)->(Option<u64>,Vec<(u64,f64,f64)>) {
        self.sync(py);
        let mut portal=None;
        for id in self.windows().into_iter().rev() {
            let p=self.geometry.origin(py,id);let r=self.geometry.rect(py,id);let o=self.geometry.offset(py,id);
            if p.0<=x && x<p.0+r.2 && p.1-o.1<=y && y<p.1+r.3 {portal=Some(id);break;}
        }
        let mut hits=vec![];
        if let Some(id)=portal {let p=self.geometry.origin(py,id);self.hit_branch(py,id,x,y,p,&mut hits);}
        else {for id in self.geometry.roots().into_iter().rev() {
            if !self.nodes[&id].portal {let p=self.geometry.origin(py,id);self.hit_branch(py,id,x,y,p,&mut hits);}
        }}
        (portal,hits)
    }
    fn nodes(&self) -> Vec<u64> {
        let mut ids: Vec<_> = self.nodes.keys().copied().collect();
        ids.sort();
        ids
    }
    fn windows(&self)->Vec<u64> {self.portals.iter().map(|(_,id)|*id).collect()}
    fn take_retired(&mut self) -> Vec<u64> {
        std::mem::take(&mut self.retired)
    }
    fn retire(&mut self, py: Python<'_>, id: u64) -> PyResult<()> {
        self.remove_node(py, id)
    }
    fn clear(&mut self, py: Python<'_>) {
        if !self.nodes.is_empty() {self.visibility_revision += 1;}
        self.reads = reads::Reads::default();
        self.placements.clear();
        self.cascades.clear();
        self.resize_rows.clear();
        self.retired.extend(self.nodes.keys().copied());
        for id in self.nodes.keys() {self.geometry.remove(py,*id);}
        self.dirty_set.clear();self.unclipped_dirty.clear();self.compose_set.clear();self.portals.clear();
        self.nodes.clear();
        self.delivered.clear();
        self.aliases.clear();
        self.identities = PyDict::new(py).unbind();
    }
    fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
        visit.call(&self.identities)?;
        for c in self.cascades.values() {visit.call(&c.capture)?;}
        for (id,n) in &self.nodes {
            visit.call(self.geometry.state_ref(*id))?;
            visit.call(&n.identity)?;
            if let Ok(value) = n.inputs.value.try_borrow() { visit.call(&*value)?; }
            if let Ok(args) = n.inputs.kwargs.try_borrow() { visit.call(&*args)?; }
            visit.call(&n.caller_input)?;
            visit.call(&n.value)?;
            for (_, anchor) in &n.aliases {
                if let Some(a) = anchor { visit.call(a)?; }
            }
        }
        Ok(())
    }
    fn __clear__(&mut self, py: Python<'_>) {
        self.reads = reads::Reads::default();
        self.placements.clear();
        self.cascades.clear();
        self.resize_rows.clear();
        self.geometry=Geometry::default();self.dirty_set.clear();self.unclipped_dirty.clear();self.compose_set.clear();self.portals.clear();
        self.nodes.clear();
        self.delivered.clear();
        self.aliases.clear();
        self.identities.bind(py).clear();
    }
}
