"""The folder an author works in, and the way a finished screen comes back.

    .venv/bin/python tests/gauntlet/kit.py new NAME DEST     NAME: a screen in screens/, the path of a target .json,
                                                             or `port` for the folder a real application is ported in
    .venv/bin/python tests/gauntlet/kit.py keep DEST NAME    once check.py passes: DEST/app.py becomes screens/NAME.py

DEST gets BRIEF.md and API.md (what every author is told), TASK.md (this screen: the original and the
technique), target.json, target.png drawn from it, and source.png when a picture is kept beside the .json.
An author is given DEST and nothing else, least of all what the screens are tested against.

A target is {size, items [kind, left, top, right, bottom], groups, source, family, technique}. The first
100 came from the visual hierarchy benchmark and the invoice samples of 2026-12-14 (`key` names the
scene). An invoice's page picture is not kept: `url` is the published sample it was measured from.

The screens from 101 on are about abrupt changes (check.py ABRUPT): a target there has no measured
original of its own. `base` names the screen it reworks (the author starts from that screen's app.py),
or `subject` describes a screen to invent. `breaks` is where check.py found each BREAKS number to jump.
The screens from 141 on are subjects built from typefaces, pictures and the less used parts of ImGui
(API.md: FONTS and IMAGES, which gauntlet.Host loads).

The screens from 171 on are ports: the interface of a real, published application, its code kept as
written (PORT.md is what a porter is told in place of BRIEF.md). Such a target holds `origin` (where it
came from, its licence, what was changed) and `kept` (how much of its interface check.py found to be the
original's), and the application's licence text is kept beside it as NAME.LICENSE.txt.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gauntlet

HERE = Path(__file__).parent
# How a screen is to be built. check.py NEEDS holds the calls each of the last eight cannot do without.
TECHNIQUES = {
    'widgets': "Build it from ImGui's own widgets and layout calls: text, buttons, checkboxes, radio buttons, inputs, combos, sliders, tables or columns, child windows, groups, same_line, indent, separators, tree nodes, collapsing headers, tab bars. Let ImGui place things: at most a handful of set_cursor_* calls for alignment, and no text drawn through the draw list.",
    'painted': "Draw it yourself, the way a custom-skinned application does. Reserve the room of each row, card or control with `invisible_button` or `dummy`, so it takes its place in the layout and can be clicked, then paint it with the window draw list (filled and outlined rectangles, text, lines, circles), working out positions from `get_cursor_screen_pos()` and your own sizes. Use a standard widget only where painting one would be silly, such as a text input.",
    'mixed': "Use ImGui's own widgets for the content, and paint your own panels behind them with the window draw list: cards, section backgrounds, highlighted rows, rules, badges. A panel's background sits behind its content and fits it exactly, also when the content grows or shrinks.",
    'tables': "Use ImGui tables (`begin_table` with `table_setup_column`, rows and columns) for every grid of rows and columns on the screen, and ImGui's own widgets for the rest. Do not place columns by hand with cursor moves or `same_line(position)`.",
    'panes': "Build it from child windows used as panes: regions side by side with `same_line` between them, a scrolling list or body inside a child of fixed height, nested children for boxed groups. ImGui's own widgets inside. Let ImGui place things: no manual cursor positioning.",
    'flow': "Plain flow layout only: text, `text_wrapped`, bullet text, buttons, checkboxes and inputs, `same_line`, groups, `indent`, separators, `columns`, tree nodes and collapsing headers. No cursor moves at all, and nothing drawn through the draw list.",
    'backdrop': "Use ImGui's own widgets for the content, each section on a painted panel of its own. Draw each panel BEFORE its content, with the draw list, at a height you work out in advance from what the section will hold (its rows, their heights, your paddings). The panel must still fit when the section's content changes.",
    'measured': "Use ImGui's own widgets for the content, each section wrapped in a group. When a group ends, read its box (`get_item_rect_min()`, `get_item_rect_max()`) and paint a panel behind it that fits it exactly, using the draw list's channels (`channels_split`, `channels_set_current`, `channels_merge`) so the panel lies under the content it was measured from.",
    'tabs': "Organise the screen with a tab bar and foldable branches: the original's sections become tabs (`begin_tab_bar`, `begin_tab_item`) or tree nodes and collapsing headers, nested where the original nests its groups. STATE owns which tab is selected and which branches are open, so the screen shows what STATE says. ImGui's own widgets for the content.",
    'columns': "Lay the screen out with ImGui's columns (`columns`, `next_column`, `set_column_width`): its side by side regions and every grid of labels and values. Put groups and further columns inside columns where the original nests. No tables and no manual cursor positioning.",
    'scroller': "Put the long part of the screen (its list, its table rows or its body text) in a scrolling child window of fixed height, and draw only the rows that are in view: work out the first and last visible row from the scroll position and the row height, and let a `dummy` stand in for the rows above and below. STATE holds the scroll position and the number of rows.",
    'responsive': "Make the layout respond to its width. STATE holds the width of the main region (a child window that wide). Things that sit side by side move onto the next line when they no longer fit (measure them against `get_content_region_available().x`), and a two column arrangement stacks into one column below a width you choose.",
    'accordion': "Give each section an opening fraction in STATE: 0 is closed, 1 is open, anything between is the section caught half way through opening. A section takes that fraction of its full height in the layout: reserve that much, clip to it with the draw list's `push_clip_rect`, and paint the section's content at full size behind the clip, so what is below slides as the section opens. Fractions outside 0 to 1 count as 0 or 1.",
    'styled': "Shape the layout through ImGui's style, not through spacers: `push_style_var` for item spacing, frame padding, indent spacing, cell padding and a child window's padding, and `push_item_width` or `set_next_item_width` for the width of controls. STATE holds two or three of those style values. No `dummy` spacers and no cursor moves.",
    'aligned': "Align by measuring. Right align and centre text and controls by working out their place from `calc_text_size` and `get_content_region_available()`, make rows end exactly at the right edge, and keep the bottom row (buttons, totals, a footer) at the bottom of its region from the height that is left. STATE holds the width and height of the main region (a child window of that size), and everything keeps its alignment when they change.",
    # From screen 101 on: layouts that change abruptly. check.py ABRUPT makes each one prove where.
    'wrap': "Text that wraps is what sizes this screen. Paragraphs, descriptions and long labels wrap at the width of their region (`text_wrapped`, `push_text_wrap_pos`, or `calc_text_size(text, wrap_width=w)` for text you paint yourself), and everything that follows a text, and every panel or card painted around one, takes its place and its height from the wrapped height. STATE holds the width of the main region (a child window that wide) and the texts. Narrowing the region at the right place pushes a word onto a new line and moves all that follows.",
    'typeset': "Type size drives the layout. STATE holds a text scale (apply it with `set_window_font_scale`) and the width of the main region (a child window that wide). Headings, body text and captions are different multiples of that scale. Text wraps at its region's width, a single line label that no longer fits is cut and ends in '...' (measure with `calc_text_size` until it fits), and rows, cards and buttons take their height from the text (`get_text_line_height()`, `get_frame_height()`), never from fixed numbers.",
    'fitting': "Things are fitted to the room there is: as many as fit are shown and the rest is summarised. A row of tags, tabs, breadcrumbs or avatars shows the ones that fit in the width and ends with '+N more'; a title is cut with '...' by measuring it; a list shows as many whole rows as fit in the height, then a line saying how many more there are. STATE holds the width and the height of the main region (a child window of that size) and the items.",
    'tiles': "A tiled grid placed by index. STATE holds the tile size, the gap, the number of items and the width of the main region (a child window that wide). The number of columns is how many tiles fit in that width, at least one; tile i goes to column `i % columns` and row `i // columns`; the last row may be part filled, and what is below the grid follows its number of rows. Paint each tile yourself (a filled box, its picture as a coloured block, a caption cut with '...' when it does not fit) and reserve its room with `invisible_button` or `dummy`.",
    'breakpoints': "The layout changes its structure with its width, at two or three widths you choose. STATE holds the width of the main region (a child window that wide). Above the widest breakpoint everything sits side by side in full; below each one things are restructured, not just squeezed: a sidebar becomes a strip of short labels or moves on top as a row, labels beside their fields move above them, a table drops its less important columns or turns each row into a small card, a row of buttons becomes one 'More' button. Each branch draws different things, chosen by an `if` on the width.",
    'branches': "Rows of different kinds, chosen by the data. STATE holds a list of entries of at least four kinds (say a heading, a plain row, a row with a second line, a row with a progress bar or a badge, a note, a group that is expanded or collapsed), and each kind is drawn by its own code at its own height. Optional parts are drawn only when an entry has them (a subtitle, a count above zero, an attachment line). A limit in STATE cuts a long list off with 'Show N more', and an empty list shows an empty state instead.",
    'overflow': "Content longer than its region. The long part sits in a child window whose height is in STATE, with more rows than fit: STATE also holds the number of rows and the scroll position, which starts away from the top (`set_scroll_y` whenever it differs from `get_scroll_y()`). The scroll bar is there only while the content is taller than the region, and while it is there the rows are narrower by its width: rows take their width from `get_content_region_available().x`, and the text in them wraps or is cut to it. A header row stays in place above the scrolling part.",
    'clamps': "Sizes with limits and steps. STATE holds the width and the height of the main region (a child window of that size). Panes share the width by fractions, but none goes below its minimum or above its maximum (`min`, `max`), and when they no longer all fit the least important one is left out. A preview keeps its aspect ratio and is fitted inside its box, held by the width or by the height, whichever binds. Sizes snap to whole steps: a grid of 8 pixels, whole rows, whole columns (`round`, `int`, `//`).",
    'popups': "Layers above the page. STATE names which of the screen's drop downs or menus is open (or none) and how tall the main region is (a child window of that height), and the screen draws the open one: a panel of rows anchored under the control it belongs to, and above it instead when there is no room below. Use ImGui's pop ups (`open_popup`, `begin_popup`, placed with `set_next_window_position`) or a panel painted last on `get_foreground_draw_list()`. A tooltip beside the row STATE names, placed the same way.",
    'feedback': "Sizes measured on one frame and used on the next. Some things cannot know their size before they are drawn: measure them once drawn (`get_item_rect_size()` after a group, `calc_text_size`, the cursor) and keep the result in STATE under a key that starts with `measured`, then use it on the next frame: to centre a block of unknown size in its region, to give every card in a row the height of the tallest, to make a label column as wide as its widest label, to right align a group of buttons. After any change the screen is settled again within two frames.",
    # From screen 141 on: typefaces, pictures and the less used parts of ImGui. check.py NEEDS and SHOWN hold each to it.
    'faces': "Typefaces carry this screen. Declare at least five entries in `FONTS` (API.md lists the faces there are: serif, sans, mono, their bold, italic and light cuts, and an icon font) and set headings, body text, captions, figures and code in different ones with `push_font`. Mix faces on one line where a real screen would (a bold name followed by a lighter detail, an icon before a label, a figure in mono inside a sentence) and keep such a line on one baseline: faces differ in height, so place each run from its own `get_text_line_height()` or `get_font_size()`. Rows and cards take their height from the faces in them, never from fixed numbers. STATE holds a size choice (small, medium, large) that switches which of the declared sizes are used.",
    'pictures': "Pictures through ImGui's image widgets. Declare the screen's pictures in `IMAGES` and show them with `imgui.image` and `imgui.image_button`: thumbnails with captions, a large preview, avatars beside text, pictures in table cells or list rows. A picture keeps its proportions: either fit it whole inside its box with room left around it, or fill the box and crop the picture through the `uv0` and `uv1` arguments, and STATE chooses which. Use the tint and border colours where a real screen would (a dimmed unselected thumbnail, a framed selected one). STATE holds the thumbnail size and which picture is selected.",
    'collage': "Pictures painted on the draw list. Declare them in `IMAGES` and paint them with `add_image` and `add_image_rounded`, reserving their room with `dummy` or `invisible_button`: round avatars, cards whose picture has rounded corners, a picture with a darker bar and a caption painted over its lower edge, pictures overlapping in a stack or a fan, one picture cut into tiles through its `uv` arguments (a sliced map, a sheet of icons), a wide banner cropped to its frame. STATE holds the sizes, the corner rounding, how far things overlap and which picture is in front.",
    'vector': "Drawn with the draw list's shapes: curves (`add_bezier_cubic`, `add_bezier_quadratic`), arcs and pie slices (`path_arc_to` with `path_stroke` or `path_fill_convex`), polylines and polygons (`add_polyline`, `add_ngon_filled`, `add_triangle_filled`, `add_quad_filled`), gradients (`add_rect_filled_multicolor`), thick and thin strokes, with text labels placed by measuring them. Positions come from the data in STATE through your own arithmetic (scales, proportions, angles with `math.sin` and `math.cos`), inside regions reserved with `dummy` or `invisible_button` whose sizes are in STATE. Widgets only for a small strip of controls.",
    'grids': "ImGui's tables at full stretch. The table sits in a child window and scrolls both ways (`TABLE_SCROLL_X | TABLE_SCROLL_Y`) with its header row and first column frozen (`table_setup_scroll_freeze`); some columns have a fixed width and others stretch by weight (`TABLE_COLUMN_WIDTH_FIXED`, `TABLE_COLUMN_WIDTH_STRETCH`); rows are striped and single cells are coloured by their value (`table_set_background_color`); cells hold wrapped text, a small widget or a table of their own, and a last row holds totals. STATE holds the number of rows, which columns are shown, the column and direction the rows are sorted by (sort the data yourself) and the size of the region.",
    'menus': "An application frame built from ImGui's bars. The main region is a child window with a menu bar (`begin_child` with the `imgui.WINDOW_MENU_BAR` flag, then `begin_menu_bar`, `begin_menu`), under it a toolbar of `small_button`s and `arrow_button`s, a tab bar for the open documents, the work area, and a status bar kept at the bottom. STATE names the menu that is open (or none). A menu only opens under a pointer, so draw the open one yourself as a pop up anchored under its title, as API.md shows for a drop down: its items with shortcuts at the right edge, a separator, a ticked item and a greyed one.",
    'controls': "The rarer controls. Build the screen from vertical sliders standing side by side (`v_slider_float`), drags for vectors (`drag_float2`, `drag_float3`), colour editors and swatches (`color_edit3`, `color_edit4`, `color_button`), plots (`plot_lines`, `plot_histogram`), progress bars with text over them, list boxes, multi line inputs and inputs with a hint, with `label_text` rows and labels lined up through `align_text_to_frame_padding`. Give controls their width with `push_item_width` (a negative width leaves that much room at the right for the label). STATE holds every value shown and the number of channels, rows or curves.",
    'trees': "A deep tree drawn from data. STATE holds a nested structure at least four levels deep (each node a dict with a name, a kind, whether it is open, and its children) and a recursive function draws it with `tree_node` and its flags (`TREE_NODE_LEAF`, `TREE_NODE_BULLET`, `TREE_NODE_FRAMED`, `TREE_NODE_SPAN_FULL_WIDTH`), with `set_next_item_open` before each so STATE owns what is open. Every row carries more than its name on the same line: a count, a size or a date lined up in columns at the right (a table whose first column holds the tree, or positions you work out), a small button or a checkbox. A pane beside the tree shows the selected node.",
    'skin': "A screen with a look of its own made through ImGui's style alone, nothing painted by hand: rounded frames and child windows, borders, paddings, spacing, alpha, where text sits inside buttons and selectables, scroll bar and grab sizes, and colours (`push_style_var`, `push_style_color`). STATE holds a density (compact, regular or roomy) that changes every padding, spacing, rounding and control size together, and a flag for borders. Different parts push different values: a dense table beside roomy cards, a toolbar of flat borderless buttons above a form of bordered fields.",
    'ported': "A real application's interface, moved here with its code kept as published.",
    'splitter': "Build it as resizable panes: child windows side by side, and stacked where the original stacks regions, with a thin bar between them that can be dragged (`invisible_button`; while it is held, the pointer's movement changes the pane's size in STATE, kept above a minimum). The panes' sizes live in STATE and everything inside a pane takes its width from `get_content_region_available()`.",
}
ORIGINALS = {       # by family; {name} is the source's file name
    'invoice': "an invoice or bill ({name}): a letterhead, address blocks, a table of line items with totals, and small print. The measured pieces are its text lines, rules and filled boxes",
    'libreoffice': "a LibreOffice dialog ({name}): a GTK dialog with labelled groups of controls and a row of buttons",
    'mallard': "a GNOME help page ({name}): a title, headings, paragraphs, lists, tables and notes",
    'manpages': "the manual page {name}: section headings, indented paragraphs and lists of options",
    'cupti': "an API reference page ({name}): a title, a table of members and a description of each",
    'svg': "a diagram ({name}): boxes, lines and labels at fixed places",
    'controls': "a small authored layout ({name}), measured boxes only",
}
PAGE = "a documentation page ({name}): its navigation, headings, lists and tables"
# The target a porter's folder starts from, and the origin.json it is to fill in (check.py ORIGIN).
PORT = {'size': None, 'items': [], 'groups': [], 'source': '', 'family': 'real', 'technique': 'ported', 'key': ''}
ORIGIN = {'name': '', 'what': '', 'url': '', 'commit': '', 'files': [], 'license': '', 'copyright': '',
          'language': 'python', 'binding': 'pyimgui', 'translated': False, 'changed': ''}
TINTS = {'text': (70, 120, 200), 'fill': (90, 170, 110), 'image': (230, 150, 60), 'line': (220, 110, 170)}


def outline(target):
    """target.png: every measured piece as a box in its kind's colour, its groups outlined in grey."""
    from PIL import Image, ImageDraw
    image = Image.new('RGB', tuple(target['size']), (250, 250, 252))
    pen = ImageDraw.Draw(image)
    items = target['items']
    for group in sorted(target['groups'], key=len, reverse=True):
        pen.rectangle([min(items[i][1] for i in group) - 4, min(items[i][2] for i in group) - 4,
                       max(items[i][3] for i in group) + 4, max(items[i][4] for i in group) + 4], outline=(150, 150, 160))
    for kind, left, top, right, bottom in items:
        pen.rectangle([left, top, max(right, left + 1), max(bottom, top + 1)], outline=TINTS.get(kind, (0, 0, 0)))
    return image


def task(target, dest, pictured):
    import check
    how = TECHNIQUES[target['technique']]
    if target['technique'] == 'ported':
        origin = target.get('origin')
        which = (f"The application is {origin['name']}: {origin['url']} at {origin['commit']}." if origin else
                 'Which application is yours to find: whoever gave you this folder said where to look.')
        about = f"""**A port.** {how} `PORT.md` in this folder is the whole assignment, and `API.md` describes the binding. {which}"""
    elif 'subject' in target:
        about = f"""**The screen:** {target['subject']}. There is no original to copy, so this folder has no source.png, target.png or measured layout: invent realistic content, enough for a real screen (a few hundred characters of text at least), and choose SIZE yourself, between 640 x 480 and 1100 x 800.

**How to build it:** {how}"""
    else:
        name = Path(target['source'].split(' page ')[0].split('#')[0]).name
        original = ORIGINALS.get(target['family'], PAGE).format(name=name)
        picture = 'source.png shows it.' if pictured else 'There is no source.png: target.png is all there is, so invent the content.'
        w, h = target['size']
        about = f"**The original:** {original}. {picture} It has {len(target['items'])} measured pieces in {len(target['groups'])} groups, in a window of {w} x {h}."
        if 'base' in target:
            about += f"""

**This screen exists already.** `app.py` in this folder is a finished version by another author. Rework it into this: {how}

Keep what it shows and where its regions are, and rebuild whatever the new behaviour needs: it may end up larger or with more content than the original (SIZE is yours to raise), and it need not match target.png any more."""
        else:
            about += f"""

**How to build this one:** {how}

Where the original has nothing that calls for this, work it into the screen where it fits best and keep the rest as the original has it."""
    if check.ABRUPT.get(target['technique']):
        about += """

**Say where it jumps.** Beside STATE, add `BREAKS = ("width", ...)`: the STATE numbers along which this layout changes abruptly (a word wraps, a column is added or dropped, a branch switches, a limit is reached, something stops growing). Each must do so somewhere between 0.6 and 1.4 times its starting value: the checker sweeps each one through that range and fails when the layout only moves evenly. A number that simply makes a list longer does not count."""
    return f"""# This screen

{about}

Check it with `{sys.executable} {HERE / 'check.py'} {dest}`.
Every signature of the binding is in `{Path(gauntlet.imgui.__file__).parent / 'core.pyi'}`.
"""


def new(name, dest):
    source = Path(name) if str(name).endswith('.json') else gauntlet.SCREENS / f'{name}.json'
    target = dict(PORT) if name == 'port' else json.loads(source.read_text())
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    picture = source.with_suffix('.png')
    if target['technique'] == 'ported':     # a porter's folder: the origin to fill in, or the one recorded
        (dest / 'origin.json').write_text(json.dumps(target.get('origin', ORIGIN), indent=1))
        (dest / 'original').mkdir(exist_ok=True)
        licence = source.with_name(f'{source.stem}.LICENSE.txt')
        if licence.exists():
            shutil.copy(licence, dest / 'LICENSE')
    if 'base' in target:        # a rework: the measured pieces and the picture are its base's
        base = json.loads((gauntlet.SCREENS / f'{target["base"]}.json').read_text())
        target.update(items=base['items'], groups=base['groups'], size=target.get('size') or base['size'])
        picture = gauntlet.SCREENS / f'{target["base"]}.png'
        shutil.copy(gauntlet.SCREENS / f'{target["base"]}.py', dest / 'app.py')
    if picture.exists():
        shutil.copy(picture, dest / 'source.png')
    (dest / 'target.json').write_text(json.dumps(target))
    if target['items']:
        outline(target).save(dest / 'target.png')
    for page in ('PORT.md' if target['technique'] == 'ported' else 'BRIEF.md', 'API.md'):
        shutil.copy(HERE / page, dest / page)
    (dest / 'TASK.md').write_text(task(target, dest, picture.exists()))
    return dest


def keep(dest, name):
    import check
    dest = Path(dest)
    notes = {}
    problems = check.check(dest, say=lambda line: None, notes=notes)
    if problems:
        sys.exit('\n'.join(f'FAIL: {p}' for p in problems))
    shutil.copy(dest / 'app.py', gauntlet.SCREENS / f'{name}.py')
    target = json.loads((dest / 'target.json').read_text())
    if 'base' in target or 'subject' in target:     # the window is the author's, and so is where it jumps
        target.update(size=notes['size'], breaks=notes['breaks'], items=[], groups=[])
    if target['technique'] == 'ported':
        origin = json.loads((dest / 'origin.json').read_text())
        target.update(size=notes['size'], source=origin['url'], key=name.split('_', 1)[-1], origin=origin, kept=notes['kept'])
        shutil.copy(dest / 'LICENSE', gauntlet.SCREENS / f'{name}.LICENSE.txt')
    if notes.get('sticky'):     # entries that leave a mark behind: a readout starts a fresh context after them
        target['sticky'] = notes['sticky']
    (gauntlet.SCREENS / f'{name}.json').write_text(json.dumps(target))
    if (dest / 'source.png').exists() and 'base' not in target:
        shutil.copy(dest / 'source.png', gauntlet.SCREENS / f'{name}.png')
    print(gauntlet.SCREENS / f'{name}.py')


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('new', 'keep'):
        sys.exit(__doc__)
    print(new(*sys.argv[2:])) if sys.argv[1] == 'new' else keep(*sys.argv[2:])
