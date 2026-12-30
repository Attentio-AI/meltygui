"""Replay just the scalar calculation while looking for an edit to its inputs."""
from math import isclose, isfinite, log, sqrt


class _Observed:
    """An observed input has a local partial derivative but stays fixed during an edit."""

    def __init__(self, value):
        self.value = value


class _Dual:
    """Small arithmetic stand-in for the future differentiation trace."""

    def __init__(self, value, gradient):
        self.value, self.gradient = value, gradient

    def _combine(self, other, value, left, right):
        gradient = {key: left * g for key, g in self.gradient.items()}
        if isinstance(other, _Dual):
            for key, g in other.gradient.items():
                gradient[key] = gradient.get(key, 0) + right * g
        return _Dual(value, gradient)

    def __add__(self, other):
        return self._combine(other, self.value + _value(other), 1, 1)

    __radd__ = __add__

    def __neg__(self):
        return self * -1

    def __sub__(self, other):
        return self + -other

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        return self._combine(other, self.value * _value(other), _value(other), self.value)

    __rmul__ = __mul__

    def __truediv__(self, other):
        return self * (other ** -1)

    def __rtruediv__(self, other):
        return other * (self ** -1)

    def __pow__(self, power):
        x, p = self.value, _value(power)
        value = x ** p
        if x == 0 and 0 < p < 1:
            slope = float('nan')
        else:
            slope = p * x ** (p - 1) if p else 0
        exponent = 0.
        if isinstance(power, _Dual):
            if x > 0:
                exponent = value * log(x)
            elif x < 0 or p <= 0:
                exponent = float('nan')
        return self._combine(power, value, slope, exponent)

    def __rpow__(self, base):
        return _Dual(base, {}) ** self


def _value(number):
    return number.value if isinstance(number, _Dual) else number


def _extreme(function, *values):
    chosen = function(values, key=_value)
    if not any(isinstance(v, _Dual) for v in values):
        return chosen
    gradient = {k: 0. for v in values if isinstance(v, _Dual) for k in v.gradient}
    if isinstance(chosen, _Dual):
        gradient.update(chosen.gradient)
    return _Dual(_value(chosen), gradient)


class Expression:
    """Pure scalar calculation over named bindings, observations or other expressions.

    The function can run many times per edit. Keep drawing and I/O outside it.
    """

    def __init__(self, function, /, **inputs):
        self.function, self.inputs = function, inputs
        depths = {}
        for item in inputs.values():
            if isinstance(item, Expression):
                for key, (ref, depth) in item._depths.items():
                    if key not in depths or depths[key][1] <= depth:
                        depths[key] = ref, depth + 1
            elif not isinstance(item, _Observed):
                depths.setdefault(id(item), (item, 0))
        # Read every occurrence before the trial dictionary combines aliases.
        self._depths = depths
        self._order = [ref for ref, _ in sorted(depths.values(), key=lambda pair: -pair[1])]

    def __call__(self, **overrides):
        return self.function(**{k: overrides[k] if k in overrides else v.value  # noqa: SIM401
                                for k, v in self.inputs.items()})

    @property
    def value(self):
        return self()

    def _run(self, values):
        return self.function(**{k: v._run(values) if isinstance(v, Expression) else
                                v.value if isinstance(v, _Observed) else values[v]
                                for k, v in self.inputs.items()})

    def evaluate(self, values):
        """Return the candidate result and derivatives by distinct input binding."""
        result = self._run({s: _Dual(v, {s: 1.}) for s, v in values.items()})
        return (_value(result), result.gradient if isinstance(result, _Dual) else {})

    @property
    def gradient(self):
        """Partial derivatives with respect to the immediate named inputs."""
        result = self.function(**{k: _Dual(v.value, {k: 1.}) for k, v in self.inputs.items()})
        return result.gradient

    def solve(self, target, optimizer, *, pins=()):
        start = {ref: ref.value for ref in self._order}
        groups = [(s,) for s in start] if optimizer is Deepest else []
        if len(start) > 1 or not groups:
            # Across a clamp the active input can switch mid-edit.
            groups.append(tuple(start))
        for active in groups:
            try:
                values = self._attempt(target, start.copy(), active, optimizer())
            except (ArithmeticError, ValueError):
                continue
            if values is not None:
                return _pin([(self, target)], pins, values) if pins else values
        raise ValueError(f'Could not reach {target:g} with these inputs')

    def _attempt(self, target, values, active, optimizer):
        previous, last_error = None, 0.
        limit = 96
        for iteration in range(limit + 1):
            value, gradient = self.evaluate(values)
            if isinstance(value, complex):
                return None
            error = value - target
            if not isfinite(error):
                return None
            if isclose(value, target, rel_tol=1e-11, abs_tol=1e-11):
                return values
            if previous is not None and error * last_error < 0:
                # The last step crossed the target. Refine on that segment.
                return self._crossing(target, previous, values, last_error)
            if iteration == limit:
                return None
            previous, last_error = values.copy(), error
            slopes = {s: gradient[s] for s in active if s in gradient and isfinite(gradient[s])}
            if not any(slopes.values()) and not iteration:
                # Try a nearby point when starting at a stationary point such as x² at zero.
                for ref in slopes:
                    values[ref] += 1.
            else:
                optimizer.step(values, error, slopes)
            if previous == values:
                return None
            if any(previous[s] * values[s] < 0 for s in active):
                # A step can cross a minimum without crossing the requested value.
                zero = {s: 0. if v * previous[s] < 0 else v for s, v in values.items()}
                if self._run(zero) == target:
                    return zero

    def _crossing(self, target, left, right, error):
        for _ in range(52):
            middle = {s: (left[s] + right[s]) * .5 for s in left}
            value = self._run(middle)
            if isclose(value, target, rel_tol=1e-11, abs_tol=1e-11):
                return middle
            if (value - target) * error > 0:
                left = middle
            else:
                right = middle
        return None


def _solve_components(rows, optimizer, *, pins=()):
    """Solve only connected outputs together. Distinct inputs keep the scalar edit policy."""
    groups = {}
    for field, target in rows:
        if isinstance(field, _Observed):
            continue
        refs = field._order if isinstance(field, Expression) else (field,)
        if not refs:
            continue
        group = []
        for ref in refs:
            old = groups.get(ref)
            if old is not None and old is not group:
                if not group:
                    group = old
                else:
                    for inputs, _, _ in old:
                        for item in inputs:
                            groups[item] = group
                    group.extend(old)
        group.append((refs, field, target))
        for ref in refs:
            groups[ref] = group

    values = {}
    for group in groups.values():
        if not group:
            continue
        if any((old := field.value) != target or type(old) is not type(target) for _, field, target in group):
            _, field, target = group[0]
            if all(other is field for _, other, _ in group):
                if any(t != target for _, _, t in group):
                    target = sum(t for _, _, t in group) / len(group)
                if isinstance(field, Expression):
                    try:
                        values.update(field.solve(target, optimizer))
                    except (ArithmeticError, ValueError):
                        values.update(_fit(group))
                else:
                    values[field] = target
            else:
                values.update(_fit(group))
        group.clear()
    return _pin(rows, pins, values) if pins and values else values


def _pin(rows, pins, solution):
    """Reduce movement of other results without giving up the requested result.

    Start at the ordinary fit, including its best effort for an unreachable target.
    Project a pin step onto the remaining free directions, then correct
    for curvature in the selected results before accepting the step.
    """
    import numpy as np

    def inputs(field):
        return field._order if isinstance(field, Expression) else (field,)

    selected = [field for field, _ in rows if not isinstance(field, _Observed)]
    variables = dict.fromkeys(ref for field in selected for ref in inputs(field))
    held = [(field, target) for field, target in pins
            if any(ref in variables for ref in inputs(field))]
    # Callers freeze out-of-scope inputs when constructing the pin expressions.
    for field, _ in held:
        variables.update(dict.fromkeys(inputs(field)))
    if not held or len(variables) < 2:
        return solution
    refs = tuple(variables)
    baseline = np.array([solution.get(ref, ref.value) for ref in refs], dtype=float)
    others, targets = zip(*held, strict=True)

    def evaluate(fields, point, gradient=False):
        values = dict(zip(refs, point.tolist(), strict=True))
        if not gradient:
            return np.array([f._run(values) if isinstance(f, Expression) else values[f] for f in fields])
        slopes = [f.evaluate(values)[1] if isinstance(f, Expression) else {f: 1.} for f in fields]
        return np.array([[row.get(ref, 0.) for ref in refs] for row in slopes])

    def correct(point):
        for _ in range(8):
            error = evaluate(selected, point) - goal
            if np.max(np.abs(error)) <= tolerance:
                return point
            jac = evaluate(selected, point, True)
            point = point - np.linalg.lstsq(jac, error, rcond=1e-10)[0]
        return None

    point = baseline
    try:
        goal = evaluate(selected, point)
        tolerance = 1e-10 * max(1., np.max(np.abs(goal)))
        error = evaluate(others, point) - targets
        for _ in range(16):
            if error @ error <= 1e-20:
                break
            jac = evaluate(selected, point, True)
            _, singular, basis = np.linalg.svd(jac, full_matrices=True)
            free = basis[np.count_nonzero(singular > singular[0] * 1e-10):].T
            if not free.size:
                break
            other = evaluate(others, point, True)
            projected = other @ free
            # A dependent pin can leave roundoff in an otherwise zero projection.
            if np.linalg.norm(projected) <= np.linalg.norm(other) * 1e-10:
                break
            step = free @ np.linalg.lstsq(projected, error, rcond=1e-10)[0]
            for i in range(10):
                try:
                    trial = correct(point - step * (0.5 ** i))
                    if trial is None or not np.isfinite(trial).all():
                        continue
                    residual = evaluate(others, trial) - targets
                except (ArithmeticError, ValueError):
                    continue
                if residual @ residual < error @ error:
                    point, error = trial, residual
                    break
            else:
                break
    except (ArithmeticError, ValueError, np.linalg.LinAlgError):
        pass  # A pin with an undefined slope cannot invalidate the primary fit.
    if point is baseline:
        return solution
    return dict(zip(refs, point.tolist(), strict=True))


def _fit(group):
    """Backtrack least-squares steps in input space. Only the best candidate is written."""
    import numpy as np

    values = {ref: ref.value for refs, _, _ in group for ref in refs}

    def residual(trial):
        return [(field._run(trial) if isinstance(field, Expression) else trial[field]) - target
                for _, field, target in group]

    errors = residual(values)
    loss = sum(e * e for e in errors)
    for _ in range(32):
        if loss <= 1e-22:
            break
        slopes = [field.evaluate(values)[1] if isinstance(field, Expression) else {field: 1.}
                  for _, field, _ in group]
        matrix = [[row.get(ref, 0.) for ref in values] for row in slopes]
        if not np.isfinite(matrix).all():
            break
        step = np.linalg.lstsq(matrix, errors, rcond=None)[0]
        if not any(step):
            # At a stationary point, try leaving the flat tangent.
            step.fill(1.)
        best = loss
        for attempt in range(12):
            scale = 0.5 ** attempt
            trial = {k: v - float(delta) * scale if delta else v
                     for (k, v), delta in zip(values.items(), step)}
            candidates = [trial]
            if attempt == 0 and any(v * trial[k] < 0 for k, v in values.items()):
                candidates.append({k: 0. if v * trial[k] < 0 else trial[k] for k, v in values.items()})
            for point in candidates:
                try:
                    candidate = residual(point)
                    score = sum(e * e for e in candidate)
                except ArithmeticError:
                    continue
                if isinstance(score, (int, float)) and score < best:
                    best, chosen, errors = score, point, candidate
            if best < loss:
                break
        if best >= loss:
            break
        values, loss = chosen, best
    # A fit can make an earlier move redundant, e.g. changing the exponent at radius zero.
    if len(values) > 1:
        for ref in reversed(values):
            if values[ref] == ref.value:
                continue
            trial = {**values, ref: ref.value}
            try:
                if residual(trial) == errors:
                    values = trial
            except ArithmeticError:
                continue
    return values


class Deepest:
    """Take a Newton step on the first responsive input, deepest first."""

    def step(self, values, error, gradient):
        for ref, slope in gradient.items():
            if slope:
                values[ref] -= error / slope
                return


class Adam:
    """Adjust all participating inputs, with steps relative to their starting scales."""

    def __init__(self):
        self.moments = {}
        self.t = 0

    def step(self, values, error, gradient):
        self.t += 1
        rate = .1 * sqrt(1 - .999 ** self.t) / (1 - .9 ** self.t)
        for ref, slope in gradient.items():
            g = error * slope
            m, v, scale = self.moments.get(ref, (0., 0., max(1., abs(values[ref]))))
            m, v = .9 * m + .1 * g, .999 * v + .001 * g * g
            self.moments[ref] = m, v, scale
            values[ref] -= rate * scale * m / (sqrt(v) + 1e-8)
