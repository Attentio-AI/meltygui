"""What the run explorer's composite tests share: the boxes of a view's nodes, and no error views."""


def nodes(host, view):
    body = view.__gui_definition__[0]
    return [node for node, record in host.cache.records.items() if record[2] is body]


def where(host, node):
    """The window position of `node`'s box: its rect plus every parent's origin."""
    graph = host.cache.graph
    x, y, w, h = graph.rect(node)
    parent = graph.parent(node)
    while parent:
        px, py, _, _ = graph.rect(parent)
        x, y = x + px, y + py
        parent = graph.parent(parent)
    return x, y, w, h


def clean(host):
    """No view failed: a failure draws an error view instead of raising."""
    from meltygui.view.common.error_view import _error
    assert not nodes(host, _error)
