"""Parameter annotations of a view, for injecting its state objects."""
import inspect
from typing import get_type_hints


def parameter_annotations(func):
    """Resolve independently: one unrelated forward ref must not hide a link."""
    raw = inspect.unwrap(func)
    params = inspect.signature(raw).parameters
    # Resolve self-referential view annotations while the view is being decorated.
    namespace = dict(getattr(raw, "__globals__", {}))
    if inspect.isfunction(raw):
        namespace[raw.__name__] = raw
    resolved = {}
    if any(isinstance(p.annotation, str) for p in params.values()):
        try:
            resolved = get_type_hints(raw, globalns=namespace)
        except (NameError, TypeError, SyntaxError, AttributeError):
            pass
    result = {}
    for name, param in params.items():
        annotation = param.annotation
        if isinstance(annotation, str) and name in resolved:
            annotation = resolved[name]
        elif isinstance(annotation, str):
            try:
                annotation = eval(annotation, namespace)
                if isinstance(annotation, str):
                    annotation = eval(annotation, namespace)
            except (NameError, TypeError, SyntaxError, AttributeError):
                pass
        result[name] = annotation
    return result
