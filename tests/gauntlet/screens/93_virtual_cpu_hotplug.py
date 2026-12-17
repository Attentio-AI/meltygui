import meltygui_imgui as imgui

TITLE = "Virtual CPU hotplug (QEMU 8.2.2 documentation)"
SIZE = (734, 384)

# Where the masthead and the tab bar sit, in window pixels; the page tab's content follows the bar.
MASTHEAD_AT = (46, 8)
MASTHEAD_LINE_GAP = 5
TABS_AT = (10, 76)

# Page text: heading scales, the paragraph's inline pieces, the list indent and the gaps around the code block.
HEADING_1 = 2.15
HEADING_2 = 1.7
LINK_COLOR = (0.0, 0.0, 0.93, 1.0)
LIST_INDENT = 40
CODE_LINE_GAP = 2
TITLE_GAP = 23
PARAGRAPH_GAP = 19
SECTION_GAP = 12
CODE_GAP = 13
PARAGRAPH = ["A complete example of vCPU hotplug (and hot-unplug) using QMP ", "device_add", " and ", "device_del", "."]

# The contents tree of the Contents tab. Each branch's open state is kept in STATE["open"], keyed by its title.
NAV = [
    ("About QEMU", None),
    ("System Emulation", [
        ("Introduction", None),
        ("Invocation", None),
        ("Virtual CPU hotplug", [("vCPU hotplug", None), ("vCPU hot-unplug", None)]),
        ("Disk Images", None),
    ]),
    ("User Mode Emulation", None),
    ("Tools", None),
]

STATE = {
    "contents_tab": False,      # True: the Contents tab is selected, False: the Page tab
    "open": {"System Emulation": True, "Virtual CPU hotplug": True},
    "step_two": "Run 'qmp-shell' (located in the source tree, under: 'scripts/qmp/') to connect to the just-launched QEMU:",
    "command": [                # the code block under step one; cut or emptied, the page moves up
        "$ qemu-system-x86_64 -display none -no-user-config -m 2048 \\",
        "    -nodefaults -monitor stdio -machine pc,accel=kvm,usb=off \\",
        "    -smp 1,maxcpus=2 -cpu IvyBridge-IBRS \\",
        "    -qmp unix:/tmp/qmp-sock,server=on,wait=off",
    ],
}


def heading(text, scale):
    imgui.set_window_font_scale(scale)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)


def anchor():
    imgui.same_line(0, 0)
    imgui.text_colored("#", *LINK_COLOR)


def masthead():
    imgui.set_cursor_pos(MASTHEAD_AT)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, MASTHEAD_LINE_GAP))
    with imgui.begin_group():
        imgui.text("QEMU documentation")
        imgui.text("QEMU version 8.2.2")
        imgui.text_disabled("Search docs...")
    imgui.pop_style_var()


def page():
    heading("Virtual CPU hotplug", HEADING_1)
    anchor()
    imgui.dummy(0, TITLE_GAP)
    for i, piece in enumerate(PARAGRAPH):
        if i:
            imgui.same_line(0, 0)
        imgui.text(piece)
    imgui.dummy(0, PARAGRAPH_GAP)
    heading("vCPU hotplug", HEADING_2)
    anchor()
    imgui.dummy(0, SECTION_GAP)
    imgui.indent(LIST_INDENT)
    imgui.text("1. Launch QEMU as follows (the 'maxcpus' option is mandatory to allow vCPU hotplug):")
    imgui.dummy(0, CODE_GAP)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, CODE_LINE_GAP))
    with imgui.begin_group():
        for line in STATE["command"]:
            imgui.text(line)
    imgui.pop_style_var()
    imgui.dummy(0, CODE_GAP)
    imgui.push_text_wrap_pos(0)
    imgui.text_wrapped("2. " + STATE["step_two"])
    imgui.pop_text_wrap_pos()
    imgui.unindent(LIST_INDENT)


def nav(items):
    for title, children in items:
        if children is None:
            imgui.bullet_text(title)
            continue
        imgui.set_next_item_open(STATE["open"][title])
        STATE["open"][title] = imgui.tree_node(title, 0)
        if STATE["open"][title]:
            nav(children)
            imgui.tree_pop()


def draw():
    masthead()
    imgui.set_cursor_pos(TABS_AT)
    tabs = imgui.begin_tab_bar("sections")
    if tabs.opened:
        page_tab = imgui.begin_tab_item("Page")
        if page_tab.selected:
            page()
            imgui.end_tab_item()
        contents_tab = imgui.begin_tab_item("Contents")
        STATE["contents_tab"] = contents_tab.selected
        if contents_tab.selected:
            nav(NAV)
            imgui.end_tab_item()
        imgui.end_tab_bar()
