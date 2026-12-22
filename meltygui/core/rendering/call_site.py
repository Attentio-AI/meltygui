"""What a view call was passed, read from the code that made the call. Experimental (links between views).

    draw_int(settings["height"])            # shows the item 'height' of `settings`
    _, Mixer.gain = gain(Mixer.gain)        # shows 'gain' of `Mixer`

A view is passed a value, and a number has no identity: two fields that hold 12 are told apart
only by where each came from. The call says where: its first argument is spelled as a name and
the keys below it. That spelling is read here, once a call site, from the caller's own source:
the text of the running call (`code.co_positions`, `linecache`), parsed alone. Nothing is asked
of the caller, and nothing is read until a link is asked for: a declaration only keeps its `site`.

Read: a name followed by constant subscripts and attributes (`a["b"].c[0]`). Anything else (a
call, an expression, a computed key) is not an item of something and gives None.

Levers: `PLUMBING` (the framework's own frames between a view call and its caller), `path`.
"""
import ast
import linecache

# Files whose frames stand between a caller's `view(...)` and the declaration: not the caller.
PLUMBING = ('core/rendering/gui_prototype.py', 'core/rendering/gui_window_prototype.py',
            'core/rendering/retained_gui_prototype.py', 'core/rendering/gui_any.py')
SPOKEN = {}      # (code, instruction offset) -> (name, keys), or None


def site(frame):
    """(code, instruction offset, globals) of the call that declares a view: the nearest frame
    from `frame` out that is not the framework's own."""
    while frame is not None and frame.f_code.co_filename.endswith(PLUMBING):
        frame = frame.f_back
    return None if frame is None else (frame.f_code, frame.f_lasti, frame.f_globals)


def path(node):
    """(name, keys) of an expression that is a name and constant keys below it, else None."""
    keys = []
    while True:
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            keys.append(node.slice.value)
        elif isinstance(node, ast.Attribute):
            keys.append(node.attr)
        elif isinstance(node, ast.Name):
            return node.id, tuple(reversed(keys))
        else:
            return None
        node = node.value


def text(filename, line, last, column, end):
    """The source from (line, column) to (last, end): columns count UTF-8 bytes, as code positions do."""
    rows = [linecache.getline(filename, at).encode() for at in range(line, last + 1)]
    if not rows or not rows[0]:
        return ''
    rows[-1] = rows[-1][:end]
    rows[0] = rows[0][column:]
    return b''.join(rows).decode()


def spoken(code, offset):
    """(name, keys) of the first argument of the call at `offset` of `code`, or None. Only the
    call's own text is parsed, once: never the file."""
    key = (code, offset)
    if key not in SPOKEN:
        found = None
        try:
            for at, position in enumerate(code.co_positions()):
                if at == offset // 2:
                    if None not in position:
                        call = ast.parse(text(code.co_filename, *position), mode='eval').body
                        if isinstance(call, ast.Call) and call.args:
                            found = path(call.args[0])
                    break
        except (SyntaxError, ValueError, OSError):
            found = None            # a file that is not the source of the running code any more, or has none
        SPOKEN[key] = found
    return SPOKEN[key]
