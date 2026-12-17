"""DictConversion, the base of Melty's state objects.

`@gui` builds one for each view parameter annotated with a DictConversion class, and
the session (core.runtime.app_session) saves them through load_save_v2. A subclass is
constructed with no arguments. Its public fields are saved unless marked `@no_save`;
a field equal to the class default is left out of the file.
"""
import weakref

from meltygui.state.core_markers import FieldMeta
from meltygui.state.core_enums import generate_id
from meltygui.core.rendering.core_decoration import exclude


@exclude("tint", "hash", "id", "name")
class DictConversion(metaclass=FieldMeta):
    # Every live instance per class: hotswap backfills fields an edit adds to them.
    _instances: weakref.WeakSet = weakref.WeakSet()
    hash = None

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        cls._instances = weakref.WeakSet()

    def __init__(self):
        self.__post_init__()
        self.__class__._instances.add(self)
        # One pristine instance per class, checked on the class itself so a subclass never
        # borrows its base's: load_save_v2 copies it to restore and diffs against it to save.
        if 'default_instance' not in self.__class__.__dict__:
            self.__class__.default_instance = None
            self.__class__.default_instance = self.__class__()

    def __post_init__(self):
        self.id = generate_id()
        self.hash = None

    def __hash__(self):
        return hash(self.id)

    def on_load(self, vis, root):
        """Called on each restored object once a session has loaded."""
