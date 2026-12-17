"""Two fields, their wrapped actions and a following button. Alternate the order each sample."""
from statistics import median
from time import perf_counter_ns

from editor_host import Host

from examples.wrap_trailing import controls, copied
from meltygui import beside


def compare():
    hosts = {fn: Host(controls, input_value=(.5, "Desk", 0), layout=fn, left=0, top=0, width=210)
             for fn in (copied, beside)}
    try:
        for mode in ("idle", "redeclare", "resize"):
            samples = {fn: [] for fn in hosts}
            counts = {fn: [] for fn in hosts}
            for i in range(140):
                for fn in (hosts if i % 2 else reversed(hosts)):
                    host = hosts[fn]
                    if mode == "redeclare":
                        host.cache.graph.invalidate_node(next(iter(host.cache.root_ids)))
                    if mode == "resize":
                        host.arguments["width"] = (300, 210)[i % 2]
                    before = host.cache.executor.runs
                    start = perf_counter_ns()
                    host.frame()
                    took = perf_counter_ns() - start
                    assert not host.cache.executor.end_frame()
                    if i >= 20:
                        samples[fn].append(took / 1000)
                        counts[fn].append(host.cache.executor.runs - before)
            for fn in hosts:
                print(mode, fn.__name__, round(median(samples[fn]), 1), "us", set(counts[fn]), "body counts")
    finally:
        for host in hosts.values():
            host.close()


if __name__ == "__main__":
    compare()
