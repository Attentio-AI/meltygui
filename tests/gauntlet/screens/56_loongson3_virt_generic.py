import meltygui_imgui as imgui

TITLE = "loongson3 virt generic platform"
SIZE = (1086, 922)

# Sizes and spacings, named at the top.
H1_SCALE = 2.0            # page title
H2_SCALE = 1.5            # section headings
STEP_INDENT = 40          # text of a numbered step, under the page margin
CODE_INDENT = 94          # continuation lines of a command
CODE_SPACING = (8, 2)     # 13 px font + 2 = 15 px line pitch inside commands
HEADER_INDENT = 40        # header text under the page margin

# Vertical gaps, measured from the target so each block starts where it did.
GAP_HEADER = 40           # header to title
GAP_TITLE = 23            # title to intro
GAP_BEFORE_H2 = 18        # paragraph to the next heading
GAP_H2 = 19               # heading to its paragraph
GAP_STEP = 13             # paragraph to the next step line

STATE = {
    "intro": ("The virt machine use gpex host bridge, and there are some emulated devices on virt board, "
              "such as loongson7a RTC device, IOAPIC device, ACPI device."),
    "cross_tools_open": True,
    "bios_see_open": True,
}


def heading(text, scale):
    imgui.set_window_font_scale(scale)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)


def code(text, indent=0):
    if indent:
        imgui.indent(indent)
    imgui.text(text)
    if indent:
        imgui.unindent(indent)


def step(title, key):
    # A numbered step: clicking its title opens or closes the detail under it.
    imgui.indent(STEP_INDENT)
    if imgui.selectable(title, False)[0]:
        STATE[key] = not STATE[key]
    imgui.unindent(STEP_INDENT)


def draw():
    imgui.dummy(0, 2)

    # Header bar: product name and search.
    imgui.indent(HEADER_INDENT)
    imgui.text("QEMU  [Logo]")
    imgui.text("Search docs")
    imgui.unindent(HEADER_INDENT)
    imgui.dummy(0, GAP_HEADER)

    heading("loongson3 virt generic platform (virt)", H1_SCALE)
    imgui.dummy(0, GAP_TITLE)
    imgui.text_wrapped(STATE["intro"])
    imgui.dummy(0, GAP_BEFORE_H2)

    heading("Supported devices", H2_SCALE)
    imgui.dummy(0, GAP_H2)
    imgui.text_wrapped("The virt machine supports: - Gpex host bridge - Ls7a RTC device - Ls7a IOAPIC device "
                       "- ACPI GED device - Fw_cfg device - PCI/PCIe devices - Memory device - CPU device. Type: la464.")
    imgui.dummy(0, GAP_BEFORE_H2)

    heading("CPU and machine Type", H2_SCALE)
    imgui.dummy(0, GAP_H2)
    imgui.text_wrapped("The qemu-system-loongarch64 provides emulation for virt machine. "
                       "You can specify the machine type virt and cpu type la464.")
    imgui.dummy(0, GAP_BEFORE_H2)

    heading("Boot options", H2_SCALE)
    imgui.dummy(0, GAP_H2)
    imgui.text_wrapped("We can boot the LoongArch virt machine by specifying the uefi bios, initrd, and linux "
                       "kernel. And those source codes and binary files can be accessed by following steps.")
    imgui.dummy(0, GAP_STEP)

    imgui.indent(STEP_INDENT)
    imgui.text("Build qemu-system-loongarch64:")
    imgui.unindent(STEP_INDENT)
    imgui.dummy(0, 13)

    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, CODE_SPACING)
    code("./configure --disable-rdma --disable-pvrdma --prefix=/usr \\")
    code('--target-list="loongarch64-softmmu" \\', CODE_INDENT)
    code("--disable-libiscsi --disable-libnfs --disable-libpmem \\", CODE_INDENT)
    code("--disable-glusterfs --enable-libusb --enable-usb-redir \\", CODE_INDENT)
    code("--disable-opengl --disable-xen --enable-spice \\", CODE_INDENT)
    code("--enable-debug --disable-capstone --disable-kvm \\", CODE_INDENT)
    code("--enable-profiler", CODE_INDENT)
    code("make -j8")
    imgui.pop_style_var()

    imgui.dummy(0, GAP_STEP)
    step("Set cross tools:", "cross_tools_open")
    if STATE["cross_tools_open"]:
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, CODE_SPACING)
        imgui.dummy(0, 13)
        code("wget https://github.com/loongson/build-tools/releases/download/2022.09.06/"
             "loongarch64-clfs-6.3-cross-tools-gcc-glibc.tar.xz")
        imgui.dummy(0, 13)
        code("tar -vxf loongarch64-clfs-6.3-cross-tools-gcc-glibc.tar.xz  -C /opt")
        imgui.dummy(0, 13)
        code("export PATH=/opt/cross-tools/bin:$PATH")
        code("export LD_LIBRARY_PATH=/opt/cross-tools/lib:$LD_LIBRARY_PATH")
        code("export LD_LIBRARY_PATH=/opt/cross-tools/loongarch64-unknown-linux-gnu/lib/:$LD_LIBRARY_PATH")
        imgui.pop_style_var()
        imgui.dummy(0, GAP_STEP)
        imgui.text("Note: You need get the latest cross-tools at https://github.com/loongson/build-tools")

    imgui.dummy(0, GAP_STEP)
    step("Build BIOS:", "bios_see_open")
    if STATE["bios_see_open"]:
        imgui.dummy(0, GAP_STEP)
        imgui.indent(STEP_INDENT)
        imgui.text("See: https://github.com/tianocore/edk2-platforms/tree/master/Platform/Loongson/"
                   "LoongArchQemuPkg#readme")
        imgui.unindent(STEP_INDENT)
    imgui.dummy(0, GAP_STEP)
    imgui.text("Note: To build the release version of the bios, set -buildtarget=RELEASE,")
