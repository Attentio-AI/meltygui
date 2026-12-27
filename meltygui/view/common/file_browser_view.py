"""Pick a file without changing the caller's selection while browsing."""

from pathlib import Path

from meltygui import gui, imgui, style
from meltygui.model.directory_model import Directory
from meltygui.rust import draw_button, draw_dropdown, draw_tab


def _navigation(listing):
    up, _ = draw_button('', width=None)
    imgui.same_line()
    refresh, _ = draw_button('', width=None)
    imgui.same_line()
    moved, path = draw_dropdown(str(listing.folder), choices=listing.parents, min_width=140)
    if up:
        return str(listing.folder.parent)
    if moved or refresh:
        return path


@style(background=0.06)
@gui(scroll=True)
def _files(input_value: tuple, listing, height, event, scroll_offset=(0, 0)):
    event.scrolled()
    entries = listing.entries
    if not entries:
        imgui.text(listing.error or 'Empty folder')
        return False, input_value

    pitch = imgui.get_text_line_height() + 8
    first = int(scroll_offset[1] // pitch)
    last = len(entries) - 1
    stop = min(last, first + int(height // pitch) + 2)

    # The final row gives the viewport its full scroll range.
    picked = input_value
    for i in (*range(first, stop), last):
        entry = entries[i]
        name, is_folder = entry
        label = f'  {name}' if is_folder else f'  {name}'
        pressed, _ = draw_tab(label, key=name, selected=entry == input_value,
                              width=None, height=pitch, top=i * pitch)
        if pressed:
            picked = entry
    return picked != input_value, picked


@gui(no_save=('directory',))
def draw_file_browser(input_value: str | Path = '', *, directory: Directory, location=('', ''),
                      draw_state, cache, canvas):
    """Pick a file. Start in the given folder, a file's parent or the working directory.
    Browsing keeps the current selection. A new file returns an absolute str or Path matching the input.
    """
    selected = str(input_value or '')
    previous, folder = location
    listing = directory.read(folder if previous == selected else selected, cache)
    if listing is None:
        imgui.text('Loading…')
        return False, input_value

    destination = _navigation(listing)
    path = Path(selected).absolute()
    current = (path.name, False) if path.parent == listing.folder else ()
    changed, entry = _files(current, listing=listing, key=str(listing.folder),
                            width=None if canvas.width is None else 1e8,
                            height=None if canvas.height is None else 1e8)
    if changed:
        name, is_folder = entry
        path = listing.folder / name
        if not is_folder:
            draw_state.location = str(path), str(listing.folder)
            return True, path if isinstance(input_value, Path) else str(path)
        destination = str(path)

    if destination is not None:
        draw_state.location = selected, destination
        directory.open(destination, cache)
    return False, input_value
