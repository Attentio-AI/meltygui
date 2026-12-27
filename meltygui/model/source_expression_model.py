"""Replay just the scalar calculation while looking for an edit to its inputs."""
from math import isclose, isfinite, sqrt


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
        if not isinstance(power, (int, float)):
            raise TypeError('Expected a fixed exponent')
        slope = power * self.value ** (power - 1) if power else 0
        return self._combine(power, self.value ** power, slope, 0)


def _value(number):
    return number.value if isinstance(number, _Dual) else number


class Expression:
    """Pure scalar calculation over named literal Sources or other expressions.

    The function can run many times per edit. Keep drawing and I/O outside it.
    """

    def __init__(self, function, /, **inputs):
        self.function, self.inputs = function, inputs
        depths = {}
        for item in inputs.values():
            if isinstance(item, Expression):
                for ref, depth in item._depths.items():
                    depths[ref] = max(depths.get(ref, 0), depth + 1)
            else:
                depths.setdefault(item, 0)
        self._depths = depths
        self._order = sorted(depths, key=depths.get, reverse=True)

    def __call__(self, **overrides):
        return self.function(**{k: overrides[k] if k in overrides else v.value  # noqa: SIM401
                                for k, v in self.inputs.items()})

    @property
    def value(self):
        return self()

    def _run(self, values):
        return self.function(**{k: v._run(values) if isinstance(v, Expression) else values[v]
                                for k, v in self.inputs.items()})

    def evaluate(self, values):
        """Return the candidate result and derivatives by distinct source occurrence."""
        result = self._run({s: _Dual(v, {s: 1.}) for s, v in values.items()})
        return result.value, result.gradient

    @property
    def gradient(self):
        """Partial derivatives with respect to the immediate named inputs."""
        result = self.function(**{k: _Dual(v.value, {k: 1.}) for k, v in self.inputs.items()})
        return result.gradient

    def solve(self, target, optimizer):
        start = {ref: ref.value for ref in self._order}
        groups = ((s,) for s in start) if optimizer is Deepest else (tuple(start),)
        for active in groups:
            values = self._attempt(target, start.copy(), active, optimizer())
            if values is not None:
                return values
        raise ValueError(f'Could not reach {target:g} with these inputs')

    def _attempt(self, target, values, active, optimizer):
        previous, last_error = None, 0.
        limit = 96
        for iteration in range(limit + 1):
            value, gradient = self.evaluate(values)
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
            slopes = {s: gradient[s] for s in active if s in gradient}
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


def _solve_components(rows, optimizer):
    """Solve only connected outputs together. Distinct inputs keep the scalar edit policy."""
    groups = {}
    for field, target in rows:
        refs = field._order if isinstance(field, Expression) else (field,)
        if not refs:
            raise ValueError('No editable input')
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
    return values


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
