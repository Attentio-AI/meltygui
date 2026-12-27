//! Reads are staged only while a body runs. No Python stack inspection, model
//! traversal or references to arbitrary user objects in the retained edges.
use super::*;

#[derive(Default)]
pub(crate) struct InputsRead {
    sources: HashMap<u64, Source>,
    moves: HashSet<u64>,
    absent: HashSet<u64>,
}

#[derive(Default)]
struct Source {
    identity: usize,
    fields: HashMap<String, Sample>,
    rect: Option<Rect>,
}

enum Sample {
    Missing,
    Scalar(Py<PyAny>),
    Object(u64),
}

// A flat tuple of primitive coordinates is cheap. Never descend into a
// container, call user equality, or retain references to mutable values.
fn simple(v: &Bound<'_, PyAny>) -> bool {
    scalar(v) || v.is_none() || v.downcast_exact::<PyTuple>().is_ok_and(|t| {
        t.len() <= 16 && t.iter().all(|item| item.is_none() || scalar(&item))
    })
}

fn equal(a: &Bound<'_, PyAny>, b: &Bound<'_, PyAny>) -> bool {
    if a.is(b) { return true; }
    if !a.get_type().is(&b.get_type()) { return false; }
    if let Ok(a) = a.downcast_exact::<PyTuple>() {
        let b = b.downcast_exact::<PyTuple>().unwrap();
        return a.len() == b.len() && a.iter().zip(b.iter()).all(|(x, y)| equal(&x, &y));
    }
    a.eq(b).unwrap_or(false) || (a.is_exact_instance_of::<PyFloat>()
        && a.extract::<f64>().unwrap().is_nan() && b.extract::<f64>().unwrap().is_nan())
}

struct Body {
    graph: Py<RetainedGraph>,
    reader: u64,
    reads: InputsRead,
}

thread_local! {
    static ACTIVE: RefCell<Option<Body>> = const { RefCell::new(None) };
}

// Suspend the parent through the whole nested executor, including its
// preparation, capture cleanup, error handling and layout callbacks.
pub(crate) struct Scope(Option<Body>);

impl Scope {
    pub(crate) fn suspend() -> Self { Self(ACTIVE.take()) }
}

impl Drop for Scope {
    fn drop(&mut self) { ACTIVE.set(self.0.take()); }
}

pub(crate) fn start(graph: Py<RetainedGraph>, reader: u64) {
    ACTIVE.set(Some(Body { graph, reader, reads: InputsRead::default() }));
}

pub(crate) fn finish() -> InputsRead { ACTIVE.take().unwrap().reads }

fn observe<T>(state: &PyRef<'_, NativeState>, read: impl FnOnce(&mut RetainedGraph, u64, u64, &mut Source) -> T) -> Option<T> {
    ACTIVE.with(|active| {
        let mut scope = active.try_borrow_mut().ok()?;
        let body = scope.as_mut()?;
        let Some((id, _)) = &state.observer else {
            // A hidden branch keeps its exact state in the session registry.
            if matches!(state.caller, crate::Caller::Retained(..)) {
                body.reads.absent.insert(state.as_ptr() as u64);
            }
            return None;
        };
        let id = *id;
        if body.reader == id { return None; }
        let mut graph = body.graph.try_borrow_mut(state.py()).ok()?;
        if !graph.nodes.contains_key(&id) || graph.geometry.state_ref(id).as_ptr() != state.as_ptr() {
            return None;
        }
        let source = body.reads.sources.entry(id).or_default();
        source.identity = state.as_ptr() as usize;
        Some(read(&mut graph, id, body.reader, source))
    })
}

pub(crate) fn field(state: &PyRef<'_, NativeState>, name: &str, value: Option<&Py<PyAny>>) {
    observe(state, |graph, id, _, source| {
        let sample = match value.map(|v| v.bind(state.py())) {
            None => Sample::Missing,
            Some(v) if simple(v) => Sample::Scalar(v.clone().unbind()),
            Some(_) => Sample::Object(graph.nodes[&id].executions),
        };
        source.fields.insert(name.to_owned(), sample);
    });
}

pub(crate) fn here(state: &PyRef<'_, NativeState>) -> PyResult<Py<PyAny>> {
    let py = state.py();
    let rect = observe(state, |graph, id, reader, source| {
        graph.sync(py);
        let rect = local(&mut graph.geometry, py, id, reader);
        source.rect = Some(rect);
        rect
    });
    let Some(rect) = rect else { return Ok(py.None()); };
    static HERE: crate::GILOnceCell<Py<PyAny>> = crate::GILOnceCell::new();
    let class = HERE.get_or_try_init(py, || {
        py.import("meltygui.core.rendering.retained_gui_prototype")?.getattr("_Here").map(Bound::unbind)
    })?;
    class.call1(py, rect)
}

fn local(geometry: &mut Geometry, py: Python<'_>, id: u64, reader: u64) -> Rect {
    let (x, y) = geometry.origin(py, id);
    let (u, v) = geometry.origin(py, reader);
    let (_, _, w, h) = geometry.rect(py, id);
    (x - u, y - v, w, h)
}

type Index = HashMap<u64, HashSet<u64>>;

#[derive(Default)]
pub(super) struct Reads {
    inputs: HashMap<u64, InputsRead>,
    users: Index,
    movement: Index,
    pending: HashSet<u64>,
    pub(super) absent: Index,
}

fn unlink_reader(index: &mut Index, id: u64, reader: u64) {
    if let Some(users) = index.get_mut(&id) {
        users.remove(&reader);
        if users.is_empty() { index.remove(&id); }
    }
}

impl Reads {
    pub(super) fn changed(&mut self, id: u64) {
        if let Some(users) = self.users.get(&id) { self.pending.extend(users); }
    }

    pub(super) fn moved(&mut self, id: u64) {
        self.changed(id); // Raw placement and scroll fields can change on replay.
        if let Some(users) = self.movement.get(&id) { self.pending.extend(users); }
    }

    pub(super) fn forget(&mut self, reader: u64) {
        self.pending.remove(&reader);
        if let Some(old) = self.inputs.remove(&reader) {
            for id in old.sources.keys() { unlink_reader(&mut self.users, *id, reader); }
            for id in old.moves { unlink_reader(&mut self.movement, id, reader); }
            for key in old.absent { unlink_reader(&mut self.absent, key, reader); }
        }
    }

    // A feedback edge would wake the same two mutable readers forever.
    fn cycle(&self, reader: u64, source: u64) -> bool {
        if !self.users.contains_key(&reader) { return false; }
        let mut todo = vec![reader];
        let mut seen = HashSet::default();
        while let Some(id) = todo.pop() {
            if id == source { return true; }
            if seen.insert(id) {
                if let Some(users) = self.users.get(&id) { todo.extend(users); }
            }
        }
        false
    }

    pub(super) fn drain(&mut self, py: Python<'_>, nodes: &HashMap<u64, Node>, geometry: &mut Geometry) -> Vec<u64> {
        let mut dirty = vec![];
        for reader in self.pending.drain() {
            let Some(inputs) = self.inputs.get(&reader) else { continue; };
            if inputs.sources.iter().any(|(&id, source)| {
                let Some(node) = nodes.get(&id) else { return true; };
                if geometry.state_ref(id).as_ptr() as usize != source.identity { return true; }
                if let Some(rect) = source.rect {
                    let other = local(geometry, py, id, reader);
                    if (rect.0 - other.0).abs() > NOISE || (rect.1 - other.1).abs() > NOISE ||
                        rect.2 != other.2 || rect.3 != other.3 { return true; }
                }
                let state = geometry.state_ref(id).borrow(py);
                source.fields.iter().any(|(name, sample)| {
                    if let Sample::Object(run) = sample { return node.executions != *run; }
                    let value = state.field_value(py, name).ok().flatten();
                    match (sample, value) {
                        (Sample::Missing, None) => false,
                        (Sample::Scalar(a), Some(b)) => !equal(a.bind(py), b.bind(py)),
                        _ => true,
                    }
                })
            }) { dirty.push(reader); }
        }
        dirty
    }
}

impl RetainedGraph {
    pub(crate) fn commit_reads(&mut self, reader: u64, mut reads: InputsRead) {
        if reads.sources.is_empty() && reads.absent.is_empty() && self.reads.inputs.is_empty() { return; }
        // The same branches are common: replace just the samples and reuse
        // the reverse indexes, including the already checked cycle boundary.
        if let Some(old) = self.reads.inputs.get_mut(&reader) {
            if old.absent == reads.absent && old.sources.len() == reads.sources.len()
                && old.sources.iter().all(|(id, before)| reads.sources.get(id)
                    .is_some_and(|after| before.rect.is_some() == after.rect.is_some()))
            {
                old.sources = reads.sources;
                self.reads.pending.insert(reader);
                return;
            }
        }
        self.reads.forget(reader);
        reads.sources.retain(|&id, source| {
            if self.reads.cycle(reader, id) { return false; }
            self.reads.users.entry(id).or_default().insert(reader);
            if source.rect.is_some() && self.nodes.contains_key(&id) {
                // Either endpoint can scroll the other. Above both paths,
                // moving or scrolling the common parent cancels out.
                reads.moves.insert(reader);
                let (mut a, mut b) = (id, reader);
                while a != b {
                    if self.depth(a) < self.depth(b) { std::mem::swap(&mut a, &mut b); }
                    reads.moves.insert(a);
                    a = self.nodes[&a].parent;
                }
            }
            true
        });
        if !reads.sources.is_empty() || !reads.absent.is_empty() {
            for &key in &reads.absent { self.reads.absent.entry(key).or_default().insert(reader); }
            for &id in &reads.moves { self.reads.movement.entry(id).or_default().insert(reader); }
            self.reads.inputs.insert(reader, reads);
            // A nested call could have changed a value after it was read.
            self.reads.pending.insert(reader);
        }
    }
}
