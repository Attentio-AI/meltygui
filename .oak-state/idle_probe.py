"""Runs the demo with developer mode and prints body-run counts to stdout every second."""
import runpy, sys, threading, time
sys.argv = ['examples/trace_demo.py']
from meltygui.core.runtime.toggles import Toggles
Toggles.developer_mode = True
from meltygui.view.common import curves_view, readout_view, trace_view
counts = {'trace': 0, 'curves': 0, 'readout': 0}
settle, line, exact = trace_view.Trace.settle, curves_view._line, readout_view.exact
def s(self, *a): counts['trace'] += 1; return settle(self, *a)
def l(*a): counts['curves'] += 1; return line(*a)
def e(*a): counts['readout'] += 1; return exact(*a)
trace_view.Trace.settle, curves_view._line, readout_view.exact = s, l, e
def report():
    while True:
        time.sleep(1); print(dict(counts), flush=True)
threading.Thread(target=report, daemon=True).start()
runpy.run_path('examples/trace_demo.py', run_name='__main__')
