"""The offline responder: a plausible reply about the attached code, made here from its syntax
tree. It sends nothing anywhere and runs nothing it reads. To make it say more, add a branch
to `compose` (intents are matched on the question's words)."""
import ast
import os
import re
import textwrap

from codex_chat.context import Attached, resolve

WORD = re.compile(r'\S+\s*|\s+')
RENAME = re.compile(r'\brename\s+`?(\w+)`?\s+(?:to|as)\s+`?(\w+)`?', re.I)
SAMPLE = {'float': '120.0', 'int': '4', 'str': "'a'", 'bool': 'True', 'list': '[]', 'dict': '{}'}
FILES = 400                     # files a search for callers reads at most


class Local:
    """`reply(history, attached, stream)` yields the answer a few characters at a time,
    `delay` seconds apart (0: all at once, for tests). `stream.stopped` ends it early."""
    name = 'local'

    def __init__(self, delay=0.012):
        self.delay = delay

    def reply(self, history, attached, stream):
        question = history[-1]['text'] if history else ''
        found = failure(question, history)
        if found is not None:
            text, stream.target = found
        else:
            text = compose(question, attached, history)
        if self.delay and stream.stopped.wait(self.delay * 12):
            return
        for piece in WORD.findall(text):
            if self.delay and stream.stopped.wait(self.delay):
                return
            yield piece


def compose(question, attached, history=()):
    """The whole reply, as Markdown with `path:line` citations and fenced code."""
    if attached is None or not attached.text.strip():
        return nothing(question, history)
    code = textwrap.dedent(attached.text)
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return partial(attached, error)
    root = project(attached.path)
    where = cite(attached.path, root)
    defs = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    asked = question.lower()
    found = RENAME.search(question)
    if found:
        return rename(attached, where, *found.groups())
    if 'test' in asked and defs:
        return tests(attached, where, defs, root)
    if 'doc' in asked and defs:
        return docs(attached, where, defs, code)
    return explain(attached, where, tree, defs, code, root)


# --- the intents --------------------------------------------------------------------------
def nothing(question, history):
    earlier = sum(1 for message in history if message.get('role') == 'user') - 1
    lines = ['Nothing is attached, so I can only answer in general.',
             '',
             '- Select lines in the editor and ask again: the selection rides along with the question.',
             '- A `file:line` in a reply opens that line in the editor.']
    if earlier > 0:
        lines.append(f'- This thread has {earlier} earlier question{"s" * (earlier > 1)}; '
                     'their attachments are not resent.')
    if question.strip():
        lines += ['', f'You asked: "{question.strip()[:200]}"']
    return '\n'.join(lines)


def partial(attached, error):
    names = sorted(set(re.findall(r'[A-Za-z_]\w*', attached.text)) - KEYWORDS)[:12]
    line = attached.first + (error.lineno or 1) - 1
    return '\n'.join([
        f'The selection {attached.label} is not a complete Python statement '
        f'(`{error.msg}` near {cite(attached.path, project(attached.path))}:{line}), so I read it as plain text.',
        '',
        'Names in it: ' + (', '.join(f'`{name}`' for name in names) or 'none') + '.',
        '',
        'Select whole definitions for a closer reading.'])


def explain(attached, where, tree, defs, code, root):
    out = []
    for node in defs or []:
        line = attached.first + node.lineno - 1
        if isinstance(node, ast.ClassDef):
            out.append(about_class(node, f'{where}:{line}'))
        else:
            out.append(about_function(node, f'{where}:{line}'))
            uses = callers(node.name, root, attached)
            if uses:
                out.append('  Used at ' + ', '.join(uses[:6]) + (' and more.' if len(uses) > 6 else '.'))
    names = [target.id for node in tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
             for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
             if isinstance(target, ast.Name)]
    if names:
        out.append('- Sets ' + ', '.join(f'`{name}`' for name in names) + f' at {where}:{attached.first}.')
    if not out:
        out.append(f'- {attached.label} holds {len(code.splitlines())} lines of statements without definitions.')
    head = f'Here is what {attached.label} does ({len(attached.text.splitlines())} lines):'
    reply = [head, ''] + out
    fix = guard(attached, defs, code)
    if fix is not None:
        name, divisor, text = fix
        reply += ['', f'`{name}` divides by `{divisor}`, so `{divisor} == 0` raises ZeroDivisionError and a '
                      f'negative `{divisor}` gives a negative result. A guard says so where it happens:',
                  '', '```python', text, '```']
    return '\n'.join(reply)


def rename(attached, where, old, new):
    changed, count = re.subn(rf'\b{re.escape(old)}\b', new, attached.text)
    if not count:
        return f'`{old}` does not occur in {attached.label}.'
    return '\n'.join([f'`{old}` occurs {count} time{"s" * (count > 1)} in {where}:{attached.first}. Renamed:', '',
                      '```python', changed.rstrip('\n'), '```', '',
                      'Uses outside the selection keep the old name.'])


def docs(attached, where, defs, code):
    lines = attached.text.split('\n')
    indent = len(lines[0]) - len(lines[0].lstrip()) if lines else 0
    added = []
    for node in sorted(defs, key=lambda node: -node.lineno):
        if ast.get_docstring(node) is not None or not node.body:
            continue
        head = node.body[0].lineno - 1
        pad = ' ' * (indent + node.body[0].col_offset)
        lines.insert(head, f'{pad}"""{summary(node)}"""')
        added.append(node.name)
    if not added:
        return f'Every definition in {where}:{attached.first} already has a docstring.'
    return '\n'.join([f'Docstrings for {", ".join(f"`{name}`" for name in reversed(added))}:', '',
                      '```python', '\n'.join(lines).rstrip('\n'), '```'])


def tests(attached, where, defs, root):
    module = dotted(attached.path, root)
    functions = [node for node in defs if not isinstance(node, ast.ClassDef) and not node.name.startswith('_')]
    names = ', '.join(node.name for node in functions) or ', '.join(node.name for node in defs)
    lines = [f'from {module} import {names}', '']
    for node in functions:
        args = ', '.join(sample(arg) for arg in node.args.args if arg.arg not in ('self', 'cls'))
        returned = ast.unparse(node.returns) if node.returns is not None else None
        lines += ['', f'def test_{node.name}():', f'    result = {node.name}({args})']
        lines.append(f'    assert isinstance(result, {returned})' if returned in SAMPLE else '    assert result is not None')
    for node in defs:
        if isinstance(node, ast.ClassDef):
            lines += ['', f'def test_{node.name.lower()}():', f'    assert {node.name}() is not None']
    target = os.path.join('tests', f'test_{os.path.splitext(os.path.basename(attached.path))[0]}.py')
    return '\n'.join([f'Tests for {where}:{attached.first}, for `{target}`:', '', '```python',
                      '\n'.join(lines).strip('\n'), '```', '',
                      'The values are samples from the annotations: put in the results you expect.'])


# --- a test run ------------------------------------------------------------------------------
ASKS = ('fail', 'error', 'why', 'broken', 'wrong', 'pass')
HEADING = re.compile(r'^_{3,} (.+?) _{3,}$')
FRAME = re.compile(r'^(\S+?\.py):(\d+): in (\S+)')
SUMMARY = re.compile(r'\d+ (?:passed|failed|error|errors|skipped)\b.*')
EQUAL = re.compile(r'assert (.+?) == (.+)$')


def failures(output):
    """[{'name', 'frames': [[path, line, function, source]], 'errors': [E lines]}] of pytest's
    `--tb=short` output, and its summary line."""
    found, current, inside, summary = [], None, False, ''
    for line in output.split('\n'):
        if line.startswith('='):
            inside = 'FAILURES' in line or 'ERRORS' in line
            current = None
            said = SUMMARY.search(line.strip('= '))
            summary = said.group(0).strip('= ') if said else summary
            continue
        heading = HEADING.match(line)
        if inside and heading:
            current = {'name': heading.group(1), 'frames': [], 'errors': []}
            found.append(current)
        elif current is not None:
            frame = FRAME.match(line)
            if frame:
                current['frames'].append([frame.group(1), int(frame.group(2)), frame.group(3), ''])
            elif line.startswith('E '):
                current['errors'].append(line[1:].strip())
            elif current['frames'] and not current['frames'][-1][3] and line.startswith('    '):
                current['frames'][-1][3] = line.strip()
    return found, summary


def failure(question, history):
    """(reply, target) about the last test run when the question asks about it, else None.
    `target`: the lines the reply's code block is for (an Attached), or None."""
    run = next((message for message in reversed(history) if message.get('role') == 'tool'), None)
    asked = question.lower()
    if run is None or not any(word in asked for word in ASKS):
        return None
    found, summary = failures(run['text'])
    if not found:
        return f'Nothing failed in the last run ({summary or "no summary yet"}).', None
    named = [item for item in found if item['name'].lower() in asked or
             any(frame[2].lower() in asked for frame in item['frames'])]
    item = (named or found)[0]
    roots = tuple(folder for folder in (run.get('root'), os.getcwd()) if folder)
    # The project's own frames: Python's (importlib's, an installed package's) say little.
    own = [frame for frame in item['frames'] if not os.path.isabs(frame[0])
           or (run.get('root') and frame[0].startswith(run['root']))]
    frames, errors = own or item['frames'], item['errors']
    name = item['name']
    collecting = name.startswith('ERROR collecting ')
    reply, target = [], None
    if frames:
        path, line, function, source = frames[0]
        said = f'`{name[17:]}` cannot be imported, at' if collecting else f'`{name}` fails at'
        # The failing line inline, not as a block: a block offers Apply, and this is no fix.
        reply += [f'{said} {path}:{line}' + (f', on `{source}`.' if source else '.')]
        for path, line, function, _ in frames[1:]:
            reply.append(f'- through `{function}` at {path}:{line}')
    else:
        reply.append(f'`{item["name"]}` fails before any test line runs.')
    if errors:
        reply += ['', 'It says: ' + '; '.join(f'`{text}`' for text in errors[:3])]      # whole: it wraps
    reason, target = diagnose(errors, frames, roots)
    reply += ['', reason] if reason else []
    rest = [other['name'] for other in found if other is not item]
    if rest:
        reply += ['', 'Also failing: ' + ', '.join(f'`{name}`' for name in rest[:6]) + '.']
    if summary:
        reply += ['', f'The run: {summary}.']
    return '\n'.join(reply), target


def diagnose(errors, frames, roots):
    """(what went wrong, the Attached a fix block is for) from the E lines."""
    said = ' '.join(errors)
    if 'ZeroDivisionError' in said:
        where = frames[-1] if frames else None
        return (f'It divides by zero' + (f' in `{where[2]}` at {where[0]}:{where[1]}' if where else '') +
                '. A guard that raises ValueError says which argument was wrong.'), None
    gone = re.search(r"cannot import name '(\w+)' from '([\w.]+)'", said)
    if gone:
        name, module = gone.groups()
        return (f'`{module}` has no `{name}` any more: it was renamed or removed. Rename the imports that '
                f'still use it, or give `{module}` the old name back.'), None
    missing = re.search(r"No module named '([\w.]+)'", said)
    if missing:
        return (f'The tests cannot import `{missing.group(1)}`: its folder is not on the path. Run from the project '
                'folder, or give the package an install.'), None
    equal = EQUAL.search(errors[0]) if errors else None
    if not equal or not frames:
        return '', None
    got, wanted = equal.group(1).strip(), equal.group(2).strip()
    path, line, _, source = frames[0]
    try:
        a, b = float(got), float(wanted)
    except ValueError:
        return f'The test wanted `{wanted}` and got `{got}`.', None
    callee = re.search(r'(\w+)\(', source)
    where = definition(callee.group(1), roots) if callee else None
    if a != b and abs(a - b) <= 1e-9 * max(abs(a), abs(b), 1.0):
        file = resolve(path, roots)
        text = line_of(file, line) if file else None
        if text is None or '==' not in text:
            return f'{got} and {wanted} differ only by rounding: compare with `pytest.approx`.', None
        head, _, tail = text.rpartition('==')
        fixed = f'{head}== pytest.approx({tail.strip()})'
        needs = '' if has_import(file) else ' The test file needs `import pytest` at the top.'
        return '\n'.join([f'{got} and {wanted} differ only by floating point rounding, so `==` is too strict. '
                          f'Compare with `pytest.approx`.{needs}', '', '```python', fixed, '```']), \
            Attached(file, line, line, text)
    return (f'`{callee.group(1) if callee else "the call"}` returns {got} where the test wants {wanted}' +
            (f'; it is defined at {where}.' if where else '.') +
            ' Either the function or the expected value is wrong: select one and ask again.'), None


def line_of(path, number):
    try:
        with open(path, encoding='utf-8') as handle:
            lines = handle.read().split('\n')
    except (OSError, UnicodeDecodeError):
        return None
    return lines[number - 1] if 0 < number <= len(lines) else None


def has_import(path):
    try:
        with open(path, encoding='utf-8') as handle:
            return re.search(r'^\s*(import pytest|from pytest import)', handle.read(), re.M) is not None
    except (OSError, UnicodeDecodeError):
        return False


def definition(name, roots):
    """`path:line` where `name` is defined under the first root, or None."""
    pattern = re.compile(rf'^\s*(?:async\s+)?def {re.escape(name)}\s*\(')
    for root in roots[:1]:
        for folder, subfolders, files in os.walk(root):
            subfolders[:] = sorted(sub for sub in subfolders if not sub.startswith(('.', '__')))
            for file in sorted(files):
                if file.endswith('.py'):
                    path = os.path.join(folder, file)
                    try:
                        with open(path, encoding='utf-8') as handle:
                            for number, text in enumerate(handle, 1):
                                if pattern.match(text):
                                    return f'{os.path.relpath(path, root)}:{number}'
                    except (OSError, UnicodeDecodeError):
                        continue
    return None


# --- reading the code ------------------------------------------------------------------------
def about_function(node, at):
    args = ast.unparse(node.args)
    returns = f' -> {ast.unparse(node.returns)}' if node.returns is not None else ''
    doc = ast.get_docstring(node)
    line = f'- `{node.name}({args}){returns}` at {at}'
    line += f': {doc.splitlines()[0]}' if doc else ', without a docstring.'
    calls = sorted({call.func.id for call in ast.walk(node)
                    if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)} - BUILTINS)
    if calls:
        line += '\n  Calls ' + ', '.join(f'`{name}`' for name in calls) + '.'
    raises = [ast.unparse(item.exc) for item in ast.walk(node) if isinstance(item, ast.Raise) and item.exc]
    if raises:
        line += '\n  Raises ' + ', '.join(f'`{text[:40]}`' for text in raises) + '.'
    return line


def about_class(node, at):
    bases = ', '.join(ast.unparse(base) for base in node.bases)
    fields = [item.target.id for item in node.body if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)]
    methods = [item.name for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))]
    decorated = ''.join(f'@{ast.unparse(item)} ' for item in node.decorator_list)
    line = f'- {decorated}class `{node.name}`' + (f'({bases})' if bases else '') + f' at {at}'
    if fields:
        line += '\n  Fields ' + ', '.join(f'`{name}`' for name in fields) + '.'
    if methods:
        line += '\n  Methods ' + ', '.join(f'`{name}`' for name in methods) + '.'
    return line


def summary(node):
    if isinstance(node, ast.ClassDef):
        return f'A {" ".join(re.findall("[A-Z][a-z]*|[a-z]+", node.name)).lower()}.'
    returned = [item.value for item in ast.walk(node) if isinstance(item, ast.Return) and item.value is not None]
    if returned:
        return f'Return `{ast.unparse(returned[0])[:60]}`.'
    return f'{node.name.replace("_", " ").capitalize()}.'


def guard(attached, defs, code):
    """(function, divisor, new selection) for the first function that divides by a parameter."""
    for node in defs:
        if isinstance(node, ast.ClassDef):
            continue
        params = {arg.arg for arg in node.args.args}
        for item in ast.walk(node):
            if (isinstance(item, ast.BinOp) and isinstance(item.op, (ast.Div, ast.FloorDiv, ast.Mod))
                    and isinstance(item.right, ast.Name) and item.right.id in params):
                name = item.right.id
                lines = attached.text.split('\n')
                body = node.body[1] if ast.get_docstring(node) is not None and len(node.body) > 1 else node.body[0]
                first = lines[0] if lines else ''
                pad = ' ' * (len(first) - len(first.lstrip()) + body.col_offset)
                at = body.lineno - 1
                lines[at:at] = [f'{pad}if {name} <= 0:',
                                f'{pad}    raise ValueError(f"{name} must be positive, got {{{name}}}")']
                return node.name, name, '\n'.join(lines).rstrip('\n')
    return None


def sample(arg):
    hint = ast.unparse(arg.annotation) if arg.annotation is not None else ''
    return SAMPLE.get(hint, 'None')


# --- the project around the code ----------------------------------------------------------------
def project(path):
    """The folder a file's top package is in (where its imports start), or the file's folder."""
    folder = os.path.dirname(os.path.abspath(path)) if path else os.getcwd()
    while os.path.isfile(os.path.join(folder, '__init__.py')):
        folder = os.path.dirname(folder)
    return folder


def cite(path, root):
    if not path:
        return 'the selection'
    relative = os.path.relpath(os.path.abspath(path), root)
    return path if relative.startswith('..') else relative


def dotted(path, root):
    relative = os.path.splitext(cite(path, root))[0]
    parts = [part for part in relative.split(os.sep) if part]
    if parts and parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts) or 'module'


def callers(name, root, attached):
    """`file:line` of the lines under `root` that call `name`, outside the selection."""
    found, seen, call = [], 0, re.compile(rf'\b{re.escape(name)}\s*\(')
    own = os.path.abspath(attached.path) if attached.path else None
    for folder, subfolders, files in os.walk(root):
        subfolders[:] = sorted(sub for sub in subfolders if not sub.startswith(('.', '__')))
        for file in sorted(files):
            if not file.endswith('.py'):
                continue
            seen += 1
            if seen > FILES:
                return found
            path = os.path.join(folder, file)
            try:
                with open(path, encoding='utf-8') as handle:
                    lines = handle.read().split('\n')
            except (OSError, UnicodeDecodeError):
                continue
            for number, text in enumerate(lines, 1):
                inside = path == own and attached.first <= number <= attached.last
                if not inside and call.search(text) and not text.lstrip().startswith(('def ', '#')):
                    found.append(f'{cite(path, root)}:{number}')
    return found


KEYWORDS = {'def', 'class', 'return', 'if', 'else', 'elif', 'for', 'while', 'in', 'not', 'and', 'or', 'import',
            'from', 'as', 'with', 'try', 'except', 'finally', 'raise', 'pass', 'None', 'True', 'False', 'lambda',
            'yield', 'is', 'del', 'global', 'nonlocal', 'assert', 'break', 'continue', 'async', 'await'}
BUILTINS = {'len', 'range', 'print', 'sum', 'min', 'max', 'abs', 'isinstance', 'list', 'dict', 'set', 'tuple', 'str',
            'int', 'float', 'bool', 'sorted', 'enumerate', 'zip', 'map', 'filter', 'any', 'all', 'super', 'type'}
