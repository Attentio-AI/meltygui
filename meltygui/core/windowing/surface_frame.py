"""One Melty surface frame, shared by desktop and externally paced native hosts.

Hosts activate their context, supply input and begin their graphics target before
calling draw_surface_frame. They submit and present afterwards.
"""
from meltygui import imgui
from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles, mix
from meltygui.core.windowing import gui_titlebar, titlebar, os_frame
from meltygui.model.color_model import _clamp_bg_value
from meltygui.utils import render_utils as views


GROUND = dict(value=-0.004, saturation=1.101, max_value=1.8)
BLEED = (-0.039,) * 3  # Fixed grey behind a depth-zero surface.


def root_background(surface, w, h, radius):
    """The surface is always at depth zero over black."""
    style = Melty.style_manager
    previous = style.get_tint()
    tint = surface.tint if surface.tint is not None else Toggles.Melty.app_root_tint
    style.set_imgui_tint(*tint[:4])
    fill = style.make_color_style_value(input=GROUND, value=10.018 * 0.021)
    color = _clamp_bg_value(mix(*fill[:3], *BLEED, 0.526), 0.130)
    imgui.get_window_draw_list().add_rect_filled(0, 0, int(w), int(h), col=(*color, 1.0), rounding=radius)
    return previous, color


def draw_surface_frame(surface, *, transparent=False, fps_counter=None, fps_only=False):
    root_flags = (imgui.WINDOW_NO_BACKGROUND | imgui.WINDOW_NO_TITLE_BAR | imgui.WINDOW_NO_RESIZE
                  | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_NAV_FOCUS
                  | imgui.WINDOW_NO_BRING_TO_FRONT_ON_FOCUS | imgui.WINDOW_NO_NAV_INPUTS
                  | imgui.WINDOW_NO_NAV | imgui.WINDOW_NO_COLLAPSE | imgui.WINDOW_NO_SAVED_SETTINGS
                  | imgui.WINDOW_NO_SCROLL_WITH_MOUSE)
    views.new_frame()
    io = imgui.get_io()
    disp_w, disp_h = io.display_size
    imgui.set_next_window_position(0, 0)
    imgui.set_next_window_size(disp_w, disp_h)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0.0, 0.0))
    imgui.push_style_var(imgui.STYLE_WINDOW_BORDERSIZE, 0.0)
    views.begin('main##window_melty', closable=False, flags=root_flags)
    imgui.pop_style_var(2)
    Melty.begin_frame()
    # Collision bounds belong to the surface, including when the OS
    # supplies its title bar and cannot accept collision-driven moves.
    os_frame.begin_frame()
    # Resize gestures belong to the surface, regardless of who paints its
    # decorations. The titlebar registers targets and os_frame gates support.
    titlebar.poll_os_window_drag()
    # A @gui root solves the OS edges with its views; a plain ImGui body (and a
    # @gui root's first frame, before its geometry exists) moves only the frame.
    prototype = getattr(surface, '_gui_prototype', None)
    if prototype is None:
        os_frame.solve()
    else:
        prototype.solve_native(os_frame)
    imgui.set_cursor_screen_pos((0, 0))
    imgui.set_item_allow_overlap()
    draw_list = imgui.get_window_draw_list()
    draw_list.channels_split(Melty.max_depth)
    Melty.channels_split = True

    radius = titlebar.frame_corner_radius() if transparent else 0.0
    previous_tint, bg_color = root_background(surface, disp_w, disp_h, radius)
    if transparent and Toggles.Melty.window_shadow_lift > 0:
        from meltygui.core.cache.tile_marks import add_shadow
        add_shadow((0, 0, disp_w, disp_h), offset=0.5, corner_radius=radius, clip=False)

    top = titlebar.top_inset()
    imgui.set_cursor_screen_pos((0, top))
    # The root fills the OS MODEL's size (os_frame.content_size): equal
    # to the display except while our own resize is still landing.
    fill_w, fill_h = os_frame.content_size((disp_w, disp_h))
    # Never under 1x1: a window squeezed below its chrome still gives the root a valid size.
    Melty.root_fill = (max(1., float(fill_w)), max(1., float(fill_h) - top), float(top))   # (w, h below the chrome, top y)
    # The ground's colour is the painted body Toggles.line_number_bg follows.
    Melty.bg_color_stack.append(bg_color)
    try:
        surface.body(surface)
    finally:
        Melty.root_fill = None
        Melty.bg_color_stack.pop()
        Melty.style_manager.set_imgui_tint(*previous_tint)
    gui_titlebar.draw(surface, draw_list, fps_counter, fps_only)
    Melty.end_frame()
    os_frame.flush()
    draw_list.channels_merge()
    Melty.channels_split = False
    views.end()
    views.end_frame()
