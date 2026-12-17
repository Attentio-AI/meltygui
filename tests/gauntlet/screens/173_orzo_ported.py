"""Orzo: the Python rendering client for NOODLES, which shows and edits a server's shared 3D scene.

Ported from https://github.com/InsightCenterNoodles/Orzo at a6bfe0e, orzo/window.py and orzo/delegates.py.
Copyright (c) 2022 Alex Racapé. MIT licence: the text is in the LICENSE beside this file.
"""
from __future__ import annotations

import copy
import json
from typing import List, Optional

import numpy as np

import meltygui_imgui as imgui

TITLE = "Orzo Window"
SIZE = (1280, 720)          # moderngl_window's default window size, at the 16:9 aspect ratio Orzo asks for
STATE = {
    "connected": True,              # False shows the login window
    "address": "ws://localhost:50000",
    "methods": ["new_point_plot", "load_table", "noo::set_position", "noo::activate", "clear_scene"],
    "selected": "Stanford Bunny",   # the entity picked in the view, "" for none (then the Document window shows)
    "expanded": ["Stanford Bunny", "Bunny Geometry", "Bunny Material", "Bunny Albedo", "Albedo Image",
                 "Albedo Sampler", "Sun"],     # the delegates whose header is open
    "invoke": "noo::set_position",  # the method whose argument pop up is open, "" for none
    "draw_bs": False,               # Show Bounding Spheres
    "camera_position": [0.0, 1.2, 4.5],
}

IMAGES = {"albedo": (128, 128)}
IMAGE = {}

# ---- stand-ins
# What the application gets from outside, as fixed sample data: the penne client library's components and the
# scene a server sent, moderngl and moderngl_window.


def dataclass(cls):
    """dataclasses.dataclass for the two records of delegates.py, without the module lookup it does for string
    annotations (the screen is loaded without an entry in sys.modules): an __init__ from the annotated fields."""
    fields = list(vars(cls).get("__annotations__", {}))
    if "__init__" not in vars(cls):
        def __init__(self, *args, **kwargs):
            for key, value in zip(fields, args):
                setattr(self, key, value)
            for key, value in kwargs.items():
                setattr(self, key, value)
        cls.__init__ = __init__
    return cls


def _copy_defaults(obj):
    """pydantic copies a field's default into each object; plain class attributes would be shared."""
    for klass in type(obj).__mro__:
        for key, value in vars(klass).items():
            if not key.startswith("__") and isinstance(value, (list, dict)) and key not in vars(obj):
                setattr(obj, key, copy.copy(value))


class _Component:
    """A penne component: its fields come from the server's message, its client is the one that made it."""

    def __init__(self, client=None, **fields):
        _copy_defaults(self)
        self.client = client
        for key, value in fields.items():
            setattr(self, key, value)

    def on_new(self, message: dict):
        pass


class _ID:
    """penne's ids: a slot and a generation, distinct per kind of component."""

    def __init__(self, slot, gen):
        self.slot, self.gen = slot, gen

    def __eq__(self, other):
        return type(self) is type(other) and (self.slot, self.gen) == (other.slot, other.gen)

    def __hash__(self):
        return hash((type(self).__name__, self.slot, self.gen))

    def __repr__(self):
        return f"{type(self).__name__}(slot={self.slot}, gen={self.gen})"


class MethodID(_ID): pass
class SignalID(_ID): pass
class TableID(_ID): pass
class PlotID(_ID): pass
class EntityID(_ID): pass
class MaterialID(_ID): pass
class GeometryID(_ID): pass
class LightID(_ID): pass
class ImageID(_ID): pass
class TextureID(_ID): pass
class SamplerID(_ID): pass
class BufferID(_ID): pass
class BufferViewID(_ID): pass


class Method(_Component): pass
class Signal(_Component): pass
class Table(_Component): pass
class Plot(_Component): pass
class Entity(_Component): pass
class Material(_Component): pass
class Geometry(_Component): pass
class Light(_Component): pass
class Image(_Component): pass
class Texture(_Component): pass
class Sampler(_Component): pass
class Buffer(_Component): pass
class BufferView(_Component): pass
class Document(_Component): pass


class _Record:
    def __init__(self, **fields):
        self.__dict__.update(fields)


class Color:
    def __init__(self, *rgba):
        self.rgba = rgba

    def as_rgb_tuple(self, alpha=True):
        return tuple(self.rgba) if alpha else tuple(self.rgba[:3])


GeometryPatch = _Record
MethodArg = _Record


class logging:
    @staticmethod
    def info(*args, **kwargs):
        pass


def get_context(delegate):
    if delegate is None:
        return None
    return {"entity": delegate.id} if isinstance(delegate, Entity) else {"table": delegate.id}


class _Client:
    """penne.Client: the server's state, by id, and the method calls sent to it."""

    def __init__(self):
        self.state = {}
        self.invoked = []

    def get_delegate(self, id):
        return self.state[id]

    def invoke_method(self, name, args, context=None):
        self.invoked.append((name, args, context))

    def shutdown(self):
        pass


class penne:
    MethodID, SignalID, TableID, PlotID, EntityID = MethodID, SignalID, TableID, PlotID, EntityID
    MaterialID, GeometryID, LightID, ImageID, TextureID = MaterialID, GeometryID, LightID, ImageID, TextureID
    SamplerID, BufferID, BufferViewID = SamplerID, BufferID, BufferViewID
    id_map = {Method: MethodID, Signal: SignalID, Table: TableID, Plot: PlotID, Entity: EntityID,
              Material: MaterialID, Geometry: GeometryID, Light: LightID, Image: ImageID, Texture: TextureID,
              Sampler: SamplerID, Buffer: BufferID, BufferView: BufferViewID, Document: None}


class moderngl:
    TRIANGLES, POINTS, LINES, LINE_LOOP, LINE_STRIP, TRIANGLE_STRIP = 4, 0, 1, 2, 3, 5
    NEAREST, LINEAR, LINEAR_MIPMAP_LINEAR = 0x2600, 0x2601, 0x2703


class _Projection:
    def update(self, near=0.1, far=1000.0):
        self.near, self.far = near, far


class _KeyboardCamera:
    def __init__(self, keys, aspect_ratio=16 / 9):
        self.projection = _Projection()


class _Wnd:
    keys = None
    aspect_ratio = 16 / 9
    width, height = 1280, 720


class mglw:
    class WindowConfig:
        """The window moderngl_window opens."""

        def __init__(self, **kwargs):
            self.wnd = _Wnd()

        def close(self):
            pass

    class scene:
        class camera:
            KeyboardCamera = _KeyboardCamera


DEFAULT_SHININESS = 10.0
DEFAULT_SPEC_STRENGTH = 0.2


def _scene(client):
    """What a NOODLES server sends on connecting: methods and signals, an entity with a textured mesh, a table and
    a light."""
    def add(kind, id, **fields):
        delegate = kind(client, id=id, **fields)
        client.state[id] = delegate
        return delegate

    array = "noo::array"
    methods = {
        "new_point_plot": ("Create a scatter plot of points in the scene from the given columns.",
                           [("xs", array, "X coordinates"), ("ys", array, "Y coordinates"),
                            ("zs", array, "Z coordinates"), ("colors", array, "Per point RGB colours"),
                            ("sizes", array, "Per point sizes")]),
        "load_table": ("Load a CSV file on the server into a new table.",
                       [("path", "noo::text", "Path of the file on the server")]),
        "noo::set_position": ("Set the position of an entity.", [("position", array, "New position, [x, y, z]")]),
        "noo::activate": ("Activate an entity, with an activation name from its choices.",
                          [("choice", "noo::any", "The name of the activation")]),
        "clear_scene": ("Remove every entity this server created.", []),
        "noo::tbl_subscribe": ("Subscribe to a table.", []),
        "noo::tbl_insert": ("Insert rows into a table.", [("rows", array, "List of rows to insert")]),
    }
    method_ids = {}
    for slot, (name, (doc, args)) in enumerate(methods.items()):
        method_ids[name] = MethodID(slot, 0)
        add(MethodDelegate, MethodID(slot, 0), name=name, doc=doc, return_doc=None,
            arg_doc=[MethodArg(name=a, editor_hint=h, doc=d) for a, h, d in args])
    signal_ids = []
    for slot, name in enumerate(["noo::tbl_reset", "noo::tbl_updated", "noo::tbl_rows_removed",
                                 "noo::tbl_selection_updated", "scene_changed"]):
        signal_ids.append(SignalID(slot, 0))
        add(SignalDelegate, SignalID(slot, 0), name=name, doc="")

    add(BufferDelegate, BufferID(0, 0), name="Bunny Buffer", size=1205620,
        bytes=b"\x00\x00\x80\xbd" + b"\x00" * 16 + b"\x1f\x85\x6b\x3e")
    add(BufferDelegate, BufferID(1, 0), name="Instance Buffer", size=640,
        bytes=b"\x00\x00\x00\x00" + b"\x00" * 16 + b"\x00\x00\x80\x3f")
    for slot, (name, buffer, kind, offset, length) in enumerate([
            ("Bunny Vertices", 0, "GEOMETRY", 0, 862416), ("Bunny Indices", 0, "GEOMETRY", 862416, 343204),
            ("Bunny Instances", 1, "UNK", 0, 640)]):
        add(BufferViewDelegate, BufferViewID(slot, 0), name=name, source_buffer=BufferID(buffer, 0), type=kind,
            offset=offset, length=length)
    for view in list(client.state.values()):
        if isinstance(view, BufferViewDelegate):
            view.on_new({})

    sampler = add(SamplerDelegate, SamplerID(0, 0), name="Albedo Sampler", mag_filter="LINEAR",
                  min_filter="LINEAR_MIPMAP_LINEAR", wrap_s="REPEAT", wrap_t="REPEAT", rep_x=True, rep_y=True)
    image = add(ImageDelegate, ImageID(0, 0), name="Albedo Image", buffer_source=None,
                uri_source="http://localhost:50001/bunny_albedo.png", size=(128, 128), components=3)
    texture = add(TextureDelegate, TextureID(0, 0), name="Bunny Albedo", image=ImageID(0, 0),
                  sampler=SamplerID(0, 0), image_delegate=image, sampler_delegate=sampler)
    add(MaterialDelegate, MaterialID(0, 0), name="Bunny Material", color=(0.82, 0.76, 0.66, 1.0),
        double_sided=False, texture_delegate=texture)

    attributes = [
        _Record(semantic=s, view=BufferViewID(0, 0), channel=0, offset=o, stride=32, format=f,
                minimum_value=lo, maximum_value=hi, normalized=False)
        for s, o, f, lo, hi in [("POSITION", 0, "VEC3", [-0.0947, 0.0330, -0.0619], [0.0610, 0.1873, 0.0588]),
                                ("NORMAL", 12, "VEC3", [-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]),
                                ("TEXTURE", 24, "U16VEC2", [0, 0], [65535, 65535])]]
    patch = GeometryPatch(attributes=attributes, vertex_count=35947, type="TRIANGLES", material=MaterialID(0, 0),
                          indices=_Record(view=BufferViewID(1, 0), count=208353, offset=0, stride=0, format="U32"))
    geometry = add(GeometryDelegate, GeometryID(0, 0), name="Bunny Geometry", patches=[patch])

    table = add(TableDelegate, TableID(0, 0), name="Bunny Measurements", meta="",
                methods_list=[method_ids["noo::tbl_subscribe"], method_ids["noo::tbl_insert"]],
                signals_list=signal_ids[:4])
    table.on_new({})
    sun = add(LightDelegate, LightID(0, 0), name="Sun", color=Color(1.0, 0.96, 0.88, 1.0), intensity=2.5,
              point=None, spot=None, directional=_Record(range=-1.0))
    sun.on_new({})

    transform = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.25, 0.0, -0.4, 1.0]
    entity_methods = [method_ids["noo::set_position"], method_ids["noo::activate"]]
    bunny = add(EntityDelegate, EntityID(0, 0), name="Stanford Bunny", transform=transform,
                np_transform=np.array(transform).reshape(4, 4),
                render_rep=_Record(mesh=GeometryID(0, 0), instances=_Record(view=BufferViewID(2, 0))),
                geometry_delegate=geometry, num_instances=10, table_delegate=table, light_delegates=[sun],
                methods_list=entity_methods, signals_list=[signal_ids[4]],
                method_delegates=[client.state[m] for m in entity_methods],
                signal_delegates=[client.state[signal_ids[4]]])
    plot = add(EntityDelegate, EntityID(1, 0), name="Measurement Plot", transform=None, render_rep=None,
               geometry_delegate=None, table_delegate=table, light_delegates=[], methods_list=[],
               signals_list=[], method_delegates=[], signal_delegates=[])
    document = DocumentDelegate(client, name="Document", methods_list=list(method_ids.values())[:5],
                                signals_list=signal_ids)
    client.state["document"] = document
    return {"entities": {e.name: e for e in (bunny, plot)}, "document": document, "method_ids": method_ids,
            "texture": image}


# ---- original
# The application's interface code, as published.

@dataclass
class FormatInfo:
    """Information about a format

    Helpful for mapping between noodle and moderngl formats
    """
    num_components: int
    format: str
    size: int  # in bytes


@dataclass
class ChangeTracker:
    """Tracks changes to an entity's transform"""
    translation: bool
    rotation: bool
    scale: bool

    def __init__(self):
        self.translation = False
        self.rotation = False
        self.scale = False

    def reset(self):
        self.translation = False
        self.rotation = False
        self.scale = False


# (num components, format per component, size per component)
FORMAT_MAP = {
    "U8": FormatInfo(1, 'u1', 1),
    "U16": FormatInfo(1, 'u2', 2),
    "U32": FormatInfo(1, 'u4', 4),
    "U16VEC2": FormatInfo(2, 'u2', 2),
    "U8VEC4": FormatInfo(4, 'u1', 1),
    "VEC2": FormatInfo(2, 'f', 4),
    "VEC3": FormatInfo(3, 'f', 4),
    "VEC4": FormatInfo(4, 'f', 4)
}

NP_FORMAT_MAP = {
    "U8": np.int8,
    "U16": np.int16,
    "U32": np.int32,
    "U8VEC4": np.int8,
    "U16VEC2": np.int16,
    "VEC2": np.single,
    "VEC3": np.single,
    "VEC4": np.single,
    "MAT3": np.single,
    "MAT4": np.single
}

MODE_MAP = {
    "TRIANGLES": moderngl.TRIANGLES,
    "POINTS": moderngl.POINTS,
    "LINES": moderngl.LINES,
    "LINE_LOOP": moderngl.LINE_LOOP,
    "LINE_STRIP": moderngl.LINE_STRIP,
    "TRIANGLE_STRIP": moderngl.TRIANGLE_STRIP
}

# Editor hint -> gui component, parameters to gui component, default values for the input
HINT_MAP = {
    "noo::any": (imgui.core.input_text, ("Any", 256), ""),
    "noo::text": (imgui.core.input_text, ("Text", 256), ""),
    "noo::integer": (imgui.core.input_int, "Int", ""),
    "noo::real": (imgui.core.input_float, ["Real"], 1.0),
    "noo::array": (imgui.core.input_text, ["[Array]", 256], ["[]"]),
    "noo::map": (imgui.core.input_text, ["{dict}", "{}", 256]),
    "noo::any_id": (imgui.core.input_int2, ["Id"], [0, 0]),
    "noo::entity_id": (imgui.core.input_int2, ["Entity Id"], [0, 0]),
    "noo::table_id": (imgui.core.input_int2, ["Table Id"], [0, 0]),
    "noo::plot_id": (imgui.core.input_int2, ["Plot Id"], [0, 0]),
    "noo::method_id": (imgui.core.input_int2, ["Method Id"], [0, 0]),
    "noo::signal_id": (imgui.core.input_int2, ["Signal Id"], [0, 0]),
    "noo::image_id": (imgui.core.input_int2, ["Image Id"], [0, 0]),
    "noo::sampler_id": (imgui.core.input_int2, ["Sampler Id"], [0, 0]),
    "noo::texture_id": (imgui.core.input_int2, ["Texture Id"], [0, 0]),
    "noo::material_id": (imgui.core.input_int2, ["Material Id"], [0, 0]),
    "noo::light_id": (imgui.core.input_int2, ["Light Id"], [0, 0]),
    "noo::buffer_id": (imgui.core.input_int2, ["Buffer Id"], [0, 0]),
    "noo::bufferview_id": (imgui.core.input_int2, ["Buffer View Id"], [0, 0]),
    "noo::range(a,b,c)": (imgui.core.input_float3, ["Range (a->b) step by c", 0, 0, 0]),
}


class MethodDelegate(Method):
    """Delegate representing a method which can be invoked on the server

    Attributes:
        client (client object): 
            client delegate is a part of
    """
    current_args: Optional[dict] = {}

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.text(self.name)

    def invoke_rep(self, on_delegate=None):

        # Main Method Rep
        if imgui.button(f"Invoke {self.name}"):

            # Invoke method if no args, otherwise open popup for arg input
            if self.arg_doc:
                imgui.open_popup(f"Invoke {self.name}")
            else:
                self.client.invoke_method(self.name, [], context=get_context(on_delegate))

        # Add more description to main window
        imgui.core.push_text_wrap_pos()
        imgui.text(f"Docs: {self.doc}")
        imgui.core.pop_text_wrap_pos()
        imgui.separator()

        # Popup window
        if imgui.begin_popup(f"Invoke {self.name}"):

            imgui.text("Input Arguments")
            imgui.separator()
            for arg in self.arg_doc:
                imgui.text(arg.name.upper())

                # Get input block from state or get default vals from map
                component, parameters, vals = self.current_args.get(arg.name, (None, None, None))
                if not component:
                    try:
                        hint = arg.editor_hint if arg.editor_hint else "noo::any"
                        component, parameters, vals = HINT_MAP[hint]
                    except Exception:
                        raise Exception(f"Invalid Hint for {arg.name} arg")

                # Render GUI component from parameters and vals
                label, rest = parameters[0], parameters[1:]
                if isinstance(vals, list):
                    changed, values = component(label, *vals, *rest)
                else:
                    changed, values = component(f"{label} for {arg.name}", vals, *rest)

                if changed:
                    print(f"Changed {arg.name} to {values}")

                self.current_args[arg.name] = (component, parameters, values)
                imgui.text(arg.doc)
                imgui.separator()

            if imgui.button("Submit"):

                # Get vals and convert type if applicable
                final_vals = []
                for arg in self.current_args.values():
                    value = arg[2]
                    try:
                        clean_val = json.loads(value)
                    except Exception:
                        clean_val = value
                    final_vals.append(clean_val)

                context = get_context(on_delegate)
                logging.info(f"Invoking the method: {self.name} w/ args: {final_vals}")
                self.client.invoke_method(self.name, final_vals, context=context)
            imgui.end_popup()


class SignalDelegate(Signal):
    """Delegate representing a signal coming from the server

    Attributes:
        client (Client): 
            client delegate is a part of
    """

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.text(f"{self.name}")


class TableDelegate(Table):
    """Delegate representing a table

    Each table delegate corresponds with a table on the server
    To use the table, you must first subscribe 

    Attributes:
        client (Client): 
            weak ref to client to invoke methods and such
        selections (dict): 
            mapping of name to selection object
        signals (signals): 
            mapping of signal name to function
        name (str): 
            name of the table
        id (list): 
            id group for delegate in state and table on server
    """

    method_delegates: list = []
    signal_delegates: list = []

    def on_new(self, message: dict):
        self.method_delegates = [self.client.get_delegate(id) for id in self.methods_list]
        self.signal_delegates = [self.client.get_delegate(id) for id in self.signals_list]

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if not expanded:
            imgui.unindent()
            return

        imgui.text(f"Attached Methods: {self.methods_list}")
        if self.method_delegates:
            for method in self.method_delegates:
                method.invoke_rep(self)

        imgui.text(f"Attached Signals: {self.signals_list}")
        if self.signal_delegates:
            for signal in self.signal_delegates:
                signal.gui_rep()
        imgui.unindent()


class DocumentDelegate(Document):

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.text(f"{self.name}")
        imgui.text("Methods")
        for method in self.methods_list:
            self.client.get_delegate(method).gui_rep()


class EntityDelegate(Entity):
    """Delegate for overarching entities
    
    Can be container for storing meshes, lights, or plots

    In the scene, this is implemented with a moderngl-window node. This node has a local and global matrix which
    are updated to reflect the entities transform. The node also has a list of children which contain patches for
    the meshes. If the entity has a mesh, a version is stored in the entities node to use as a ghost preview. Another
    is stored in the child node. This may misbehave with multiple patches, but for now it works well enough.

    Lights are attached to the scene and updated with the entity's transform.

    !!! note

        All transforms should be column major order (OpenGL style). This is not the same as the
        numpy default row major, so be careful when using numpy arrays. Transposing then multiplying
        is the same as swapping the order, so many times you'll see the order swapped.
    
    Attributes:
        name (str): Name of the entity, defaults to 'No-Name Entity'
    """

    node: Optional[mglw.scene.Node] = None
    patch_nodes: list = []
    light_delegates: list[LightDelegate] = []
    geometry_delegate: Optional[GeometryDelegate] = None
    methods_list: Optional[List[MethodID]] = []
    signals_list: Optional[List[SignalID]] = []
    method_delegates: Optional[list[MethodDelegate]] = None
    signal_delegates: Optional[list[SignalDelegate]] = None
    table_delegate: Optional[TableDelegate] = None
    num_instances: Optional[int] = 0
    np_transform: Optional[np.ndarray] = np.eye(4)

    # These correspond to current state / preview
    translation: Optional[np.ndarray] = np.array([0.0, 0.0, 0.0])
    scale: Optional[np.ndarray] = np.array([1.0, 1.0, 1.0])
    changed: Optional[ChangeTracker] = ChangeTracker()

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if not expanded:
            imgui.unindent()
            return

        if self.geometry_delegate:
            self.geometry_delegate.gui_rep()
            if self.render_rep.instances:
                self.client.get_delegate(self.render_rep.instances.view).gui_rep()
            imgui.text(f"Num Instances: {self.num_instances}")
        if self.table_delegate:
            self.table_delegate.gui_rep()
        if self.light_delegates:
            for light in self.light_delegates:
                light.gui_rep()

        if self.transform is not None:
            imgui.text(f"Transform: {self.np_transform}")

        imgui.text(f"Attached Methods: {self.methods_list}")
        if self.method_delegates:
            for method in self.method_delegates:
                method.invoke_rep(self)

        imgui.text(f"Attached Signals: {self.signals_list}")
        if self.signal_delegates:
            for signal in self.signal_delegates:
                signal.gui_rep()
        imgui.unindent()



class PlotDelegate(Plot):

    method_delegates: list = []
    signal_delegates: list = []

    def on_new(self, message: dict):
        self.method_delegates = [self.client.get_delegate(id) for id in self.methods_list]
        self.signal_delegates = [self.client.get_delegate(id) for id in self.signals_list]

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if not expanded:
            imgui.unindent()
            return

        imgui.text(f"Attached Methods: {self.methods_list}")
        if self.method_delegates:
            for method in self.method_delegates:
                method.invoke_rep(self)

        imgui.text(f"Attached Signals: {self.signals_list}")
        if self.signal_delegates:
            for signal in self.signal_delegates:
                signal.gui_rep()
        imgui.unindent()



class GeometryDelegate(Geometry):

    def patch_gui_rep(self, patch: GeometryPatch):
        """Rep for patches to be nested in GUI"""
        imgui.text("Attributes")
        for attribute in patch.attributes:
            imgui.indent()
            imgui.text(attribute.semantic)
            imgui.text(f"From buffer {attribute.view}")
            expanded, visible = imgui.collapsing_header(f"More Info for {attribute.semantic}", visible=True)
            if expanded:
                imgui.text(f"Channel: {attribute.channel}")
                imgui.text(f"Offset: {attribute.offset}")
                imgui.text(f"Stride: {attribute.stride}")
                imgui.text(f"Format: {attribute.format}")
                imgui.text(f"Min Value: {attribute.minimum_value}")
                imgui.text(f"Max Value: {attribute.maximum_value}")
                imgui.text(f"Normalized: {attribute.normalized}")
            imgui.unindent()

        imgui.separator()
        imgui.text("Index Info")
        index = patch.indices
        index_view = self.client.get_delegate(index.view)
        index_view.gui_rep()
        imgui.text(f"Count: {index.count}")
        imgui.text(f"Offset: {index.offset}")
        imgui.text(f"Stride: {index.stride}")
        imgui.text(f"Format: {index.format}")
        imgui.separator()

        if patch.material:
            self.client.get_delegate(patch.material).gui_rep()

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:

            imgui.indent()
            for patch in self.patches:
                self.patch_gui_rep(patch)
            imgui.unindent()

        imgui.unindent()



class LightDelegate(Light):
    """Delegate to store basic info associated with that light"""

    light_basics: dict = {}

    def on_new(self, message: dict):

        # Add info based on light type
        color = self.color
        if self.point:
            light_type = 0
            info = (self.intensity, self.point.range, 0.0, 0.0)
        elif self.spot:
            light_type = 1
            info = (self.intensity, self.spot.range, self.spot.inner_cone_angle_rad, self.spot.outer_cone_angle_rad)
        else:
            light_type = 2
            info = (self.intensity, self.directional.range, 0.0, 0.0)

        # Arrange info into dict to store
        self.light_basics = {
            "color": color.as_rgb_tuple(alpha=True),
            "ambient": (.1, .1, .1),
            "type": light_type,
            "info": info,
        }

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:
            for key, val in self.light_basics.items():
                imgui.text(f"{key.upper()}: {val}")
        imgui.unindent()



class MaterialDelegate(Material):
    """Delegate representing a Noodles Material"""

    texture_delegate: TextureDelegate = None
    color: tuple = None
    mglw_material: mglw.scene.Material = None

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:
            imgui.text(f"Color: {self.color}")
            self.texture_delegate.gui_rep() if self.texture_delegate else imgui.text(f"No Texture")
        imgui.unindent()



class ImageDelegate(Image):

    size: tuple = (0, 0)
    components: int = None
    bytes: bytes = None
    texture_id: int = None
    component_map: dict = {
        "RGB": 3,
        "RGBA": 4
    }

    def gui_rep(self):
        """Representation to be displayed in GUI"""

        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:
            imgui.image(self.texture_id, *self.size)
            imgui.text(f"Size: {self.size}")
            imgui.text(f"Components: {self.components}")
        imgui.unindent()



class TextureDelegate(Texture):

    image_delegate: ImageDelegate = None
    sampler_delegate: SamplerDelegate = None
    mglw_texture: moderngl.Texture = None

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:
            self.image_delegate.gui_rep()
            self.sampler_delegate.gui_rep() if self.sampler else imgui.text(f"No Sampler")
        imgui.unindent()



class SamplerDelegate(Sampler):

    rep_x: bool = None
    rep_y: bool = None
    mglw_sampler: moderngl.Sampler = None

    FILTER_MAP: dict = {
        "NEAREST": moderngl.NEAREST,
        "LINEAR": moderngl.LINEAR,
        "LINEAR_MIPMAP_LINEAR": moderngl.LINEAR_MIPMAP_LINEAR,
    }

    SAMPLER_MODE_MAP: dict = {
        "CLAMP_TO_EDGE": False,
        "REPEAT": True,
        "MIRRORED_REPEAT": True  # This is off but mglw only allows for boolean
    }

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:
            imgui.text(f"Min Filter: {self.min_filter}")
            imgui.text(f"Mag Filter: {self.mag_filter}")
            imgui.text(f"Repeat X: {self.rep_x}")
            imgui.text(f"Repeat Y: {self.rep_y}")
        imgui.unindent()



class BufferDelegate(Buffer):
    """Stores Buffer Info for Easier Access"""

    bytes: bytes = None

    def gui_rep(self):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{self.name} {self.id.slot, self.id.gen}", visible=True)
        if expanded:
            imgui.text(f"Size: {self.size} bytes")
            imgui.text(f"Bytes: {self.bytes[:4]}...{self.bytes[-4:]}")
        imgui.unindent()



class BufferViewDelegate(BufferView):
    """Stores pointer to buffer for easier access"""

    buffer_delegate: BufferDelegate = None

    def on_new(self, message: dict):
        self.buffer_delegate: BufferDelegate = self.client.get_delegate(self.source_buffer)

    def gui_rep(self, description=""):
        """Representation to be displayed in GUI"""
        imgui.indent()
        expanded, visible = imgui.collapsing_header(f"{description}{self.name} {self.id.slot, self.id.gen}",
                                                    visible=True)
        if expanded:
            self.buffer_delegate.gui_rep()
            imgui.text(f"Type: {self.type}")
            imgui.text(f"Offset: {self.offset}")
            imgui.text(f"Length: {self.length}")
        imgui.unindent()


delegate_map = {
    Entity: EntityDelegate,
    Table: TableDelegate,
    Plot: PlotDelegate,
    Signal: SignalDelegate,
    Method: MethodDelegate,
    Material: MaterialDelegate,
    Geometry: GeometryDelegate,
    Light: LightDelegate,
    Image: ImageDelegate,
    Texture: TextureDelegate,
    Sampler: SamplerDelegate,
    Buffer: BufferDelegate,
    BufferView: BufferViewDelegate,
    Document: DocumentDelegate
}


SPECIFIER_MAP = {
    penne.MethodID: "Methods",
    penne.SignalID: "Signals",
    penne.TableID: "Tables",
    penne.PlotID: "Plots",
    penne.EntityID: "Entities",
    penne.MaterialID: "Materials",
    penne.GeometryID: "Geometries",
    penne.LightID: "Lights",
    penne.ImageID: "Images",
    penne.TextureID: "Textures",
    penne.SamplerID: "Samplers",
    penne.BufferID: "Buffers",
    penne.BufferViewID: "Buffer Views",
    None: "Document"
}


class Window(mglw.WindowConfig):
    """Base Window with built-in 3D camera support
    
    Most work happens in the render function which is called every frame
    """

    gl_version = (3, 3)
    aspect_ratio = 16 / 9
    title = "Orzo Window"
    resizable = True
    client = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Set Up Camera
        self.camera = mglw.scene.camera.KeyboardCamera(self.wnd.keys, aspect_ratio=self.wnd.aspect_ratio)
        self.camera.projection.update(near=0.1, far=1000.0)  # Range where camera will cutoff
        self.camera.mouse_sensitivity = 0.1
        self.camera.velocity = 3.0
        self.camera.zoom = 2.5
        self.camera_position = [0.0, 0.0, 0.0]

        # Window Options
        self.wnd.mouse_exclusivity = True
        self.camera_enabled = True

        # Store Light Info
        self.lights = {}  # light_id: light_info
        self.default_lighting = True

        # Store shader settings
        self.shininess = DEFAULT_SHININESS
        self.spec_strength = DEFAULT_SPEC_STRENGTH

        self.address = "ws://localhost:50000"
        self.client_needs_shutdown = False
        self.args = {}
        self.selected_entity = None  # Current entity that is selected
        self.selected_instance = None  # Number instance that is selected
        self.rotating = False  # Flag for rotating entity on drag
        self.active_widget = None  # String for active widget type
        self.widgets_align_local = 0  # Whether widgets should be axis aligned or local
        self.translate_widgets = True  # Flags for enabling and disabling widgets
        self.rotate_widgets = True
        self.scale_widgets = True
        self.origin_centered = 0  # Where transforms like rotations should be centered

        # Flag for rendering bounding spheres on mesh, can be toggled in GUI
        self.draw_bs = False

        # Set up skybox
        self.skybox_on = True

    def close(self):
        if self.client_needs_shutdown:
            self.client.shutdown()

    def render_login(self):
        imgui.begin("Connect to Server")
        imgui.text("Enter Websocket Address")
        changed, self.address = imgui.input_text("Address", self.address, 256)
        if imgui.button("Connect"):
            self.client = penne.Client(self.address, delegate_map)
            self.client.thread.start()  # Starts websocket connection in new thread
            self.client.connection_established.wait()
            self.client_needs_shutdown = True
        imgui.end()

        # Scene Info
        self.render_scene_info()

    def render_scene_info(self):
        # Scene Info
        imgui.begin("Basic Info")
        imgui.text(f"Camera Position: {self.camera_position}")
        imgui.text(f"Press 'Space' to toggle camera/GUI")
        imgui.text(f"Click and drag an entity to move it")
        imgui.text(f"Hold 'r' while dragging to rotate an entity")
        _, self.draw_bs = imgui.checkbox("Show Bounding Spheres", self.draw_bs)
        imgui.end()

    def render_document(self):
        imgui.begin("Document")
        document = self.client.state["document"]

        # Methods
        imgui.text(f"Methods")
        imgui.separator()
        for method_id in document.methods_list:
            method = self.client.get_delegate(method_id)
            method.invoke_rep()

        # Signals
        imgui.text(f"Signals")
        imgui.separator()
        for signal_id in document.signals_list:
            signal = self.client.get_delegate(signal_id)
            signal.gui_rep()
        imgui.end()

    def update_gui(self):

        state = self.client.state

        # Main Menu
        if imgui.begin_main_menu_bar():

            if imgui.begin_menu("State", True):
                for id_type in penne.id_map.values():

                    expanded, visible = imgui.collapsing_header(f"{SPECIFIER_MAP[id_type]}", visible=True)
                    if not expanded:
                        continue

                    select_components = [component for id, component in state.items() if type(id) is id_type]
                    for delegate in select_components:
                        delegate.gui_rep()
                imgui.end_menu()
            if imgui.begin_menu("File", True):

                clicked_quit, selected_quit = imgui.menu_item("Quit", 'Cmd+Q', False, True)
                if clicked_quit:
                    self.close()
                imgui.end_menu()
            if imgui.begin_menu("Settings", True):

                # Bboxes
                clicked, self.draw_bs = imgui.checkbox("Show Bounding Spheres", self.draw_bs)

                # Skybox
                clicked, self.skybox_on = imgui.checkbox("Use Skybox", self.skybox_on)

                # Camera Settings
                imgui.menu_item("Camera Settings", None, False, True)
                changed, speed = imgui.slider_float("Speed", self.camera.velocity, 0.0, 10.0, format="%.0f")
                if changed:
                    self.camera.velocity = speed

                changed, sensitivity = imgui.slider_float("Sensitivity", self.camera.mouse_sensitivity, 0.0, 1.0)
                if changed:
                    self.camera.mouse_sensitivity = sensitivity

                # Shader Settings
                imgui.menu_item("Shader Settings", None, False, True)
                shininess = self.shininess
                spec = self.spec_strength
                changed, shininess = imgui.slider_float("Shininess", shininess, 0.0, 100.0, format="%.0f",
                                                        power=1.0)
                if changed:
                    self.shininess = shininess

                changed, spec = imgui.slider_float("Specular Strength", spec, 0.0, 1.0, power=1.0)
                if changed:
                    self.spec_strength = spec

                # Lighting Settings
                imgui.menu_item("Lighting Settings", None, False, True)
                changed, self.default_lighting = imgui.checkbox("Default Lighting", self.default_lighting)

                # Widget Settings
                imgui.menu_item("Widget Settings", None, False, True)

                # Toggle which are active
                changed_t, self.translate_widgets = imgui.checkbox("Movement Widgets", self.translate_widgets)
                changed_r, self.rotate_widgets = imgui.checkbox("Rotation Widgets", self.rotate_widgets)
                changed_s, self.scale_widgets = imgui.checkbox("Scaling Widgets", self.scale_widgets)
                if self.active_widget is not None and (changed_t or changed_r or changed_s):
                    self.remove_widgets()
                    self.add_widgets()

                # Toggle alignment
                clicked, self.widgets_align_local = imgui.combo(
                    "Widget Alignment", self.widgets_align_local, ["Global", "Local"]
                )
                if clicked and self.selected_entity:
                    preview = self.selected_entity.node.matrix_global
                    old = self.selected_entity.node.children[0].matrix_global
                    self.update_widgets(old, preview)

                # Toggle origin
                clicked, self.origin_centered = imgui.combo(
                    "Transformation Origin", self.origin_centered, ["Center of Mesh", "Object Origin"]
                )

                imgui.end_menu()
            imgui.end_main_menu_bar()

        self.render_scene_info()

        # Render Document Methods and Signals or selection
        if self.selected_entity is None:
            self.render_document()
        else:
            imgui.begin("Selection")
            self.selected_entity.gui_rep()
            imgui.text(f"Instance: {self.selected_instance}")
            imgui.end()


# ---- bridge
# Builds the window and the scene once; each frame copies STATE in, runs the frame's GUI the way Window.render does,
# and copies back what it changed. Delegate headers keep their open state inside ImGui: an opener in front of
# each gui_rep sets it from STATE, the way a click would have left it.

_app = {}


def _opener(delegate):
    method = delegate.gui_rep

    def gui_rep(*args):
        imgui.set_next_item_open(delegate.name in STATE["expanded"], imgui.ALWAYS)
        return method(*args)
    delegate.gui_rep = gui_rep


def _popup(method):
    """Opens the method's argument pop up when STATE names it, beside the window, and notes when it closes."""
    invoke_rep = method.invoke_rep
    title = f"Invoke {method.name}"

    def opened(on_delegate=None):
        if STATE["invoke"] == method.name and method.arg_doc and not imgui.is_popup_open(title):
            imgui.open_popup(title)
        imgui.set_next_window_position(560, 160, imgui.ALWAYS)
        invoke_rep(on_delegate)
        _app["popups"][method.name] = imgui.is_popup_open(title)
    method.invoke_rep = opened


def _build():
    window = Window()
    client = _Client()
    data = _scene(client)
    for delegate in client.state.values():
        if hasattr(delegate, "gui_rep") and not isinstance(delegate, (DocumentDelegate, SignalDelegate)):
            if not isinstance(delegate, MethodDelegate):
                _opener(delegate)
        if isinstance(delegate, MethodDelegate):
            _popup(delegate)
    _app.update(window=window, client=client, popups={}, **data)
    return _app


def draw():
    app = _app or _build()
    window, client, document = app["window"], app["client"], app["document"]
    app["texture"].texture_id = IMAGE.get("albedo", 0)

    window.client = client if STATE["connected"] else None
    window.address = str(STATE["address"])
    window.draw_bs = bool(STATE["draw_bs"])
    position = (list(STATE["camera_position"]) + [0.0, 0.0, 0.0])[:3]
    window.camera_position = np.array(position, dtype=np.float32)
    document.methods_list = [app["method_ids"][m] for m in dict.fromkeys(STATE["methods"]) if m in app["method_ids"]]
    window.selected_entity = app["entities"].get(STATE["selected"])
    window.selected_instance = 3 if window.selected_entity is not None else None

    # The windows open where the saved imgui.ini of a session left them.
    imgui.set_window_position_labeled("Basic Info", 16, 32, imgui.ALWAYS)
    imgui.set_window_position_labeled("Connect to Server", 16, 160, imgui.ALWAYS)
    for name in ("Document", "Selection"):
        imgui.set_window_position_labeled(name, 16, 160, imgui.ALWAYS)
        imgui.set_window_size_named(name, 520, 545, imgui.ALWAYS)

    app["popups"].clear()
    if window.client is None:                               # Window.render, without the scene
        window.render_login()
    else:
        window.update_gui()

    STATE["address"] = window.address
    STATE["draw_bs"] = window.draw_bs
    if STATE["invoke"] and STATE["invoke"] in app["popups"] and not app["popups"][STATE["invoke"]]:
        if client.state[app["method_ids"][STATE["invoke"]]].arg_doc:
            STATE["invoke"] = ""                            # the pop up was closed
