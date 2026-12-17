class GlobalStyle:
    """The ImGui colour table a tint is spread over (style_core.set_imgui_tint): each entry's
    value is added to the tint's own value times `base_value`. Change an entry here."""
    base_value = 0.3
    secondary_value = 0.5

    main_const = {
        "window": {
            "background": {
                "value": 0.01,
                "saturation": 0.7,
                "alpha": 1.0
            },
            "border": {
                "value": 0.34,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "child_bg": {
                "value": 0.01,
                "saturation": 0.7,
                "alpha": 1.0
            },
            "popup_bg": {
                "value": 0.01,
                "saturation": 0.7,
                "alpha": 1.0
            },
            "title_bg": {
                "value": 0.01,
                "saturation": 0.7,
                "alpha": 1.0
            },
            "title_bg_active": {
                "value": 0.01,
                "saturation": 0.7,
                "alpha": 1.0
            },
            "title_bg_collapsed": {
                "value": 0.01,
                "saturation": 0.5,
                "alpha": 1.0
            },
            "header": {
                "value": 0.01,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "header_hovered": {
                "value": 0.45,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "header_active": {
                "value": 0.55,
                "saturation": 1.0,
                "alpha": 1.0
            }
        },

        "widget": {
            "text": {
                "value": 0.95,
                "saturation": 0.2,
                "alpha": 1.0
            },
            "text_disabled": {
                "value": 0.5,
                "saturation": 0.2,
                "alpha": 1.0
            },
            "resize_grip": {
                "value": 0.35,
                "saturation": 0.8,
                "alpha": 1.0
            },
            "resize_hovered": {
                "value": 0.45,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "resize_active": {
                "value": 0.55,
                "saturation": 1.0,
                "alpha": 1.0
            },
            "button": {
                "value": 0.35,
                "saturation": 0.8,
                "alpha": 1.0
            },
            "button_hovered": {
                "value": 0.45,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "button_active": {
                "value": 0.55,
                "saturation": 1.0,
                "alpha": 1.0
            },
            "check_mark": {
                "value": 0.9,
                "saturation": 1.0,
                "alpha": 1.0
            },
            "text_selected_bg": {
                "value": 0.35,
                "saturation": 0.8,
                "alpha": 1.0
            },
            "slider_grab": {
                "value": 0.5,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "slider_grab_active": {
                "value": 0.6,
                "saturation": 1.0,
                "alpha": 1.0
            },
            "scrollbar_grab": {
                "value": 0.5,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "scrollbar_grab_hovered": {
                "value": 0.5,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "scrollbar_grab_active": {
                "value": 0.5,
                "saturation": 0.9,
                "alpha": 1.0
            }
        },

        "frame": {
            "frame_bg": {
                "value": 0.15,
                "saturation": 0.9,
                "alpha": 1.0
            },
            "frame_hovered": {
                "value": 0.25,
                "saturation": 0.5,
                "alpha": 1.0
            },
            "frame_active": {
                "value": 0.3,
                "saturation": 0.6,
                "alpha": 1.0
            },
            "separator": {
                "value": 0.4,
                "saturation": 0.7,
                "alpha": 1.0
            }
        },

        "tab": {
            "tab": {
                "value": 0.25,
                "saturation": 0.7,
                "alpha": 1.0
            },
            "tab_hovered": {
                "value": 0.35,
                "saturation": 0.8,
                "alpha": 1.0
            },
            "tab_active": {
                "value": 0.4,
                "saturation": 0.9,
                "alpha": 1.0
            }
        }
    }
