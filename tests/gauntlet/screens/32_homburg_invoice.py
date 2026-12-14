import meltygui_imgui as imgui

TITLE = "Print"
SIZE = (913, 1244)

PAD = 8                  # window padding, the content starts here
LEFT = 116.9             # text column of the page body
LABEL_X = 121.0          # labels of the rows below the rule
VALUE_X = 244.5          # row text
RIGHT = 856.9            # right edge of all body text
REF_LABEL_X = 565.7      # customer reference block, top right
REF_RIGHT = 856.5
BODY_SCALE = 0.75        # small print; lower it to fit more characters per line
TITLE_SCALE = 1.2
REF_SCALE = 1.1
ROW_GAP = 10             # space between label rows
SECTION_GAP = 11         # space between paragraphs
LOGO_PANEL_H = 189
LOGO_H = 135
LOGO_W = 396
LOGO_X = 233.2
LOGO_TOP = 28            # below the panel's top padding

STATE = {
    "terms_open": True,
    "terms": [
        ["Abschlagszahlungen:", "Die Abschlagszahlungen sind eine Teilzahlung bzw. Anzahlung auf die bereits gelieferten Energielieferungen und werden mit der turnusmäßigen Endabrechnung verrechnet. Die Höhe des Abschlages orientiert sich an den zu erwartenden Energieverbrauch."],
        ["Grundpreis:", "Der Grundpreis dient der Abdeckung der verbrauchsunabhängigen Kosten."],
        ["Konzessionsabgabe:", "Entgelte für die Nutzung von öffentlichen Verkehrswegen durch Versorgungsleitungen. Daher wird auch die jeweilige Konzessionsabgabe seitens des Netzbetreibers weiterverrechnet und vom Lieferanten in Rechnung gestellt."],
        ["Lieferstelle:", "Ort, an dem die Strom- bzw. Gaslieferung erbracht wird."],
        ["Messstellenbetrieb:", "Messstellenbetrieb umfasst den Ein- und Ausbau sowie Betrieb und Wartung von Zählern. Diese Kosten werden vom Netzbetreiber bzw. Messstellenbetreiber in Rechnung gestellt. Die ID für den grundzuständigen Messstellenbetreiber lautet: 9800151600001"],
        ["Messdienstleistung:", "Die Messung beinhaltet die Ermittlung des Energieverbrauchs sowie die Erfassung, Verwaltung und Bereitstellung der Zählerdaten. Diese Kosten werden vom Netzbetreiber bzw. Messdienstleister in Rechnung gestellt."],
        ["Netzbetreibernummer:", "Die Netzbetreibernummer (9870005700009) dient der eindeutigen Identifikation des örtlichen Verteilnetzbetreibers, an dessen Netz die Lieferstelle angeschlossen ist."],
    ],
    "fee": "Die Trinkwassergebühr beträgt ab dem 01.01.2024 3,06 netto/m³. Die Schmutzwassergebühr beträgt ab dem 01.01.2024 1,87 netto/m³.",
}

PARAGRAPHS = [
    ("Fragen oder Beschwerden im Zusammenhang mit Ihrer Energielieferung",
     "Können an unseren Verbraucherservice per Post (Stadtwerke Bad Homburg, Justus-von-Liebig-Straße 3, 61352 Bad Homburg v.d.Höhe), telefonisch (06172 4013-444) oder per E-Mail (verbraucherservice@bad-homburg.de) gerichtet werden. Weitere Informationen werden auf den Internetseiten der Stadtwerke unter www.stadtwerke-bad-homburg.de zur Verfügung gestellt."),
    ("Der Verbraucherservice der Bundesnetzagentur für den Bereich Elektrizität und Gas",
     "Der Verbraucherservice der Bundesnetzagentur stellt Ihnen Informationen über das geltende Recht, Ihre Rechte als Haushaltskunden und über Streitbeilegungsverfahren für die Bereiche Elektrizität und Gas zur Verfügung und ist unter folgenden Kontaktdaten erreichbar:"),
]

ADDRESS = [
    "Bundesnetzagentur für Elektrizität, Gas, Telekommunikation, Post und Eisenbahnen",
    "Verbraucherservice Energie",
    "Postfach 8001 / 53105 Bonn",
    "Telefon: 030 22480-500 Mo. - Do. von 09:00 bis 15:00 Uhr, Fr. von 9:00 bis 12:00 Uhr   Telefax: 030 22480-323   Mail: verbraucherservice-energie@bnetza.de   Internet: www.bundesnetzagentur.de",
]

DISPUTE = "Zur Beilegung von Streitigkeiten kann ein Schlichtungsverfahren bei der Schlichtungsstelle Energie beantragt werden. Voraussetzung dafür ist, dass der Verbraucherservice unseres Unternehmens angerufen und keine beidseitig zufriedenstellende Lösung gefunden wurde."

NOTICES = [
    ("Information gemäß § 4 Abs. 1 Satz 2 des Gesetzes über Energiedienstleistungen und andere Energieeffizienzmaßnahmen vom 04.11.2010",
     "Informationen zu Anbietern von wirksamen Maßnahmen zur Energieeffizienzverbesserung und Energieeinsparung sowie ihren Angeboten finden Sie auf einer bei der Bundesstelle Energieeffizienz (BEE) öffentlich gelisteten Anbieterliste unter www.bfee-online.de."),
    ("Information gemäß § 4 Abs. 2 des Gesetzes über Energiedienstleistungen und andere Energieeffizienzmaßnahmen vom 04.11.2010",
     "Informationen zu Maßnahmen zur Steigerung der Energieeffizienz und der Energieeinsparung mit Vergleichswerten zum Energieverbrauch sowie Kontaktmöglichkeiten zu Verbraucherorganisationen, Energieagenturen oder ähnlichen Einrichtungen erhalten Sie auf folgenden Internetseiten: www.dena.de, www.energieagenturen.de, www.verbraucherzentrale.de."),
    ("Hinweis gem. § 107 Abs. 2 EnergieStV",
     "Steuerbegünstigtes Energieerzeugnis! Darf nicht als Kraftstoff verwendet werden, es sei denn, eine solche Verwendung ist nach dem Energiesteuergesetz oder der Energiesteuer-Durchführungsverordnung zulässig. Jede andere Verwendung als Kraftstoff hat steuer- und strafrechtliche Folgen! In Zweifelsfällen wenden Sie sich an Ihr zuständiges Hauptzollamt."),
]

USAGE_ROWS = [
    ("Datenschutz:", "Alle zur Erfüllung des Vertrages erforderlichen Daten werden elektronisch gespeichert, verarbeitet und - soweit zur Vertragserfüllung und aufgrund gesetzlicher Vorschriften notwendig - an andere Stellen weitergegeben. Die Bestimmungen des Bundesdatenschutzgesetzes werden dabei beachtet."),
    ("Beschaffenheit des Trinkwassers:", "Gemäß §45 der Trinkwasserverordnung 2023 informieren die Stadtwerke Bad Homburg v. d. Höhe über die Beschaffenheit ihres Trinkwassers. Aktuelle Trinkwasseranalysen und Angaben zu Härte, Aufbereitungsstoffen und eingesetzten Desinfektionsverfahren sind über die Homepage der Stadtwerke abrufbar."),
    ("Rechtsbehelfsbelehrung (Gebühren):", "Die Kanal- und Trinkwassergebühr ist eine öffentlich-rechtliche Abgabe, die aufgrund der Kanalbeitrags- und Gebührensatzungen der Stadt Bad Homburg durch Verwaltungsakt erhoben wird. Gegen diesen Verwaltungsakt kann bei den Stadtwerken schriftlich oder zur Niederschrift Widerspruch eingelegt werden. Die Frist zur Einlegung des Widerspruchs beträgt einen Monat."),
    ("Servicezeiten:", "Wir stehen Ihnen gerne unter der Rufnummer 06172 4013-0 oder in unserem Kundencenter montags bis donnerstags von 8:00 Uhr bis 16:00 Uhr und freitags von 8:00 Uhr bis 12:00 Uhr zur Verfügung."),
    ("Notrufnummer:", "Das Entstörungsmanagement ist unter der Telefonnummer 06172 4013-0 erreichbar."),
    ("Gebühren:", "FEE"),
    ("Vertragsdauer:", "In der Grundversorgung (VIVO Gas mini, VIVO Gas medi oder VIVO Gas maxi) gilt eine unbefristete Laufzeit. Die Grundversorgungstarife sind jederzeit mit einer Frist von zwei Wochen kündbar."),
    ("Lieferantenwechsel:", "Der Lieferantenwechsel ist kostenfrei und innerhalb der vertraglichen und gesetzlichen Fristen möglich."),
]


def indent_to(x):
    imgui.indent(x - PAD)


def unindent_from(x):
    imgui.unindent(x - PAD)


def wrapped(text, right):
    imgui.push_text_wrap_pos(right)
    imgui.text_wrapped(text)
    imgui.pop_text_wrap_pos()


def row(label, text):
    # label column, then the text at VALUE_X wrapping to the right edge
    indent_to(LABEL_X)
    wrapped(label, VALUE_X - 8)
    imgui.same_line(VALUE_X)
    wrapped(text, RIGHT)
    unindent_from(LABEL_X)
    imgui.dummy(0, ROW_GAP)


def paragraph(heading, text):
    indent_to(LEFT)
    wrapped(heading, RIGHT)
    wrapped(text, RIGHT)
    unindent_from(LEFT)
    imgui.dummy(0, SECTION_GAP)


def logo_panel():
    imgui.set_window_font_scale(1.0)
    with imgui.begin_child("letterhead", imgui.get_content_region_available().x - 2, LOGO_PANEL_H, True):
        imgui.dummy(0, LOGO_TOP)
        indent_to(LOGO_X)
        with imgui.begin_child("logo", LOGO_W, LOGO_H, True):
            pass
        unindent_from(LOGO_X)
    imgui.set_window_font_scale(BODY_SCALE)


def customer_block():
    imgui.set_window_font_scale(REF_SCALE)
    indent_to(726.8)
    imgui.text("Bitte stets angeben!")
    unindent_from(726.8)
    imgui.dummy(0, 20)
    for label, value in (("Kundennummer", "1234/56789"),
                         ("Rechnungsdatum", "31.12.2024"),
                         ("Rg.-Nr.", "001-ARV-2024-123456")):
        indent_to(REF_LABEL_X)
        imgui.text(label)
        imgui.same_line(REF_RIGHT - imgui.calc_text_size(value).x)
        imgui.text(value)
        unindent_from(REF_LABEL_X)
        imgui.dummy(0, 3)
    imgui.set_window_font_scale(BODY_SCALE)


def title_block():
    imgui.set_window_font_scale(TITLE_SCALE)
    indent_to(LEFT)
    imgui.text("Gebührenbescheid")
    imgui.set_window_font_scale(1.0)
    imgui.same_line(598.8)
    imgui.text("Seite")
    imgui.same_line(856.3 - imgui.calc_text_size("3").x)
    imgui.text("3")
    unindent_from(LEFT)
    imgui.set_window_font_scale(0.85)
    indent_to(LEFT)
    imgui.text("für die Zeit vom 01.01.2024 bis 31.12.2024")
    unindent_from(LEFT)
    imgui.set_window_font_scale(BODY_SCALE)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 0))
    imgui.set_window_font_scale(BODY_SCALE)

    logo_panel()
    imgui.dummy(0, 50)
    customer_block()
    imgui.dummy(0, 53)
    title_block()
    imgui.dummy(0, 16)
    imgui.separator()
    imgui.dummy(0, 5)

    for heading, text in PARAGRAPHS:
        paragraph(heading, text)
    indent_to(LEFT)
    wrapped(DISPUTE, RIGHT)
    unindent_from(LEFT)
    imgui.dummy(0, SECTION_GAP)

    for heading, text in NOTICES:
        paragraph(heading, text)

    indent_to(LEFT)
    wrapped("Weitere Hinweise zu Ihrer Verbrauchsabrechnung", RIGHT)
    unindent_from(LEFT)
    imgui.dummy(0, ROW_GAP)
    for label, text in USAGE_ROWS:
        row(label, STATE["fee"] if text == "FEE" else text)

    imgui.dummy(0, SECTION_GAP)
    imgui.set_next_item_open(STATE["terms_open"])
    STATE["terms_open"], _ = imgui.collapsing_header("Standardisierte Begriffserklärungen gemäß §40 Abs. 6 EnWG", None)
    if STATE["terms_open"]:
        for label, text in STATE["terms"]:
            row(label, text)

    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)
