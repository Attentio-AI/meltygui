"""What a message carries from the editor (a file's lines) and how a reply's code goes back."""
import os
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Attached:
    """Lines `first`..`last` (1-based, inclusive) of `path` and their `text`: the shape of
    code_pane's context, kept in a message as a plain dict (`saved`)."""
    path: str
    first: int
    last: int
    text: str

    @classmethod
    def of(cls, context):
        """An `Attached` of any object with `.path`, `.first`, `.last` and `.text`, or None."""
        if context is None:
            return None
        if isinstance(context, Attached):
            return context
        if isinstance(context, dict):
            return cls(**context)
        return cls(str(context.path or ''), int(context.first), int(context.last), str(context.text))

    def saved(self):
        return asdict(self)

    @property
    def label(self):
        name = os.path.basename(self.path) or 'selection'
        return f'{name}:{self.first}' if self.first == self.last else f'{name}:{self.first}-{self.last}'


def replace_lines(source, first, last, text):
    """Put `text` in place of lines `first`..`last` of `source` (a `Source`, or anything with
    `.text` and `.splice(low, high, new)`), as one splice. Returns the text it replaced."""
    whole = source.text
    lines = whole.split('\n')
    first = max(1, min(first, len(lines)))
    last = max(first, min(last, len(lines)))
    low = sum(len(line) + 1 for line in lines[:first - 1])
    high = low + len('\n'.join(lines[first - 1:last]))
    old = whole[low:high]
    source.splice(low, high, text.rstrip('\n'))
    return old


def resolve(name, roots):
    """The file a reply names: `name` itself when it is there, else under any of `roots` or a
    folder above one. None when no such file exists."""
    name = os.path.expanduser(name)
    if os.path.isabs(name):
        return name if os.path.isfile(name) else None
    seen = set()
    for root in roots:
        folder = os.path.abspath(root)
        while folder not in seen:
            seen.add(folder)
            found = os.path.join(folder, name)
            if os.path.isfile(found):
                return found
            folder, rest = os.path.dirname(folder), folder
            if folder == rest:
                break
    return None
