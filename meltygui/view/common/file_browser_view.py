"""Select files and folders separately from navigating the directory tree."""

from contextlib import nullcontext
from pathlib import Path

from meltygui import columns, gui, imgui, style
from meltygui.model.directory_model import Directory
from meltygui.rust import draw_button, draw_dropdown, draw_tab


@style(background=0.06)
@gui(scroll=True)
def _favorites(input_value: str, favorites: dict):
    picked = input_value
    for path, name in favorites.items():
        label = f'  {name}' if path.startswith('/') else f'  {name}'
        pressed, _ = draw_tab(label, key=path, selected=path == input_value, width=None)
        if pressed:
            picked = path
    return picked != input_value, picked


@gui(height=None)
def _navigation(input_value: str, parents: dict):
    if not parents:
        home, _ = draw_button('  Home', width=None)
        imgui.same_line()
        connect, _ = draw_button('  Connect', width=None)
        return home or connect, str(Path.home()) if home else input_value

    up, _ = draw_button('', width=None)
    imgui.same_line()
    refresh, _ = draw_button('', width=None)
    imgui.same_line()
    moved, path = draw_dropdown(input_value, choices=parents, min_width=140)
    return up or refresh or moved, str(Path(input_value).parent) if up else path


@style(background=0.06)
@gui(scroll=True, no_save=('last_press',))
def _files(input_value: tuple, listing, height, event, canvas, draw_state, scroll_offset=(0, 0), last_press=None):
    event.scrolled()
    entries = listing.entries
    if not entries:
        imgui.text_wrapped(listing.error or 'Empty folder')
        return False, input_value

    pitch = imgui.get_text_line_height() + 8
    first = int(scroll_offset[1] // pitch)
    last = len(entries) - 1
    stop = last if canvas.height is None else min(last, first + int(height // pitch) + 2)

    # The final row gives the viewport its full scroll range.
    picked = input_value
    for i in (*range(first, stop), last):
        entry = entries[i]
        name, is_folder = entry
        label = f'  {name}' if is_folder else f'  {name}'
        pressed, _, tab = draw_tab(label, key=name, selected=name == input_value[0],
                                   width=None, height=pitch, top=i * pitch, return_extras=True)
        if pressed:
            enter = is_folder and tab.event.clicks == 2 and last_press == entry
            draw_state.last_press = entry
            picked = name, enter
    return picked != input_value, picked


@gui(no_save=('directory',))
def draw_file_browser(input_value: str | Path = '', *, directory: Directory, location=('', ''),
                      draw_state, cache, canvas):
    """Click a file or folder to select its absolute path. Double-click a folder to enter it.
    Start in the given folder, a file's parent or the working directory.
    Selections preserve str or Path. Favorites follow the desktop's GTK bookmarks.
    """
    selected = str(input_value or '')
    previous, folder = location
    target = folder if previous == selected else selected
    listing = directory.read(target, cache)
    if listing is None:
        imgui.text('Loading…')
        return False, input_value

    width = None if canvas.width is None else 1e8
    height = None if canvas.height is None else 1e8
    current = str(listing.folder) if listing.folder else target
    active = target if target in listing.favorites else current
    main = nullcontext()
    destination = None
    if listing.favorites:
        sidebar, main = columns(192, ..., mins=(192, 216) if width is None else (72, 160))
        with sidebar:
            # imgui.align_text_to_frame_padding()
            imgui.text('    Favorites')
            moved, favorite = _favorites(active, favorites=listing.favorites, width=width, height=height)
            if moved:
                destination = favorite

    with main:
        moved, folder = _navigation(current, parents=listing.parents)
        if moved:
            destination = folder
        path = Path(selected).absolute()
        selection = (path.name, False) if selected and path.parent == listing.folder else ('', False)
        changed, (name, enter) = _files(selection, listing=listing, key=current, width=width, height=height)
        if changed:
            path = listing.folder / name
            if not enter:
                draw_state.location = str(path), active
                return True, path if isinstance(input_value, Path) else str(path)
            destination = str(path)

    if destination is not None:
        draw_state.location = selected, destination
        directory.open(destination, cache, connect=listing.folder is None and destination == target)
    return False, input_value
