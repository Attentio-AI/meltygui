import meltygui_imgui as imgui

TITLE = "Tree"
SIZE = (137, 182)

INDENT = 16          # px per tree depth, STATE["indent"] overrides it
ROW_GAP = 8          # vertical space between rows (default 4): rows sit 21 px apart

STATE = {
    "projects_open": True,            # first root expanded: its rows below show
    "drafts_open": True,              # its first branch expanded: two leaves show
    "shares": ["Shared notes", "Shared images"],    # leaves of the second root: cut or emptied to change its height
    "indent": INDENT,                 # px per depth level
}


def row(label, depth):
    """One tree row at its depth. True when it was clicked."""
    step = STATE["indent"] * depth
    if step:                          # indent(0) means the default 21 px here
        imgui.indent(step)
    clicked, _ = imgui.selectable(label, False)
    if step:
        imgui.unindent(step)
    return clicked


def draw():
    s = STATE
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, ROW_GAP))
    if row("Project files", 0):
        s["projects_open"] = not s["projects_open"]
    if s["projects_open"]:
        if row("Drafts folder", 1):
            s["drafts_open"] = not s["drafts_open"]
        if s["drafts_open"]:
            row("Week one plan", 2)
            row("Week two plan", 2)
        row("Archive 2025", 1)
    row("Shared items", 0)
    for name in s["shares"]:
        row(name, 1)
    imgui.pop_style_var()
