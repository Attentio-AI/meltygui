"""gui_editor_tree.py with only what every view gets for nothing.

    .venv/bin/python examples/gui_links_for_nothing.py

The same app, unchanged, with the views' own answers turned off (`gui_links.ANSWERS`): the editor
cannot say where characters are and the tree cannot say where a row out of sight or inside a closed
branch is. What is left is what the framework knows of any `@gui` view: which value a view was
passed, and which item of a collection a view was declared for. Compare with gui_editor_tree.py.
"""
import runpy
from pathlib import Path

from meltygui.core.rendering import gui_links

gui_links.ANSWERS = False
runpy.run_path(str(Path(__file__).with_name('gui_editor_tree.py')), run_name='__main__')
