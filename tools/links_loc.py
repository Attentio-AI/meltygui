"""Net ordinary Python lines of the links change against git HEAD: .venv/bin/python tools/links_loc.py

A line counts when it holds code: not blank, not only a comment, not part of a docstring. A statement over
several lines counts each of them. Stubs (.pyi) are left out. Read from the files as they are now.
"""
import ast
import io
import subprocess
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MINE = {'tools/links_loc.py', 'tools/links_cost.py'}      # the measuring tools, no part of the change
TRIVIA = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}


def git(*arguments):
    return subprocess.run(['git', *arguments], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def docstrings(text):
    """The (start, end) of every docstring, as tokenize gives positions: line, column in characters."""
    lines = text.splitlines(keepends=True)

    def at(line, column):
        return line, len(lines[line - 1].encode()[:column].decode())
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                yield at(first.lineno, first.col_offset), at(first.end_lineno, first.end_col_offset)


def code_lines(text):
    """How many physical lines of `text` hold code."""
    if not text.strip():
        return 0
    skipped = list(docstrings(text))
    lines, found = text.splitlines(), set()
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type in TRIVIA or any(start <= token.start and token.end <= end for start, end in skipped):
            continue
        found.update(line for line in range(token.start[0], token.end[0] + 1) if lines[line - 1].strip())
    return len(found)


def changed(*where):
    """(state, path) of every file that differs from HEAD under `where`. A rename is a removal and an addition."""
    parts = git('diff', '--no-renames', '--name-status', '-z', 'HEAD', '--', *where).split('\0')
    yield from zip(parts[0:-1:2], parts[1::2])
    for path in git('ls-files', '--others', '--exclude-standard', '-z', '--', *where).split('\0')[:-1]:
        yield 'new', path


def report(title, files):
    print(f'\n{title}\n{"stock":>7} {"now":>6} {"net":>6}  file')
    totals = [0, 0]
    for state, path in sorted(files, key=lambda file: file[1]):
        stock = 0 if state in ('new', 'A') else code_lines(git('show', f'HEAD:{path}'))
        now = 0 if state == 'D' else code_lines((ROOT / path).read_text())
        totals[0] += stock
        totals[1] += now
        print(f'{stock:7} {now:6} {now - stock:+6}  {path}{" (new)" if state in ("new", "A") else ""}')
    print(f'{totals[0]:7} {totals[1]:6} {totals[1] - totals[0]:+6}  total')
    return totals[1] - totals[0]


def main():
    files = [file for file in changed() if file[1] not in MINE]
    python = [file for file in files if file[1].endswith('.py')]
    inside = report('meltygui/ against HEAD, lines of code', [file for file in python if file[1].startswith('meltygui/')])
    tests = report('Outside meltygui/: tests/, same count', [file for file in python if file[1].startswith('tests/')])
    outside = report('Outside meltygui/: examples/ and anything else, same count',
                     [file for file in python if not file[1].startswith(('meltygui/', 'tests/'))])
    print(f'\nNet in meltygui/ {inside:+}, in tests/ {tests:+}, in examples/ and elsewhere {outside:+}')
    other = [path for _, path in files if not path.endswith('.py')]
    if other:
        print('Changed, not counted (no ordinary Python):', ', '.join(other))


if __name__ == '__main__':
    main()
