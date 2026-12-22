"""Standard library opcodes. Only LF starts a new editor row."""
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from io import StringIO


def align(left, right):
    a, b = StringIO(left).readlines(), StringIO(right).readlines()
    return SequenceMatcher(None, a, b, autojunk=max(len(a), len(b)) > 2000).get_opcodes()


def changes(work, left, right, wake):
    """At most one pending or finished diff in the view, valid only for its two revisions."""
    heads = left, left.head, right, right.head
    if work:
        versions, job = next(iter(work.items()))
        if not job.done():
            return ()
        if versions == heads:
            return job.result()
        work.clear()
    worker = ThreadPoolExecutor(1)
    job = work[heads] = worker.submit(align, left.native.text(), right.native.text())
    job.add_done_callback(lambda _: wake())
    worker.shutdown(wait=False)
    return ()
