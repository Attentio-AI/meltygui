"""Runs the demo with the reference step supplied as 1200, to look at the pin and the change column."""
import runpy, sys
sys.argv = ['examples/trace_demo.py']
import meltygui.rust
real = meltygui.rust.draw_trace
meltygui.rust.draw_trace = lambda *a, **k: real(*a, pin=1200, **k)
runpy.run_path('examples/trace_demo.py', run_name='__main__')
