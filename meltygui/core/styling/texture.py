"""Textures as a style value: a colour with as many coordinates as its scope binds generators.
Trial F13 of docs/GUI_STYLING_TRIALS.md (bounded coverage), private to its worktree.

    from meltygui import style, METAL, GLASS, SOURCE_CODE, DISK, MEMORY

    with style(textures=(METAL, GLASS, SOURCE_CODE, DISK, MEMORY),
               texture=lambda parent, delta: parent + delta + (0, 0, 0.4, 0, 0)):
        draw_any(camera)

- `textures` binds an ordered basis for its scope: generators (`Texture`), each once. A coordinate
  is the amount of the generator at its place. A scope that binds another basis keeps the
  coordinates of the generators both name (`REBASE`: 'map'), never by place.
- `texture` gives each level under it (an opaque fill, a view's tint: as `background`) a vector, a
  `Mix`: a tuple of offsets, a rule, or a list of them, one per nested level, the last one held.
  A rule is asked with `parent`, the vector of the level it is drawn on in this layer, and `delta`,
  the level's vector as it enters this layer less its parent's: `parent + delta` keeps what the
  styles around it made. An offset is added to the entering vector, with no compounding.
- A `texture` further in is a later layer: it is asked with what the ones around it answered, and
  the last answer is drawn. A view under none is drawn as written.
- Arithmetic is coordinate by coordinate, with a number, a tuple of as many or another `Mix`, on
  either side; a `Mix` unpacks and indexes as a tuple. The vector is kept signed and whole
  between levels and layers. Only the shader bounds it (`covered`): negative amounts draw nothing,
  the fill keeps the coverage the amounts leave, and a total past one is scaled to one.

Where things are, and how to change them:
- The five generators are `METAL` ... `MEMORY` below, each the body of `vec3 (vec2 p, vec3 base)`
  in linear light; `SEED` and `SCALE` are theirs alone. Another one is `Texture(name, body)`.
- The shading rule is `shade` (GLSL) and `covered` (the same in Python, for tests and readouts).
- A vector travels to the shader in `CHUNKS` vec4 uniforms of an ordinary effect (effect.py).
  Each holds the level's state number and three coordinates: the binding asks a value's rule with
  that value on the level around it, and the number finds the whole state here (`Chain.step`),
  so a rule sees every coordinate of every layer while the binding sees four floats.
- A view finds the level it sits on in its parent's rows (`fills`, `holding`; relative_style.py:
  `Levels.reground`), since the binding chains a value only inside one view.
- relative_style.py: `style(textures=, texture=)`, the rows (`over`, `called`), the chain of a view
  (`Levels.textured`) and of a block (`Levels.tell_run`, `Levels.painted`).

Limits, as measured in the trial (melty-wave1-results/F13/README.md):
- `MOST` coordinates (9; `CHUNKS` up to 8 gives 24: a look row holds 32 floats).
- A view that has run in the frame its parent's fill changed is drawn on the new state one frame
  later (`Levels.reground`, as `settle` seats a colour), and finding it is a scan of the parent's
  fills for each view inside.
- A rule that reads a value outside it is found at the next push of its style (`recheck`), and
  every view then runs once (`renew`).
- An effect after the vector that has a rule of its own is asked in every frame, the vector with it.
"""
import operator
import struct
import sys
import weakref

from meltygui.core.styling import effect as effects

# Lever: where every generator's hash starts.
SEED = 42
# Lever: pixels per pattern unit, for all five.
SCALE = 1.0
# Lever: the vec4 uniforms a vector travels in, three coordinates each (the binding holds 8 of them).
CHUNKS = 3
MOST = CHUNKS * 3
# Lever: a vector entering a scope that binds another basis. 'map' keeps the coordinates of the
# generators both bases name; 'reset' starts the scope at zero. Change it with `rebase`.
REBASE = ['map']
# Lever: when the amounts are scaled to a total of one. 'past one' is the trial's rule. 'always' is
# the rejected one, every nonzero vector at full strength, kept to show what it loses: set it
# before the first style is drawn (the programs hold it).
FIT = ['past one']
# The largest state number a float uniform holds exactly.
LAST = (1 << 24) - 1
# relative_style.h of the binding: LookRow (program, flags, count, index, rect, radii, reach, values).
ROW = struct.Struct('4I9f32f')
UNDER = 1


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


class Mix(tuple):
    """Texture coordinates, one per generator of the basis in force: the `parent` and `delta` of a
    `texture` rule. A tuple whose arithmetic is coordinate by coordinate, with a number, a tuple
    of as many, or another one, on either side: `parent + delta + (0, 0, 0.4, 0, 0)`."""
    __slots__ = ()

    def _each(self, other, how):
        if number(other):
            return Mix([how(one, other) for one in self])
        if isinstance(other, (tuple, list)):
            if len(other) != len(self):
                raise TypeError(f'{len(self)} texture coordinates take a number or {len(self)} of them: got {len(other)}')
            return Mix([how(one, two) for one, two in zip(self, other)])
        return NotImplemented

    def __add__(self, other): return self._each(other, operator.add)
    __radd__ = __add__
    def __sub__(self, other): return self._each(other, operator.sub)
    def __rsub__(self, other): return self._each(other, lambda one, two: two - one)
    def __mul__(self, other): return self._each(other, operator.mul)
    __rmul__ = __mul__
    def __truediv__(self, other): return self._each(other, operator.truediv)
    def __rtruediv__(self, other): return self._each(other, lambda one, two: two / one)
    def __neg__(self): return Mix([-one for one in self])
    def __pos__(self): return self
    def __abs__(self): return Mix([abs(one) for one in self])

    def clip(self, low=None, high=None):
        """Each coordinate no lower than `low` and no higher than `high`: a number or None."""
        made = self if low is None else [max(one, low) for one in self]
        return Mix(made if high is None else [min(one, high) for one in made])


class Texture:
    """A procedural generator, one coordinate of a basis: `body` is the body of
    `vec3 (vec2 p, vec3 base)` and sets `tx`, the opaque linear colour at `p` (pixels from the
    shape's top left) over the fill `base`. It reads what an effect reads (`size`, `shape`,
    `normal`) and `tx_hash(vec2)`, `tx_noise(vec2)`, `TX_SCALE`."""
    __slots__ = ('name', 'body', 'serial', '__weakref__')

    def __init__(self, name, body):
        if not isinstance(name, str) or not name.isidentifier():
            raise TypeError(f'Texture takes a name, not {name!r}')
        if not isinstance(body, str) or not body.strip() or '\0' in body:
            raise TypeError(f'Texture {name} is missing its generator: the body of vec3 (vec2 p, vec3 base)')
        effects.SERIAL[0] += 1
        self.name, self.body, self.serial = name, body, effects.SERIAL[0]

    def __repr__(self):
        return self.name


# What every generator reads, as macros: a body is also valid inside another function (the stock
# comparison in examples/texture_f13.py writes them in line). An integer hash: the same bits on every driver.
COMMON = f'''
#define TX_A(q) (uint(int(floor((q).x)) + 32768) * 374761393u + uint(int(floor((q).y)) + 32768) * 668265263u + {SEED}u * 2246822519u)
#define TX_B(q) ((TX_A(q) ^ (TX_A(q) >> 13)) * 1274126177u)
#define tx_hash(q) (float(TX_B(q) ^ (TX_B(q) >> 16)) / 4294967295.0)
#define TX_S(t) ((t) * (t) * (3.0 - 2.0 * (t)))
#define tx_noise(q) mix(mix(tx_hash(q), tx_hash((q) + vec2(1.0, 0.0)), TX_S(fract((q).x))), mix(tx_hash((q) + vec2(0.0, 1.0)), tx_hash((q) + vec2(1.0, 1.0)), TX_S(fract((q).x))), TX_S(fract((q).y)))
#define TX_SCALE {SCALE}
'''
# Fine directional grain and a broad highlight.
METAL = Texture('METAL', '''
    vec2 q = p / TX_SCALE;
    float grain = 0.6 * tx_noise(vec2(q.x * 0.07, q.y * 1.9)) + 0.4 * tx_noise(vec2(q.x * 0.29, q.y * 3.3));
    float band = (p.y / max(size.y, 1.0) - 0.3) / 0.3;
    vec3 steel = mix(base, vec3(0.15, 0.16, 0.18), 0.8);
    tx = steel * (0.6 + 0.5 * grain) + vec3(0.10, 0.105, 0.11) * exp(-band * band);
''')
# Soft translucent colour and a narrow analytic rim.
GLASS = Texture('GLASS', '''
    float d = shape(p);
    float rim = exp(-(d + 1.5) * (d + 1.5) / 0.8);
    float lit = 0.5 + 0.5 * dot(normal(p), vec2(-0.6, -0.8));
    vec3 body = mix(base, vec3(0.10, 0.20, 0.26), 0.6) + vec3(0.03, 0.04, 0.05) * (1.0 - p.y / max(size.y, 1.0));
    tx = body + vec3(0.45, 0.55, 0.60) * rim * (0.35 + 0.65 * lit);
''')
# Rows of short and long aligned strokes with changing indent.
SOURCE_CODE = Texture('SOURCE_CODE', '''
    vec2 q = p / TX_SCALE;
    float row = floor(q.y / 7.0), y = fract(q.y / 7.0);
    float indent = 6.0 + 12.0 * floor(tx_hash(vec2(floor(row / 3.0), 3.0)) * 4.0);
    float x = q.x - indent;
    float token = floor(x / 26.0), within = x - token * 26.0;
    float reach = mix(6.0, 22.0, tx_hash(vec2(token, row)));
    float line = mix(40.0, 190.0, tx_hash(vec2(row, 7.0)));
    float on = step(0.0, x) * step(within, reach) * step(x, line) * step(0.28, y) * step(y, 0.64);
    on *= step(0.14, tx_hash(vec2(row, 11.0)));
    vec3 page = mix(base, vec3(0.010, 0.013, 0.018), 0.8);
    vec3 ink = mix(vec3(0.20, 0.42, 0.26), vec3(0.45, 0.38, 0.18), step(0.7, tx_hash(vec2(token, row + 31.0))));
    tx = mix(page, ink, on);
''')
# Concentric tracks and occasional sectors.
DISK = Texture('DISK', '''
    vec2 c = (p - size * 0.5) / TX_SCALE;
    float r = length(c), turn = atan(c.y, c.x) / 6.2831853 + 0.5;
    float track = floor(r / 5.0);
    float groove = smoothstep(0.32, 0.5, abs(fract(r / 5.0) - 0.5));
    float sectors = 6.0 + floor(tx_hash(vec2(track, 5.0)) * 10.0);
    float lit = step(0.84, tx_hash(vec2(track, floor(turn * sectors))));
    vec3 platter = mix(base, vec3(0.07, 0.05, 0.10), 0.8);
    tx = platter * (1.0 - 0.5 * groove) + vec3(0.30, 0.16, 0.42) * lit * (1.0 - groove);
''')
# Banks of fine rectangular cells with sparse activity.
MEMORY = Texture('MEMORY', '''
    vec2 q = p / TX_SCALE / vec2(6.0, 4.0);
    vec2 cell = floor(q), f = fract(q);
    vec2 place = cell - floor(cell / vec2(8.0, 4.0)) * vec2(8.0, 4.0);
    float bank = step(place.x, 6.5) * step(place.y, 2.5);
    float body = step(0.16, f.x) * step(f.x, 0.84) * step(0.22, f.y) * step(f.y, 0.78);
    float active = step(0.93, tx_hash(cell));
    vec3 board = mix(base, vec3(0.012, 0.025, 0.022), 0.8);
    tx = mix(board, mix(vec3(0.03, 0.09, 0.075), vec3(0.20, 0.70, 0.48), active), body * bank);
''')

BASES = {}                                  # a basis as written -> the one tuple kept for it
LAYERS = weakref.WeakValueDictionary()      # (stops, basis) -> Layer
CHAINS = weakref.WeakValueDictionary()      # (basis, layers) -> Chain
STATES = weakref.WeakValueDictionary()      # (basis, held) -> State
NUMBERED = weakref.WeakValueDictionary()    # state number -> State, as a row's first value names it
ASKERS = weakref.WeakValueDictionary()      # Chain -> the rules the binding asks for it (`Askers`)
PAINTED = weakref.WeakValueDictionary()     # (chain, ground number, effects around it) -> Look
RULES = weakref.WeakSet()                   # every rule the binding asks: their kept answers go in `renew`
ANSWERS = weakref.WeakKeyDictionary()       # a `texture` rule -> {(parent, delta): its answer} (`recheck`)
CHECKED = weakref.WeakKeyDictionary()       # a `texture` rule -> the frame `recheck` last asked it in
FAMILIES = weakref.WeakKeyDictionary()      # the effects after a vector (a Look, or ALONE) -> the number such looks tell the binding
ALONE = effects.Look(())                    # no effect after it
PROGRAMS = set()                            # the programs whose first values are a vector (`fills`)
SERIAL = [0]


def covered(mix):
    """Bounded coverage, what `shade` draws of a vector: (the amount of each generator, the
    coverage left to the fill). Negative amounts draw nothing; a total past one is scaled to one,
    so only the proportions are left of it."""
    positive = [max(float(one), 0.0) for one in mix]
    total = sum(positive)
    if FIT[0] == 'always' and total > 0.0:
        return Mix([one / total for one in positive]), 0.0
    fit = 1.0 / max(total, 1.0)
    return Mix([one * fit for one in positive]), max(1.0 - total, 0.0)


def shade(basis):
    """The body of the effect that draws a level's vector over `basis`: `covered`, in GLSL. `t0`,
    `t1`, ... are the chunks; `.x` is the state number, which no pixel reads."""
    count = len(basis)
    amounts = ', '.join(f't{at // 3}.{"yzw"[at % 3]}' for at in range(count))
    lines = [f'float w[{count}] = float[{count}]({amounts});',
             'float total = 0.0;',
             f'for (int i = 0; i < {count}; ++i) {{ w[i] = max(w[i], 0.0); total += w[i]; }}',
             'float fit = 1.0 / max(total, 1.0);',
             'vec3 mixed = color.rgb * max(1.0 - total, 0.0);']
    if FIT[0] == 'always':
        lines[3:] = ['float fit = total > 0.0 ? 1.0 / total : 0.0;', 'vec3 mixed = total > 0.0 ? vec3(0.0) : color.rgb;']
    lines += [f'if (w[{at}] > 0.0) mixed += w[{at}] * fit * tx{one.serial}(p, color.rgb);' for at, one in enumerate(basis)]
    return '\n    '.join(['', *lines, 'return vec4(mixed, color.a);'])


def head(basis):
    return COMMON + ''.join(f'vec3 tx{one.serial}(vec2 p, vec3 base) {{ vec3 tx = base;{one.body}\n    return tx; }}\n' for one in basis)


def bound(value):
    """`style(textures=...)` as written: a tuple of generators, each once. () binds none."""
    if not isinstance(value, (tuple, list)):
        raise TypeError(f'style(textures=...) takes a tuple of generators (METAL, GLASS, ...), not {value!r}')
    for at, one in enumerate(value):
        if one.__class__ is not Texture:
            raise TypeError(f'style(textures=...): entry {at} is {one!r}, which is no generator (a Texture, as METAL)')
        if one in value[:at]:
            raise TypeError(f'style(textures=...) names {one.name} twice: a generator is one coordinate')
    if len(value) > MOST:
        raise TypeError(f'style(textures=...) binds {MOST} generators at most: got {len(value)}')
    value = tuple(value)
    return BASES.setdefault(value, value)


def offset(value):
    if isinstance(value, tuple) and all(number(one) for one in value):
        return Mix([float(one) for one in value])
    raise TypeError('style(texture=...) takes a tuple of coordinates, one per generator of `textures`, '
                    f'a rule, or a list of these, not {value!r}')


def written(value):
    """`style(texture=...)` as written: its stops, each a `Mix` of offsets or a rule of `parent`
    and `delta` (relative_style.py: `channels`)."""
    from meltygui.core.styling import relative_style
    stops = value if isinstance(value, list) else [value]
    if not stops:
        raise TypeError('texture needs at least one stop')
    return tuple(relative_style.channels(stop, offset) for stop in stops)


def names(basis):
    return f'textures=({", ".join(getattr(one, "name", "?") for one in basis)}{"," if len(basis) == 1 else ""})'


def answered(answer, basis, as_written):
    """What a rule answered, as a `Mix` over `basis`: a tuple of as many (None in it: that
    coordinate as written), or None for all as written."""
    if answer is None:
        return as_written
    if not isinstance(answer, (tuple, list)):
        raise TypeError(f'a texture rule answers {len(basis)} coordinates, one per generator of {names(basis)}: got {answer!r}')
    if len(answer) != len(basis):
        raise TypeError(f'a texture rule answers {len(basis)} coordinates, one per generator of {names(basis)}: got {len(answer)}')
    made = []
    for one, kept in zip(answer, as_written):
        if one is not None and not number(one):
            raise TypeError(f'a texture coordinate is a number, not {one!r}')
        made.append(kept if one is None else float(one))
    return Mix(made)


class Layer:
    """One `texture=` in force: its stops and the basis they are written in. `error`: what its
    probe or a later ask raised (a layer with one is left out: `chain`)."""
    __slots__ = ('stops', 'basis', 'error', '__weakref__')

    def __init__(self, stops, basis):
        self.stops, self.basis = stops, basis
        self.probe()

    def probe(self):
        """Ask each stop once, at zero: one that cannot answer a vector over the basis says so
        where the style is used, before a level is drawn with it."""
        basis, self.error = self.basis, None
        zero = Mix((0.0,) * len(basis))
        for stop in self.stops:
            try:
                if callable(stop):
                    answered(stop(zero, zero), basis, zero)
                elif len(stop) != len(basis):
                    raise TypeError(f'texture={tuple(stop)} has {len(stop)} coordinates under {names(basis)}, which binds {len(basis)}')
            except TypeError as error:
                self.error = error
                break
            except Exception:       # (a rule that cannot be asked at zero is asked where it is drawn)
                pass

    def ask(self, above, delta, entering, depth):
        """The vector of a level `depth` levels into this layer: `above` its parent's here,
        `entering` its own as the layers around this one left it, `delta` that less its parent's."""
        stop = self.stops[min(depth, len(self.stops) - 1)]
        if not callable(stop):
            return entering + stop
        try:
            answer = answered(stop(above, delta), self.basis, above + delta)
        except Exception as error:
            self.error = self.error or error
            return above + delta
        try:
            asked = ANSWERS.get(stop)
            if asked is None:
                asked = ANSWERS[stop] = {}
            elif len(asked) > 4096:
                asked.clear()       # Lever: the answers kept to ask again. Past it `recheck` starts over.
            asked[(above, delta)] = answer
        except TypeError:           # (a rule that takes no weak reference is never asked again)
            pass
        return answer


class State:
    """What one level holds: the basis in force there and, for each layer in force, outermost
    first, (layer, its vector here, how many levels into it). `mix` is the last one's, which is
    drawn; `chunks` what the uniforms hold of it."""
    __slots__ = ('number', 'basis', 'held', 'mix', 'chunks', '__weakref__')

    def __init__(self, basis, held, serial=None):
        if serial is None:
            while True:
                SERIAL[0] = SERIAL[0] % LAST + 1
                if SERIAL[0] not in NUMBERED:
                    break
            serial = SERIAL[0]
        self.number, self.basis, self.held = serial, basis, held
        self.mix = held[-1][1] if held else Mix((0.0,) * len(basis))
        padded = tuple(self.mix) + (0.0,) * (MOST - len(self.mix))
        self.chunks = tuple((float(serial), *padded[at * 3:at * 3 + 3]) for at in range(CHUNKS))

    def __repr__(self):
        return f'State({self.number}, {dict(zip((one.name for one in self.basis), self.mix))})'


# What a root sits on: no basis, no layer.
ZERO = State((), (), 0)
NUMBERED[0] = ZERO


def moved(mix, source, target, entering=False):
    """`mix` over `source` as a vector over `target`: each generator keeps its amount, by what it
    is and never by its place. `entering`: into the scope of another basis (`REBASE`)."""
    if source is target:
        return mix
    if entering and REBASE[0] == 'reset':
        return Mix((0.0,) * len(target))
    return Mix([mix[source.index(one)] if one in source else 0.0 for one in target])


class Chain:
    """The layers in force for a level, outermost first, and the basis its vector is in."""
    __slots__ = ('basis', 'layers', 'steps', '__weakref__')

    def __init__(self, basis, layers):
        self.basis, self.layers, self.steps = basis, layers, {}

    def step(self, serial):
        """The state of a level drawn on the level whose state has the number `serial`."""
        found = self.steps.get(serial)
        if found is None:
            found = self.steps[serial] = self.under(NUMBERED.get(serial) or ZERO)
        return found

    def under(self, parent):
        basis = self.basis
        entering = around = Mix((0.0,) * len(basis))
        held = []
        for layer in self.layers:
            for one, mix, depth in parent.held:
                if one is layer:
                    above, depth = moved(mix, parent.basis, basis, True), depth + 1
                    break
            else:
                above, depth = around, 0        # its parent is under no such layer: it passes through it
            delta = entering - around
            if layer.basis is basis:
                answer = layer.ask(above, delta, entering, depth)
            else:
                # Asked in the basis it was written in. What that one cannot name stays as written.
                answer = layer.ask(*(moved(one, basis, layer.basis) for one in (above, delta, entering)), depth)
                kept = above + delta
                answer = Mix([answer[layer.basis.index(one)] if one in layer.basis else kept[at] for at, one in enumerate(basis)])
            held.append((layer, answer, depth))
            entering, around = answer, above
        key = basis, tuple(held)
        found = STATES.get(key)
        if found is None:
            found = STATES[key] = State(basis, key[1])
            NUMBERED[found.number] = found
        return found


def chain(basis, entries, report=None):
    """The Chain of `entries`, each (stops, the basis they were written under or None: `basis`,
    the one in force around their body). A layer that raised is left out and told to `report`."""
    if not entries or basis is None:
        return None
    layers = []
    for stops, own in entries:
        own = basis if own is None else own
        layer = LAYERS.get((stops, own))
        if layer is None:
            layer = LAYERS[(stops, own)] = Layer(stops, own)
        if layer.error is not None:
            layer.probe()           # a rule edited in place may answer now
        if layer.error is None:
            layers.append(layer)
        elif report is not None:
            report(layer.error, f'texture:{id(layer)}')
    if not layers or not basis:
        return None
    key = basis, tuple(layers)
    found = CHAINS.get(key)
    if found is None:
        found = CHAINS[key] = Chain(*key)
    return found


class Askers:
    """The rules the binding asks for a chain, one per chunk: each is given that chunk on the level
    around (`parent`), whose first float is that level's state number, and answers this level's."""
    __slots__ = ('rules', '__weakref__')

    def __init__(self, chain):
        from meltygui.core.styling import relative_style

        def asker(at):
            return lambda parent: chain.step(int(parent[0])).chunks[at]
        self.rules = tuple(relative_style.kept(asker(at)) for at in range(CHUNKS))
        RULES.update(self.rules)


class Paint(effects.Effect):
    """The effect that draws a vector. `head`: the generators, written before its function."""
    __slots__ = ('head',)


def look(chain, ground, plain):
    """The Look of the levels under `chain` in a view that sits on the state `ground`, with the
    effects of `plain` (a Look or None) after it. One program per basis: a vector that moves is
    other uniforms. `plain` itself under no chain."""
    if chain is None:
        return plain
    key = chain, ground.number, plain
    found = PAINTED.get(key)
    if found is None:
        askers = ASKERS.get(chain)
        if askers is None:
            askers = ASKERS[chain] = Askers(chain)
        start = {f't{at}': (float(ground.number), 0.0, 0.0, 0.0) for at in range(CHUNKS)}
        paint = Paint(shade(chain.basis), dict(zip(start, askers.rules)), start, None, None)
        paint.head = head(chain.basis)
        paint.same += (paint.head, askers)
        found = effects.Look((paint,) + (plain.effects if plain is not None else ()))
        # One number for every look with these effects after the vector, whatever the basis: the
        # binding chains a level to the level around it under the same number, so through blocks
        # and rows that add a layer or bind other generators (another program, the same first values).
        around = ALONE if plain is None else plain
        family = FAMILIES.get(around)
        if family is None:
            effects.SERIAL[0] += 1
            family = FAMILIES[around] = effects.SERIAL[0]
        PROGRAMS.add(found.parts[-1][0].number)
        found.number = family
        # A vector's rules read nothing outside them (`recheck` asks the app's rule): no frame asks them again.
        found.ruled = plain is not None and plain.ruled
        found.fixed = None
        if not found.reaches:
            found.fixed = found.told()
        PAINTED[key] = found
    return found


def fills(scope):
    """The levels of a view's run that hold a vector, last drawn first: (left, top, right,
    bottom, State), in the view's pixels."""
    found = []
    for program, flags, _, _, left, top, right, bottom, *rest in ROW.iter_unpack(scope.rows()):
        if program in PROGRAMS and not flags & UNDER:
            state = NUMBERED.get(int(rest[5]))
            if state is not None:
                found.append((left, top, right, bottom, state))
    found.reverse()
    return found


def holding(table, x, y):
    """The state of the last fill of `table` (`fills`) that holds the point, or None."""
    for left, top, right, bottom, state in table:
        if left <= x < right and top <= y < bottom:
            return state
    return None


def renew():
    """Every chain answers anew and every view runs again: a rule read another value outside
    it, or `REBASE` changed."""
    from meltygui.core.styling import relative_style
    forget = getattr(sys.modules.get('meltygui_imgui'), 'forget_style', None)
    for one in tuple(CHAINS.values()):
        one.steps.clear()
    if forget is not None:
        for rule in tuple(RULES):
            forget(id(rule))
    relative_style.EDITS[0] += 1


def rebase(how):
    """Set `REBASE` ('map' or 'reset') for every scope, from the next frame."""
    if how not in ('map', 'reset'):
        raise ValueError("rebase takes 'map' or 'reset'")
    if REBASE[0] != how:
        REBASE[0] = how
        renew()


def recheck(stops):
    """A `texture` comes into force. Its rules may read what is outside them (a setting, a
    slider): each is asked again for what it answered, once a frame, and `renew` when one differs."""
    binding = sys.modules.get('meltygui_imgui')
    for stop in stops:
        asked = ANSWERS.get(stop) if callable(stop) else None
        if not asked:
            continue
        try:
            frame = binding.get_frame_count()
        except Exception:
            frame = None
        if frame is not None and CHECKED.get(stop) == frame:
            continue
        CHECKED[stop] = frame
        try:
            same = all(answered(stop(above, delta), answer, above + delta) == answer
                       for (above, delta), answer in tuple(asked.items()))
        except Exception:
            same = False
        if not same:
            asked.clear()
            renew()
