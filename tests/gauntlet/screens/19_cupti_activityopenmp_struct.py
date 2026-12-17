import meltygui_imgui as imgui

TITLE = "CUpti_ActivityOpenMp Struct Reference"
SIZE = (772, 400)
STATE = {
    "fields_open": True,
    "fields": [
        ("uint32_t", "cuProcessId"),
        ("uint32_t", "cuThreadId"),
        ("uint64_t", "end"),
        ("CUpti_OpenMpEventKind", "eventKind"),
        ("CUpti_ActivityKind", "kind"),
        ("uint64_t", "start"),
        ("uint32_t", "threadId"),
        ("uint32_t", "version"),
    ],
    "summary": "The base activity record for OpenMp records.",
    "see_also": ["CUpti_ActivityKind"],
}

# Levers. Y values are window coordinates; the page is centred on PAGE_CENTRE_X.
PAGE_CENTRE_X = 590
LEFT = 10                  # page margin, also the headings' and summary's x
PAD = 8                    # window padding that the content region starts after
TITLE_SCALE = 1.3
TITLE_Y = 10
SUBTITLE_Y = 31
SUMMARY_Y = 60
TEXT_LINE = 16
HEADING_H = 16
HEADING_GAP = 36           # summary's last line to the Data Fields heading
HEADING_TO_ROWS = 30
ROW_H = 16
TYPE_RIGHT_X = 159
NAME_X = 167
DETAIL_LINK_X = 50
BLOCK_GAP = 23             # end of one section to the next heading

INK = (0.0, 0.0, 0.0, 1.0)
LINK = (0.16, 0.29, 0.55, 1.0)
BACKGROUND = (0.976, 0.976, 0.984, 1.0)


def text_width(text):
    return imgui.calc_text_size(text).x


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and text_width(trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    return lines


def draw():
    origin = imgui.get_window_position()
    ox, oy = origin.x, origin.y
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], BACKGROUND)

    # Title, then the bracketed subtitle, both centred on the page.
    imgui.set_window_font_scale(TITLE_SCALE)
    dl.add_text(ox + PAGE_CENTRE_X - text_width(TITLE) / 2, oy + TITLE_Y, INK, TITLE)
    imgui.set_window_font_scale(1.0)
    parts = [("[", INK), ("CUPTI Activity API", LINK), ("]", INK)]
    x = ox + PAGE_CENTRE_X - sum(text_width(s) for s, _ in parts) / 2
    for s, col in parts:
        dl.add_text(x, oy + SUBTITLE_Y, col, s)
        x += text_width(s)

    # Summary wraps to the window's width; the link sits after its last line.
    wrap_width = imgui.get_content_region_available().x - (LEFT - PAD)
    lines = wrap(STATE["summary"], wrap_width)
    for i, s in enumerate(lines):
        dl.add_text(ox + LEFT, oy + SUMMARY_Y + TEXT_LINE * i, INK, s)
    last = SUMMARY_Y + TEXT_LINE * (len(lines) - 1)
    dl.add_text(ox + LEFT + text_width(lines[-1] + " "), oy + last, LINK, "More...")

    # Data Fields: a heading that folds the table, the table below it.
    data_y = SUMMARY_Y + TEXT_LINE * len(lines) + HEADING_GAP
    imgui.set_cursor_screen_pos((ox + LEFT, oy + data_y))
    if imgui.invisible_button("data_fields", text_width("Data Fields"), HEADING_H):
        STATE["fields_open"] = not STATE["fields_open"]
    dl.add_text(ox + LEFT, oy + data_y, INK, "Data Fields")
    if STATE["fields_open"]:
        top = data_y + HEADING_TO_ROWS
        for i, (kind, name) in enumerate(STATE["fields"]):
            y = oy + top + ROW_H * i
            dl.add_text(ox + TYPE_RIGHT_X - text_width(kind), y, INK, kind)
            dl.add_text(ox + NAME_X, y, LINK, name)
        content_bottom = top + ROW_H * len(STATE["fields"])
    else:
        content_bottom = data_y + HEADING_H

    # Detailed Description: the see-also links, then Field Documentation.
    detail_y = content_bottom + BLOCK_GAP
    dl.add_text(ox + LEFT, oy + detail_y, INK, "Detailed Description")
    see_also = STATE["see_also"]
    if see_also:
        dl.add_text(ox + LEFT, oy + detail_y + 28, INK, "See also:")
        for i, name in enumerate(see_also):
            dl.add_text(ox + DETAIL_LINK_X, oy + detail_y + 42 + ROW_H * i, LINK, name)
        end = detail_y + 42 + ROW_H * len(see_also)
    else:
        end = detail_y + HEADING_H
    field_doc_y = end + BLOCK_GAP
    dl.add_text(ox + LEFT, oy + field_doc_y, INK, "Field Documentation")

    # Reserve the room the page takes, so the window's content height follows it.
    imgui.set_cursor_screen_pos((ox, oy + field_doc_y + HEADING_H))
    imgui.dummy(1, 1)
