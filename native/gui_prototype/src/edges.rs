//! Retained, one-dimensional constraints. No renderer or platform dependencies.
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::rc::Rc;

type Positions = BTreeMap<u64, f64>;

type Cell = (u64, u64, f64, Option<f64>);
#[derive(Clone)]
struct Edge {
    owner: u64,
    key: String,
    value: f64,
}
#[derive(Clone)]
struct Gesture {
    token: u64,
    edge: u64,
    travel: f64,
    press: Rc<Positions>,
    start: Rc<Positions>,
    version: u64,
    walls: BTreeSet<u64>,
    paths: [Option<Rc<Positions>>; 2],
}

#[pyclass(unsendable)]
#[derive(Clone)]
pub struct EdgeGraph {
    edges: BTreeMap<u64, Edge>,
    cells: BTreeMap<u64, Vec<Cell>>,
    next: u64,
    version: u64,
    // Every mutating call, including solved positions. `version` only tracks topology.
    mutations: u64,
    gesture: Option<Gesture>,
    visits: usize,
}

impl EdgeGraph {
    fn snapshot(&self) -> BTreeMap<u64, f64> {
        self.edges.iter().map(|(&id, e)| (id, e.value)).collect()
    }
    fn restore(&mut self, values: &BTreeMap<u64, f64>) {
        for (&id, &value) in values {
            if let Some(e) = self.edges.get_mut(&id) {
                e.value = value;
            }
        }
    }
    fn feasible(&self) -> bool {
        // A positive cycle would let pressure travel forever.
        let mut distance: BTreeMap<u64, f64> = self.edges.keys().map(|&id| (id, 0.)).collect();
        for iteration in 0..self.edges.len() {
            let mut changed = false;
            for &(a, b, min, max) in self.cells.values().flatten() {
                if distance[&a] > distance[&b] - min {
                    distance.insert(a, distance[&b] - min);
                    changed = true;
                }
                if let Some(cap) = max {
                    if distance[&b] > distance[&a] + cap {
                        distance.insert(b, distance[&a] + cap);
                        changed = true;
                    }
                }
            }
            if !changed {
                return true;
            }
            if iteration + 1 == self.edges.len() {
                return false;
            }
        }
        true
    }
    // Moving right pushes across a minimum and pulls back across a maximum.
    // Moving left reverses both links. In the direction of travel the strongest
    // offset from the moving edge gives the least slack along any path.
    fn offsets(&self, edge: u64, forward: bool, walls: &BTreeSet<u64>) -> Positions {
        let mut links: BTreeMap<u64, Vec<(u64, f64)>> = BTreeMap::new();
        for &(a, b, min, max) in self.cells.values().flatten() {
            let (a, b) = if forward { (a, b) } else { (b, a) };
            links.entry(a).or_default().push((b, min));
            if let Some(cap) = max {
                links.entry(b).or_default().push((a, -cap));
            }
        }
        let mut best = BTreeMap::from([(edge, 0.)]);
        let mut queue = VecDeque::from([edge]);
        while let Some(id) = queue.pop_front() {
            let at = best[&id];
            if let Some(neighbors) = links.get(&id) {
                for &(next, offset) in neighbors {
                    let wanted = at + offset;
                    let prior = best.entry(next).or_insert(f64::NEG_INFINITY);
                    if wanted > *prior + 1e-9 {
                        *prior = wanted;
                        if !walls.contains(&next) {
                            queue.push_back(next);
                        }
                    }
                }
            }
        }
        best
    }

    fn run(&mut self, edge: u64, target: f64, walls: &BTreeSet<u64>) -> PyResult<()> {
        let old = self.position(edge)?;
        if !target.is_finite() {
            return Err(PyValueError::new_err("non-finite edge target"));
        }
        if old == target || walls.contains(&edge) {
            return Ok(());
        }
        let forward = target > old;
        let sign = if forward { 1. } else { -1. };
        let cached = self
            .gesture
            .as_ref()
            .filter(|g| g.edge == edge && g.version == self.version && g.walls == *walls);
        let paths = match cached.and_then(|g| g.paths[forward as usize].clone()) {
            Some(paths) => paths,
            None => {
                let paths = Rc::new(self.offsets(edge, forward, walls));
                if cached.is_some() {
                    self.gesture.as_mut().unwrap().paths[forward as usize] = Some(paths.clone());
                }
                paths
            }
        };
        let mut limit = sign * target;
        for &id in walls {
            let wall = self.position(id)?;
            if let Some(offset) = paths.get(&id) {
                limit = limit.min(sign * wall - offset);
            }
        }
        // A surface can already be smaller than the content it clips.
        limit = limit.max(sign * old);
        self.visits += paths.len();
        for (&id, &offset) in paths.iter() {
            if !walls.contains(&id) {
                let value = &mut self.edges.get_mut(&id).unwrap().value;
                if sign * *value < limit + offset {
                    *value = sign * (limit + offset);
                }
            }
        }
        Ok(())
    }

    fn delta(&self, before: &Positions) -> Vec<(u64, f64)> {
        self.edges
            .iter()
            .filter_map(|(&id, e)| (before.get(&id) != Some(&e.value)).then_some((id, e.value)))
            .collect()
    }
}

#[pymethods]
impl EdgeGraph {
    #[new]
    fn new() -> Self {
        Self {
            edges: BTreeMap::new(),
            cells: BTreeMap::new(),
            next: 0,
            version: 0,
            mutations: 0,
            gesture: None,
            visits: 0,
        }
    }

    fn fork(&self) -> Self {
        self.clone()
    }
    /// Changes whenever a fork taken earlier could differ from this graph.
    #[getter]
    fn mutations(&self) -> u64 {
        self.mutations
    }
    fn edge(&mut self, owner: u64, key: String, initial: f64) -> PyResult<u64> {
        if !initial.is_finite() {
            return Err(PyValueError::new_err("non-finite initial edge"));
        }
        if let Some((&id, _)) = self
            .edges
            .iter()
            .find(|(_, e)| e.owner == owner && e.key == key)
        {
            return Ok(id);
        }
        self.next += 1;
        self.version += 1;
        self.mutations += 1;
        self.edges.insert(
            self.next,
            Edge {
                owner,
                key,
                value: initial,
            },
        );
        Ok(self.next)
    }
    fn position(&self, id: u64) -> PyResult<f64> {
        self.edges
            .get(&id)
            .map(|e| e.value)
            .ok_or_else(|| PyValueError::new_err(format!("retired or unknown edge {id}")))
    }
    fn values(&self) -> BTreeMap<u64, f64> {
        self.snapshot()
    }
    fn owner_edges(&self, owner: u64) -> Vec<u64> {
        self.edges
            .iter()
            .filter_map(|(&id, e)| (e.owner == owner).then_some(id))
            .collect()
    }
    #[pyo3(signature=(values, *, carry=false))]
    fn set_positions(&mut self, values: Positions, carry: bool) -> PyResult<Vec<(u64, f64)>> {
        for (&id, &value) in &values {
            self.position(id)?;
            if !value.is_finite() {
                return Err(PyValueError::new_err("non-finite edge"));
            }
        }
        let before = self.snapshot();
        self.mutations += 1;
        // A caller carrying a fixed view changes the coordinate system of its
        // dividers. Keep their press positions local to that view.
        if carry {
            if let Some(g) = self
                .gesture
                .as_mut()
                .filter(|g| !values.contains_key(&g.edge))
            {
                let press = Rc::make_mut(&mut g.press);
                for (&id, &at) in &values {
                    if let Some(origin) = press.get_mut(&id) {
                        *origin += at - before[&id];
                    }
                }
                g.version = 0;
            }
        }
        self.restore(&values);
        Ok(self.delta(&before))
    }
    fn replace_cells(&mut self, owner: u64, cells: Vec<Cell>) -> PyResult<bool> {
        for &(a, b, min, max) in &cells {
            self.position(a)?;
            self.position(b)?;
            if a == b
                || !min.is_finite()
                || min < 0.
                || max.is_some_and(|v| !v.is_finite() || v < min)
            {
                return Err(PyValueError::new_err(
                    "invalid cell: distinct edges and finite 0 <= minimum <= maximum required",
                ));
            }
        }
        if self.cells.get(&owner) == Some(&cells) {
            return Ok(false);
        }
        self.mutations += 1;
        let old = self.cells.insert(owner, cells);
        if !self.feasible() {
            match old {
                Some(v) => {
                    self.cells.insert(owner, v);
                }
                None => {
                    self.cells.remove(&owner);
                }
            }
            return Err(PyValueError::new_err(
                "cyclic or contradictory span constraints",
            ));
        }
        self.version += 1;
        Ok(true)
    }
    fn remove(&mut self, owner: u64) -> Vec<u64> {
        let removed: BTreeSet<u64> = self
            .edges
            .iter()
            .filter_map(|(&id, e)| (e.owner == owner).then_some(id))
            .collect();
        if self.cells.remove(&owner).is_none() && removed.is_empty() {
            return Vec::new();
        }
        self.mutations += 1;
        // Registrations borrowing deleted edges retire with those edges.
        let dependents: Vec<u64> = self
            .cells
            .iter()
            .filter_map(|(&id, c)| {
                c.iter()
                    .any(|(a, b, _, _)| removed.contains(a) || removed.contains(b))
                    .then_some(id)
            })
            .collect();
        for id in &dependents {
            self.cells.remove(id);
        }
        for id in removed {
            self.edges.remove(&id);
        }
        self.version += 1;
        if self
            .gesture
            .as_ref()
            .is_some_and(|g| !self.edges.contains_key(&g.edge))
        {
            self.gesture = None;
        }
        dependents
    }
    #[pyo3(signature=(edge, target, walls=Vec::new()))]
    fn solve(&mut self, edge: u64, target: f64, walls: Vec<u64>) -> PyResult<Vec<(u64, f64)>> {
        let before = self.snapshot();
        self.visits = 0;
        self.mutations += 1;
        if let Err(e) = self.run(edge, target, &walls.into_iter().collect()) {
            self.restore(&before);
            return Err(e);
        }
        Ok(self.delta(&before))
    }
    #[pyo3(signature=(token, edge, displacement, walls=Vec::new(), opposite=None, *, incremental=false))]
    fn drag(
        &mut self,
        token: u64,
        edge: u64,
        displacement: f64,
        walls: Vec<u64>,
        opposite: Option<u64>,
        incremental: bool,
    ) -> PyResult<Vec<(u64, f64)>> {
        if !displacement.is_finite() {
            return Err(PyValueError::new_err("non-finite displacement"));
        }
        self.position(edge)?;
        if let Some(other) = opposite {
            self.position(other)?;
        }
        self.mutations += 1;
        let walls: BTreeSet<u64> = walls.into_iter().collect();
        for &wall in &walls {
            self.position(wall)?;
        }
        let before = self.snapshot();
        let mut gesture = match self.gesture.take() {
            Some(g) if g.token == token && g.edge == edge => g,
            _ => {
                let press = Rc::new(before.clone());
                Gesture {
                    token,
                    edge,
                    travel: 0.,
                    press: press.clone(),
                    start: press,
                    version: self.version,
                    walls: walls.clone(),
                    paths: [None, None],
                }
            }
        };
        if gesture.version != self.version || gesture.walls != walls {
            // Keep the press positions of surviving edges. A new minimum or
            // anchor can make those positions impossible. In that case walk
            // the live layout back towards them with the new constraints.
            let mut start = before.clone();
            for (&id, at) in &mut start {
                if !walls.contains(&id) {
                    if let Some(original) = gesture.press.get(&id) {
                        *at = *original;
                    }
                }
            }
            self.restore(&start);
            if !self._satisfied() {
                self.restore(&before);
                for (&id, &at) in &start {
                    if id != edge && self.position(id)? != at {
                        self.run(id, at, &walls)?;
                    }
                }
                self.run(edge, start[&edge], &walls)?;
                start = self.snapshot();
            }
            gesture.start = Rc::new(start);
            gesture.version = self.version;
            gesture.walls = walls.clone();
            gesture.paths = [None, None];
        }
        let displacement = if incremental {
            gesture.travel + displacement
        } else {
            displacement
        };
        let target = gesture.press[&edge] + displacement;
        let start = gesture.start.clone();
        gesture.travel = displacement;
        self.gesture = Some(gesture);
        self.restore(&start);
        for &wall in &walls {
            self.edges.get_mut(&wall).unwrap().value = before[&wall];
        }
        self.visits = 0;
        let result = (|| {
            self.run(edge, target, &walls)?;
            if let Some(other) = opposite {
                let residual = target - self.position(edge)?;
                // Only expansion of the active cell can flip at a wall.
                if (start[&edge] - start[&other]) * displacement > 0. && residual.abs() > 1e-8 {
                    let mut held = walls.clone();
                    held.insert(edge);
                    self.run(other, self.position(other)? - residual, &held)?;
                }
            }
            Ok(())
        })();
        if let Err(e) = result {
            self.restore(&before);
            return Err(e);
        }
        Ok(self.delta(&before))
    }
    fn end_drag(&mut self) {
        if self.gesture.is_some() {
            self.mutations += 1;
        }
        self.gesture = None;
    }
    /// If all shared constraints hold, no divider needs projecting back into range.
    fn _satisfied(&self) -> bool {
        self.cells.values().flatten().all(|&(a, b, min, max)| {
            let span = self.edges[&b].value - self.edges[&a].value;
            span >= min && max.map_or(true, |limit| span <= limit)
        })
    }
    #[pyo3(signature=(near, far, maximum=false))]
    fn span(&self, near: u64, far: u64, maximum: bool) -> Option<f64> {
        if maximum {
            self.offsets(far, true, &BTreeSet::new())
                .get(&near)
                .map(|at| -at)
        } else {
            self.offsets(near, true, &BTreeSet::new())
                .get(&far)
                .copied()
        }
    }
    fn stats(&self) -> (usize, usize, u64, usize) {
        (
            self.edges.len(),
            self.cells.values().map(Vec::len).sum(),
            self.version,
            self.visits,
        )
    }
}
