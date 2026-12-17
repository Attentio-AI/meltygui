import meltygui_imgui as imgui

TITLE = "Pricing"
SIZE = (900, 640)

HEADING = "Simple, honest pricing"
HEADING_SCALE = 1.6
INTRO_WIDTH = 520            # the paragraph under the heading is centred at this width
TOGGLE_WIDTH = 120           # each billing button
YEARLY_SAVING = 0.2          # yearly months cost this fraction less than monthly
CARD_MIN_WIDTH = 180         # below this width a row of cards wraps onto the next row
CARD_PADDING = 12            # space inside a card's border
BUTTON_GAP = 10              # space between the last feature line and the card's button
ACCENT = (0.25, 0.55, 1.0, 1.0)     # selected billing button, featured plan
GREEN = (0.35, 0.8, 0.45, 1.0)
FOOTER = "Prices in USD, excluding tax. Cancel anytime from your account page."
FAQ_TITLE = "Frequently asked questions"
FAQ = (
    ("Can I change plans later?",
     "Yes. Upgrades apply at once, and downgrades take effect from your next billing date."),
    ("Is there a free trial?",
     "Every paid plan starts with a 14-day trial. No card is needed until the trial ends."),
)

STATE = {
    "intro": "Start free and upgrade when your team grows. Every paid plan includes a 14-day trial, "
             "email support, and access to the mobile apps for everyone in your workspace.",
    "yearly": False,           # billing toggle: adds a savings line to every card
    "gap": 16.0,               # space between cards, which also sets their width
    "faq_open": False,         # collapsing header of the questions
    "measured_body_h": 0.0,    # tallest card text, measured last frame; sets every card's height
    "plans": [
        {"name": "Starter", "monthly": 9, "cta": "Start free", "featured": False,
         "features": ["Up to 3 projects", "1 GB of storage", "Community support"]},
        {"name": "Pro", "monthly": 19, "cta": "Start trial", "featured": True,
         "features": ["Unlimited projects", "50 GB of storage", "Priority email support",
                      "Shared templates", "Version history for 30 days"]},
        {"name": "Team", "monthly": 39, "cta": "Choose Team", "featured": False,
         "features": ["Everything in Pro", "500 GB of storage", "Admin controls and audit log",
                      "Single sign-on", "Guest access for clients"]},
        {"name": "Enterprise", "monthly": 99, "cta": "Talk to sales", "featured": False,
         "features": ["Everything in Team", "Unlimited storage", "Dedicated success manager",
                      "99.9 percent uptime guarantee", "Custom data retention", "On-premise option",
                      "Invoice billing"]},
    ],
}


def center_x(width, left, avail):
    imgui.set_cursor_pos_x(left + max(0.0, (avail - width) / 2))


def draw_heading(left, avail):
    imgui.set_window_font_scale(HEADING_SCALE)
    center_x(imgui.calc_text_size(HEADING).x, left, avail)
    imgui.text(HEADING)
    imgui.set_window_font_scale(1.0)


def draw_intro(left, avail):
    width = min(INTRO_WIDTH, avail)
    x = left + max(0.0, (avail - width) / 2)
    imgui.set_cursor_pos_x(x)
    imgui.push_text_wrap_pos(x + width)
    imgui.text(STATE["intro"])
    imgui.pop_text_wrap_pos()


def billing_button(label, yearly):
    selected = STATE["yearly"] == yearly
    if selected:
        imgui.push_style_color(imgui.COLOR_BUTTON, *ACCENT)
    if imgui.button(label, TOGGLE_WIDTH, 0):
        STATE["yearly"] = yearly
    if selected:
        imgui.pop_style_color()


def draw_billing(left, avail):
    center_x(TOGGLE_WIDTH * 2 + imgui.get_style().item_spacing.x, left, avail)
    billing_button("Monthly", False)
    imgui.same_line()
    billing_button("Yearly", True)


def card_body(plan, yearly):
    imgui.text(plan["name"])
    price = plan["monthly"] * (1 - YEARLY_SAVING) if yearly else plan["monthly"]
    imgui.text(f"${price:.0f} a month")
    if yearly:
        imgui.text_colored(f"Billed yearly, save {YEARLY_SAVING:.0%}", *GREEN)
    else:
        imgui.text_disabled("Billed monthly")
    imgui.spacing()
    imgui.separator()
    imgui.spacing()
    for feature in plan["features"]:
        imgui.text_wrapped(f"+ {feature}")


def draw_card(index, plan, width, height, frame, yearly):
    """Draws one card and returns the height of its text, for the next frame's card height."""
    featured = plan["featured"]
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (CARD_PADDING, CARD_PADDING))
    if featured:
        imgui.push_style_color(imgui.COLOR_BORDER, *ACCENT)
    with imgui.begin_child(f"plan_{index}", width, height, True):
        with imgui.begin_group():
            card_body(plan, yearly)
        body_h = imgui.get_item_rect_size().y
        imgui.set_cursor_pos((CARD_PADDING, height - CARD_PADDING - frame))
        if featured:
            imgui.push_style_color(imgui.COLOR_BUTTON, *ACCENT)
        imgui.button(plan["cta"], width - 2 * CARD_PADDING, 0)
        if featured:
            imgui.pop_style_color()
    if featured:
        imgui.pop_style_color()
    imgui.pop_style_var()
    return body_h


def draw_cards(left, avail, top):
    plans = STATE["plans"]
    if not plans:
        imgui.text_disabled("No plans to show yet.")
        return
    gap = STATE["gap"]
    per_row = max(1, int((avail + gap) // (CARD_MIN_WIDTH + gap)))
    width = (avail - gap * (per_row - 1)) / per_row
    frame = imgui.get_frame_height()
    height = STATE["measured_body_h"] + BUTTON_GAP + frame + 2 * CARD_PADDING
    yearly = STATE["yearly"]
    tallest = 0.0
    for index, plan in enumerate(plans):
        row, col = divmod(index, per_row)
        row_count = min(per_row, len(plans) - row * per_row)
        row_w = row_count * width + (row_count - 1) * gap
        x = left + (avail - row_w) / 2 + col * (width + gap)
        imgui.set_cursor_pos((x, top + row * (height + gap)))
        tallest = max(tallest, draw_card(index, plan, width, height, frame, yearly))
    STATE["measured_body_h"] = tallest
    rows = (len(plans) - 1) // per_row + 1
    imgui.set_cursor_pos((left, top + rows * height + (rows - 1) * gap + gap))


def draw_footer(left, avail):
    center_x(imgui.calc_text_size(FOOTER).x, left, avail)
    imgui.text_disabled(FOOTER)


def draw_faq():
    imgui.set_next_item_open(STATE["faq_open"])
    STATE["faq_open"], _ = imgui.collapsing_header(FAQ_TITLE, None)
    if STATE["faq_open"]:
        for question, answer in FAQ:
            imgui.text_colored(question, *ACCENT)
            imgui.text_wrapped(answer)
            imgui.spacing()


def draw():
    left = imgui.get_cursor_pos_x()
    avail = imgui.get_content_region_available().x
    draw_heading(left, avail)
    imgui.spacing()
    draw_intro(left, avail)
    imgui.spacing()
    draw_billing(left, avail)
    imgui.spacing()
    draw_cards(left, avail, imgui.get_cursor_pos_y())
    draw_footer(left, avail)
    imgui.spacing()
    draw_faq()
