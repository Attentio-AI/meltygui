"""chips: the Z80 CPU and Disassembler debugger windows of Andre Weissflog's emulators (KC85, ZX Spectrum, CPC).

Ported from https://github.com/floooh/chips at 7ef8776, ui/ui_z80.h, ui/ui_chip.h, ui/ui_dasm.h and the helpers they
call in ui/ui_util.h, translated line by line from C++.
Copyright (c) 2018 Andre Weissflog. zlib/libpng licence: the text is in the LICENSE beside this file.
"""
import meltygui_imgui as imgui      # the original reaches it as ImGui::

TITLE = "chips debugger"
SIZE = (800, 520)
STATE = {
    "cpu_window": True,         # the Z80 CPU window
    "dasm_window": True,        # the Disassembler window
    "start_addr": 0x0000,       # where the disassembly starts
    "layer": 0,                 # the memory layer it reads (CPU Mapped, Layer 0 ...)
    "stack": [0x000E, 0x0070],  # the bookmark stack of jumps followed
    "stack_pos": 1,             # its selected entry
    "highlight": 0x000D,        # the address highlighted in green (a jump target under the pointer)
    "pc": 0x0087,               # the CPU's program counter
    "flags": 0x44,              # the F register
    "pins": ["M1", "MREQ", "RD"],   # the CPU pins that are active
}

# ---- stand-ins
# What the windows get from the emulator: the Z80 CPU state, the system's memory and chips' z80dasm.h
# disassembler (rebuilt here: a compact decoder printing chips' format). The machine runs a small homebrew program.

FLT_MAX = 3.402823466e+38
UI_CHIP_MAX_PINS = 64
UI_DASM_USE_Z80 = True          # the build's #defines
UI_DASM_USE_M6502 = False
UI_DASM_USE_W65C02 = False
m6502dasm_op = w65c02dasm_op = None     # not compiled into this build


def CHIPS_ASSERT(c):
    assert c


def ui_util_options_menu():
    pass


Z80_CF, Z80_NF, Z80_VF, Z80_XF, Z80_HF, Z80_YF, Z80_ZF, Z80_SF = 1, 2, 4, 8, 16, 32, 64, 128
PIN = {"M1": 24, "MREQ": 25, "IORQ": 26, "RD": 27, "WR": 28, "HALT": 29, "INT": 30, "RES": 31, "NMI": 32,
       "WAIT": 33, "RFSH": 34}
for _n in range(16):
    PIN["A%d" % _n] = _n
for _n in range(8):
    PIN["D%d" % _n] = 16 + _n
Z80 = {name: 1 << bit for name, bit in PIN.items()}


def Z80_GET_ADDR(p):
    return p & 0xFFFF


def Z80_GET_DATA(p):
    return (p >> 16) & 0xFF


class z80_t:
    def __init__(self):
        self.af, self.bc, self.de, self.hl = 0x1F44, 0xFDFE, 0x4001, 0x4000
        self.af2, self.bc2, self.de2, self.hl2 = 0x0000, 0x0000, 0x0000, 0x0000
        self.ix, self.iy, self.pc, self.sp = 0xC010, 0x5C3A, 0x0087, 0xFEFA
        self.ir, self.wz = 0x3F21, 0x0084
        self.im = 1
        self.iff1 = self.iff2 = True
        self.pins = 0

    @property
    def f(self):
        return self.af & 0xFF


def ui_chip_pin(name, slot, mask):
    return {"name": name, "slot": slot, "mask": mask}


_cpu_pins = [ui_chip_pin(n, s, Z80[n]) for s, n in enumerate(
    ["D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "M1", "MREQ", "IORQ", "RD", "WR", "RFSH", "HALT", "INT", "NMI",
     "WAIT"] + ["A%d" % i for i in range(16)])]


def _program():
    code = {
        0x0000: "F3 31 00 FF ED 56 CD 48 00 CD 58 00 FB 76 CD 70 00 3A 00 C0 FE 01 28 05 CD 80 00 18 F0 21 00 C1 34 18 EA",
        0x0038: "F5 E5 2A 02 C0 23 22 02 C0 E1 F1 FB ED 4D",
        0x0048: "21 00 40 11 01 40 01 FF 17 36 00 ED B0 C9",
        0x0058: "AF 32 00 C0 21 00 00 22 02 C0 DD 21 10 C0 DD 36 00 80 DD 36 01 60 C9",
        0x0070: "01 FE FD ED 78 2F E6 1F 32 00 C0 C9",
        0x0080: "DD 21 10 C0 3A 00 C0 CB 47 28 03 DD 35 00 CB 4F 28 03 DD 34 00 CB 57 C4 C0 00 C9",
        0x00C0: "DD 7E 01 FE 20 D8 D6 04 DD 77 01 06 08 10 FE C9",
        0x00D0: "48 41 52 42 4F 52 20 52 55 4E 00",
    }
    mem = bytearray(0x10000)
    for addr, text in code.items():
        data = bytes.fromhex(text)
        mem[addr:addr + len(data)] = data
    return mem


def _sound_bank():
    mem = bytearray(0x10000)
    data = bytes.fromhex("3E 07 D3 FE 01 FD FF 3E 07 ED 79 06 BF 3E 38 ED 79 21 40 00 7E B7 C8 06 FF ED 79 23 18 F6 C9")
    mem[0:len(data)] = data
    return mem


MEMORY = [_program(), _program(), _sound_bank()]       # CPU Mapped, Layer 0 (RAM), Layer 1 (sound bank)


def _mem_read(layer, addr, user_data):
    return MEMORY[layer][addr & 0xFFFF] if layer < len(MEMORY) else 0


_R = ["B", "C", "D", "E", "H", "L", "(HL)", "A"]
_RP = ["BC", "DE", "HL", "SP"]
_RP2 = ["BC", "DE", "HL", "AF"]
_CC = ["NZ", "Z", "NC", "C", "PO", "PE", "P", "M"]
_ALU = ["ADD A,", "ADC A,", "SUB ", "SBC A,", "AND ", "XOR ", "OR ", "CP "]
_ROT = ["RLC", "RRC", "RL", "RR", "SLA", "SRA", "SLL", "SRL"]
_BLI = {(4, 0): "LDI", (4, 1): "CPI", (4, 2): "INI", (4, 3): "OUTI", (5, 0): "LDD", (5, 1): "CPD", (5, 2): "IND",
        (5, 3): "OUTD", (6, 0): "LDIR", (6, 1): "CPIR", (6, 2): "INIR", (6, 3): "OTIR", (7, 0): "LDDR",
        (7, 1): "CPDR", (7, 2): "INDR", (7, 3): "OTDR"}


def z80dasm_op(pc, in_cb, out_cb, user_data):     # chips' z80dasm.h: numbers as 1234h, offsets as +5
    def fetch():
        nonlocal pc
        pc = (pc + 1) & 0xFFFF
        return in_cb(user_data)

    def u8():
        return "%02Xh" % fetch()

    def u16():
        lo = fetch()
        return "%04Xh" % (lo | (fetch() << 8))

    def d8(d):
        return ("-%d" % -d) if d < 0 else ("+%d" % d)

    def s8(v):
        return v - 256 if v >= 128 else v

    op = fetch()
    pre = ""
    if op in (0xDD, 0xFD):
        pre = "IX" if op == 0xDD else "IY"
        op = fetch()
    r = list(_R)
    rp = list(_RP)
    rp2 = list(_RP2)
    if pre:
        r[4], r[5], r[6] = pre + "H", pre + "L", "(" + pre
        rp[2] = rp2[2] = pre
    disp = None

    def m(i):                   # r[i], with (IX+d) read when it is memory
        nonlocal disp
        if i == 6 and pre:
            if disp is None:
                disp = s8(fetch())
            return "(%s%s)" % (pre, d8(disp))
        return r[i]

    x, y, z, p, q = op >> 6, (op >> 3) & 7, op & 7, (op >> 4) & 3, (op >> 3) & 1
    if op == 0xCB:
        if pre:
            disp = s8(fetch())
        op2 = fetch()
        x, y, z = op2 >> 6, (op2 >> 3) & 7, op2 & 7
        target = "(%s%s)" % (pre, d8(disp)) if pre else _R[z]
        s = (_ROT[y] + " " + target) if x == 0 else ("%s %d,%s" % (("BIT", "RES", "SET")[x - 1], y, target))
    elif op == 0xED:
        op2 = fetch()
        x, y, z, p, q = op2 >> 6, (op2 >> 3) & 7, op2 & 7, (op2 >> 4) & 3, (op2 >> 3) & 1
        if x == 1:
            if z == 0:
                s = ("IN %s,(C)" % _R[y]) if y != 6 else "IN (C)"
            elif z == 1:
                s = ("OUT (C),%s" % _R[y]) if y != 6 else "OUT (C),0"
            elif z == 2:
                s = ("SBC HL,%s" if q == 0 else "ADC HL,%s") % _RP[p]
            elif z == 3:
                s = ("LD (%s),%s" % (u16(), _RP[p])) if q == 0 else ("LD %s,(%s)" % (_RP[p], u16()))
            elif z == 4:
                s = "NEG"
            elif z == 5:
                s = "RETI" if y == 1 else "RETN"
            elif z == 6:
                s = "IM %s" % ("0", "0", "1", "2")[y & 3]
            else:
                s = ("LD I,A", "LD R,A", "LD A,I", "LD A,R", "RRD", "RLD", "NOP", "NOP")[y]
        elif x == 2 and (y, z) in _BLI:
            s = _BLI[(y, z)]
        else:
            s = "NOP"
    elif x == 0:
        if z == 0:
            s = ("NOP", "EX AF,AF'", None, None, None, None, None, None)[y] if y < 2 else None
            if y == 2:
                d = s8(fetch()); s = "DJNZ %04Xh" % ((pc + d) & 0xFFFF)
            elif y == 3:
                d = s8(fetch()); s = "JR %04Xh" % ((pc + d) & 0xFFFF)
            elif y >= 4:
                d = s8(fetch()); s = "JR %s,%04Xh" % (_CC[y - 4], (pc + d) & 0xFFFF)
        elif z == 1:
            s = ("LD %s,%s" % (rp[p], u16())) if q == 0 else ("ADD %s,%s" % (rp[2], rp[p]))
        elif z == 2:
            s = (("LD (BC),A", "LD (DE),A", None, None) if q == 0 else ("LD A,(BC)", "LD A,(DE)", None, None))[p]
            if p == 2:
                s = ("LD (%s),%s" % (u16(), rp[2])) if q == 0 else ("LD %s,(%s)" % (rp[2], u16()))
            elif p == 3:
                s = ("LD (%s),A" % u16()) if q == 0 else ("LD A,(%s)" % u16())
        elif z == 3:
            s = ("INC " if q == 0 else "DEC ") + rp[p]
        elif z == 4:
            s = "INC " + m(y)
        elif z == 5:
            s = "DEC " + m(y)
        elif z == 6:
            s = "LD %s,%s" % (m(y), u8())
        else:
            s = ("RLCA", "RRCA", "RLA", "RRA", "DAA", "CPL", "SCF", "CCF")[y]
    elif x == 1:
        if op == 0x76:
            s = "HALT"
        else:
            s = "LD %s,%s" % (m(y) if y == 6 else (_R[y] if z == 6 else r[y]),
                              m(z) if z == 6 else (_R[z] if y == 6 else r[z]))
    elif x == 2:
        s = _ALU[y] + m(z)
    else:
        if z == 0:
            s = "RET " + _CC[y]
        elif z == 1:
            s = ("POP " + rp2[p]) if q == 0 else ("RET", "EXX", "JP (%s)" % rp[2], "LD SP,%s" % rp[2])[p]
        elif z == 2:
            s = "JP %s,%s" % (_CC[y], u16())
        elif z == 3:
            if y == 0:
                s = "JP %s" % u16()
            elif y == 2:
                s = "OUT (%s),A" % u8()
            elif y == 3:
                s = "IN A,(%s)" % u8()
            else:
                s = ("", "", "", "", "EX (SP),%s" % rp[2], "EX DE,HL", "DI", "EI")[y]
        elif z == 4:
            s = "CALL %s,%s" % (_CC[y], u16())
        elif z == 5:
            s = ("PUSH " + rp2[p]) if q == 0 else ("CALL %s" % u16())
        elif z == 6:
            s = _ALU[y] + u8()
        else:
            s = "RST %02Xh" % (y * 8)
    for c in s:
        out_cb(c, user_data)
    return pc

# ---- original

# --- ui/ui_chip.h

def ui_chip_init(c, desc):
    CHIPS_ASSERT(c and desc)
    CHIPS_ASSERT(desc.name)
    c.__dict__.clear()
    c.name = desc.name
    if 0 == desc.num_slots:
        c.num_slots = desc.num_slots_left + desc.num_slots_right + desc.num_slots_top + desc.num_slots_bottom
        c.num_slots_left = desc.num_slots_left
        c.num_slots_right = desc.num_slots_right
        c.num_slots_top = desc.num_slots_top
        c.num_slots_bottom = desc.num_slots_bottom
    else:
        c.num_slots = desc.num_slots
        c.num_slots_right = desc.num_slots // 2
        c.num_slots_left = c.num_slots - c.num_slots_right
        c.num_slots_top = 0
        c.num_slots_bottom = 0
    CHIPS_ASSERT(c.num_slots > 0)
    c.pin_slot_dist = 16.0 if (desc.pin_slot_dist == 0) else float(desc.pin_slot_dist)
    c.pin_width = 12.0 if (desc.pin_width == 0) else float(desc.pin_width)
    c.pin_height = 12.0 if (desc.pin_height == 0) else float(desc.pin_height)
    c.pin_names_inside = desc.pin_names_inside
    c.name_outside = desc.name_outside
    if desc.chip_width == 0:
        if c.num_slots_top > 0:
            c.chip_width = c.num_slots_top * c.pin_slot_dist
        else:
            c.chip_width = 64.0
    else:
        c.chip_width = float(desc.chip_width)
    if desc.chip_height == 0:
        if c.num_slots_left > 0:
            c.chip_height = c.num_slots_left * c.pin_slot_dist
        else:
            c.chip_height = 64.0
    else:
        c.chip_height = float(desc.chip_height)
    c.pins = [None] * UI_CHIP_MAX_PINS
    for i in range(UI_CHIP_MAX_PINS):
        c.pins[i] = desc.pins[i]


def ui_chip_pin_pos(c, pin_index, cx, cy):
    CHIPS_ASSERT(c)
    CHIPS_ASSERT((pin_index >= 0) and (pin_index < UI_CHIP_MAX_PINS))
    pos = ui_chip_vec2_t(0.0, 0.0)
    if pin_index < c.num_slots:
        w = c.chip_width
        h = c.chip_height
        x0 = float(int(cx - (w * 0.5)))
        y0 = float(int(cy - (h * 0.5)))
        slot_dist = c.pin_slot_dist
        pwh = c.pin_width * 0.5
        phh = c.pin_height * 0.5
        l = c.num_slots_left
        r = c.num_slots_right
        t = c.num_slots_top
        b = c.num_slots_bottom
        pin = c.pins[pin_index]
        if pin.slot < l:
            # left side
            pos.x = x0 - pwh
            pos.y = y0 + slot_dist * 0.5 + pin.slot * slot_dist
        elif pin.slot < (l + r):
            # right side
            pos.x = x0 + w + pwh
            pos.y = y0 + slot_dist * 0.5 + (pin.slot - l) * slot_dist
        elif pin.slot < (l + r + t):
            # top side
            pos.x = x0 + slot_dist * 0.5 + (pin.slot - (l + r)) * slot_dist
            pos.y = y0 - phh
        elif pin.slot < (l + r + t + b):
            # bottom side
            pos.x = x0 + slot_dist * 0.5 + (pin.slot - (l + r + t)) * slot_dist
            pos.y = y0 + h + phh
    return pos


def ui_chip_pin_index(c, mask):
    CHIPS_ASSERT(c)
    for i in range(c.num_slots):
        if c.pins[i].mask == mask:
            return i
    return -1


def ui_chip_pinmask_pos(c, pin_mask, cx, cy):
    CHIPS_ASSERT(c)
    pin_index = ui_chip_pin_index(c, pin_mask)
    CHIPS_ASSERT(pin_index != -1)
    return ui_chip_pin_pos(c, pin_index, cx, cy)


def ui_chip_draw_at(c, pins, x, y):
    dl = imgui.get_window_draw_list()
    w = c.chip_width
    h = c.chip_height
    x0 = float(int(x - (w * 0.5)))
    y0 = float(int(y - (h * 0.5)))
    x1 = x0 + w
    y1 = y0 + h
    xm = float(int((x0 + x1) * 0.5))
    ym = float(int((y0 + y1) * 0.5))
    pw = c.pin_width
    ph = c.pin_height
    l = c.num_slots_left
    r = c.num_slots_right
    text_color = ui_util_color(imgui.COLOR_TEXT)
    line_color = text_color
    pin_color_on = imgui.get_color_u32_rgba(0.0, 1.0, 0.0, imgui.get_style().alpha)
    pin_color_off = imgui.get_color_u32_rgba(0.0, 0.25, 0.0, imgui.get_style().alpha)
    dl.add_rect(x0, y0, x1, y1, line_color)
    ts = imgui.calc_text_size(c.name)
    if c.name_outside:
        dl.add_text(xm - (ts.x / 2), y0 - ts.y, text_color, c.name)
    else:
        dl.add_text(xm - (ts.x / 2), ym - (ts.y / 2), text_color, c.name)
    px, py, tx, ty = 0.0, 0.0, 0.0, 0.0
    for i in range(c.num_slots):
        pin = c.pins[i]
        if not pin.name:
            break
        pin_pos = ui_chip_pin_pos(c, i, x, y)
        px = pin_pos.x - pw * 0.5
        py = pin_pos.y - ph * 0.5
        ts = imgui.calc_text_size(pin.name)
        if pin.slot < l:
            # left side
            if c.pin_names_inside:
                tx = px + pw + 4
            else:
                tx = px - ts.x - 4
            ty = py + (ph * 0.5) - (ts.y * 0.5)
        elif pin.slot < (l + r):
            # right side
            if c.pin_names_inside:
                tx = px - ts.x - 4
            else:
                tx = px + pw + 4
            ty = py + (ph * 0.5) - (ts.y * 0.5)
        else:
            # FIXME: top/bottom text (must be rendered vertical)
            tx = px
            ty = py
        dl.add_rect_filled(px, py, px + pw, py + ph, pin_color_on if (pins & pin.mask) else pin_color_off)
        dl.add_rect(px, py, px + pw, py + ph, line_color)
        dl.add_text(tx, ty, text_color, pin.name)


def ui_chip_draw(c, pins):
    canvas_pos = imgui.get_cursor_screen_pos()
    canvas_area = imgui.get_content_region_available()
    x = canvas_pos.x + (canvas_area.x * 0.5)
    y = canvas_pos.y + (canvas_area.y * 0.5)
    ui_chip_draw_at(c, pins, x, y)


def ui_chip_init_chip_desc(desc, name, num_slots, pins, num_pins):
    CHIPS_ASSERT(desc)
    CHIPS_ASSERT(name)
    CHIPS_ASSERT((num_slots >= 0) and (num_slots < UI_CHIP_MAX_PINS))
    CHIPS_ASSERT(pins and (num_pins <= num_slots))
    desc.__init__()
    desc.name = name
    desc.num_slots = num_slots
    for i in range(num_pins):
        CHIPS_ASSERT(pins[i].name)
        desc.pins[i] = pins[i]

# --- ui/ui_dasm.h

UI_DASM_MAX_LAYERS = 16
UI_DASM_MAX_STRLEN = 32
UI_DASM_MAX_BINLEN = 16
UI_DASM_NUM_LINES = 512
UI_DASM_MAX_STACK = 128

# CPU types
UI_DASM_CPUTYPE_Z80 = 0
UI_DASM_CPUTYPE_M6502 = 1
UI_DASM_CPUTYPE_W65C02 = 2


def ui_dasm_init(win, desc):
    CHIPS_ASSERT(win and desc)
    CHIPS_ASSERT(desc.title)
    win.__init__()
    win.title = desc.title
    win.cpu_type = desc.cpu_type
    win.read_cb = desc.read_cb
    win.start_addr = desc.start_addr
    win.user_data = desc.user_data
    win.init_x = float(desc.x)
    win.init_y = float(desc.y)
    win.init_w = float(400 if (desc.w == 0) else desc.w)
    win.init_h = float(256 if (desc.h == 0) else desc.h)
    win.open = win.last_open = desc.open
    win.highlight_color = 0xFF30FF30
    for i in range(UI_DASM_MAX_LAYERS):
        if desc.layers[i]:
            win.num_layers += 1
            win.layers[i] = desc.layers[i]
        else:
            break
    win.valid = True


def ui_dasm_discard(win):
    CHIPS_ASSERT(win and win.valid)
    win.valid = False


# disassembler callback to fetch the next instruction byte
def _ui_dasm_in_cb(user_data):
    win = user_data
    val = win.read_cb(win.cur_layer, win.cur_addr, win.user_data)
    win.cur_addr = (win.cur_addr + 1) & 0xFFFF
    if win.bin_pos < UI_DASM_MAX_BINLEN:
        win.bin_buf[win.bin_pos] = val
        win.bin_pos += 1
    return val


# disassembler callback to output a character
def _ui_dasm_out_cb(c, user_data):
    win = user_data
    if (win.str_pos + 1) < UI_DASM_MAX_STRLEN:
        win.str_buf = win.str_buf[:win.str_pos] + c
        win.str_pos += 1


# disassemble the next instruction
def _ui_dasm_disasm(win):
    win.str_pos = 0
    win.str_buf = ""
    win.bin_pos = 0
    if UI_DASM_USE_Z80:
        if win.cpu_type == UI_DASM_CPUTYPE_Z80:
            z80dasm_op(win.cur_addr, _ui_dasm_in_cb, _ui_dasm_out_cb, win)
            return
    if UI_DASM_USE_W65C02:
        if win.cpu_type == UI_DASM_CPUTYPE_W65C02:
            w65c02dasm_op(win.cur_addr, _ui_dasm_in_cb, _ui_dasm_out_cb, win)
            return
    # fall back to whichever 6502-family disassembler is compiled in
    if UI_DASM_USE_M6502:
        m6502dasm_op(win.cur_addr, _ui_dasm_in_cb, _ui_dasm_out_cb, win)
    elif UI_DASM_USE_W65C02:
        w65c02dasm_op(win.cur_addr, _ui_dasm_in_cb, _ui_dasm_out_cb, win)
    elif UI_DASM_USE_Z80:
        z80dasm_op(win.cur_addr, _ui_dasm_in_cb, _ui_dasm_out_cb, win)


def int8_t(v):
    return v - 256 if v >= 128 else v


# check if the current Z80 or m6502 instruction contains a jump target
def _ui_dasm_jumptarget(win, pc, out_addr):
    if win.cpu_type == UI_DASM_CPUTYPE_Z80:
        if win.bin_pos == 3:
            if win.bin_buf[0] in (
                    # CALL nnnn
                    0xCD,
                    # CALL cc,nnnn
                    0xDC, 0xFC, 0xD4, 0xC4,
                    0xF4, 0xEC, 0xE4, 0xCC,
                    # JP nnnn
                    0xC3,
                    # JP cc,nnnn
                    0xDA, 0xFA, 0xD2, 0xC2,
                    0xF2, 0xEA, 0xE2, 0xCA):
                out_addr.value = (win.bin_buf[2] << 8) | win.bin_buf[1]
                return True
        elif win.bin_pos == 2:
            if win.bin_buf[0] in (
                    # DJNZ d
                    0x10,
                    # JR d
                    0x18,
                    # JR cc,d
                    0x38, 0x30, 0x20, 0x28):
                out_addr.value = (pc + int8_t(win.bin_buf[1])) & 0xFFFF
                return True
        elif win.bin_pos == 1:
            # RST
            rst = {0xC7: 0x00, 0xCF: 0x08, 0xD7: 0x10, 0xDF: 0x18, 0xE7: 0x20, 0xEF: 0x28, 0xF7: 0x30, 0xFF: 0x38}
            if win.bin_buf[0] in rst:
                out_addr.value = rst[win.bin_buf[0]]
                return True
    else:
        # MOS 6502 / WDC 65C02 CPU
        w65c02 = (win.cpu_type == UI_DASM_CPUTYPE_W65C02)
        if win.bin_pos == 3:
            # JSR/JMP abs
            if win.bin_buf[0] in (0x20, 0x4C):
                out_addr.value = (win.bin_buf[2] << 8) | win.bin_buf[1]
                return True
            # JMP ind
            if win.bin_buf[0] == 0x6C:
                addr = (win.bin_buf[2] << 8) | win.bin_buf[1]
                l = win.read_cb(win.cur_layer, addr, win.user_data)
                addr += 1
                h = win.read_cb(win.cur_layer, addr, win.user_data)
                addr += 1
                out_addr.value = (h << 8) | l
                return True
            # 65C02 BBR0..7 / BBS0..7 (zp,rel), relative offset is the third byte
            if w65c02 and ((win.bin_buf[0] & 0x0F) == 0x0F):
                out_addr.value = (pc + int8_t(win.bin_buf[2])) & 0xFFFF
                return True
        elif win.bin_pos == 2:
            # relative branch
            if win.bin_buf[0] in (0x10, 0x30, 0x50, 0x70, 0x90, 0xB0, 0xD0, 0xF0):
                out_addr.value = (pc + int8_t(win.bin_buf[1])) & 0xFFFF
                return True
            # 65C02 BRA
            if w65c02 and (win.bin_buf[0] == 0x80):
                out_addr.value = (pc + int8_t(win.bin_buf[1])) & 0xFFFF
                return True
    return False


# push an address on the bookmark stack
def _ui_dasm_stack_push(win, addr):
    if win.stack_num < UI_DASM_MAX_STACK:
        # ignore if the same address is already on top of stack
        if (win.stack_num > 0) and (addr == win.stack[win.stack_num - 1]):
            return
        win.stack_pos = win.stack_num
        win.stack[win.stack_num] = addr
        win.stack_num += 1


# return current address on stack, and set pos to previous
def _ui_dasm_stack_back(win, addr):
    if win.stack_num > 0:
        addr.value = win.stack[win.stack_pos]
        if win.stack_pos > 0:
            win.stack_pos -= 1
        return True
    addr.value = 0
    return False


# goto to address, op address on stack
def _ui_dasm_goto(win, addr):
    win.start_addr = addr


# draw the address entry field and layer combo
def _ui_dasm_draw_controls(win):
    win.start_addr = ui_util_input_u16("##addr", win.start_addr)
    imgui.same_line()
    addr = Ref(0)
    if imgui.arrow_button("##back", imgui.DIRECTION_LEFT):
        if _ui_dasm_stack_back(win, addr):
            _ui_dasm_goto(win, addr.value)
    if imgui.is_item_hovered() and (win.stack_num > 0):
        imgui.set_tooltip("Goto %04X" % win.stack[win.stack_pos])
    imgui.same_line()
    imgui.same_line()
    imgui.push_item_width(imgui.get_content_region_available().x)
    _, win.cur_layer = imgui.combo("##layer", win.cur_layer, win.layers[:win.num_layers])
    imgui.pop_item_width()


# draw the disassembly column
def _ui_dasm_draw_disasm(win):
    imgui.begin_child("##dasmbox", 0, 0, True)
    _ui_dasm_draw_controls(win)

    imgui.begin_child("##dasm", 0, 0)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    line_height = imgui.get_text_line_height()
    glyph_width = imgui.calc_text_size("F").x
    cell_width = 3 * glyph_width
    clipper = ImGuiListClipper()
    clipper.Begin(UI_DASM_NUM_LINES, line_height)
    clipper.Step()

    # skip hidden lines
    win.cur_addr = win.start_addr
    line_i = 0
    while (line_i < clipper.DisplayStart) and (line_i < UI_DASM_NUM_LINES):
        _ui_dasm_disasm(win)
        line_i += 1

    # visible items
    for line_i in range(clipper.DisplayStart, clipper.DisplayEnd):
        op_addr = win.cur_addr
        _ui_dasm_disasm(win)
        num_bytes = win.bin_pos

        # highlight current hovered address
        highlight = False
        if win.highlight_addr == op_addr:
            imgui.push_style_color(imgui.COLOR_TEXT, *ImColor_U32(win.highlight_color))
            highlight = True

        # address
        imgui.text("%04X: " % op_addr)
        imgui.same_line()

        # instruction bytes
        line_start_x = imgui.get_cursor_pos_x()
        for n in range(num_bytes):
            imgui.same_line(line_start_x + cell_width * n)
            imgui.text("%02X " % win.bin_buf[n])

        # disassembled instruction
        imgui.same_line(line_start_x + cell_width * 4 + glyph_width * 2)
        imgui.text("%s" % win.str_buf)

        if highlight:
            imgui.pop_style_color()

        # check for jump instruction and draw an arrow
        jump_addr = Ref(0)
        if _ui_dasm_jumptarget(win, win.cur_addr, jump_addr):
            imgui.same_line(line_start_x + cell_width * 4 + glyph_width * 2 + glyph_width * 20)
            imgui.push_id(str(line_i))
            if imgui.arrow_button("##btn", imgui.DIRECTION_RIGHT):
                imgui.set_scroll_y(0)
                _ui_dasm_goto(win, jump_addr.value)
                _ui_dasm_stack_push(win, op_addr)
            if imgui.is_item_hovered():
                imgui.set_tooltip("Goto %04X" % jump_addr.value)
                win.highlight_addr = jump_addr.value
            imgui.pop_id()
    clipper.End()
    imgui.pop_style_var(2)
    imgui.end_child()
    imgui.end_child()


# draw the stack
def _ui_dasm_draw_stack(win):
    imgui.begin_child("##stackbox", 72, 0, True)
    if imgui.button("Clear"):
        win.stack_num = 0
    buf = ""
    if imgui.begin_list_box("##stack", -1, -1):
        for i in range(win.stack_num):
            buf = "%04X" % win.stack[i]
            imgui.push_id(str(i))
            if imgui.selectable(buf, i == win.stack_pos)[0]:
                win.stack_pos = i
                _ui_dasm_goto(win, win.stack[i])
            if imgui.is_item_hovered():
                imgui.set_tooltip("Goto %04X" % win.stack[i])
                win.highlight_addr = win.stack[i]
            imgui.pop_id()
        imgui.end_list_box()
    imgui.end_child()


def ui_dasm_draw(win):
    CHIPS_ASSERT(win and win.valid and win.title)
    ui_util_handle_window_open_dirty(win, "open", "last_open")
    if not win.open:
        return
    imgui.set_next_window_position(win.init_x, win.init_y, imgui.FIRST_USE_EVER)
    imgui.set_next_window_size(win.init_w, win.init_h, imgui.FIRST_USE_EVER)
    expanded, win.open = imgui.begin(win.title, win.open)
    if expanded:
        _ui_dasm_draw_stack(win)
        imgui.same_line()
        _ui_dasm_draw_disasm(win)
    imgui.end()

# --- ui/ui_util.h

def ui_util_input_u16(label, val):
    buf = ""
    for i in range(4):
        buf += "0123456789ABCDEF"[val >> ((3 - i) * 4) & 0xF]
    flags = imgui.INPUT_TEXT_CHARS_HEXADECIMAL | \
        imgui.INPUT_TEXT_CHARS_UPPERCASE | \
        imgui.INPUT_TEXT_ENTER_RETURNS_TRUE
    imgui.push_item_width(38)
    changed, buf = imgui.input_text(label, buf, 5, flags)
    if changed:
        res = Ref(0)
        if sscanf(buf, "%X", res) == 1:
            val = res.value & 0xFFFF
    imgui.pop_item_width()
    return val


def ui_util_color(imgui_color):
    style = imgui.get_style()
    c = list(style.colors[imgui_color])
    c[3] *= style.alpha
    return imgui.get_color_u32_rgba(*c)


def ui_util_handle_window_open_dirty(win, cur_open, last_open):
    CHIPS_ASSERT(win)
    if getattr(win, cur_open) != getattr(win, last_open):
        setattr(win, last_open, getattr(win, cur_open))
        # ImGui::MarkIniSettingsDirty(): this binding keeps no ini settings

# --- ui/ui_z80.h

def ui_z80_init(win, desc):
    CHIPS_ASSERT(win and desc)
    CHIPS_ASSERT(desc.title)
    CHIPS_ASSERT(desc.cpu)
    win.__init__()
    win.title = desc.title
    win.cpu = desc.cpu
    win.init_x = float(desc.x)
    win.init_y = float(desc.y)
    win.init_w = float(360 if (desc.w == 0) else desc.w)
    win.init_h = float(340 if (desc.h == 0) else desc.h)
    win.open = win.last_open = desc.open
    win.valid = True
    ui_chip_init(win.chip, desc.chip_desc)


def ui_z80_discard(win):
    CHIPS_ASSERT(win and win.valid)
    win.valid = False


def _ui_z80_regs(win):
    cpu = win.cpu
    imgui.text("AF: %04X  AF': %04X" % (cpu.af, cpu.af2))
    imgui.text("BC: %04X  BC': %04X" % (cpu.bc, cpu.bc2))
    imgui.text("DE: %04X  DE': %04X" % (cpu.de, cpu.de2))
    imgui.text("HL: %04X  HL': %04X" % (cpu.hl, cpu.hl2))
    imgui.separator()
    imgui.text("IX: %04X  IY:  %04X" % (cpu.ix, cpu.iy))
    imgui.text("PC: %04X  SP:  %04X" % (cpu.pc, cpu.sp))
    imgui.text("IR: %04X  WZ:  %04X" % (cpu.ir, cpu.wz))
    imgui.text("IM: %02X" % cpu.im)
    imgui.separator()
    f = cpu.f
    f_str = "".join([
        'S' if (f & Z80_SF) else '-',
        'Z' if (f & Z80_ZF) else '-',
        'Y' if (f & Z80_YF) else '-',
        'H' if (f & Z80_HF) else '-',
        'X' if (f & Z80_XF) else '-',
        'V' if (f & Z80_VF) else '-',
        'N' if (f & Z80_NF) else '-',
        'C' if (f & Z80_CF) else '-',
    ])
    imgui.text("Flags: %s" % f_str)
    imgui.text("IFF1:  %s" % ("ON" if cpu.iff1 else "OFF"))
    imgui.text("IFF2:  %s" % ("ON" if cpu.iff2 else "OFF"))
    imgui.separator()
    imgui.text("Addr:  %04X" % Z80_GET_ADDR(cpu.pins))
    imgui.text("Data:  %02X" % Z80_GET_DATA(cpu.pins))


def ui_z80_draw(win):
    CHIPS_ASSERT(win and win.valid and win.title and win.cpu)
    ui_util_handle_window_open_dirty(win, "open", "last_open")
    if not win.open:
        return
    imgui.set_next_window_position(win.init_x, win.init_y, imgui.FIRST_USE_EVER)
    imgui.set_next_window_size(win.init_w, win.init_h, imgui.FIRST_USE_EVER)
    expanded, win.open = imgui.begin(win.title, win.open)
    if expanded:
        imgui.begin_child("##z80_chip", 176, 0, True)
        ui_chip_draw(win.chip, win.cpu.pins)
        imgui.end_child()
        imgui.same_line()
        imgui.begin_child("##z80_regs", 0, 0, True)
        _ui_z80_regs(win)
        imgui.end_child()
    imgui.end()

# ---- bridge

# The C structs the headers declare, and the system UI's init code (ui_zx.h's, here for a small Z80 machine).


class Ref:                      # an out-parameter: uint16_t* addr, int* res
    def __init__(self, value):
        self.value = value


class Struct:
    def __init__(self, **fields):
        self.__dict__.update(fields)


def ImColor_U32(col):           # ImGui::ColorConvertU32ToFloat4
    return ((col & 0xFF) / 255.0, ((col >> 8) & 0xFF) / 255.0, ((col >> 16) & 0xFF) / 255.0, ((col >> 24) & 0xFF) / 255.0)


def sscanf(buf, fmt, out):      # %X: one hexadecimal number
    digits = ""
    for ch in buf.strip():
        if ch in "0123456789abcdefABCDEF":
            digits += ch
        else:
            break
    if not digits:
        return 0
    out.value = int(digits, 16)
    return 1


class ImGuiListClipper:         # submits every line of the 512
    def Begin(self, items_count, items_height=-1.0):
        self.ItemsCount = items_count
        self.DisplayStart = 0
        self.DisplayEnd = 0

    def Step(self):
        self.DisplayEnd = self.ItemsCount
        return True

    def End(self):
        pass


class ui_chip_vec2_t(Struct):
    def __init__(self, x=0.0, y=0.0):
        super().__init__(x=x, y=y)


class ui_chip_desc_t(Struct):
    def __init__(self):
        super().__init__(name=None, num_slots=0, num_slots_left=0, num_slots_right=0, num_slots_top=0,
                         num_slots_bottom=0, chip_width=0, chip_height=0, pin_slot_dist=0, pin_width=0,
                         pin_height=0, pin_names_inside=False, name_outside=False,
                         pins=[Struct(name=None, slot=0, mask=0) for _ in range(UI_CHIP_MAX_PINS)])


class ui_chip_t(Struct):
    pass


class ui_dasm_t(Struct):
    def __init__(self):
        super().__init__(title=None, read_cb=None, cpu_type=0, cur_layer=0, num_layers=0,
                         layers=[None] * UI_DASM_MAX_LAYERS, user_data=None, init_x=0.0, init_y=0.0, init_w=0.0,
                         init_h=0.0, open=False, last_open=False, valid=False, start_addr=0, cur_addr=0, str_pos=0,
                         str_buf="", bin_pos=0, bin_buf=[0] * UI_DASM_MAX_BINLEN, stack_num=0, stack_pos=0,
                         stack=[0] * UI_DASM_MAX_STACK, highlight_addr=0, highlight_color=0)


class ui_z80_t(Struct):
    def __init__(self):
        super().__init__(title=None, cpu=None, init_x=0.0, init_y=0.0, init_w=0.0, init_h=0.0, open=False,
                         last_open=False, valid=False, chip=ui_chip_t())


cpu = z80_t()
ui_cpu = ui_z80_t()
ui_dasm = ui_dasm_t()


def _init():
    desc = Struct(title="Z80 CPU", cpu=cpu, x=8, y=8, w=0, h=504, open=True, chip_desc=ui_chip_desc_t())
    ui_chip_init_chip_desc(desc.chip_desc, "Z80\nCPU", 36, [Struct(**p) for p in _cpu_pins], len(_cpu_pins))
    ui_z80_init(ui_cpu, desc)
    desc = Struct(title="Disassembler #1", layers=["CPU Mapped", "Layer 0", "Layer 1", "Layer 2", "Layer 3",
                                                   "Layer 4", "Layer 5", "Layer 6"] + [None] * 8,
                  cpu_type=UI_DASM_CPUTYPE_Z80, start_addr=0x0000, read_cb=_mem_read, user_data=None,
                  x=376, y=8, w=416, h=504, open=True)
    ui_dasm_init(ui_dasm, desc)


_init()


def _int(value, default, lo, hi):
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


def draw():
    ui_cpu.open = bool(STATE["cpu_window"])
    ui_dasm.open = bool(STATE["dasm_window"])
    ui_dasm.start_addr = _int(STATE["start_addr"], 0, 0, 0xFFFF)
    ui_dasm.cur_layer = _int(STATE["layer"], 0, 0, ui_dasm.num_layers - 1)
    stack = [_int(a, 0, 0, 0xFFFF) for a in STATE["stack"]] if isinstance(STATE["stack"], (list, tuple)) else []
    ui_dasm.stack_num = min(len(stack), UI_DASM_MAX_STACK)
    ui_dasm.stack[:ui_dasm.stack_num] = stack[:ui_dasm.stack_num]
    ui_dasm.stack_pos = _int(STATE["stack_pos"], 0, 0, max(0, ui_dasm.stack_num - 1))
    ui_dasm.highlight_addr = _int(STATE["highlight"], 0, 0, 0xFFFF)
    cpu.pc = _int(STATE["pc"], 0, 0, 0xFFFF)
    cpu.af = (cpu.af & 0xFF00) | _int(STATE["flags"], 0, 0, 0xFF)
    active = STATE["pins"] if isinstance(STATE["pins"], (list, tuple)) else []
    cpu.pins = cpu.pc | (MEMORY[0][cpu.pc] << 16)
    for name in active:
        cpu.pins |= Z80.get(name, 0)

    before = (ui_cpu.open, ui_dasm.open, ui_dasm.start_addr, ui_dasm.cur_layer, list(ui_dasm.stack[:ui_dasm.stack_num]),
              ui_dasm.stack_pos, ui_dasm.highlight_addr)
    ui_z80_draw(ui_cpu)
    ui_dasm_draw(ui_dasm)

    # copy back only what the frame changed
    if ui_cpu.open != before[0]:
        STATE["cpu_window"] = ui_cpu.open
    if ui_dasm.open != before[1]:
        STATE["dasm_window"] = ui_dasm.open
    if ui_dasm.start_addr != before[2]:
        STATE["start_addr"] = ui_dasm.start_addr
    if ui_dasm.cur_layer != before[3]:
        STATE["layer"] = ui_dasm.cur_layer
    if list(ui_dasm.stack[:ui_dasm.stack_num]) != before[4]:
        STATE["stack"] = list(ui_dasm.stack[:ui_dasm.stack_num])
    if ui_dasm.stack_pos != before[5]:
        STATE["stack_pos"] = ui_dasm.stack_pos
    if ui_dasm.highlight_addr != before[6]:
        STATE["highlight"] = ui_dasm.highlight_addr
