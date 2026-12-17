import meltygui_imgui as imgui

TITLE = "Sign up"
SIZE = (960, 720)
# The main region's width: the layout switches at WIDE_FROM and NARROW_BELOW.
BREAKS = ("width",)

STATE = {
    "width": 900,              # width of the main region (a child window)
    "show_summary": True,      # summary: side panel, strip on top, or header
    "address_open": True,      # the Address section is expanded
    "first": "Maria",
    "last": "Lindqvist",
    "email": "maria.lindqvist@example.com",
    "company": "Northfield Studio",
    "username": "mlindqvist",
    "password": "",
    "street": "14 Harbour Road",
    "city": "Bristol",
    "postcode": "BS1 4DJ",
    "country": 0,
    "plan": "Team",
    "chosen": ["Email updates", "Two-step sign in"],
    "note": "Please send the invoices to the finance mailbox and copy me on renewals.",
}

# Breakpoints for the main region's width. Change them here.
WIDE_FROM = 760            # two field columns, labels beside fields, summary at the side
NARROW_BELOW = 580         # labels above fields, summary in a header, one More button

MAIN_PAD = 8
MIN_BODY = 60              # least height of the form and summary areas
GAP = 16                   # between columns, and between buttons
LABEL_W = 116              # label column for labels beside their fields
SIDE_W = 250               # summary panel width in the wide layout
BUTTON_W = 100
PAD = 8                    # padding inside the summary strip

COUNTRIES = ["United Kingdom", "Ireland", "Germany", "Netherlands", "Other"]
PLANS = ["Personal", "Team", "Business"]
OPTIONS = ["Email updates", "Two-step sign in", "Team workspace"]
LABELS = {
    "first": "First name", "last": "Last name", "email": "Work email", "company": "Company",
    "username": "Username", "password": "Password", "street": "Street", "city": "City",
    "postcode": "Postcode", "country": "Country", "note": "Note for team",
}
HELP = {
    "email": "We send a confirmation link to this address.",
    "username": "Letters, numbers and dashes, 3 to 20 characters.",
    "password": "At least 12 characters, with one number and one symbol.",
    "postcode": "Used to check delivery times for your invoices.",
}
ACCOUNT_ROWS = (("first", "last"), ("email", "company"), ("username",), ("password",))
ADDRESS_ROWS = (("street",), ("city", "postcode"), ("country",))
NOTE_ROWS = (("note",),)


def mode_of(width):
    return "wide" if width >= WIDE_FROM else "mid" if width >= NARROW_BELOW else "narrow"


def arrange(rows, wide):
    # Two fields per row in the wide layout, one per row otherwise.
    if wide:
        return rows
    return [(key,) for row in rows for key in row]


def help_text(text, x, right):
    imgui.set_cursor_pos_x(x)
    imgui.push_text_wrap_pos(right)
    imgui.text_disabled(text)
    imgui.pop_text_wrap_pos()


def field(key, width, beside):
    x0 = imgui.get_cursor_pos().x
    if beside:
        imgui.align_text_to_frame_padding()
        imgui.text(LABELS[key])
        imgui.same_line(0, LABEL_W - imgui.calc_text_size(LABELS[key]).x)
        control_w = width - LABEL_W
    else:
        imgui.text(LABELS[key])
        control_w = width
    imgui.set_next_item_width(control_w)
    if key == "country":
        _, STATE[key] = imgui.combo("##" + key, STATE[key], COUNTRIES)
    elif key == "password":
        _, STATE[key] = imgui.input_text("##" + key, STATE[key], 128, imgui.INPUT_TEXT_PASSWORD)
    else:
        _, STATE[key] = imgui.input_text("##" + key, STATE[key], 128)
    if key in HELP:
        help_text(HELP[key], x0 + (LABEL_W if beside else 0), x0 + width)


def rows(field_rows, beside):
    width = imgui.get_content_region_available().x
    for keys in field_rows:
        cell = (width - GAP * (len(keys) - 1)) / len(keys)
        for i, key in enumerate(keys):
            if i:
                imgui.same_line(0, GAP)
            with imgui.begin_group():
                field(key, cell, beside)


def choose_plan(inline):
    for i, name in enumerate(PLANS):
        if i and inline:
            imgui.same_line(0, GAP)
        if imgui.radio_button(name, STATE["plan"] == name):
            STATE["plan"] = name


def choose_options(inline):
    for i, name in enumerate(OPTIONS):
        if i and inline:
            imgui.same_line(0, GAP)
        clicked, on = imgui.checkbox(name, name in STATE["chosen"])
        if clicked and on:
            STATE["chosen"].append(name)
        elif clicked:
            STATE["chosen"].remove(name)


def summary_lines():
    imgui.text(f"Plan: {STATE['plan']}")
    if STATE["chosen"]:
        for name in STATE["chosen"]:
            imgui.bullet_text(name)
    else:
        imgui.text_disabled("Nothing chosen yet")
    imgui.spacing()
    imgui.text("Note for team")
    imgui.text_wrapped(STATE["note"] or "No note yet.")


def summary_panel():
    imgui.text("Summary")
    imgui.separator()
    summary_lines()


def summary_header():
    # The ### keeps the open state when the count in the label changes.
    expanded, _ = imgui.collapsing_header(f"Summary ({len(STATE['chosen'])} chosen)###summary", None)
    if expanded:
        summary_lines()
    imgui.spacing()


def summary_strip():
    width = imgui.get_content_region_available().x
    chosen = ", ".join(STATE["chosen"]) or "nothing yet"
    text = f"Plan: {STATE['plan']}. Chosen: {chosen}. Note: {STATE['note'] or 'none'}"
    height = imgui.calc_text_size(text, wrap_width=width - 2 * PAD).y + 2 * PAD
    with imgui.begin_child("strip", width, height, True):
        imgui.text_wrapped(text)
    imgui.spacing()


def form(mode):
    wide = mode == "wide"
    beside = mode != "narrow"
    inline = mode != "narrow"

    imgui.text("Account")
    imgui.separator()
    rows(arrange(ACCOUNT_ROWS, wide), beside)
    imgui.spacing()

    imgui.set_next_item_open(STATE["address_open"])
    STATE["address_open"], _ = imgui.collapsing_header("Address", None)
    if STATE["address_open"]:
        rows(arrange(ADDRESS_ROWS, wide), beside)
    imgui.spacing()

    imgui.text("Plan")
    imgui.separator()
    choose_plan(inline)
    imgui.spacing()

    imgui.text("Options")
    imgui.separator()
    choose_options(inline)
    imgui.spacing()

    rows(NOTE_ROWS, beside)


def buttons(avail, mode):
    labels = ("More",) if mode == "narrow" else ("Back", "Save draft", "Continue")
    total = len(labels) * BUTTON_W + (len(labels) - 1) * GAP
    imgui.set_cursor_pos_x(imgui.get_cursor_pos().x + max(0, avail - total))
    for i, label in enumerate(labels):
        if i:
            imgui.same_line(0, GAP)
        imgui.button(label, BUTTON_W, 0)


def draw():
    width = min(STATE["width"], SIZE[0] - 2 * MAIN_PAD)  # the window is SIZE: the region stops growing at its edge
    mode = mode_of(width)
    show = STATE["show_summary"]
    imgui.set_cursor_pos_x(MAIN_PAD)
    with imgui.begin_child("main", width, 0, False):
        imgui.set_window_font_scale(1.5)
        imgui.text("Create your account")
        imgui.set_window_font_scale(1.0)
        imgui.text_disabled("Step 1 of 2: account details")
        imgui.spacing()

        avail = imgui.get_content_region_available().x
        body_h = max(MIN_BODY, imgui.get_content_region_available().y - imgui.get_frame_height() - GAP)
        if mode == "wide":
            form_w = avail - (SIDE_W + GAP if show else 0)
            with imgui.begin_child("form", form_w, body_h, False):
                form(mode)
            if show:
                imgui.same_line(0, GAP)
                with imgui.begin_child("summary", SIDE_W, body_h, True):
                    summary_panel()
        else:
            with imgui.begin_child("form", avail, body_h, False):
                if show and mode == "mid":
                    summary_strip()
                elif show:
                    summary_header()
                form(mode)
        buttons(avail, mode)
