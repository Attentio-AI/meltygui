"""The folder an author works in, and the way a finished screen comes back.

    .venv/bin/python tests/gauntlet/kit.py new NAME DEST     NAME: a screen in screens/, or the path of a target .json
    .venv/bin/python tests/gauntlet/kit.py keep DEST NAME    once check.py passes: DEST/app.py becomes screens/NAME.py

DEST gets BRIEF.md and API.md (what every author is told), TASK.md (this screen: the original and the
technique), target.json, target.png drawn from it, and source.png when a picture is kept beside the .json.
An author is given DEST and nothing else, least of all what the screens are tested against.

A target is {size, items [kind, left, top, right, bottom], groups, source, family, technique}. The 100
here came from the visual hierarchy benchmark and the invoice samples of 2026-12-14 (`key` names the
scene). An invoice's page picture is not kept: `url` is the published sample it was measured from.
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
    name = Path(target['source'].split(' page ')[0].split('#')[0]).name
    original = ORIGINALS.get(target['family'], PAGE).format(name=name)
    picture = 'source.png shows it.' if pictured else 'There is no source.png: target.png is all there is, so invent the content.'
    w, h = target['size']
    return f"""# This screen

**The original:** {original}. {picture} It has {len(target['items'])} measured pieces in {len(target['groups'])} groups, in a window of {w} x {h}.

**How to build this one:** {TECHNIQUES[target['technique']]}

Where the original has nothing that calls for this, work it into the screen where it fits best and keep the rest as the original has it.

Check it with `{sys.executable} {HERE / 'check.py'} {dest}`.
Every signature of the binding is in `{Path(gauntlet.imgui.__file__).parent / 'core.pyi'}`.
"""


def new(name, dest):
    source = Path(name) if str(name).endswith('.json') else gauntlet.SCREENS / f'{name}.json'
    target = json.loads(source.read_text())
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    picture = source.with_suffix('.png')
    if picture.exists():
        shutil.copy(picture, dest / 'source.png')
    shutil.copy(source, dest / 'target.json')
    outline(target).save(dest / 'target.png')
    for page in ('BRIEF.md', 'API.md'):
        shutil.copy(HERE / page, dest / page)
    (dest / 'TASK.md').write_text(task(target, dest, picture.exists()))
    return dest


def keep(dest, name):
    import check
    dest = Path(dest)
    problems = check.check(dest, say=lambda line: None)
    if problems:
        sys.exit('\n'.join(f'FAIL: {p}' for p in problems))
    shutil.copy(dest / 'app.py', gauntlet.SCREENS / f'{name}.py')
    shutil.copy(dest / 'target.json', gauntlet.SCREENS / f'{name}.json')
    if (dest / 'source.png').exists():
        shutil.copy(dest / 'source.png', gauntlet.SCREENS / f'{name}.png')
    print(gauntlet.SCREENS / f'{name}.py')


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('new', 'keep'):
        sys.exit(__doc__)
    print(new(*sys.argv[2:])) if sys.argv[1] == 'new' else keep(*sys.argv[2:])
