"""Hazelnut: the editor of the Hazel game engine, its Scene Hierarchy, Properties and Content Browser panels.

Ported from https://github.com/TheCherno/Hazel at 1feb705, Hazelnut/src/Panels/ContentBrowserPanel.cpp,
Hazelnut/src/Panels/SceneHierarchyPanel.cpp and Hazel/src/Hazel/UI/UI.h, translated line by line from C++.
Copyright the Hazel authors (Yan Chernikov and contributors). Apache License 2.0: the text is in the LICENSE beside this file.
"""
import enum

import meltygui_imgui as imgui      # the original reaches it as ImGui::

TITLE = "Hazelnut"
SIZE = (1280, 720)
STATE = {
    "entities": 12,             # how many of the scene's entities the hierarchy lists
    "selected": "Player",       # the selected entity, by its tag: the Properties panel shows its components
    "running": False,           # Scene::IsRunning: the Script component shows the live instance's fields
    "player_speed": 3.5,        # the Player script's Speed field
    "body_type": "Dynamic",     # the Player's Rigidbody 2D type
    "folder": "",               # the Content Browser's directory, under Assets
    "thumbnail_size": 128.0,    # Content Browser: thumbnail size (sets the column count)
    "padding": 16.0,            # Content Browser: padding between cells
}

FONTS = {"bold": ("sans-bold", 18), "regular": ("sans", 18)}    # ImGuiLayer: OpenSans Bold is Fonts[0], Regular the default
FONT = {}
IMAGES = {"DirectoryIcon": (256, 256), "FileIcon": (256, 256)}
IMAGE = {}

# ---- stand-ins
# What the panels get from the engine: glm, the entity registry and its components, the camera, the
# script engine, the project's asset folder and textures. Fixed data for a 2D physics sandbox scene.


class vec(list):                # glm::vec2 / vec3 / vec4
    x = property(lambda s: s[0], lambda s, v: s.__setitem__(0, v))
    y = property(lambda s: s[1], lambda s, v: s.__setitem__(1, v))
    z = property(lambda s: s[2], lambda s, v: s.__setitem__(2, v))
    w = property(lambda s: s[3], lambda s, v: s.__setitem__(3, v))


class glm:
    @staticmethod
    def degrees(v):
        return vec(c * 57.29577951308232 for c in v) if isinstance(v, list) else v * 57.29577951308232

    @staticmethod
    def radians(v):
        return vec(c * 0.017453292519943295 for c in v) if isinstance(v, list) else v * 0.017453292519943295

    @staticmethod
    def value_ptr(v):
        return v


def HZ_WARN(*args):
    pass


class TypeInfo:
    def __init__(self, T):
        self.T = T

    def hash_code(self):        # a fixed number per component type
        h = 5381
        for ch in self.T.__name__:
            h = (h * 33 + ord(ch)) & 0xFFFFFFFF
        return h


def typeid(T):
    return TypeInfo(T)


class Texture2D:
    def __init__(self, path):
        self.path = path

    @staticmethod
    def Create(path):
        return Texture2D(path)

    def GetRendererID(self):
        name = self.path.rsplit("/", 1)[-1].split(".")[0]
        return IMAGE.get(name, 0)

    def IsLoaded(self):
        return self.path.endswith(".png")


class SceneCamera:
    class ProjectionType(enum.IntEnum):
        Perspective = 0
        Orthographic = 1

    def __init__(self):
        self.m_ProjectionType = SceneCamera.ProjectionType.Orthographic
        self.m_PerspectiveFOV = glm.radians(45.0)
        self.m_PerspectiveNear, self.m_PerspectiveFar = 0.01, 1000.0
        self.m_OrthographicSize = 10.0
        self.m_OrthographicNear, self.m_OrthographicFar = -1.0, 1.0

    def GetProjectionType(self): return self.m_ProjectionType
    def SetProjectionType(self, t): self.m_ProjectionType = t
    def GetPerspectiveVerticalFOV(self): return self.m_PerspectiveFOV
    def SetPerspectiveVerticalFOV(self, v): self.m_PerspectiveFOV = v
    def GetPerspectiveNearClip(self): return self.m_PerspectiveNear
    def SetPerspectiveNearClip(self, v): self.m_PerspectiveNear = v
    def GetPerspectiveFarClip(self): return self.m_PerspectiveFar
    def SetPerspectiveFarClip(self, v): self.m_PerspectiveFar = v
    def GetOrthographicSize(self): return self.m_OrthographicSize
    def SetOrthographicSize(self, v): self.m_OrthographicSize = v
    def GetOrthographicNearClip(self): return self.m_OrthographicNear
    def SetOrthographicNearClip(self, v): self.m_OrthographicNear = v
    def GetOrthographicFarClip(self): return self.m_OrthographicFar
    def SetOrthographicFarClip(self, v): self.m_OrthographicFar = v


class TagComponent:
    def __init__(self, tag=""):
        self.Tag = tag


class TransformComponent:
    def __init__(self, translation=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
        self.Translation = vec(translation)
        self.Rotation = vec(rotation)
        self.Scale = vec(scale)


class SpriteRendererComponent:
    def __init__(self, color=(1.0, 1.0, 1.0, 1.0), texture=None, tiling=1.0):
        self.Color = vec(color)
        self.Texture = texture
        self.TilingFactor = tiling


class CircleRendererComponent:
    def __init__(self, color=(1.0, 1.0, 1.0, 1.0), thickness=1.0, fade=0.005):
        self.Color = vec(color)
        self.Thickness = thickness
        self.Fade = fade


class CameraComponent:
    def __init__(self):
        self.Camera = SceneCamera()
        self.Primary = True     # TODO: think about moving to Scene
        self.FixedAspectRatio = False


class ScriptComponent:
    def __init__(self, class_name=""):
        self.ClassName = class_name


class Rigidbody2DComponent:
    class BodyType(enum.IntEnum):
        Static = 0
        Dynamic = 1
        Kinematic = 2

    def __init__(self, body_type=0, fixed_rotation=False):
        self.Type = Rigidbody2DComponent.BodyType(body_type)
        self.FixedRotation = fixed_rotation


class BoxCollider2DComponent:
    def __init__(self, size=(0.5, 0.5), friction=0.5, restitution=0.0):
        self.Offset = vec((0.0, 0.0))
        self.Size = vec(size)
        self.Density = 1.0
        self.Friction = friction
        self.Restitution = restitution
        self.RestitutionThreshold = 0.5


class CircleCollider2DComponent:
    def __init__(self, radius=0.5, restitution=0.0):
        self.Offset = vec((0.0, 0.0))
        self.Radius = radius
        self.Density = 1.0
        self.Friction = 0.5
        self.Restitution = restitution
        self.RestitutionThreshold = 0.5


class TextComponent:
    def __init__(self, text=""):
        self.TextString = text
        self.Color = vec((1.0, 1.0, 1.0, 1.0))
        self.Kerning = 0.0
        self.LineSpacing = 0.0


class Registry:                 # entt::registry: each() visits the newest entity first
    def __init__(self):
        self.components = {}    # handle -> {type: component}
        self.alive = []
        self.shown = None       # the bridge limits how many are listed

    def each(self, func):
        for handle in list(reversed(self.alive))[:self.shown]:
            func(handle)


class Scene:
    def __init__(self):
        self.m_Registry = Registry()
        self.m_IsRunning = False
        self.next = 1

    def CreateEntity(self, name):
        handle = self.next
        self.next += 1
        self.m_Registry.alive.append(handle)
        self.m_Registry.components[handle] = {TagComponent: TagComponent(name)}
        return Entity(handle, self)

    def DestroyEntity(self, entity):
        self.m_Registry.alive.remove(entity.m_EntityHandle)

    def IsRunning(self):
        return self.m_IsRunning


class Entity:
    def __init__(self, handle=0, scene=None):
        self.m_EntityHandle = handle
        self.m_Scene = scene

    def HasComponent(self, T):
        return T in self.m_Scene.m_Registry.components[self.m_EntityHandle]

    def GetComponent(self, T):
        return self.m_Scene.m_Registry.components[self.m_EntityHandle][T]

    def AddComponent(self, T, *args):
        component = T(*args)
        self.m_Scene.m_Registry.components[self.m_EntityHandle][T] = component
        return component

    def RemoveComponent(self, T):
        del self.m_Scene.m_Registry.components[self.m_EntityHandle][T]

    def GetUUID(self):
        return 0x5EED0000 + self.m_EntityHandle

    def __bool__(self):
        return self.m_EntityHandle != 0

    def __int__(self):
        return self.m_EntityHandle

    def __eq__(self, other):
        return self.m_EntityHandle == other.m_EntityHandle and self.m_Scene is other.m_Scene


class ScriptFieldType(enum.IntEnum):
    None_ = 0
    Float = 1
    Double = 2
    Bool = 3


class ScriptField:
    def __init__(self, name="", field_type=ScriptFieldType.None_):
        self.Name = name
        self.Type = field_type


class ScriptFieldInstance:
    def __init__(self, field=None, value=0.0):
        self.Field = field
        self.value = value

    def GetValue(self):
        return self.value

    def SetValue(self, value):
        self.value = value


class ScriptClass:
    def __init__(self, fields):
        self.fields = {name: ScriptField(name, t) for name, t in sorted(fields.items())}   # std::map: by name

    def GetFields(self):
        return self.fields


class ScriptInstance:
    def __init__(self, script_class, values):
        self.script_class = script_class
        self.values = values

    def GetScriptClass(self):
        return self.script_class

    def GetFieldValue(self, name):
        return self.values.get(name, 0.0)

    def SetFieldValue(self, name, value):
        self.values[name] = value


class ScriptEngine:
    classes = {
        "Sandbox.Player": ScriptClass({"Speed": ScriptFieldType.Float, "Time": ScriptFieldType.Float,
                                       "JumpForce": ScriptFieldType.Float}),
        "Sandbox.Camera": ScriptClass({"DistanceFromPlayer": ScriptFieldType.Float}),
    }
    field_maps = {}             # entity uuid -> {name: ScriptFieldInstance}
    instances = {}              # entity uuid -> ScriptInstance, while the scene runs

    @staticmethod
    def EntityClassExists(name):
        return name in ScriptEngine.classes

    @staticmethod
    def GetEntityClass(name):
        return ScriptEngine.classes[name]

    @staticmethod
    def GetScriptFieldMap(entity):
        return ScriptEngine.field_maps.setdefault(entity.GetUUID(), {})

    @staticmethod
    def GetEntityScriptInstance(uuid):
        return ScriptEngine.instances.get(uuid)


class filesystem:               # std::filesystem over the fixed asset tree below
    class path:
        def __init__(self, p=""):
            self.p = p.p if isinstance(p, filesystem.path) else str(p)

        def parent_path(self):
            return filesystem.path(self.p.rsplit("/", 1)[0] if "/" in self.p else "")

        def filename(self):
            return filesystem.path(self.p.rsplit("/", 1)[-1])

        def string(self):
            return self.p

        def c_str(self):
            return self.p

        def __truediv__(self, other):
            return filesystem.path(self.p + "/" + filesystem.path(other).p)

        def __eq__(self, other):
            return self.p == filesystem.path(other).p

        def __ne__(self, other):
            return not self == other

    class directory_entry:
        def __init__(self, p, is_dir):
            self.p = p
            self.is_dir = is_dir

        def path(self):
            return self.p

        def is_directory(self):
            return self.is_dir

    @staticmethod
    def directory_iterator(p):
        for name in ASSETS.get(filesystem.path(p).p, []):
            yield filesystem.directory_entry(filesystem.path(p) / name.rstrip("/"), name.endswith("/"))


ASSETS = {
    "SandboxProject/Assets": ["Audio/", "Fonts/", "Scenes/", "Scripts/", "Shaders/", "Textures/",
                              "AssetRegistry.hzr", "Sandbox.hproj"],
    "SandboxProject/Assets/Audio": ["Jump.wav", "Land.wav", "Theme.ogg"],
    "SandboxProject/Assets/Fonts": ["opensans/", "OpenSans-Regular.ttf", "OpenSans-Bold.ttf"],
    "SandboxProject/Assets/Scenes": ["3DExample.hazel", "Example.hazel", "Physics2D.hazel", "PinkCube.hazel",
                                     "Sandbox.hazel"],
    "SandboxProject/Assets/Scripts": ["Binaries/", "Source/", "Sandbox.csproj"],
    "SandboxProject/Assets/Scripts/Source": ["Camera.cs", "Player.cs"],
    "SandboxProject/Assets/Shaders": ["Renderer2D_Circle.glsl", "Renderer2D_Line.glsl", "Renderer2D_Quad.glsl",
                                      "Renderer2D_Text.glsl"],
    "SandboxProject/Assets/Textures": ["Checkerboard.png", "ChernoLogo.png", "RPGpack_sheet_2X.png"],
}


class Project:
    @staticmethod
    def GetAssetDirectory():
        return filesystem.path("SandboxProject/Assets")


def _sandbox_scene():
    scene = Scene()
    e = scene.CreateEntity("Background")
    e.AddComponent(TransformComponent, (0.0, 0.0, -0.5), (0.0, 0.0, 0.0), (32.0, 18.0, 1.0))
    e.AddComponent(SpriteRendererComponent, (0.85, 0.87, 0.9, 1.0), Texture2D("Textures/Checkerboard.png"), 10.0)
    e = scene.CreateEntity("Title")
    e.AddComponent(TransformComponent, (-4.0, 3.5, 0.0))
    text = e.AddComponent(TextComponent, "Hazel 2D\nPhysics Sandbox")
    text.Kerning, text.LineSpacing = 0.02, 0.1
    e = scene.CreateEntity("Platform")
    e.AddComponent(TransformComponent, (4.0, 0.0, 0.0), (0.0, 0.0, 0.2618), (4.0, 0.4, 1.0))
    e.AddComponent(SpriteRendererComponent, (0.55, 0.6, 0.65, 1.0))
    e.AddComponent(Rigidbody2DComponent, 2)
    e.AddComponent(BoxCollider2DComponent)
    e = scene.CreateEntity("Sun")
    e.AddComponent(TransformComponent, (-6.0, 4.0, 0.0), (0.0, 0.0, 0.0), (1.5, 1.5, 1.0))
    e.AddComponent(CircleRendererComponent, (1.0, 0.85, 0.2, 1.0), 1.0, 0.05)
    for i in (4, 3, 2, 1):
        e = scene.CreateEntity("Crate %d" % i)
        e.AddComponent(TransformComponent, (-2.0 + 0.55 * i, -1.5 + 0.5 * (i % 2), 0.0), (0.0, 0.0, 0.05 * i))
        e.AddComponent(SpriteRendererComponent, (0.62, 0.42, 0.22, 1.0))
        e.AddComponent(Rigidbody2DComponent, 1)
        e.AddComponent(BoxCollider2DComponent, (0.5, 0.5), 0.8)
    e = scene.CreateEntity("Ball")
    e.AddComponent(TransformComponent, (1.2, 4.0, 0.0), (0.0, 0.0, 0.0), (0.6, 0.6, 1.0))
    e.AddComponent(CircleRendererComponent, (0.9, 0.3, 0.2, 1.0))
    e.AddComponent(Rigidbody2DComponent, 1)
    e.AddComponent(CircleCollider2DComponent, 0.5, 0.6)
    e = scene.CreateEntity("Ground")
    e.AddComponent(TransformComponent, (0.0, -2.5, 0.0), (0.0, 0.0, 0.0), (20.0, 1.0, 1.0))
    e.AddComponent(SpriteRendererComponent, (0.3, 0.32, 0.35, 1.0))
    e.AddComponent(Rigidbody2DComponent, 0)
    e.AddComponent(BoxCollider2DComponent)
    e = scene.CreateEntity("Player")
    e.AddComponent(TransformComponent, (0.0, 1.5, 0.0))
    e.AddComponent(ScriptComponent, "Sandbox.Player")
    e.AddComponent(SpriteRendererComponent, (0.2, 0.8, 0.3, 1.0))
    e.AddComponent(Rigidbody2DComponent, 1, True)
    e.AddComponent(BoxCollider2DComponent, (0.5, 0.5), 0.5)
    ScriptEngine.GetScriptFieldMap(e)["Speed"] = ScriptFieldInstance(ScriptField("Speed", ScriptFieldType.Float), 3.5)
    ScriptEngine.instances[e.GetUUID()] = ScriptInstance(ScriptEngine.GetEntityClass("Sandbox.Player"),
                                                         {"Speed": 3.5, "Time": 12.84, "JumpForce": 6.0})
    e = scene.CreateEntity("Camera")
    e.AddComponent(TransformComponent, (0.0, 0.0, 10.0))
    e.AddComponent(CameraComponent)
    e.AddComponent(ScriptComponent, "Sandbox.Camera")
    ScriptEngine.instances[e.GetUUID()] = ScriptInstance(ScriptEngine.GetEntityClass("Sandbox.Camera"),
                                                         {"DistanceFromPlayer": 8.0})
    return scene

# ---- original

# --- Hazelnut/src/Panels/ContentBrowserPanel.cpp

padding = 16.0                  # static float padding, in OnImGuiRender
thumbnailSize = 128.0           # static float thumbnailSize, in OnImGuiRender


class ContentBrowserPanel:
    def __init__(self):
        self.m_BaseDirectory = Project.GetAssetDirectory()
        self.m_CurrentDirectory = self.m_BaseDirectory
        self.m_DirectoryIcon = Texture2D.Create("Resources/Icons/ContentBrowser/DirectoryIcon.png")
        self.m_FileIcon = Texture2D.Create("Resources/Icons/ContentBrowser/FileIcon.png")

    def OnImGuiRender(self):
        global padding, thumbnailSize
        imgui.begin("Content Browser")

        if self.m_CurrentDirectory != filesystem.path(self.m_BaseDirectory):
            if imgui.button("<-"):
                self.m_CurrentDirectory = self.m_CurrentDirectory.parent_path()

        cellSize = thumbnailSize + padding

        panelWidth = imgui.get_content_region_available().x
        columnCount = int(panelWidth / cellSize)
        if columnCount < 1:
            columnCount = 1

        imgui.columns(columnCount, None, False)

        for directoryEntry in filesystem.directory_iterator(self.m_CurrentDirectory):
            path = directoryEntry.path()
            filenameString = path.filename().string()

            imgui.push_id(filenameString)
            icon = self.m_DirectoryIcon if directoryEntry.is_directory() else self.m_FileIcon
            imgui.push_style_color(imgui.COLOR_BUTTON, 0, 0, 0, 0)
            imgui.image_button(icon.GetRendererID(), thumbnailSize, thumbnailSize, (0, 1), (1, 0))

            if imgui.begin_drag_drop_source():
                relativePath = filesystem.path(path)
                itemPath = relativePath.c_str()
                imgui.set_drag_drop_payload("CONTENT_BROWSER_ITEM", itemPath.encode())
                imgui.end_drag_drop_source()

            imgui.pop_style_color()
            if imgui.is_item_hovered() and imgui.is_mouse_double_clicked(0):
                if directoryEntry.is_directory():
                    self.m_CurrentDirectory /= path.filename()

            imgui.text_wrapped(filenameString)

            imgui.next_column()

            imgui.pop_id()

        imgui.columns(1)

        _, thumbnailSize = imgui.slider_float("Thumbnail Size", thumbnailSize, 16, 512)
        _, padding = imgui.slider_float("Padding", padding, 0, 32)

        # TODO: status bar
        imgui.end()


# --- Hazelnut/src/Panels/SceneHierarchyPanel.cpp

class SceneHierarchyPanel:
    def __init__(self, context=None):
        self.m_Context = None
        self.m_SelectionContext = Entity()
        if context is not None:
            self.SetContext(context)

    def SetContext(self, context):
        self.m_Context = context
        self.m_SelectionContext = Entity()

    def OnImGuiRender(self):
        imgui.begin("Scene Hierarchy")

        if self.m_Context:
            def each(entityID):
                entity = Entity(entityID, self.m_Context)
                self.DrawEntityNode(entity)
            self.m_Context.m_Registry.each(each)

            if imgui.is_mouse_down(0) and imgui.is_window_hovered():
                self.m_SelectionContext = Entity()

            # Right-click on blank space
            if imgui.begin_popup_context_window(None, 1, False):
                if imgui.menu_item("Create Empty Entity")[0]:
                    self.m_Context.CreateEntity("Empty Entity")

                imgui.end_popup()

        imgui.end()

        imgui.begin("Properties")
        if self.m_SelectionContext:
            self.DrawComponents(self.m_SelectionContext)

        imgui.end()

    def GetSelectedEntity(self):
        return self.m_SelectionContext

    def SetSelectedEntity(self, entity):
        self.m_SelectionContext = entity

    def DrawEntityNode(self, entity):
        tag = entity.GetComponent(TagComponent).Tag

        flags = (imgui.TREE_NODE_SELECTED if (self.m_SelectionContext == entity) else 0) | imgui.TREE_NODE_OPEN_ON_ARROW
        flags |= imgui.TREE_NODE_SPAN_AVAILABLE_WIDTH
        opened = imgui.tree_node("%s##%d" % (tag, int(entity)), flags)
        if imgui.is_item_clicked():
            self.m_SelectionContext = entity

        entityDeleted = False
        if imgui.begin_popup_context_item():
            if imgui.menu_item("Delete Entity")[0]:
                entityDeleted = True

            imgui.end_popup()

        if opened:
            flags = imgui.TREE_NODE_OPEN_ON_ARROW | imgui.TREE_NODE_SPAN_AVAILABLE_WIDTH
            opened = imgui.tree_node("%s##%d" % (tag, 9817239), flags)
            if opened:
                imgui.tree_pop()
            imgui.tree_pop()

        if entityDeleted:
            self.m_Context.DestroyEntity(entity)
            if self.m_SelectionContext == entity:
                self.m_SelectionContext = Entity()

    # static void DrawVec3Control, file-local in SceneHierarchyPanel.cpp
    @staticmethod
    def DrawVec3Control(label, values, resetValue=0.0, columnWidth=100.0):
        io = imgui.get_io()
        boldFont = FONT.get("bold")                         # io.Fonts->Fonts[0]

        imgui.push_id(label)

        imgui.columns(2)
        imgui.set_column_width(0, columnWidth)
        imgui.text(label)
        imgui.next_column()

        PushMultiItemsWidths(3, CalcItemWidth())
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))

        lineHeight = imgui.get_font_size() + imgui.get_style().frame_padding.y * 2.0
        buttonSize = (lineHeight + 3.0, lineHeight)

        imgui.push_style_color(imgui.COLOR_BUTTON, 0.8, 0.1, 0.15, 1.0)
        imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.9, 0.2, 0.2, 1.0)
        imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.8, 0.1, 0.15, 1.0)
        if boldFont: imgui.push_font(boldFont)
        if imgui.button("X", *buttonSize):
            values.x = resetValue
        if boldFont: imgui.pop_font()
        imgui.pop_style_color(3)

        imgui.same_line()
        _, values.x = imgui.drag_float("##X", values.x, 0.1, 0.0, 0.0, "%.2f")
        imgui.pop_item_width()
        imgui.same_line()

        imgui.push_style_color(imgui.COLOR_BUTTON, 0.2, 0.7, 0.2, 1.0)
        imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.3, 0.8, 0.3, 1.0)
        imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.2, 0.7, 0.2, 1.0)
        if boldFont: imgui.push_font(boldFont)
        if imgui.button("Y", *buttonSize):
            values.y = resetValue
        if boldFont: imgui.pop_font()
        imgui.pop_style_color(3)

        imgui.same_line()
        _, values.y = imgui.drag_float("##Y", values.y, 0.1, 0.0, 0.0, "%.2f")
        imgui.pop_item_width()
        imgui.same_line()

        imgui.push_style_color(imgui.COLOR_BUTTON, 0.1, 0.25, 0.8, 1.0)
        imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.2, 0.35, 0.9, 1.0)
        imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.1, 0.25, 0.8, 1.0)
        if boldFont: imgui.push_font(boldFont)
        if imgui.button("Z", *buttonSize):
            values.z = resetValue
        if boldFont: imgui.pop_font()
        imgui.pop_style_color(3)

        imgui.same_line()
        _, values.z = imgui.drag_float("##Z", values.z, 0.1, 0.0, 0.0, "%.2f")
        imgui.pop_item_width()

        imgui.pop_style_var()

        imgui.columns(1)

        imgui.pop_id()

    # template<typename T, typename UIFunction> static void DrawComponent
    @staticmethod
    def DrawComponent(T, name, entity, uiFunction):
        treeNodeFlags = imgui.TREE_NODE_DEFAULT_OPEN | imgui.TREE_NODE_FRAMED | imgui.TREE_NODE_SPAN_AVAILABLE_WIDTH | imgui.TREE_NODE_ALLOW_ITEM_OVERLAP | imgui.TREE_NODE_FRAME_PADDING
        if entity.HasComponent(T):
            component = entity.GetComponent(T)
            contentRegionAvailable = imgui.get_content_region_available()

            imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (4, 4))
            lineHeight = imgui.get_font_size() + imgui.get_style().frame_padding.y * 2.0
            imgui.separator()
            open = imgui.tree_node("%s##%d" % (name, typeid(T).hash_code()), treeNodeFlags)
            imgui.pop_style_var(
            )
            imgui.same_line(contentRegionAvailable.x - lineHeight * 0.5)
            if imgui.button("+", lineHeight, lineHeight):
                imgui.open_popup("ComponentSettings")

            removeComponent = False
            if imgui.begin_popup("ComponentSettings"):
                if imgui.menu_item("Remove component")[0]:
                    removeComponent = True

                imgui.end_popup()

            if open:
                uiFunction(component)
                imgui.tree_pop()

            if removeComponent:
                entity.RemoveComponent(T)

    def DrawComponents(self, entity):
        if entity.HasComponent(TagComponent):
            tag = entity.GetComponent(TagComponent)     # auto& tag = ...Tag: the component, to write through

            buffer = tag.Tag[:255]                      # char buffer[256]; memset; strncpy_s
            changed, buffer = imgui.input_text("##Tag", buffer, 256)
            if changed:
                tag.Tag = str(buffer)

        imgui.same_line()
        imgui.push_item_width(-1)

        if imgui.button("Add Component"):
            imgui.open_popup("AddComponent")

        if imgui.begin_popup("AddComponent"):
            self.DisplayAddComponentEntry(CameraComponent, "Camera")
            self.DisplayAddComponentEntry(ScriptComponent, "Script")
            self.DisplayAddComponentEntry(SpriteRendererComponent, "Sprite Renderer")
            self.DisplayAddComponentEntry(CircleRendererComponent, "Circle Renderer")
            self.DisplayAddComponentEntry(Rigidbody2DComponent, "Rigidbody 2D")
            self.DisplayAddComponentEntry(BoxCollider2DComponent, "Box Collider 2D")
            self.DisplayAddComponentEntry(CircleCollider2DComponent, "Circle Collider 2D")
            self.DisplayAddComponentEntry(TextComponent, "Text Component")

            imgui.end_popup()

        imgui.pop_item_width()

        def transform_ui(component):
            DrawVec3Control("Translation", component.Translation)
            rotation = glm.degrees(component.Rotation)
            DrawVec3Control("Rotation", rotation)
            component.Rotation = glm.radians(rotation)
            DrawVec3Control("Scale", component.Scale, 1.0)
        DrawComponent(TransformComponent, "Transform", entity, transform_ui)

        def camera_ui(component):
            camera = component.Camera

            _, component.Primary = imgui.checkbox("Primary", component.Primary)

            projectionTypeStrings = ("Perspective", "Orthographic")
            currentProjectionTypeString = projectionTypeStrings[int(camera.GetProjectionType())]
            if imgui.begin_combo("Projection", currentProjectionTypeString):
                for i in range(2):
                    isSelected = currentProjectionTypeString == projectionTypeStrings[i]
                    if imgui.selectable(projectionTypeStrings[i], isSelected)[0]:
                        currentProjectionTypeString = projectionTypeStrings[i]
                        camera.SetProjectionType(SceneCamera.ProjectionType(i))

                    if isSelected:
                        imgui.set_item_default_focus()

                imgui.end_combo()

            if camera.GetProjectionType() == SceneCamera.ProjectionType.Perspective:
                perspectiveVerticalFov = glm.degrees(camera.GetPerspectiveVerticalFOV())
                changed, perspectiveVerticalFov = imgui.drag_float("Vertical FOV", perspectiveVerticalFov)
                if changed:
                    camera.SetPerspectiveVerticalFOV(glm.radians(perspectiveVerticalFov))

                perspectiveNear = camera.GetPerspectiveNearClip()
                changed, perspectiveNear = imgui.drag_float("Near", perspectiveNear)
                if changed:
                    camera.SetPerspectiveNearClip(perspectiveNear)

                perspectiveFar = camera.GetPerspectiveFarClip()
                changed, perspectiveFar = imgui.drag_float("Far", perspectiveFar)
                if changed:
                    camera.SetPerspectiveFarClip(perspectiveFar)

            if camera.GetProjectionType() == SceneCamera.ProjectionType.Orthographic:
                orthoSize = camera.GetOrthographicSize()
                changed, orthoSize = imgui.drag_float("Size", orthoSize)
                if changed:
                    camera.SetOrthographicSize(orthoSize)

                orthoNear = camera.GetOrthographicNearClip()
                changed, orthoNear = imgui.drag_float("Near", orthoNear)
                if changed:
                    camera.SetOrthographicNearClip(orthoNear)

                orthoFar = camera.GetOrthographicFarClip()
                changed, orthoFar = imgui.drag_float("Far", orthoFar)
                if changed:
                    camera.SetOrthographicFarClip(orthoFar)

                _, component.FixedAspectRatio = imgui.checkbox("Fixed Aspect Ratio", component.FixedAspectRatio)
        DrawComponent(CameraComponent, "Camera", entity, camera_ui)

        scene = self.m_Context

        def script_ui(component):
            scriptClassExists = ScriptEngine.EntityClassExists(component.ClassName)

            buffer = component.ClassName[:63]           # static char buffer[64]; strcpy_s

            with UI.ScopedStyleColor(imgui.COLOR_TEXT, (0.9, 0.2, 0.3, 1.0), not scriptClassExists) as textColor:

                changed, buffer = imgui.input_text("Class", buffer, 64)
                if changed:
                    component.ClassName = buffer
                    return

                # Fields
                sceneRunning = scene.IsRunning()
                if sceneRunning:
                    scriptInstance = ScriptEngine.GetEntityScriptInstance(entity.GetUUID())
                    if scriptInstance:
                        fields = scriptInstance.GetScriptClass().GetFields()
                        for name, field in fields.items():
                            if field.Type == ScriptFieldType.Float:
                                data = scriptInstance.GetFieldValue(name)
                                changed, data = imgui.drag_float(name, data)
                                if changed:
                                    scriptInstance.SetFieldValue(name, data)
                else:
                    if scriptClassExists:
                        entityClass = ScriptEngine.GetEntityClass(component.ClassName)
                        fields = entityClass.GetFields()

                        entityFields = ScriptEngine.GetScriptFieldMap(entity)
                        for name, field in fields.items():
                            # Field has been set in editor
                            if name in entityFields:
                                scriptField = entityFields[name]

                                # Display control to set it maybe
                                if field.Type == ScriptFieldType.Float:
                                    data = scriptField.GetValue()
                                    changed, data = imgui.drag_float(name, data)
                                    if changed:
                                        scriptField.SetValue(data)
                            else:
                                # Display control to set it maybe
                                if field.Type == ScriptFieldType.Float:
                                    data = 0.0
                                    changed, data = imgui.drag_float(name, data)
                                    if changed:
                                        fieldInstance = entityFields.setdefault(name, ScriptFieldInstance())
                                        fieldInstance.Field = field
                                        fieldInstance.SetValue(data)
        DrawComponent(ScriptComponent, "Script", entity, script_ui)

        def sprite_ui(component):
            _, component.Color[:] = imgui.color_edit4("Color", *glm.value_ptr(component.Color))

            imgui.button("Texture", 100.0, 0.0)
            if imgui.begin_drag_drop_target():
                payload = imgui.accept_drag_drop_payload("CONTENT_BROWSER_ITEM")
                if payload is not None:
                    path = payload.decode()
                    texturePath = filesystem.path(path)
                    texture = Texture2D.Create(texturePath.string())
                    if texture.IsLoaded():
                        component.Texture = texture
                    else:
                        HZ_WARN("Could not load texture {0}", texturePath.filename().string())
                imgui.end_drag_drop_target()

            _, component.TilingFactor = imgui.drag_float("Tiling Factor", component.TilingFactor, 0.1, 0.0, 100.0)
        DrawComponent(SpriteRendererComponent, "Sprite Renderer", entity, sprite_ui)

        def circle_ui(component):
            _, component.Color[:] = imgui.color_edit4("Color", *glm.value_ptr(component.Color))
            _, component.Thickness = imgui.drag_float("Thickness", component.Thickness, 0.025, 0.0, 1.0)
            _, component.Fade = imgui.drag_float("Fade", component.Fade, 0.00025, 0.0, 1.0)
        DrawComponent(CircleRendererComponent, "Circle Renderer", entity, circle_ui)

        def rigidbody_ui(component):
            bodyTypeStrings = ("Static", "Dynamic", "Kinematic")
            currentBodyTypeString = bodyTypeStrings[int(component.Type)]
            if imgui.begin_combo("Body Type", currentBodyTypeString):
                for i in range(2):
                    isSelected = currentBodyTypeString == bodyTypeStrings[i]
                    if imgui.selectable(bodyTypeStrings[i], isSelected)[0]:
                        currentBodyTypeString = bodyTypeStrings[i]
                        component.Type = Rigidbody2DComponent.BodyType(i)

                    if isSelected:
                        imgui.set_item_default_focus()

                imgui.end_combo()

            _, component.FixedRotation = imgui.checkbox("Fixed Rotation", component.FixedRotation)
        DrawComponent(Rigidbody2DComponent, "Rigidbody 2D", entity, rigidbody_ui)

        def box_collider_ui(component):
            _, component.Offset[:] = imgui.drag_float2("Offset", *glm.value_ptr(component.Offset))
            _, component.Size[:] = imgui.drag_float2("Size", *glm.value_ptr(component.Size))
            _, component.Density = imgui.drag_float("Density", component.Density, 0.01, 0.0, 1.0)
            _, component.Friction = imgui.drag_float("Friction", component.Friction, 0.01, 0.0, 1.0)
            _, component.Restitution = imgui.drag_float("Restitution", component.Restitution, 0.01, 0.0, 1.0)
            _, component.RestitutionThreshold = imgui.drag_float("Restitution Threshold", component.RestitutionThreshold, 0.01, 0.0)
        DrawComponent(BoxCollider2DComponent, "Box Collider 2D", entity, box_collider_ui)

        def circle_collider_ui(component):
            _, component.Offset[:] = imgui.drag_float2("Offset", *glm.value_ptr(component.Offset))
            _, component.Radius = imgui.drag_float("Radius", component.Radius)
            _, component.Density = imgui.drag_float("Density", component.Density, 0.01, 0.0, 1.0)
            _, component.Friction = imgui.drag_float("Friction", component.Friction, 0.01, 0.0, 1.0)
            _, component.Restitution = imgui.drag_float("Restitution", component.Restitution, 0.01, 0.0, 1.0)
            _, component.RestitutionThreshold = imgui.drag_float("Restitution Threshold", component.RestitutionThreshold, 0.01, 0.0)
        DrawComponent(CircleCollider2DComponent, "Circle Collider 2D", entity, circle_collider_ui)

        def text_ui(component):
            _, component.TextString = imgui.input_text_multiline("Text String", component.TextString, len(component.TextString) + 256)
            _, component.Color[:] = imgui.color_edit4("Color", *glm.value_ptr(component.Color))
            _, component.Kerning = imgui.drag_float("Kerning", component.Kerning, 0.025)
            _, component.LineSpacing = imgui.drag_float("Line Spacing", component.LineSpacing, 0.025)
        DrawComponent(TextComponent, "Text Renderer", entity, text_ui)

    def DisplayAddComponentEntry(self, T, entryName):
        if not self.m_SelectionContext.HasComponent(T):
            if imgui.menu_item(entryName)[0]:
                self.m_SelectionContext.AddComponent(T)
                imgui.close_current_popup()


DrawVec3Control = SceneHierarchyPanel.DrawVec3Control
DrawComponent = SceneHierarchyPanel.DrawComponent


# --- Hazel/src/Hazel/UI/UI.h

class UI:
    class ScopedStyleColor:
        def __init__(self, idx=None, color=None, predicate=True):
            self.m_Set = False
            if idx is None:     # ScopedStyleColor() = default;
                return
            self.m_Set = predicate
            if predicate:
                if isinstance(color, int):      # ScopedStyleColor(ImGuiCol idx, ImU32 color, bool predicate = true)
                    color = ((color & 0xFF) / 255.0, ((color >> 8) & 0xFF) / 255.0, ((color >> 16) & 0xFF) / 255.0, ((color >> 24) & 0xFF) / 255.0)
                imgui.push_style_color(idx, *color)

        def __enter__(self):
            return self

        def __exit__(self, *exc):               # ~ScopedStyleColor()
            if self.m_Set:
                imgui.pop_style_color()

# ---- bridge

# Dear ImGui internals Hazel calls (imgui_internal.h), which the binding lacks.


def CalcItemWidth():            # the default item width: Columns push 65% of the column, a window has 65% of its width
    if imgui.get_columns_count() > 1:
        return float(int(imgui.get_column_width() * 0.65))
    return float(int(imgui.get_window_width() * 0.65))


def PushMultiItemsWidths(components, w_full):
    style = imgui.get_style()
    w_item_one = max(1.0, float(int((w_full - style.item_inner_spacing.x * (components - 1)) / components)))
    w_item_last = max(1.0, float(int(w_full - (w_item_one + style.item_inner_spacing.x) * (components - 1))))
    imgui.push_item_width(w_item_last)
    for _ in range(components - 1):
        imgui.push_item_width(w_item_one)


m_ActiveScene = _sandbox_scene()
ENTITIES = list(reversed(m_ActiveScene.m_Registry.alive))
m_SceneHierarchyPanel = SceneHierarchyPanel()
m_SceneHierarchyPanel.SetContext(m_ActiveScene)
m_ContentBrowserPanel = ContentBrowserPanel()
LAYOUT = {"Scene Hierarchy": (0, 0, 300, 720), "Properties": (300, 0, 460, 720), "Content Browser": (760, 0, 520, 720)}


def _number(value, default, lo, hi):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, value))


def _entity(tag):
    for handle in ENTITIES:
        entity = Entity(handle, m_ActiveScene)
        if entity.GetComponent(TagComponent).Tag == tag:
            return entity
    return None


def draw():
    global padding, thumbnailSize
    registry = m_ActiveScene.m_Registry
    registry.shown = int(_number(STATE["entities"], len(ENTITIES), 0, len(ENTITIES)))
    listed = ENTITIES[:registry.shown]
    selected = _entity(STATE["selected"])
    m_SceneHierarchyPanel.SetSelectedEntity(selected if selected and selected.m_EntityHandle in listed else Entity())
    m_ActiveScene.m_IsRunning = bool(STATE["running"])
    player = _entity("Player")
    speed = _number(STATE["player_speed"], 3.5, -1e6, 1e6)
    ScriptEngine.GetScriptFieldMap(player)["Speed"].SetValue(speed)
    ScriptEngine.GetEntityScriptInstance(player.GetUUID()).SetFieldValue("Speed", speed)
    names = [t.name for t in Rigidbody2DComponent.BodyType]
    body = player.GetComponent(Rigidbody2DComponent)
    body.Type = Rigidbody2DComponent.BodyType[STATE["body_type"]] if STATE["body_type"] in names else body.Type
    folder = str(STATE["folder"]).strip("/")
    base = m_ContentBrowserPanel.m_BaseDirectory
    current = base / folder if folder else filesystem.path(base)
    m_ContentBrowserPanel.m_CurrentDirectory = current if current.p in ASSETS else filesystem.path(base)
    thumbnailSize = _number(STATE["thumbnail_size"], 128.0, 16.0, 512.0)
    padding = _number(STATE["padding"], 16.0, 0.0, 32.0)

    for name, (x, y, w, h) in LAYOUT.items():           # Hazelnut docks them; here they sit side by side
        imgui.set_window_position_labeled(name, x, y, imgui.ALWAYS)
        imgui.set_window_size_named(name, w, h, imgui.ALWAYS)
    regular = FONT.get("regular")                       # io.FontDefault
    if regular:
        imgui.push_font(regular)
    before = (m_SceneHierarchyPanel.GetSelectedEntity(), speed, body.Type, m_ContentBrowserPanel.m_CurrentDirectory,
              thumbnailSize, padding)
    m_SceneHierarchyPanel.OnImGuiRender()
    m_ContentBrowserPanel.OnImGuiRender()
    if regular:
        imgui.pop_font()

    chosen = m_SceneHierarchyPanel.GetSelectedEntity()     # copy back only what the frame changed
    if not chosen == before[0]:
        STATE["selected"] = chosen.GetComponent(TagComponent).Tag if chosen else ""
    if ScriptEngine.GetScriptFieldMap(player)["Speed"].GetValue() != before[1]:
        STATE["player_speed"] = ScriptEngine.GetScriptFieldMap(player)["Speed"].GetValue()
    if body.Type != before[2]:
        STATE["body_type"] = body.Type.name
    if m_ContentBrowserPanel.m_CurrentDirectory != before[3]:
        STATE["folder"] = m_ContentBrowserPanel.m_CurrentDirectory.p[len(base.p) + 1:]
    if thumbnailSize != before[4]:
        STATE["thumbnail_size"] = thumbnailSize
    if padding != before[5]:
        STATE["padding"] = padding
