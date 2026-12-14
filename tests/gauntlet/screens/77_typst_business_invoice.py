import meltygui_imgui as imgui

TITLE = "Rechnung RE-2025-042"
SIZE = (771, 1085)

# Font scales, taken from the widths of the original (the default font is about 7 px a character)
SCALE_SENDER = 0.7
SCALE_SMALL = 0.8        # contact blocks and the footer
SCALE_BIG = 1.1          # recipient address
SCALE_HEAD = 1.15        # the "Rechnung" heading
SCALE_BODY = 0.9
SCALE_TABLE = 0.78       # line items
SCALE_NOTE = 0.72        # description under each line item
SCALE_TOTAL = 0.95

MARGIN = 8               # content edge, left and right
RIGHT_BLOCK_X = 466      # where the right header block starts
TAB_BAR_Y = 176          # the gap between the header and the body
RULE = (0.85, 0.3, 0.55, 1.0)
INK = (1.0, 1.0, 1.0, 1.0)

# Table columns: x of the centre (C), the left edge (L) or the right edge (R), from the window's left or right side
POS_C = 38
TEXT_L = 63
QTY_C = 351
UNIT_L = 407
VAT_C = 488
PRICE_R = 136            # from the right edge
SUM_R = 31               # from the right edge
ROW_GAP = 19.6           # space below a line item's description, before the next line item
RULE_GAP = 22            # rule to first line item, and last line item to the next rule
TOTAL_PITCH = 24.6

STATE = {
    "tab": "Rechnung",       # the tab to show; a click on a tab writes its name here
    "shown": "Rechnung",      # the tab that was selected last frame, to tell a click from a change in STATE
    "items": [
        {"text": "Cloud-Architektur & Konzeption", "qty": 5, "unit": "Tage", "vat": 19, "price": 1400.0,
         "note": "Analyse der bestehenden On-Premise-Infrastruktur | Erstellung der Ziel-Architektur auf AWS | "
                 "Compliance-Konzept (DSGVO, ISO 27001) | Kosten-Nutzen-Analyse und TCO-Beleg"},
        {"text": "Migration Phase 1 - Datenbanken", "qty": 8, "unit": "Tage", "vat": 19, "price": 1400.0,
         "note": "Migration PostgreSQL zu Amazon RDS | Setup Multi-AZ für High Availability | "
                 "Datenmigration mit AWS DMS | Performanceoptimierung und Testing"},
        {"text": "Migration Phase 2 - Applikationen", "qty": 10, "unit": "Tage", "vat": 19, "price": 1400.0,
         "note": "Containerisierung mit Docker/ECS | Setup CI/CD Pipeline mit AWS CodePipeline | "
                 "Terraform Infrastructure as Code | Blue-Green Deployment Strategie"},
        {"text": "Schulung IT-Team", "qty": 2, "unit": "Tage", "vat": 19, "price": 1600.0,
         "note": "2-tägiger AWS-Workshop für Entwickler | Schulungsunterlagen und Hands-on Labs | "
                 "Best Practices für Cloud Operations"},
        {"text": "Go-Live Support & Hypercare", "qty": 1, "unit": "Pauschal", "vat": 19, "price": 4500.0,
         "note": "Begleitung des Produktiv-Umzugs | 2 Wochen Hypercare-Phase"},
    ],
    "intro": "wie vereinbart stellen wir Ihnen hiermit die Leistungen für Januar 2025 im Rahmen des "
             "Cloud-Migrationsprojekts in Rechnung:",
    "row_gap": ROW_GAP,
}

TABS = ("Rechnung", "Kurzfassung")   # Kurzfassung leaves out the line item descriptions


def eur(value):
    return f"{value:.2f}".replace(".", ",")


def scale(value):
    imgui.set_window_font_scale(value)


def origin():
    """The window's top-left in screen coordinates, to turn a local x into a wrap position."""
    sx, sy = imgui.get_cursor_screen_pos()
    lx, ly = imgui.get_cursor_pos()
    return sx - lx, sy - ly


def at(x, y, text, align="left"):
    width = imgui.calc_text_size(text).x
    if align == "centre":
        x -= width / 2
    elif align == "right":
        x -= width
    imgui.set_cursor_pos((x, y))
    imgui.text(text)


def rgba_u32(rgba):
    r, g, b, a = (int(c * 255) for c in rgba)
    return r | g << 8 | b << 16 | a << 24


def rule(y):
    ox, oy = origin()
    left, right = ox + MARGIN + 2, ox + imgui.get_window_width() - MARGIN - 10
    imgui.get_window_draw_list().add_line(left, oy + y, right, oy + y, rgba_u32(RULE), 1)


def header():
    right = imgui.get_window_width() - MARGIN
    scale(SCALE_SENDER)
    at(MARGIN + 2, 8, "Dr. Michael Hoffmann - Friedrichstraße 123 - 10117 Berlin")
    scale(SCALE_BIG)
    for i, line in enumerate(("Dr. Petra Schmidt", "MedTech Solutions AG", "Potsdamer Platz 1", "10785 Berlin")):
        at(MARGIN + 2, 50 + i * 23.6, line)
    scale(SCALE_SMALL)
    for i, line in enumerate(("Rückfragen an:", "Techvision Consulting", "+49 30 12345678",
                              "info@techvision-consulting.de")):
        at(RIGHT_BLOCK_X, 10 + i * 13.9, line)
    scale(1.0)
    for i, line in enumerate(("Rechnungs-Nr.: RE-2025-042", "Kunden-Nr.: K-007", "Rechnungsdatum: 22.01.25",
                              "Leistungszeitraum: 01/2025")):
        at(RIGHT_BLOCK_X, 81 + i * 18.9, line)


def tab_body(items, notes, row_gap, intro):
    W = imgui.get_window_width()
    total = sum(item["qty"] * item["price"] for item in items)
    tax = sum(item["qty"] * item["price"] * item["vat"] / 100 for item in items)

    scale(SCALE_HEAD)
    at(MARGIN + 2, 248, "Rechnung")
    scale(SCALE_BODY)
    at(MARGIN + 2, 281, "Projekt: P-007-02 AWS Cloud Migration")
    at(MARGIN + 2, 318, "Sehr geehrte Frau Dr. Schmidt,")
    imgui.set_cursor_pos((MARGIN + 2, 351))
    imgui.push_text_wrap_pos(origin()[0] + W - MARGIN - 4)
    imgui.text_wrapped(intro)
    imgui.pop_text_wrap_pos()

    # Table head: seven columns, names from the original
    scale(SCALE_TABLE)
    head_y = imgui.get_cursor_pos_y() + 26
    for x, align, name in ((POS_C, "centre", "Pos."), (TEXT_L, "left", "Bezeichnung"), (QTY_C, "centre", "Menge"),
                           (UNIT_L, "left", "Einh."), (VAT_C, "centre", "MwSt."),
                           (W - PRICE_R, "right", "Einzelpreis"), (W - SUM_R, "right", "Summe")):
        at(x, head_y, name, align)
    rule(head_y + 39)

    y = head_y + 55
    for number, item in enumerate(items, 1):
        at(POS_C, y, str(number), "centre")
        at(TEXT_L, y, item["text"])
        at(QTY_C, y, str(item["qty"]), "centre")
        at(UNIT_L, y, item["unit"])
        at(VAT_C, y, f"{item['vat']}%", "centre")
        at(W - PRICE_R, y, eur(item["price"]), "right")
        at(W - SUM_R, y, eur(item["qty"] * item["price"]), "right")
        if notes:
            scale(SCALE_NOTE)
            imgui.set_cursor_pos((TEXT_L, y + 26))
            imgui.push_text_wrap_pos(origin()[0] + W - SUM_R)
            imgui.text_wrapped(item["note"])
            imgui.pop_text_wrap_pos()
            scale(SCALE_TABLE)
            y = imgui.get_cursor_pos_y() - imgui.get_style().item_spacing.y + row_gap
        else:
            y += 26 + row_gap
    rule_y = y + 14
    rule(rule_y)

    scale(SCALE_TOTAL)
    top = rule_y + 16
    for i, (label, value) in enumerate((("Nettobetrag:", total), ("MwSt. (19%):", tax),
                                        ("Gesamtbetrag:", total + tax))):
        at(W - 129, top + i * TOTAL_PITCH, label, "right")
        at(W - MARGIN - 2, top + i * TOTAL_PITCH, f"{eur(value)} EUR", "right")

    scale(SCALE_BODY)
    at(MARGIN + 2, top + 3 * TOTAL_PITCH + 12, "Zahlbar ohne Abzug bis zum 21.02.25.")
    at(MARGIN + 2, top + 3 * TOTAL_PITCH + 52, "Gelieferte Waren bleiben bis zur vollständigen Bezahlung unser Eigentum.")

    scale(SCALE_SMALL)
    imgui.set_cursor_pos((MARGIN + 2, 1001))
    columns = (
        ("TechVision Consulting", "Dr. Michael Hoffmann", "Friedrichstraße 123", "10117 Berlin"),
        ("Tel.: +49 30 12345678", "Email: info@techvision-consulting.de", "Web: www.techvision-consulting.de"),
        ("Geschäftsinhaber:", "Dr. Michael Hoffmann", "USt-IdNr.:", "DE946078801", "Steuernummer: 27/456/12345"),
        ("Bank: Deutsche Bank", "Kontoinhaber: TechVision Consulting GmbH", "IBAN: DE89 3704 0044 0532 0130 00",
         "BIC/SWIFT-Code: DEUTDEDBXXX"),
    )
    imgui.columns(len(columns), "footer", False)
    for lines in columns:
        for line in lines:
            imgui.text_wrapped(line)
        imgui.next_column()
    imgui.columns(1)
    scale(1.0)


def draw():
    state = STATE
    scale(1.0)
    header()

    # STATE moves the selection one frame later (ImGui applies it next frame), so the tab that is still
    # selected in that frame is not taken for a click and written back over STATE.
    shown = state["shown"]
    picked = shown
    imgui.set_cursor_pos((MARGIN, TAB_BAR_Y))
    with imgui.begin_tab_bar("views"):
        for name in TABS:
            flags = imgui.TAB_ITEM_SET_SELECTED if name == state["tab"] and state["tab"] != shown else 0
            with imgui.begin_tab_item(name, None, flags) as tab:
                if tab.selected:
                    picked = name
                    tab_body(state["items"], name == "Rechnung", state["row_gap"], state["intro"])
    if picked != shown:
        state["tab"] = picked
    state["shown"] = picked
