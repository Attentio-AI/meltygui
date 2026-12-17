"""GNOME history is a virtual location without a filesystem parent."""
from meltygui.model.file_location_model import RECENT_URI, FileLocation


def test_virtual_location_has_no_filesystem_parent():
    recent = FileLocation(RECENT_URI)
    assert recent.is_recent and recent.directory is None and recent.parent is None
    assert FileLocation('/tmp/example').parent == '/tmp'
