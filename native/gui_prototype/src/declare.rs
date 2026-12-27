//! Repeated declarations in one native crossing.
//!
//! The bridge resolves a declaration fully the first time and remembers its
//! inputs and result here. A later call with the same keyword arguments, flow
//! position and state geometry is declared again natively. A child under an
//! executing parent finishes without returning to the bridge: unchanged, it
//! is only placed again; dirty, the executor runs it first. Anything else
//! hands the already declared node back for the bridge's tail.
use crate::executor::Executor;
use crate::hash::Map as HashMap;
use crate::identity::Identities;
use crate::retained::{scalar, RetainedGraph};
use crate::texture::TextureCache;
use crate::NativeState;
use pyo3::class::gc::{PyTraverseError, PyVisit};
use pyo3::intern;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyString, PyTuple};
use std::rc::Rc;

/// How a call's keyword arguments compare with the remembered ones.
enum Call {
    Same,
    // They differ only in values of the parameters exempt from a new declaration.
    Placed,
    Other,
}

/// Same keys in the same order, with values that are identical objects or equal exact
/// primitives (`same_argument`), except under the `exempt` names, where one number may
/// replace another. A value that is or was None is not a placement: it changes what the
/// caller leaves to the view.
fn compare(previous: &Bound<'_, PyDict>, current: &Bound<'_, PyDict>, exempt: &[Py<PyString>]) -> PyResult<Call> {
    if previous.len() != current.len() { return Ok(Call::Other); }
    let py = current.py();
    let mut call = Call::Same;
    for ((key_a, value_a), (key_b, value_b)) in previous.iter().zip(current.iter()) {
        if !key_a.is(&key_b) && !key_a.eq(&key_b)? { return Ok(Call::Other); }
        if crate::retained::same_argument(&value_a, &value_b)? { continue; }
        if value_a.is_none() || value_b.is_none() { return Ok(Call::Other); }
        let mut listed = false;
        for name in exempt {
            if key_b.is(name.bind(py)) || key_b.eq(name.bind(py))? { listed = true; break; }
        }
        if !listed { return Ok(Call::Other); }
        call = Call::Placed;
    }
    Ok(call)
}

struct Slot {
    // The caller's keyword arguments and position-default generation.
    kwargs: Py<PyDict>,
    path_arguments: bool,
    generation: u64,
    // Layout cursor coordinates the resolution depended on; None: explicit axis.
    flow: (Option<f64>, Option<f64>),
    // The room right of / below the cursor a size that fills its parent was resolved from.
    automatic_width: Option<f64>,
    automatic_height: Option<f64>,
    // (arguments, x, y, w, h, automatic height, scrollable, extras, caller keys).
    resolved: Py<PyTuple>,
    arguments: Py<PyDict>,
    position: (f64, f64),
    rect: (f64, f64, f64, f64),
    scrollable: bool,
    extras: bool,
    state: Py<NativeState>,
    // The node and input of the latest declaration through this slot.
    node: u64,
    input: Option<Py<PyAny>>,
}

struct Api {
    cursor: Py<PyAny>,
    set_cursor: Py<PyAny>,
    dummy: Py<PyAny>,
    draw_list: Py<PyAny>,
    content_region: Py<PyAny>,
}

#[pyclass(unsendable, module = "meltygui.core.rendering._gui_native")]
pub struct Declarations {
    graph: Option<Py<RetainedGraph>>,
    identities: Option<Py<Identities>>,
    gpu: Option<Py<TextureCache>>,
    executor: Option<Py<Executor>>,
    api: Option<Rc<Api>>,
    path: Py<PyAny>,
    slots: HashMap<usize, Slot>,
    // The parameters a call may change without being declared anew (`exempt`).
    exempt: Vec<Py<PyString>>,
}

#[pymethods]
impl Declarations {
    #[new]
    #[pyo3(signature = (graph, identities, imgui=None))]
    fn new(py: Python<'_>, graph: Py<RetainedGraph>, identities: Py<Identities>, imgui: Option<Bound<'_, PyAny>>) -> PyResult<Self> {
        let api = match imgui {
            Some(module) => Some(Rc::new(Api {
                cursor: module.getattr(intern!(py, "get_cursor_screen_pos"))?.unbind(),
                set_cursor: module.getattr(intern!(py, "set_cursor_screen_pos"))?.unbind(),
                // A child's room. The binding tells it from what a body lays out itself, so a
                // view that scrolls finds its children on the fills it paints (child_dummy).
                dummy: module.getattr(intern!(py, "child_dummy")).or_else(|_| module.getattr(intern!(py, "dummy")))?.unbind(),
                draw_list: module.getattr(intern!(py, "get_window_draw_list"))?.unbind(),
                content_region: module.getattr(intern!(py, "get_content_region_available"))?.unbind(),
            })),
            None => None,
        };
        Ok(Self {
            graph: Some(graph),
            identities: Some(identities),
            gpu: None,
            executor: None,
            api,
            path: py.import("pathlib")?.getattr("Path")?.unbind(),
            slots: HashMap::default(),
            exempt: Vec::new(),
        })
    }
    /// The parameters exempt from a new declaration: a call that differs from the
    /// remembered one only in their values is placed again by the bridge, with
    /// everything else of its resolution kept. The bridge owns the list (`PLACED`).
    fn exempt(&mut self, names: Vec<Py<PyString>>) {
        self.exempt = names;
    }
    /// The texture cache, once the bridge created it; needed to place the
    /// image of an unchanged child inside a non-scrolling parent.
    #[pyo3(signature = (gpu))]
    fn set_gpu(&mut self, gpu: Option<Py<TextureCache>>) {
        self.gpu = gpu;
    }
    /// Remember a fully resolved declaration. `resolved` is (arguments, x, y,
    /// w, h, automatic height, scrollable, extras, caller keys); `flow_x` and
    /// `flow_y` are the cursor coordinates it depended on, None when explicit.
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (handle, kwargs, generation, flow_x, flow_y, automatic_width, automatic_height, resolved, state))]
    fn remember(&mut self, py: Python<'_>, handle: usize, kwargs: Py<PyDict>, generation: u64, flow_x: Option<f64>,
                flow_y: Option<f64>, automatic_width: Option<f64>, automatic_height: Option<f64>,
                resolved: Bound<'_, PyTuple>,
                state: Py<NativeState>) -> PyResult<()> {
        let arguments = resolved.get_item(0)?.downcast_into::<PyDict>()?.unbind();
        let (x, y, w, h): (f64, f64, f64, f64) = (resolved.get_item(1)?.extract()?, resolved.get_item(2)?.extract()?,
                                                  resolved.get_item(3)?.extract()?, resolved.get_item(4)?.extract()?);
        let auto_height = resolved.get_item(5)?.is_truthy()?;
        state.borrow_mut(py).remember_geometry();
        // When the primary input changes, the bridge also refreshes path-like arguments
        // whose text may have changed in place. Exact strings are immutable.
        let path_arguments = kwargs.bind(py).iter().any(|(_, v)| !scalar(&v) &&
            (v.is_instance_of::<PyString>() || v.get_type().is_subclass(self.path.bind(py)).unwrap_or(true)));
        // Replace in two steps: dropping the old slot can run Python destructors.
        let previous = self.slots.insert(handle, Slot {
            kwargs, path_arguments, generation, flow: (flow_x, flow_y), automatic_width, automatic_height,
            arguments, position: (x, y), rect: (x, y, w, if auto_height { -1. } else { h }),
            scrollable: resolved.get_item(6)?.is_truthy()?, extras: resolved.get_item(7)?.is_truthy()?,
            resolved: resolved.unbind(), state, node: 0, input: None,
        });
        drop(previous);
        Ok(())
    }
    /// Drop one remembered declaration, releasing its caller arguments.
    fn forget(&mut self, handle: usize) {
        let previous = self.slots.remove(&handle);
        drop(previous);
    }
    fn clear(&mut self) {
        let slots = std::mem::take(&mut self.slots);
        self.exempt.clear();
        self.graph = None;
        self.identities = None;
        self.gpu = None;
        let executor = self.executor.take();
        drop((slots, executor));
    }
    /// The executor that runs a dirty child without returning to the bridge.
    #[pyo3(signature = (executor))]
    fn set_executor(&mut self, executor: Option<Py<Executor>>) {
        self.executor = executor;
    }
    /// Declare one view. Returns
    /// - a tuple: the finished result of a child whose declaration needed
    ///   nothing from the bridge, executed here first when it was dirty;
    /// - a list [handle, node, flags, resolved]: declared from the remembered
    ///   resolution, the bridge continues with change detection and execution;
    /// - a list [handle, resolved]: only exempt parameters differ from the
    ///   remembered call, or the state no longer holds what it resolved to. The
    ///   bridge places the view again and keeps the rest of the resolution;
    /// - an int handle: nothing remembered applies, the bridge resolves fully.
    /// `scoped` is whether no layout cell of this parent is active, `unbound` whether the
    /// bridge has no placement of its own to do, `bindings` the views bound to a cell (None: no
    /// view is), `thawed` whether no view is frozen by a resize gesture.
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (parent, renderer, keyed, key, name, generation, scoped, unbound, thawed, auto_layout, input, kwargs, bindings=None))]
    fn declare<'py>(slf: &Bound<'py, Self>, py: Python<'py>, parent: u64, renderer: u128, keyed: bool,
                    key: Option<Bound<'py, PyAny>>, name: Option<Bound<'py, PyAny>>, generation: u64, scoped: bool,
                    unbound: bool, thawed: bool, auto_layout: bool, input: Bound<'py, PyAny>,
                    kwargs: Bound<'py, PyDict>, bindings: Option<Bound<'py, PyDict>>) -> PyResult<Bound<'py, PyAny>> {
        // Phase one, under this table's borrow: identity, the remembered call
        // and the declaration itself. No view body runs here.
        let (graph, api, gpu, executor, node, flags, execute, position, extras) = {
            let mut guard = slf.borrow_mut();
            let this = &mut *guard;
            let (Some(graph), Some(identities)) = (&this.graph, &this.identities) else {
                return Err(pyo3::exceptions::PyRuntimeError::new_err("retained runtime is closed"));
            };
            let handle = identities.borrow_mut(py).handle(renderer, key.as_ref(), name.as_ref(), keyed)?;
            let fallback = |py: Python<'py>| Ok(handle.into_pyobject(py)?.into_any());
            let Some(slot) = this.slots.get_mut(&handle) else { return fallback(py); };
            if !scoped || slot.generation != generation { return fallback(py); }
            let call = compare(slot.kwargs.bind(py), &kwargs, &this.exempt)?;
            if matches!(call, Call::Other) { return fallback(py); }
            if matches!(call, Call::Placed) || !slot.state.borrow(py).settled() {
                // A place that depends on the layout cursor is resolved in full.
                if slot.flow.0.is_some() || slot.flow.1.is_some() || slot.automatic_width.is_some()
                    || slot.automatic_height.is_some() {
                    return fallback(py);
                }
                let resolved = slot.resolved.bind(py).clone().into_any();
                drop(guard);
                return Ok(PyList::new(py, [handle.into_pyobject(py)?.into_any(), resolved])?.into_any());
            }
            let flows = slot.flow.0.is_some() || slot.flow.1.is_some();
            if flows || slot.automatic_width.is_some() || slot.automatic_height.is_some() {
                // The cursor is read where the bridge reads it: under a parent or an automatic layout.
                let cursor: (f64, f64) = match &this.api {
                    Some(api) if parent != 0 || auto_layout => api.cursor.bind(py).call0()?.extract()?,
                    Some(_) => (0., 0.),
                    None if flows => return fallback(py),
                    None => (0., 0.),
                };
                if slot.flow.0.is_some_and(|x| x != cursor.0) || slot.flow.1.is_some_and(|y| y != cursor.1) {
                    return fallback(py);
                }
                // A size that fills its parent holds while the room it was resolved from does.
                if slot.automatic_width.is_some() || slot.automatic_height.is_some() {
                    let room: (f64, f64) = if parent != 0 {
                        let (wide, tall) = graph.borrow_mut(py).constraints(py, parent);
                        (wide - cursor.0, tall - cursor.1)
                    } else {
                        let Some(api) = &this.api else { return fallback(py); };
                        api.content_region.bind(py).call0()?.extract()?
                    };
                    if slot.automatic_width.is_some_and(|width| width != room.0)
                        || slot.automatic_height.is_some_and(|height| height != room.1) {
                        return fallback(py);
                    }
                }
            }
            let identical = slot.input.as_ref().is_some_and(|old| old.as_ptr() == input.as_ptr());
            let replacement = match &slot.input {
                Some(old) if !identical && !slot.path_arguments && scalar(&input)
                    && input.get_type().is(&old.bind(py).get_type()) && input.eq(old.bind(py))? => Some(old),
                _ => None,
            };
            let mut nodes = graph.borrow_mut(py);
            let known = nodes.known_child(slot.node, parent);
            // `bindings` holds the views bound to a layout cell: only such a view needs the
            // bridge's tail, the other views of an app with layouts finish here like any.
            let free = match &bindings {
                Some(bindings) => bindings.is_empty() || !bindings.contains(slot.node)?,
                None => true,
            };
            let direct = parent != 0 && unbound && free && known
                && (replacement.is_some() || identical && (input.is_exact_instance_of::<PyString>()
                    || (!input.is_instance_of::<PyString>() && !input.is_instance(this.path.bind(py))?)))
                && (this.api.is_none() || this.gpu.is_some())
                && this.executor.as_ref().is_some_and(|executor| executor.borrow(py).attached(slot.node));
            // A clean child needs no visibility test; a dirty one is culled by it.
            let clean = direct && nodes.clean_child(slot.node, parent);
            let (node, mut flags) = nodes.declare_flags(py, parent, 0, handle.into_pyobject(py)?.into_any().unbind(),
                input.clone().unbind(), slot.arguments.clone_ref(py), slot.rect, false,
                Some(slot.state.clone_ref(py)), slot.scrollable, !clean)?;
            if clean && flags & 3 != 0 && flags & 4 != 0 && nodes.is_visible(py, node) { flags |= 8; }
            let dirty = flags & 2 != 0;
            let finish = direct && node == slot.node && flags & 1 == 0 && (!dirty || thawed);
            if let Some(previous) = replacement.filter(|_| finish) {
                this.executor.as_ref().unwrap().borrow(py).update_invocation(py, node, &input, &slot.arguments)?;
                nodes.replace_scalar_alias(node, previous, &input);
            }
            drop(nodes);
            slot.node = node;
            // An input offered during delivery has not been accepted by the graph.
            let previous_input = if flags & 1 != 0 { slot.input.take() } else { slot.input.replace(input.unbind()) };
            if !finish {
                let resolved = slot.resolved.bind(py).clone().into_any();
                drop(guard);
                drop(previous_input);
                return Ok(PyList::new(py, [handle.into_pyobject(py)?.into_any(), node.into_pyobject(py)?.into_any(),
                                           flags.into_pyobject(py)?.into_any(), resolved])?.into_any());
            }
            // Cull whole scroll tiles (flag 4: the parent scrolls). An unmeasured
            // automatic-height tile needs one capture before it can be culled.
            let execute = dirty && (flags & 4 == 0 || flags & 8 != 0 || (slot.rect.3 < 0. && !this.executor.as_ref()
                .is_some_and(|executor| executor.borrow(py).captured(node))));
            (graph.clone_ref(py), this.api.clone(), this.gpu.as_ref().map(|gpu| gpu.clone_ref(py)),
             this.executor.as_ref().map(|executor| executor.clone_ref(py)), node, flags, execute,
             slot.position, slot.extras)
        };
        // Phase two, with no borrow held: the body may declare its own children.
        if execute {
            Executor::run_node(executor.as_ref().unwrap().bind(py), py, node, false)?;
        }
        let mut nodes = graph.borrow_mut(py);
        let (changed, value, w, h, pull) = nodes.conclude(py, node)?;
        // A dirty child can replace its state during execution.
        let state = extras.then(|| nodes.state(py, node));
        drop(nodes);
        let (x, y) = pull.map_or(position, |p| (p.0, p.1));
        if let Some(api) = &api {
            // Advance the parent's layout past this view; a non-scrolling
            // parent also draws the child's image into its own packet.
            api.set_cursor.bind(py).call1(((x, y),))?;
            if flags & 4 == 0 {
                let (texture, tw, th) = gpu.as_ref().unwrap().borrow(py).image(node)
                    .ok_or_else(|| pyo3::exceptions::PyRuntimeError::new_err("missing child texture"))?;
                let snap = |v: f64| (v + 0.5).floor();
                let (left, top, right, bottom) = (snap(x), snap(y), snap(x + w), snap(y + h));
                let draw = api.draw_list.bind(py).call0()?;
                draw.call_method1(intern!(py, "push_clip_rect"), (left, top, right, bottom, true))?;
                let image = draw.call_method1(intern!(py, "add_image"),
                    (texture, (left, top), (left + tw as f64, top + th as f64), (0, 1), (1, 0)));
                draw.call_method0(intern!(py, "pop_clip_rect"))?;
                image?;
            }
            if let Some((_, _, right, bottom)) = pull {
                api.dummy.bind(py).call1((w, h, right, bottom))?;
            } else {
                api.dummy.bind(py).call1((w, h))?;
            }
        }
        Ok(if let Some(state) = state { (changed, value, state).into_pyobject(py)?.into_any() }
           else { (changed, value).into_pyobject(py)?.into_any() })
    }
    fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
        if let Some(graph) = &self.graph { visit.call(graph)?; }
        if let Some(identities) = &self.identities { visit.call(identities)?; }
        if let Some(gpu) = &self.gpu { visit.call(gpu)?; }
        if let Some(executor) = &self.executor { visit.call(executor)?; }
        for name in &self.exempt { visit.call(name)?; }
        for slot in self.slots.values() {
            visit.call(&slot.kwargs)?;
            visit.call(&slot.resolved)?;
            visit.call(&slot.arguments)?;
            visit.call(&slot.state)?;
            if let Some(input) = &slot.input { visit.call(input)?; }
        }
        Ok(())
    }
    fn __clear__(&mut self) {
        self.clear();
    }
}
