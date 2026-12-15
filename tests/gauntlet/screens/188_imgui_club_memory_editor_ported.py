"""Memory Editor: the mini hex editor for Dear ImGui that emulators and game tools embed.

Ported from https://github.com/ocornut/imgui_club at b083116, imgui_memory_editor/imgui_memory_editor.h (v0.59),
translated line by line from C++.
Copyright (c) 2017-2024 Omar Cornut. MIT licence: the text is in the LICENSE beside this file.
"""
import struct

import meltygui_imgui as imgui      # the original reaches it as ImGui::

TITLE = "Memory Editor"
SIZE = (600, 560)
STATE = {
    "cols": 16,                 # Cols: bytes per row
    "bytes": 512,               # mem_size: how much of the image is shown
    "show_options": True,       # OptShowOptions: the Options/Range/goto footer
    "show_data_preview": True,  # OptShowDataPreview: the Preview as footer
    "show_ascii": True,         # OptShowAscii: the ASCII column
    "show_hexii": False,        # OptShowHexII
    "grey_out_zeroes": True,    # OptGreyOutZeroes
    "uppercase_hex": True,      # OptUpperCaseHex
    "mid_cols": 8,              # OptMidColsCount: a gap every n columns
    "preview_addr": 0x18,       # DataPreviewAddr: the selected byte (e_entry), -1 for none
    "preview_type": "Uint64",   # PreviewDataType, by its name
    "endianness": "LE",         # PreviewEndianness: LE or BE
    "goto": "4000B0",           # AddrInputBuf: the goto field
    "highlight": [0x40, 0x78],  # HighlightMin, HighlightMax: the first program header
    "options_popup": False,     # the right-click Options popup
}

# ---- stand-ins
# What the editor gets from outside: libc, the C types and the memory it views (an x86-64 ELF executable's head).

FLT_MAX = 3.402823466e+38
FLT_MIN = 1.175494351e-38
IMGUI_VERSION_NUM = 18200       # this binding is Dear ImGui 1.82
_PRISizeT = ""                  # the printf size_t modifier: Python's % takes none
IM_COL32_A_MASK = 0xFF000000


def IM_COL32(r, g, b, a):
    return (a << 24) | (b << 16) | (g << 8) | r


def IM_ASSERT(cond):
    assert cond


def IM_UNUSED(_):
    pass


def size_t(v):                  # (size_t)v: wraps like the C type
    return v & 0xFFFFFFFFFFFFFFFF


def ptrdiff_t(v):               # (ptrdiff_t)v
    v = size_t(v)
    return v - (1 << 64) if v >= (1 << 63) else v


def ImSnprintf(out_buf_size, fmt, *args):
    return (fmt % args)[:out_buf_size - 1]


def sscanf(buf, fmt, out):      # %X only: one hexadecimal number into out[0], returns the count read
    text = buf.strip()
    digits = ""
    for ch in text:
        if ch in "0123456789abcdefABCDEF":
            digits += ch
        else:
            break
    if not digits:
        return 0
    out[0] = int(digits, 16)
    return 1


class ImVec2:
    def __init__(self, x=0.0, y=0.0):
        self.x = x
        self.y = y


class ImGuiListClipper:         # submits every line: the image is a few dozen rows
    def Begin(self, items_count, items_height=-1.0):
        self.ItemsCount = items_count
        self.DisplayStart = 0
        self.DisplayEnd = 0
        self.StepNo = 0

    def Step(self):
        if self.StepNo == 0:
            self.StepNo = 1
            self.DisplayEnd = self.ItemsCount
            return True
        return False

    def End(self):
        pass


def _elf_image():
    ehdr = struct.pack("<4sBBBBB7sHHIQQQIHHHHHH", b"\x7fELF", 2, 1, 1, 0, 0, bytes(7),
                       2, 0x3E, 1, 0x4010B0, 64, 0x3A58, 0, 64, 56, 3, 64, 30, 29)
    phdrs = (struct.pack("<IIQQQQQQ", 6, 4, 0x40, 0x400040, 0x400040, 0xA8, 0xA8, 8)
             + struct.pack("<IIQQQQQQ", 3, 4, 0xE8, 0x4000E8, 0x4000E8, 0x1C, 0x1C, 1)
             + struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0x1F8C, 0x1F8C, 0x1000))
    interp = b"/lib64/ld-linux-x86-64.so.2\x00"
    text = bytes.fromhex("f30f1efa31ed4989d15e4889e24883e4f050544531c031c948c7c7d6114000"
                         "ff15c32f0000f4662e0f1f840000000000f30f1efac3")
    shstr = b"\x00.shstrtab\x00.interp\x00.text\x00.rodata\x00.data\x00.bss\x00.comment\x00GCC: (GNU) 13.2.1\x00"
    rodata = struct.pack("<8f", 1.0, 0.5, 3.14159274, -2.5, 60.0, 0.0166666, 100.0, 9.81)
    image = bytearray(ehdr + phdrs + interp)
    image += bytes(0x120 - len(image)) + text
    image += bytes(0x170 - len(image)) + shstr
    image += bytes(0x1C0 - len(image)) + rodata + struct.pack("<2d", 6378.137, -0.000123)
    image += bytes(0x200 - len(image))
    return image


MEMORY = _elf_image()           # mem_data
BASE_ADDR = 0x400000            # base_display_addr: where the image is loaded

# ---- original

# Mini memory editor for Dear ImGui (to embed in your game/tools)
# Get latest version at http://www.github.com/ocornut/imgui_club
# Licensed under The MIT License (MIT)

# Right-click anywhere to access the Options menu!
# You can adjust the keyboard repeat delay/rate in ImGuiIO.
# The code assume a mono-space font for simplicity!
# If you don't use the default font, use ImGui::PushFont()/PopFont() to switch to a mono-space font before calling this.

class MemoryEditor:
    DataFormat_Bin = 0
    DataFormat_Dec = 1
    DataFormat_Hex = 2
    DataFormat_COUNT = 3

    def __init__(self):
        # Settings
        self.Open = True                    # set to false when DrawWindow() was closed. ignore if not using DrawWindow().
        self.ReadOnly = False               # disable any editing.
        self.Cols = 16                      # number of columns to display.
        self.OptShowOptions = True          # display options button/context menu. when disabled, options will be locked unless you provide your own UI for them.
        self.OptShowDataPreview = False     # display a footer previewing the decimal/binary/hex/float representation of the currently selected bytes.
        self.OptShowHexII = False           # display values in HexII representation instead of regular hexadecimal: hide null/zero bytes, ascii values as ".X".
        self.OptShowAscii = True            # display ASCII representation on the right side.
        self.OptGreyOutZeroes = True        # display null/zero bytes using the TextDisabled color.
        self.OptUpperCaseHex = True         # display hexadecimal values as "FF" instead of "ff".
        self.OptMidColsCount = 8            # set to 0 to disable extra spacing between every mid-cols.
        self.OptAddrDigitsCount = 0         # number of addr digits to display (default calculated based on maximum displayed addr).
        self.OptFooterExtraHeight = 0.0     # space to reserve at the bottom of the widget to add custom widgets
        self.HighlightColor = IM_COL32(255, 255, 255, 50)
        self.ReadFn = None
        self.WriteFn = None
        self.HighlightFn = None
        self.BgColorFn = None
        self.UserData = None

        # State/Internals
        self.ContentsWidthChanged = False
        self.DataPreviewAddr = self.DataEditingAddr = size_t(-1)
        self.DataEditingTakeFocus = False
        self.DataInputBuf = ""
        self.AddrInputBuf = ""
        self.GotoAddr = size_t(-1)
        self.MouseHovered = False
        self.MouseHoveredAddr = 0
        self.HighlightMin = self.HighlightMax = size_t(-1)
        self.PreviewEndianness = 0
        self.PreviewDataType = imgui.DATA_TYPE_S32

    def GotoAddrAndHighlight(self, addr_min, addr_max):
        self.GotoAddr = addr_min
        self.HighlightMin = addr_min
        self.HighlightMax = addr_max

    class Sizes:
        def __init__(self):
            self.AddrDigitsCount = 0        # Number of digits required to represent maximum address.
            self.LineHeight = 0.0           # Height of each line (no spacing).
            self.GlyphWidth = 0.0           # Glyph width (assume mono-space).
            self.HexCellWidth = 0.0         # Width of a hex edit cell ~2.5f * GlypHWidth.
            self.SpacingBetweenMidCols = 0.0  # Spacing between each columns section (OptMidColsCount).
            self.OffsetHexMinX = 0.0
            self.OffsetHexMaxX = 0.0
            self.OffsetAsciiMinX = 0.0
            self.OffsetAsciiMaxX = 0.0
            self.WindowWidth = 0.0          # Ideal window width.

    def CalcSizes(self, s, mem_size, base_display_addr):
        style = imgui.get_style()
        s.AddrDigitsCount = self.OptAddrDigitsCount
        if s.AddrDigitsCount == 0:
            n = size_t(base_display_addr + mem_size - 1)
            while n > 0:
                s.AddrDigitsCount += 1
                n >>= 4
        s.LineHeight = imgui.get_text_line_height()
        s.GlyphWidth = imgui.calc_text_size("F").x + 1                  # We assume the font is mono-space
        s.HexCellWidth = float(int(s.GlyphWidth * 2.5))                 # "FF " we include trailing space in the width to easily catch clicks everywhere
        s.SpacingBetweenMidCols = float(int(s.HexCellWidth * 0.25))     # Every OptMidColsCount columns we add a bit of extra spacing
        s.OffsetHexMinX = (s.AddrDigitsCount + 2) * s.GlyphWidth
        s.OffsetHexMaxX = s.OffsetHexMinX + (s.HexCellWidth * self.Cols)
        s.OffsetAsciiMinX = s.OffsetAsciiMaxX = s.OffsetHexMaxX
        if self.OptShowAscii:
            s.OffsetAsciiMinX = s.OffsetHexMaxX + s.GlyphWidth * 1
            if self.OptMidColsCount > 0:
                s.OffsetAsciiMinX += float((self.Cols + self.OptMidColsCount - 1) // self.OptMidColsCount) * s.SpacingBetweenMidCols
            s.OffsetAsciiMaxX = s.OffsetAsciiMinX + self.Cols * s.GlyphWidth
        s.WindowWidth = s.OffsetAsciiMaxX + style.scrollbar_size + style.window_padding.x * 2 + s.GlyphWidth

    # Standalone Memory Editor window
    def DrawWindow(self, title, mem_data, mem_size, base_display_addr=0x0000):
        s = MemoryEditor.Sizes()
        self.CalcSizes(s, mem_size, base_display_addr)
        imgui.set_next_window_size(s.WindowWidth, s.WindowWidth * 0.60, imgui.FIRST_USE_EVER)
        imgui.set_next_window_size_constraints((0.0, 0.0), (s.WindowWidth, FLT_MAX))

        self.Open = True
        expanded, self.Open = imgui.begin(title, self.Open, imgui.WINDOW_NO_SCROLLBAR)
        if expanded:
            self.DrawContents(mem_data, mem_size, base_display_addr)
            if self.ContentsWidthChanged:
                self.CalcSizes(s, mem_size, base_display_addr)
                imgui.set_window_size(s.WindowWidth, imgui.get_window_size().y)
        imgui.end()

    # Memory Editor contents only
    def DrawContents(self, mem_data_void, mem_size, base_display_addr=0x0000):
        if self.Cols < 1:
            self.Cols = 1

        mem_data = mem_data_void
        s = MemoryEditor.Sizes()
        self.CalcSizes(s, mem_size, base_display_addr)
        style = imgui.get_style()

        contents_pos_start = imgui.get_cursor_screen_pos()

        # We begin into our scrolling region with the 'ImGuiWindowFlags_NoMove' in order to prevent click from moving the window.
        # This is used as a facility since our main click detection code doesn't assign an ActiveId so the click would normally be caught as a window-move.
        height_separator = style.item_spacing.y
        footer_height = self.OptFooterExtraHeight
        if self.OptShowOptions:
            footer_height += height_separator + imgui.get_frame_height_with_spacing() * 1
        if self.OptShowDataPreview:
            footer_height += height_separator + imgui.get_frame_height_with_spacing() * 1 + imgui.get_text_line_height_with_spacing() * 3
        imgui.begin_child("##scrolling", -FLT_MIN, -footer_height, False, imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_NAV)
        draw_list = imgui.get_window_draw_list()

        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 0))
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))

        # We are not really using the clipper API correctly here, because we rely on visible_start_addr/visible_end_addr for our scrolling function.
        avail_size = imgui.get_content_region_available()
        line_total_count = int((mem_size + self.Cols - 1) // self.Cols)
        clipper = ImGuiListClipper()
        clipper.Begin(line_total_count, s.LineHeight)

        data_next = False

        if self.DataEditingAddr >= mem_size:
            self.DataEditingAddr = size_t(-1)
        if self.DataPreviewAddr >= mem_size:
            self.DataPreviewAddr = size_t(-1)

        preview_data_type_size = self.DataTypeGetSize(self.PreviewDataType) if self.OptShowDataPreview else 0

        data_editing_addr_next = size_t(-1)
        if self.DataEditingAddr != size_t(-1):
            # Move cursor but only apply on next frame so scrolling with be synchronized (because currently we can't change the scrolling while the window is being rendered)
            if imgui.is_key_pressed(imgui.get_key_index(imgui.KEY_UP_ARROW)) and ptrdiff_t(self.DataEditingAddr) >= ptrdiff_t(self.Cols):                 data_editing_addr_next = self.DataEditingAddr - self.Cols
            elif imgui.is_key_pressed(imgui.get_key_index(imgui.KEY_DOWN_ARROW)) and ptrdiff_t(self.DataEditingAddr) < ptrdiff_t(mem_size) - self.Cols:  data_editing_addr_next = self.DataEditingAddr + self.Cols
            elif imgui.is_key_pressed(imgui.get_key_index(imgui.KEY_LEFT_ARROW)) and ptrdiff_t(self.DataEditingAddr) > ptrdiff_t(0):                     data_editing_addr_next = self.DataEditingAddr - 1
            elif imgui.is_key_pressed(imgui.get_key_index(imgui.KEY_RIGHT_ARROW)) and ptrdiff_t(self.DataEditingAddr) < ptrdiff_t(mem_size) - 1:        data_editing_addr_next = self.DataEditingAddr + 1

        # Draw vertical separator
        window_pos = imgui.get_window_position()
        if self.OptShowAscii:
            draw_list.add_line(window_pos.x + s.OffsetAsciiMinX - s.GlyphWidth, window_pos.y, window_pos.x + s.OffsetAsciiMinX - s.GlyphWidth, window_pos.y + 9999, imgui.get_color_u32_idx(imgui.COLOR_BORDER))

        color_text = imgui.get_color_u32_idx(imgui.COLOR_TEXT)
        color_disabled = imgui.get_color_u32_idx(imgui.COLOR_TEXT_DISABLED) if self.OptGreyOutZeroes else color_text

        format_address = "%0*" + _PRISizeT + "X: " if self.OptUpperCaseHex else "%0*" + _PRISizeT + "x: "
        format_data = "%0*" + _PRISizeT + "X" if self.OptUpperCaseHex else "%0*" + _PRISizeT + "x"
        format_byte = "%02X" if self.OptUpperCaseHex else "%02x"
        format_byte_space = "%02X " if self.OptUpperCaseHex else "%02x "

        self.MouseHovered = False
        self.MouseHoveredAddr = 0

        while clipper.Step():
            for line_i in range(clipper.DisplayStart, clipper.DisplayEnd):  # display only visible lines
                addr = line_i * self.Cols
                imgui.text(format_address % (s.AddrDigitsCount, base_display_addr + addr))

                # Draw Hexadecimal
                n = 0
                while n < self.Cols and addr < mem_size:
                    byte_pos_x = s.OffsetHexMinX + s.HexCellWidth * n
                    if self.OptMidColsCount > 0:
                        byte_pos_x += float(n // self.OptMidColsCount) * s.SpacingBetweenMidCols
                    imgui.same_line(byte_pos_x)

                    # Draw highlight or custom background color
                    is_highlight_from_user_range = (addr >= self.HighlightMin and addr < self.HighlightMax)
                    is_highlight_from_user_func = (self.HighlightFn and self.HighlightFn(mem_data, addr, self.UserData))
                    is_highlight_from_preview = (addr >= self.DataPreviewAddr and addr < size_t(self.DataPreviewAddr + preview_data_type_size))

                    bg_color = 0
                    is_next_byte_highlighted = False
                    if is_highlight_from_user_range or is_highlight_from_user_func or is_highlight_from_preview:
                        is_next_byte_highlighted = (addr + 1 < mem_size) and ((self.HighlightMax != size_t(-1) and addr + 1 < self.HighlightMax) or (self.HighlightFn and self.HighlightFn(mem_data, addr + 1, self.UserData)) or (addr + 1 < size_t(self.DataPreviewAddr + preview_data_type_size)))
                        bg_color = self.HighlightColor
                    elif self.BgColorFn is not None:
                        is_next_byte_highlighted = (addr + 1 < mem_size) and ((self.BgColorFn(mem_data, addr + 1, self.UserData) & IM_COL32_A_MASK) != 0)
                        bg_color = self.BgColorFn(mem_data, addr, self.UserData)
                    if bg_color != 0:
                        bg_width = s.GlyphWidth * 2
                        if is_next_byte_highlighted or (n + 1 == self.Cols):
                            bg_width = s.HexCellWidth
                            if self.OptMidColsCount > 0 and n > 0 and (n + 1) < self.Cols and ((n + 1) % self.OptMidColsCount) == 0:
                                bg_width += s.SpacingBetweenMidCols
                        pos = imgui.get_cursor_screen_pos()
                        draw_list.add_rect_filled(pos.x, pos.y, pos.x + bg_width, pos.y + s.LineHeight, bg_color)

                    if self.DataEditingAddr == addr:
                        # Display text input on current byte
                        data_write = False
                        imgui.push_id(str(addr))
                        if self.DataEditingTakeFocus:
                            imgui.set_keyboard_focus_here(0)
                            self.AddrInputBuf = ImSnprintf(32, format_data, s.AddrDigitsCount, base_display_addr + addr)
                            self.DataInputBuf = ImSnprintf(32, format_byte, self.ReadFn(mem_data, addr, self.UserData) if self.ReadFn else mem_data[addr])

                        class InputTextUserData:
                            # FIXME: We should have a way to retrieve the text edit cursor position more easily in the API, this is rather tedious. This is such a ugly mess we may be better off not using InputText() at all here.
                            @staticmethod
                            def Callback(data):
                                user_data = data.user_data
                                if not data.has_selection():
                                    user_data.CursorPos = data.cursor_pos
                                if IMGUI_VERSION_NUM < 19102:
                                    if data.flags & imgui.INPUT_TEXT_READ_ONLY:
                                        return 0
                                if data.selection_start == 0 and data.selection_end == data.buffer_text_length:
                                    # When not editing a byte, always refresh its InputText content pulled from underlying memory data
                                    # (this is a bit tricky, since InputText technically "owns" the master copy of the buffer we edit it in there)
                                    data.delete_chars(0, data.buffer_text_length)
                                    data.insert_chars(0, user_data.CurrentBufOverwrite)
                                    data.selection_start = 0
                                    data.selection_end = 2
                                    data.cursor_pos = 0
                                return 0
                            CurrentBufOverwrite = ""  # Input
                            CursorPos = 0             # Output
                        input_text_user_data = InputTextUserData()
                        input_text_user_data.CursorPos = -1
                        input_text_user_data.CurrentBufOverwrite = ImSnprintf(3, format_byte, self.ReadFn(mem_data, addr, self.UserData) if self.ReadFn else mem_data[addr])
                        flags = imgui.INPUT_TEXT_CHARS_HEXADECIMAL | imgui.INPUT_TEXT_ENTER_RETURNS_TRUE | imgui.INPUT_TEXT_AUTO_SELECT_ALL | imgui.INPUT_TEXT_NO_HORIZONTAL_SCROLL | imgui.INPUT_TEXT_CALLBACK_ALWAYS
                        if self.ReadOnly:
                            flags |= imgui.INPUT_TEXT_READ_ONLY
                        flags |= imgui.INPUT_TEXT_ALWAYS_OVERWRITE  # was ImGuiInputTextFlags_AlwaysInsertMode
                        imgui.set_next_item_width(s.GlyphWidth * 2)
                        changed, self.DataInputBuf = imgui.input_text("##data", self.DataInputBuf, 32, flags, InputTextUserData.Callback, input_text_user_data)
                        if changed:
                            data_write = data_next = True
                        elif not self.DataEditingTakeFocus and not imgui.is_item_active():
                            self.DataEditingAddr = data_editing_addr_next = size_t(-1)
                        self.DataEditingTakeFocus = False
                        if input_text_user_data.CursorPos >= 2:
                            data_write = data_next = True
                        if data_editing_addr_next != size_t(-1):
                            data_write = data_next = False
                        data_input_value = [0]
                        if not self.ReadOnly and data_write and sscanf(self.DataInputBuf, "%X", data_input_value) == 1:
                            if self.WriteFn:
                                self.WriteFn(mem_data, addr, data_input_value[0] & 0xFF, self.UserData)
                            else:
                                mem_data[addr] = data_input_value[0] & 0xFF
                        if imgui.is_item_hovered():
                            self.MouseHovered = True
                            self.MouseHoveredAddr = addr
                        imgui.pop_id()
                    else:
                        # NB: The trailing space is not visible but ensure there's no gap that the mouse cannot click on.
                        b = self.ReadFn(mem_data, addr, self.UserData) if self.ReadFn else mem_data[addr]

                        if self.OptShowHexII:
                            if (b >= 32 and b < 128):
                                imgui.text(".%c " % b)
                            elif b == 0xFF and self.OptGreyOutZeroes:
                                imgui.text_disabled("## ")
                            elif b == 0x00:
                                imgui.text("   ")
                            else:
                                imgui.text(format_byte_space % b)
                        else:
                            if b == 0 and self.OptGreyOutZeroes:
                                imgui.text_disabled("00 ")
                            else:
                                imgui.text(format_byte_space % b)
                        if imgui.is_item_hovered():
                            self.MouseHovered = True
                            self.MouseHoveredAddr = addr
                            if imgui.is_mouse_clicked(0):
                                self.DataEditingTakeFocus = True
                                data_editing_addr_next = addr
                    n += 1
                    addr += 1

                if self.OptShowAscii:
                    # Draw ASCII values
                    imgui.same_line(s.OffsetAsciiMinX)
                    pos = ImVec2(*imgui.get_cursor_screen_pos())
                    addr = line_i * self.Cols

                    mouse_off_x = imgui.get_io().mouse_pos.x - pos.x
                    mouse_addr = addr + int(mouse_off_x / s.GlyphWidth) if (mouse_off_x >= 0.0 and mouse_off_x < s.OffsetAsciiMaxX - s.OffsetAsciiMinX) else size_t(-1)

                    imgui.push_id(str(line_i))
                    if imgui.invisible_button("ascii", s.OffsetAsciiMaxX - s.OffsetAsciiMinX, s.LineHeight):
                        self.DataEditingAddr = self.DataPreviewAddr = mouse_addr
                        self.DataEditingTakeFocus = True
                    if imgui.is_item_hovered():
                        self.MouseHovered = True
                        self.MouseHoveredAddr = mouse_addr
                    imgui.pop_id()
                    n = 0
                    while n < self.Cols and addr < mem_size:
                        if addr == self.DataEditingAddr:
                            draw_list.add_rect_filled(pos.x, pos.y, pos.x + s.GlyphWidth, pos.y + s.LineHeight, imgui.get_color_u32_idx(imgui.COLOR_FRAME_BACKGROUND))
                            draw_list.add_rect_filled(pos.x, pos.y, pos.x + s.GlyphWidth, pos.y + s.LineHeight, imgui.get_color_u32_idx(imgui.COLOR_TEXT_SELECTED_BACKGROUND))
                        elif self.BgColorFn:
                            draw_list.add_rect_filled(pos.x, pos.y, pos.x + s.GlyphWidth, pos.y + s.LineHeight, self.BgColorFn(mem_data, addr, self.UserData))
                        c = self.ReadFn(mem_data, addr, self.UserData) if self.ReadFn else mem_data[addr]
                        display_c = ord('.') if (c < 32 or c >= 128) else c
                        draw_list.add_text(pos.x, pos.y, color_text if (display_c == c) else color_disabled, chr(display_c))
                        pos.x += s.GlyphWidth
                        n += 1
                        addr += 1
        imgui.pop_style_var(2)
        child_width = imgui.get_window_size().x
        imgui.end_child()

        # Notify the main window of our ideal child content size (FIXME: we are missing an API to get the contents size from the child)
        backup_pos = imgui.get_cursor_screen_pos()
        imgui.set_cursor_pos_x(s.WindowWidth)
        imgui.dummy(0.0, 0.0)
        imgui.set_cursor_screen_pos(backup_pos)

        if data_next and self.DataEditingAddr + 1 < mem_size:
            self.DataEditingAddr = self.DataPreviewAddr = self.DataEditingAddr + 1
            self.DataEditingTakeFocus = True
        elif data_editing_addr_next != size_t(-1):
            self.DataEditingAddr = self.DataPreviewAddr = data_editing_addr_next
            self.DataEditingTakeFocus = True

        lock_show_data_preview = self.OptShowDataPreview
        if self.OptShowOptions:
            imgui.separator()
            self.DrawOptionsLine(s, mem_data, mem_size, base_display_addr)

        if lock_show_data_preview:
            imgui.separator()
            self.DrawPreviewLine(s, mem_data, mem_size, base_display_addr)

        if self.GotoAddr != size_t(-1):
            if self.GotoAddr < mem_size:
                imgui.begin_child("##scrolling")
                imgui.set_scroll_y((self.GotoAddr // self.Cols) * imgui.get_text_line_height() - avail_size.y * 0.5)
                imgui.end_child()
                self.DataEditingAddr = self.DataPreviewAddr = self.GotoAddr
                self.DataEditingTakeFocus = True
            self.GotoAddr = size_t(-1)

        contents_pos_end = (contents_pos_start.x + child_width, imgui.get_cursor_screen_pos().y)
        # ImGui::GetForegroundDrawList()->AddRect(contents_pos_start, contents_pos_end, IM_COL32(255, 0, 0, 255));
        if self.OptShowOptions:
            if imgui.is_mouse_hovering_rect(contents_pos_start.x, contents_pos_start.y, contents_pos_end[0], contents_pos_end[1]):
                if imgui.is_window_hovered(imgui.HOVERED_CHILD_WINDOWS) and imgui.is_mouse_released(1):
                    imgui.open_popup("OptionsPopup")

        if imgui.begin_popup("OptionsPopup"):
            imgui.set_next_item_width(s.GlyphWidth * 7 + style.frame_padding.x * 2.0)
            changed, self.Cols = imgui.drag_int("##cols", self.Cols, 0.2, 4, 32, "%d cols")
            if changed:
                self.ContentsWidthChanged = True
                if self.Cols < 1:
                    self.Cols = 1
            _, self.OptShowDataPreview = imgui.checkbox("Show Data Preview", self.OptShowDataPreview)
            _, self.OptShowHexII = imgui.checkbox("Show HexII", self.OptShowHexII)
            changed, self.OptShowAscii = imgui.checkbox("Show Ascii", self.OptShowAscii)
            if changed:
                self.ContentsWidthChanged = True
            _, self.OptGreyOutZeroes = imgui.checkbox("Grey out zeroes", self.OptGreyOutZeroes)
            _, self.OptUpperCaseHex = imgui.checkbox("Uppercase Hex", self.OptUpperCaseHex)

            imgui.end_popup()

    def DrawOptionsLine(self, s, mem_data, mem_size, base_display_addr):
        IM_UNUSED(mem_data)
        style = imgui.get_style()
        format_range = "Range %0*" + _PRISizeT + "X..%0*" + _PRISizeT + "X" if self.OptUpperCaseHex else "Range %0*" + _PRISizeT + "x..%0*" + _PRISizeT + "x"

        # Options menu
        if imgui.button("Options"):
            imgui.open_popup("OptionsPopup")

        imgui.same_line()
        imgui.text(format_range % (s.AddrDigitsCount, base_display_addr, s.AddrDigitsCount, base_display_addr + mem_size - 1))
        imgui.same_line()
        imgui.set_next_item_width((s.AddrDigitsCount + 1) * s.GlyphWidth + style.frame_padding.x * 2.0)
        changed, self.AddrInputBuf = imgui.input_text("##addr", self.AddrInputBuf, 32, imgui.INPUT_TEXT_CHARS_HEXADECIMAL | imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
        if changed:
            goto_addr = [0]
            if sscanf(self.AddrInputBuf, "%" + _PRISizeT + "X", goto_addr) == 1:
                self.GotoAddr = goto_addr[0] - base_display_addr
                self.HighlightMin = self.HighlightMax = size_t(-1)

        # if (MouseHovered)
        # {
        #     ImGui::SameLine();
        #     ImGui::Text("Hovered: %p", MouseHoveredAddr);
        # }

    def DrawPreviewLine(self, s, mem_data_void, mem_size, base_display_addr):
        IM_UNUSED(base_display_addr)
        mem_data = mem_data_void
        style = imgui.get_style()
        imgui.align_text_to_frame_padding()
        imgui.text("Preview as:")
        imgui.same_line()
        imgui.set_next_item_width((s.GlyphWidth * 10.0) + style.frame_padding.x * 2.0 + style.item_inner_spacing.x)

        supported_data_types = (imgui.DATA_TYPE_S8, imgui.DATA_TYPE_U8, imgui.DATA_TYPE_S16, imgui.DATA_TYPE_U16, imgui.DATA_TYPE_S32, imgui.DATA_TYPE_U32, imgui.DATA_TYPE_S64, imgui.DATA_TYPE_U64, imgui.DATA_TYPE_FLOAT, imgui.DATA_TYPE_DOUBLE)
        if imgui.begin_combo("##combo_type", self.DataTypeGetDesc(self.PreviewDataType), imgui.COMBO_HEIGHT_LARGEST):
            for n in range(len(supported_data_types)):
                data_type = supported_data_types[n]
                if imgui.selectable(self.DataTypeGetDesc(data_type), self.PreviewDataType == data_type)[0]:
                    self.PreviewDataType = data_type
            imgui.end_combo()
        imgui.same_line()
        imgui.set_next_item_width((s.GlyphWidth * 6.0) + style.frame_padding.x * 2.0 + style.item_inner_spacing.x)
        _, self.PreviewEndianness = imgui.combo("##combo_endianness", self.PreviewEndianness, ["LE", "BE"])

        buf = [""]
        x = s.GlyphWidth * 6.0
        has_value = self.DataPreviewAddr != size_t(-1)
        if has_value:
            self.DrawPreviewData(self.DataPreviewAddr, mem_data, mem_size, self.PreviewDataType, self.DataFormat_Dec, buf, 128)
        imgui.text("Dec"); imgui.same_line(x); imgui.text_unformatted(buf[0] if has_value else "N/A")
        if has_value:
            self.DrawPreviewData(self.DataPreviewAddr, mem_data, mem_size, self.PreviewDataType, self.DataFormat_Hex, buf, 128)
        imgui.text("Hex"); imgui.same_line(x); imgui.text_unformatted(buf[0] if has_value else "N/A")
        if has_value:
            self.DrawPreviewData(self.DataPreviewAddr, mem_data, mem_size, self.PreviewDataType, self.DataFormat_Bin, buf, 128)
        buf[0] = buf[0][:128 - 1]
        imgui.text("Bin"); imgui.same_line(x); imgui.text_unformatted(buf[0] if has_value else "N/A")

    # Utilities for Data Preview (since we don't access imgui_internal.h)
    # FIXME: This technically depends on ImGuiDataType order.
    def DataTypeGetDesc(self, data_type):
        descs = ("Int8", "Uint8", "Int16", "Uint16", "Int32", "Uint32", "Int64", "Uint64", "Float", "Double")
        IM_ASSERT(data_type >= 0 and data_type < len(descs))
        return descs[data_type]

    def DataTypeGetSize(self, data_type):
        sizes = (1, 1, 2, 2, 4, 4, 8, 8, 4, 8)
        IM_ASSERT(data_type >= 0 and data_type < len(sizes))
        return sizes[data_type]

    def DataFormatGetDesc(self, data_format):
        descs = ("Bin", "Dec", "Hex")
        IM_ASSERT(data_format >= 0 and data_format < self.DataFormat_COUNT)
        return descs[data_format]

    def IsBigEndian(self):
        x = 1
        c = struct.pack("=H", x)    # memcpy(c, &x, 2)
        return c[0] != 0

    @staticmethod
    def EndiannessCopyBigEndian(_dst, _src, s, is_little_endian):
        if is_little_endian:
            dst = 0
            src = s - 1
            for i in range(s):
                _dst[dst] = _src[src]
                dst += 1
                src -= 1
            return _dst
        else:
            _dst[0:s] = _src[0:s]
            return _dst

    @staticmethod
    def EndiannessCopyLittleEndian(_dst, _src, s, is_little_endian):
        if is_little_endian:
            _dst[0:s] = _src[0:s]
            return _dst
        else:
            dst = 0
            src = s - 1
            for i in range(s):
                _dst[dst] = _src[src]
                dst += 1
                src -= 1
            return _dst

    _EndiannessCopy_fp = None

    def EndiannessCopy(self, dst, src, size):
        fp = MemoryEditor._EndiannessCopy_fp
        if fp is None:
            fp = MemoryEditor._EndiannessCopy_fp = MemoryEditor.EndiannessCopyBigEndian if self.IsBigEndian() else MemoryEditor.EndiannessCopyLittleEndian
        return fp(dst, src, size, self.PreviewEndianness)

    def FormatBinary(self, buf, width):
        IM_ASSERT(width <= 64)
        out_buf = []
        n = width // 8
        for j in range(n - 1, -1, -1):
            for i in range(8):
                out_buf.append('1' if (buf[j] & (1 << (7 - i))) else '0')
            out_buf.append(' ')
        IM_ASSERT(len(out_buf) < 64 + 8 + 1)
        return "".join(out_buf)

    # [Internal]
    def DrawPreviewData(self, addr, mem_data, mem_size, data_type, data_format, out_buf, out_buf_size):
        buf = bytearray(8)
        elem_size = self.DataTypeGetSize(data_type)
        size = mem_size - addr if addr + elem_size > mem_size else elem_size
        if self.ReadFn:
            for i in range(size):
                buf[i] = self.ReadFn(mem_data, addr + i, self.UserData)
        else:
            buf[0:size] = mem_data[addr:addr + size]

        if data_format == self.DataFormat_Bin:
            binbuf = bytearray(8)
            self.EndiannessCopy(binbuf, buf, size)
            out_buf[0] = ImSnprintf(out_buf_size, "%s", self.FormatBinary(binbuf, size * 8))
            return

        out_buf[0] = ""
        if data_type == imgui.DATA_TYPE_S8:
            data = bytearray(1)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=b", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%d", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%02x", data & 0xFF); return
        elif data_type == imgui.DATA_TYPE_U8:
            data = bytearray(1)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=B", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%u", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%02x", data & 0XFF); return
        elif data_type == imgui.DATA_TYPE_S16:
            data = bytearray(2)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=h", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%hd", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%04x", data & 0xFFFF); return
        elif data_type == imgui.DATA_TYPE_U16:
            data = bytearray(2)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=H", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%hu", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%04x", data & 0xFFFF); return
        elif data_type == imgui.DATA_TYPE_S32:
            data = bytearray(4)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=i", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%d", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%08x", data & 0xFFFFFFFF); return
        elif data_type == imgui.DATA_TYPE_U32:
            data = bytearray(4)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=I", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%u", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%08x", data); return
        elif data_type == imgui.DATA_TYPE_S64:
            data = bytearray(8)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=q", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%d", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%016x", data & 0xFFFFFFFFFFFFFFFF); return
        elif data_type == imgui.DATA_TYPE_U64:
            data = bytearray(8)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=Q", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%u", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "0x%016x", data); return
        elif data_type == imgui.DATA_TYPE_FLOAT:
            data = bytearray(4)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=f", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%f", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "%s", float.hex(data)); return
        elif data_type == imgui.DATA_TYPE_DOUBLE:
            data = bytearray(8)
            self.EndiannessCopy(data, buf, size)
            data = struct.unpack("=d", data)[0]
            if data_format == self.DataFormat_Dec: out_buf[0] = ImSnprintf(out_buf_size, "%f", data); return
            if data_format == self.DataFormat_Hex: out_buf[0] = ImSnprintf(out_buf_size, "%s", float.hex(data)); return
        IM_ASSERT(0)  # Shouldn't reach

# ---- bridge

mem_edit = MemoryEditor()
TYPE_NAMES = ("Int8", "Uint8", "Int16", "Uint16", "Int32", "Uint32", "Int64", "Uint64", "Float", "Double")
applied = {}


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def draw():
    m = mem_edit
    mem_size = max(1, min(len(MEMORY), _int(STATE["bytes"], len(MEMORY))))
    cols = max(1, min(64, _int(STATE["cols"], 16)))
    if applied.get("cols", cols) != cols:
        m.ContentsWidthChanged = True       # as the Options popup's cols drag does
    m.Cols = cols
    m.OptShowOptions = bool(STATE["show_options"])
    m.OptShowDataPreview = bool(STATE["show_data_preview"])
    m.OptShowAscii = bool(STATE["show_ascii"])
    m.OptShowHexII = bool(STATE["show_hexii"])
    m.OptGreyOutZeroes = bool(STATE["grey_out_zeroes"])
    m.OptUpperCaseHex = bool(STATE["uppercase_hex"])
    m.OptMidColsCount = max(0, min(64, _int(STATE["mid_cols"], 8)))
    preview = _int(STATE["preview_addr"], -1)
    m.DataPreviewAddr = preview if 0 <= preview < mem_size else size_t(-1)
    name = STATE["preview_type"]
    m.PreviewDataType = TYPE_NAMES.index(name) if name in TYPE_NAMES else imgui.DATA_TYPE_S32
    m.PreviewEndianness = 1 if STATE["endianness"] == "BE" else 0
    m.AddrInputBuf = str(STATE["goto"])[:31]
    span = list(STATE["highlight"]) if isinstance(STATE["highlight"], (list, tuple)) else []
    if len(span) >= 2:
        m.HighlightMin, m.HighlightMax = max(0, _int(span[0], 0)), max(0, _int(span[1], 0))
    else:
        m.HighlightMin = m.HighlightMax = size_t(-1)
    applied["cols"] = cols

    s = MemoryEditor.Sizes()
    m.CalcSizes(s, mem_size, BASE_ADDR)
    imgui.set_next_window_position(8, 8, imgui.ALWAYS)
    fields = ("Cols", "OptShowDataPreview", "OptShowAscii", "OptShowHexII", "OptGreyOutZeroes", "OptUpperCaseHex",
              "DataPreviewAddr", "PreviewDataType", "PreviewEndianness", "AddrInputBuf")
    before = {f: getattr(m, f) for f in fields}
    m.DrawWindow("Memory Editor", MEMORY, mem_size, BASE_ADDR)
    imgui.set_window_size_named("Memory Editor", s.WindowWidth, SIZE[1] - 16, imgui.ALWAYS)

    with imgui.begin("Memory Editor"):              # the popup the right click opens
        if STATE["options_popup"] and not imgui.is_popup_open("OptionsPopup"):
            imgui.open_popup("OptionsPopup")
        elif not STATE["options_popup"] and imgui.is_popup_open("OptionsPopup"):
            if imgui.begin_popup("OptionsPopup"):
                imgui.close_current_popup()
                imgui.end_popup()

    changed = {f for f in fields if getattr(m, f) != before[f]}     # copy back only what the frame changed
    if "Cols" in changed:
        STATE["cols"] = m.Cols
    if "OptShowDataPreview" in changed:
        STATE["show_data_preview"] = m.OptShowDataPreview
    if "OptShowAscii" in changed:
        STATE["show_ascii"] = m.OptShowAscii
    if "OptShowHexII" in changed:
        STATE["show_hexii"] = m.OptShowHexII
    if "OptGreyOutZeroes" in changed:
        STATE["grey_out_zeroes"] = m.OptGreyOutZeroes
    if "OptUpperCaseHex" in changed:
        STATE["uppercase_hex"] = m.OptUpperCaseHex
    if "DataPreviewAddr" in changed:
        STATE["preview_addr"] = m.DataPreviewAddr if m.DataPreviewAddr != size_t(-1) else -1
    if "PreviewDataType" in changed:
        STATE["preview_type"] = m.DataTypeGetDesc(m.PreviewDataType)
    if "PreviewEndianness" in changed:
        STATE["endianness"] = "BE" if m.PreviewEndianness else "LE"
    if "AddrInputBuf" in changed:
        STATE["goto"] = m.AddrInputBuf
