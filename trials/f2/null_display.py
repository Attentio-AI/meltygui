"""A pytest plugin for this slot's runs: `-p null_display` gives the suites an offscreen GL context (GLFW's
null platform over OSMesa), so no window opens on anyone's desktop. PYTHONPATH must hold this folder."""
import glfw

glfw.init_hint(glfw.PLATFORM, glfw.PLATFORM_NULL)
assert glfw.init()
glfw.window_hint(glfw.CONTEXT_CREATION_API, glfw.OSMESA_CONTEXT_API)
