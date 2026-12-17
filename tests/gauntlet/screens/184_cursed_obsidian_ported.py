"""Cursed Obsidian: downloads and updates the Minecraft mods of an instance from CurseForge.

Ported from https://github.com/matcool/cursed-obsidian at 0ce1338, main.py (the interface), with the
Addon and AddonFile shapes of curseforge.py as stand-ins.
Copyright (c) 2020 mat. MIT licence: the text is in the LICENSE beside this file.
"""
import meltygui_imgui as imgui      # the original takes it from glfw_helper, which imports imgui
import datetime
import json
import textwrap
from enum import Enum
from typing import Optional, Tuple

TITLE = "Cursed Obsidian"
SIZE = (800, 600)           # Helper('Cursed Obsidian', 800, 600, ...)
STATE = {
    "file_open": True,          # an obsidian.json is open: without one only the menu bar shows
    "mods": 24,                 # installed mods listed in the Main window
    "edit_mod": 0,              # mod open in "Edit mod", -1 closes it
    "edit_version": 0,          # version picked in the "Edit mod" combo
    "versions": True,           # "Get versions" has fetched the version lists
    "search_open": True,        # the "Search" window is open
    "search_query": "tinker",   # its query text
    "results": 10,              # results of the last search
    "add_mod": 0,               # search result open in "Add mod", -1 closes it
    "add_version": 0,           # version picked in the "Add mod" combo
    "busy": False,              # a download is running: the buttons grey out
    "popup": "",                # "update" or "remove" over "Edit mod", "downloading" over "Add mod"
}

# ---- stand-ins
# CurseForge's addon API, the mods folder and obsidian.json, the file dialogs and the download threads,
# as fixed sample data in the shapes curseforge.py and main.py use.

MODS_FOLDER = '/home/alex/.minecraft/mods'
DISK = {}                   # path -> text: the files the application reads and writes, in memory

# (name, addon id, author, downloads, summary, versions newest first, game version)
INSTALLED = [
    ("Fabric API", 306612, "modmuss50", 31800412, "Core API library for the Fabric toolchain",
     ["[20w07a/20w08a] Fabric API 0.4.33 build 299", "[20w06a] Fabric API 0.4.32 build 297",
      "[1.15.2] Fabric API 0.4.29 build 290", "[1.15.1] Fabric API 0.4.27 build 286",
      "[1.15] Fabric API 0.4.25 build 280", "[1.14.4] Fabric API 0.4.1 build 253"], "1.15.2"),
    ("FarLands", 362024, "Kaloyan", 48210, "Far Lands in 1.14+",
     ["[20w09a] v1.6.8+build.20", "[20w08a] v1.6.7+build.19", "[1.15.2] v1.6.5+build.17"], "1.15.2"),
    ("Inventory Tweaks", 223094, "Kobata", 54208771,
     "Tweaks to inventory handling for ease of use, including sorting and automatic tool replacement",
     ["Inventory Tweaks 1.64+dev.150", "Inventory Tweaks 1.64+dev.146", "Inventory Tweaks 1.63+release.109"], "1.12.2"),
    ("Mouse Wheelie (Fabric)", 317514, "Siphalor", 1320455,
     "A small clientside mod to enable various mouse wheel related actions. Features item scrolling, inventory sorting and more",
     ["1.3.11+1.15.2-pre1", "1.3.10+1.15.1", "1.3.9+1.15", "1.3.6+1.14.4"], "1.15.2"),
    ("Xaero's World Map", 317780, "xaero96", 9410322,
     "Adds a fullscreen worldmap which shows you what you have explored in the world. Works with Xaero's Minimap",
     ["v1.5.5 for Minecraft 1.15.2", "v1.5.4 for Minecraft 1.15.2", "v1.5.3 for Minecraft 1.15.1",
      "v1.5.1 for Minecraft 1.14.4"], "1.15.2"),
    ("Litematica", 308892, "masa", 2264101,
     "A modern schematic mod written for LiteLoader / Rift / Fabric, with some extra features",
     ["litematica-fabric-1.15.2-0.0.0-dev.20200212.174750.jar", "litematica-fabric-1.15.2-0.0.0-dev.20200129.164310.jar",
      "litematica-fabric-1.15.1-0.0.0-dev.20191221.224421.jar"], "1.15.2"),
    ("Tinkers' Skyblock", 271834, "Shadows_of_Fire", 612399, "Utilities for a less grindy start in Skyblock maps, based on TiC",
     ["TinkerSkyblock-1.12.2-1.2.jar", "TinkerSkyblock-1.12.2-1.1.jar", "TinkerSkyblock-1.12.2-1.0.jar"], "1.12.2"),
    ("Mystical Agriculture", 246640, "BlakeBr0", 41733610, "Adds resource crops for more than 150+ vanilla & modded materials!",
     ["MysticalAgriculture-1.15.2-3.0.0.jar", "MysticalAgriculture-1.14.4-2.0.4.jar", "MysticalAgriculture-1.14.4-2.0.2.jar"], "1.15.2"),
    ("Just Enough Items (JEI)", 238222, "mezz", 112093560, "View Items and Recipes",
     ["jei-1.15.2-6.0.0.2.jar", "jei-1.15.2-6.0.0.1.jar", "jei-1.15.1-6.0.0.0.jar", "jei-1.14.4-6.0.0.27.jar"], "1.15.2"),
    ("JourneyMap", 32274, "techbrew", 98244630, "Real-time mapping in game or in a web browser as you explore.",
     ["journeymap-1.15.2-5.7.0beta4", "journeymap-1.15.2-5.7.0beta3", "journeymap-1.14.4-5.7.0beta2"], "1.15.2"),
    ("Applied Energistics 2", 223794, "AlgorithmX2", 79301157,
     "A Mod about Matter, Energy and using them to conjure items from thin air!",
     ["appliedenergistics2-7.0.0-alpha.6", "appliedenergistics2-7.0.0-alpha.5", "appliedenergistics2-7.0.0-alpha.4"], "1.15.2"),
    ("Biomes O' Plenty", 220318, "Forstride", 71220934, "Adds over 50 new biomes, blocks, and more!",
     ["BiomesOPlenty-1.15.2-10.0.0.364-universal.jar", "BiomesOPlenty-1.15.2-10.0.0.357-universal.jar",
      "BiomesOPlenty-1.15.1-10.0.0.347-universal.jar"], "1.15.2"),
    ("Waystones", 245755, "BlayTheNinth", 47811902, "Teleport back to activated waystones. For Survival, Adventure or Servers.",
     ["Waystones_1.15.2-6.0.1.jar", "Waystones_1.15.2-6.0.0.jar", "Waystones_1.14.4-5.0.2.jar"], "1.15.2"),
    ("Iron Chests", 228756, "ProgWML6", 88760214, "Adds a variety of new chests",
     ["ironchest-1.15.2-10.0.3.jar", "ironchest-1.15.2-10.0.2.jar", "ironchest-1.15.1-10.0.1.jar"], "1.15.2"),
    ("Storage Drawers", 223852, "Texelsaur", 63318090, "Compact, organized storage for bulk items",
     ["StorageDrawers-1.15.2-7.0.2.jar", "StorageDrawers-1.15.2-7.0.1.jar", "StorageDrawers-1.14.4-6.0.8.jar"], "1.15.2"),
    ("Botania", 225643, "Vazkii", 51209877, "An innovative natural magic themed tech mod",
     ["Botania r1.15-381", "Botania r1.15-379", "Botania r1.14-375"], "1.15.2"),
    ("Create", 328085, "simibubi", 3104722, "Aesthetic Technology that empowers the Player",
     ["create-mc1.15.2_v0.2.2.jar", "create-mc1.15.2_v0.2.1.jar", "create-mc1.14.4_v0.2.0.jar"], "1.15.2"),
    ("Quark", 243121, "Vazkii", 44507730, "A Quark of Minecraft",
     ["Quark-r2.0-210.jar", "Quark-r2.0-203.jar", "Quark-r2.0-198.jar"], "1.15.2"),
    ("AppleSkin", 248787, "squeek502", 59901483, "Adds various food-related HUD improvements",
     ["AppleSkin-mc1.15-1.0.14.jar", "AppleSkin-mc1.15-1.0.13.jar", "AppleSkin-mc1.14.4-1.0.12.jar"], "1.15.2"),
    ("Clumps", 256717, "Jaredlll08", 66870054, "Clumps XP orbs together to reduce lag",
     ["Clumps-5.0.0.jar", "Clumps-4.0.5.jar", "Clumps-4.0.3.jar"], "1.15.2"),
    ("Mouse Tweaks", 60089, "YaLTeR", 75210345,
     "Enhances inventory management by adding various functions to the mouse buttons.",
     ["MouseTweaks-2.11-mc1.15.2.jar", "MouseTweaks-2.10-mc1.14.4.jar", "MouseTweaks-2.10-mc1.12.2.jar"], "1.15.2"),
    ("Controlling", 250398, "Jaredlll08", 56602111, "Adds the ability to search for keybinds using their name",
     ["Controlling-6.1.3.jar", "Controlling-6.1.2.jar", "Controlling-6.0.2.jar"], "1.15.2"),
    ("Mod Menu", 308702, "Prospector", 12230981, "Adds a mod menu to view the list of mods you have installed.",
     ["ModMenu 1.10.1+build.30", "ModMenu 1.10.0+build.28", "ModMenu 1.8.5+build.23"], "1.15.2"),
    ("MiniHUD", 244260, "masa", 3920677, "A \"mini F3\" HUD mod, and some overlay renderers",
     ["minihud-fabric-1.15.2-0.19.0-dev.20200209.231225.jar", "minihud-fabric-1.15.1-0.19.0-dev.20191215.003401.jar"], "1.15.2"),
    ("Tweakeroo", 297344, "masa", 3360128, "A client-side mod that adds a selection of miscellaneous tweaks",
     ["tweakeroo-fabric-1.15.2-0.10.0-dev.20200213.155143.jar", "tweakeroo-fabric-1.15.1-0.10.0-dev.20191218.213820.jar"], "1.15.2"),
    ("Item Scroller", 242064, "masa", 2817415,
     "Move items in inventory GUIs by scrolling the mouse wheel or dragging over slots",
     ["itemscroller-fabric-1.15.2-0.10.0-dev.20200204.215510.jar", "itemscroller-fabric-1.15.1-0.10.0-dev.20191217.201745.jar"], "1.15.2"),
    ("Roughly Enough Items (REI)", 310111, "shedaniel", 4412907, "To allow players to view items and recipes.",
     ["[Fabric 1.15.2] v3.4.6", "[Fabric 1.15.2] v3.4.5", "[Fabric 1.15.1] v3.3.15"], "1.15.2"),
    ("Cloth Config API", 319057, "shedaniel", 6230512, "Configuration Library for Minecraft Mods",
     ["[Fabric 1.15] v2.10", "[Fabric 1.15] v2.9", "[Fabric 1.14] v1.8"], "1.15.2"),
]

# The results the query "tinker" returns.
SEARCHED = [
    ("Tinkers Construct", 74072, "mDiyo", 90412350, "Modify all the things, then do it again!",
     ["TConstruct-1.12.2-2.13.0.179.jar", "TConstruct-1.12.2-2.13.0.171.jar", "TConstruct-1.12.2-2.12.0.157.jar",
      "TConstruct-1.12.2-2.12.0.156.jar", "TConstruct-1.12.2-2.12.0.135.jar", "TConstruct-1.12.2-2.12.0.123.jar",
      "TConstruct-1.12.2-2.12.0.120.jar", "TConstruct-1.12.2-2.12.0.115.jar", "TConstruct-1.12.2-2.11.0.106.jar",
      "TConstruct-1.12.2-2.10.1.87.jar"], "1.12.2"),
    ("Tinkers' Tool Leveling", 250957, "bonusboni", 30871002, "Use tools. Get modifiers.",
     ["TinkerToolLeveling-1.12.2-1.1.0.jar", "TinkerToolLeveling-1.12.2-1.0.4.jar"], "1.12.2"),
    ("Tinkers' Complement", 257187, "KnightMiner", 27650418,
     "Addon for Tinkers Construct to bring compatibility and features that don't fit in the base mod",
     ["tinkerscomplement-1.12.2-0.4.3.jar", "tinkerscomplement-1.12.2-0.4.2.jar"], "1.12.2"),
    ("Moar Tinkers", 279624, "jojo135", 912344,
     "Currently adds 63 moar tinkers construct tool material types and a bunch of traits.",
     ["moartinkers-0.6.0.jar", "moartinkers-0.5.5.jar"], "1.12.2"),
    ("Tinker I/O", 245917, "Mrbysco", 2204561,
     "Tinker I/O is a addon which use to extend the series of TConstruct Smeltery tech",
     ["tinkerio-1.12.2-1.4.1.jar", "tinkerio-1.12.2-1.4.0.jar"], "1.12.2"),
    ("Thaumic Tinkerer", 226338, "Pixlepix", 12804477, "Tinkerering with Thaumic Creations!",
     ["ThaumicTinkerer-2.10-543.jar", "ThaumicTinkerer-2.10-542.jar"], "1.7.10"),
    ("Tinker's JEI", 277244, "Rongmario", 4870120, "Adds a JEI Tab to look at material stats from TConstruct",
     ["tinkersjei-1.2.jar", "tinkersjei-1.1.jar"], "1.12.2"),
    ("TinkerStages", 280554, "Darkhax", 6602188,
     "This mod hooks in to the GameStage API, and allows various aspects of Tinkers Construct to be put into custom stages.",
     ["TinkerStages-1.12.2-1.0.13.jar", "TinkerStages-1.12.2-1.0.12.jar"], "1.12.2"),
    ("PlusTiC", 260327, "Landmaster", 14380621, "Adds more materials to Tinkers' Construct",
     ["plustic-7.1.6.1.jar", "plustic-7.1.6.0.jar", "plustic-7.1.5.3.jar"], "1.12.2"),
    ("Tinkers' Skyblock", 271834, "Shadows_of_Fire", 612399, "Utilities for a less grindy start in Skyblock maps, based on TiC",
     ["TinkerSkyblock-1.12.2-1.2.jar", "TinkerSkyblock-1.12.2-1.1.jar", "TinkerSkyblock-1.12.2-1.0.jar"], "1.12.2"),
]


def _file_name(version):
    return version if version.endswith('.jar') else version.replace(' ', '-').replace('/', '-') + '.jar'


def _addon_data(row):
    name, addon_id, author, downloads, summary, versions, game_version = row
    slug = name.lower().replace("'", '').replace(' ', '-')
    files = []
    for k, version in enumerate(versions):
        day = datetime.date(2020, 2, 21) - datetime.timedelta(days=17 * k + addon_id % 7)
        files.append({'id': 2860000 + addon_id % 9000 * 10 - k * 13, 'displayName': version, 'fileName': _file_name(version),
                      'fileDate': f'{day.isoformat()}T{(addon_id + k) % 24:02d}:14:07.583Z', 'fileLength': 180000 + addon_id % 4000 * 211,
                      'downloadUrl': f'https://edge.forgecdn.net/files/{addon_id % 3000}/{k}/{_file_name(version)}',
                      'gameVersion': [game_version]})
    return {'name': name, 'id': addon_id, 'authors': [{'name': author, 'id': addon_id * 3 + 1}],
            'websiteUrl': f'https://www.curseforge.com/minecraft/mc-mods/{slug}', 'summary': summary,
            'downloadCount': downloads, 'files': files,
            'attachments': [{'isDefault': True, 'url': f'https://media.forgecdn.net/avatars/thumbnails/{addon_id % 400}/{addon_id % 977}/64/64/icon.png'}]}


CATALOGUE = {row[1]: _addon_data(row) for row in INSTALLED + SEARCHED}


class Author:
    def __init__(self, data: dict):
        self.data = data
        self.name = data['name']
        self.id = data['id']


class AddonFile:
    def __init__(self, data: dict):
        self.data = data
        self.id = data['id']
        self.name = data['displayName']
        self.file_name = data['fileName']
        self.date = data['fileDate']
        self.size = data['fileLength']
        self.url = data['downloadUrl']
        self.game_version = data['gameVersion']

    def download(self, path: str='', add_file_name: bool=True) -> str:
        if add_file_name:
            path = os.path.join(path, self.file_name)
        DISK[path] = ''
        return path


class Addon:
    def __init__(self, data: dict):
        self.data = data
        self.name = data['name']
        self.id = data['id']
        self.authors = tuple(Author(i) for i in data['authors'])
        self.url = data['websiteUrl']
        self.summary = data['summary']
        self.downloads = int(data['downloadCount'])
        self.icon = None
        for att in data['attachments']:
            if att['isDefault']: self.icon = att['url']

    @classmethod
    def from_id(cls, id: int):
        return cls(CATALOGUE[id])

    def get_files(self) -> Tuple[AddonFile]:
        return tuple(AddonFile(i) for i in self.data['files'])

    @staticmethod
    def search_addon(name: str, entries: int=10) -> Tuple['Addon']:
        return tuple(Addon(CATALOGUE[row[1]]) for row in SEARCHED if name.lower() in row[0].lower())[:entries]


def _installed(addon):
    af = addon.get_files()[min(1, len(addon.get_files()) - 1)]     # one version behind the newest
    return {'name': addon.name, 'id': addon.id, 'url': addon.url, 'version_name': af.name, 'file_name': af.file_name,
            'file_id': af.id, 'icon': addon.icon, 'summary': addon.summary}


MODS = [_installed(Addon.from_id(row[1])) for row in INSTALLED]
RESULTS = Addon.search_addon('tinker')
DISK[f'{MODS_FOLDER}/obsidian.json'] = json.dumps({'mods': MODS})
for _mod in MODS:
    DISK[f'{MODS_FOLDER}/{_mod["file_name"]}'] = ''


def date_parse(text):       # dateutil.parser.parse, for the ISO dates CurseForge sends
    return datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))


class _File:
    def __init__(self, path, mode):
        self.path, self.mode, self.parts = path, mode, []

    def read(self):
        return DISK.get(self.path, '{"mods": []}')

    def write(self, text):
        self.parts.append(text)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if 'w' in self.mode:
            DISK[self.path] = ''.join(self.parts)


def disk_open(path, mode='r'):  # open(), on the files of the mods folder in DISK
    return _File(path, mode)


class os:                   # the mods folder, in DISK
    class path:
        join = staticmethod(lambda *parts: '/'.join(parts))
        isfile = staticmethod(lambda path: path in DISK)
        dirname = staticmethod(lambda path: path.rsplit('/', 1)[0])
    remove = staticmethod(lambda path: DISK.pop(path, None))


class easygui:              # the file dialogs answer with the instance's obsidian.json
    filesavebox = staticmethod(lambda msg='', default='', filetypes=(): f'{MODS_FOLDER}/obsidian.json')
    fileopenbox = staticmethod(lambda msg='', default='', filetypes=(): f'{MODS_FOLDER}/obsidian.json')


class threading:            # a download runs at once, inside the frame that asked for it
    class Thread:
        def __init__(self, target):
            self.target = target

        def start(self):
            self.target()

# ---- original
data = None
folder = None

# Utils

def save_data():
    with disk_open(os.path.join(folder, 'obsidian.json'), 'w') as file:
        json.dump(data, file)

_button_disabled = False
def button_disable_color(condition: bool=True):
    global _button_disabled
    if condition:
        if _button_disabled:
            imgui.pop_style_color(3)
        else:
            imgui.push_style_color(imgui.COLOR_BUTTON, 0.3, 0.3, 0.3)
            imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.3, 0.3, 0.3)
            imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 0.3, 0.3, 0.3)
        _button_disabled = not _button_disabled

def get_versions(addon: Addon, sort: bool=True) -> Tuple[AddonFile]:
    files = addon.get_files()
    if sort:
        files = tuple(reversed(sorted(files, key=lambda af: date_parse(af.date))))
    return files

def download_func(use_done: bool=False, var_name: str='download_state'):
    def decorator(func):
        def wrapper(cls, *args, **kwargs):
            setattr(cls, var_name, DLState.DOWNLOADING)
            func(cls, *args, **kwargs)
            setattr(cls, var_name, DLState.DONE if use_done else DLState.IDLE)
        return wrapper
    return decorator

class DLState(Enum):
    IDLE = 0
    DOWNLOADING = 1
    DONE = 2 # not used sometimes

class MultiButton:
    """
    Wraps an Selectable across multiple widgets

    Usage:
    ```py
    button = MultiButton()
    with button:
        imgui.text('Hello')
        imgui.text('World')
    if button:
        print('Pressed')
    ```
    """
    def __init__(self, id=''):
        self.start_pos = None
        self.value = None
        self.id = id

    def __enter__(self):
        self.start_pos = imgui.get_cursor_pos()
    
    def __exit__(self, *args):
        end_pos = imgui.get_cursor_pos()
        imgui.set_cursor_pos((8, self.start_pos[1]))
        self.value = imgui.selectable(f'##0n{self.id}', width=imgui.get_window_width() - 10, height=end_pos[1] - self.start_pos[1] - 4)
        imgui.set_cursor_pos(end_pos)

    def __bool__(self):
        return self.value[0]

class EasyContext:
    def __init__(self, enter, exit):
        self.enter = enter
        self.exit = exit
    def __enter__(self):
        return self.enter()
    def __exit__(self, *_):
        return self.exit()

def revert_cursor():
    start = None
    def enter():
        nonlocal start
        start = imgui.get_cursor_pos()
        return start
    def _exit():
        imgui.set_cursor_pos(start)
    return EasyContext(enter, _exit)

# Windows

class MainW:
    @classmethod
    def render(cls):
        imgui.begin('Main', flags=imgui.WINDOW_MENU_BAR | imgui.WINDOW_NO_TITLE_BAR)

        if imgui.begin_menu_bar():
            if imgui.begin_menu('Add mod'):
                if imgui.menu_item('Search')[0]:
                    SearchModW.init()
                imgui.end_menu()
            imgui.end_menu_bar()

        for i, mod in enumerate(data['mods']):
            button = MultiButton(i)
            with button:
                imgui.begin_group()
                
                top_y = imgui.get_cursor_pos()[1]
                imgui.text(mod['name'])
                imgui.text_colored(textwrap.shorten(mod['summary'], width=70), 0.82, 0.82, 0.82)
                
                imgui.end_group()

                with revert_cursor():
                    version_name = mod['version_name']
                    imgui.set_cursor_pos((imgui.get_window_width() - len(version_name) * 7 - 8, top_y))
                    imgui.text_colored(version_name, 0.5, 0.5, 0.5)

            if button:
                imgui.set_next_window_focus()
                EditModW.init(i)
        
        imgui.end()

class EditModW:
    current_mod: Optional[dict] = None
    versions: Tuple[AddonFile] = tuple()
    selected: int = 0
    download_state: DLState = DLState.IDLE

    @classmethod
    def init(cls, mod_index: int):
        cls.current_mod = data['mods'][mod_index]

    @classmethod
    def disable(cls):
        cls.current_mod = None
        cls.versions = tuple()
        cls.selected = 0

    @classmethod
    @download_func()
    def get_versions(cls):
        cls.versions = get_versions(Addon.from_id(cls.current_mod['id']))

        cls.selected = 0
        for i, af in enumerate(cls.versions):
            if af.id == cls.current_mod['file_id']:
                cls.selected = i
                break

    @classmethod
    @download_func(use_done=True)
    def download_version(cls):
        af: AddonFile = cls.versions[cls.selected]
        af.download(folder)
        
        old_path = os.path.join(folder, cls.current_mod['file_name'])
        if os.path.isfile(old_path): # just in case
            os.remove(old_path)
        
        cls.current_mod.update({
            'version_name': af.name,
            'file_id': af.id,
            'file_name': af.file_name
        })
        save_data()
    
    @classmethod
    def render(cls):
        if cls.current_mod is None: return

        if imgui.begin('Edit mod', closable=True)[1]:
            imgui.text_colored(cls.current_mod['name'], 1, 1, 1)
            
            imgui.push_text_wrap_pos(imgui.get_window_width())
            imgui.text_colored(cls.current_mod['summary'], 0.82, 0.82, 0.82)
            imgui.pop_text_wrap_pos()

            imgui.separator()

            _, cls.selected = imgui.combo('Select version', cls.selected, [af.name for af in cls.versions])
            
            disabled = cls.download_state == DLState.DOWNLOADING
            
            button_disable_color(disabled)
            if imgui.button('Get versions') and not disabled:
                t = threading.Thread(target=cls.get_versions)
                t.start()
            button_disable_color(disabled)

            imgui.set_cursor_pos((0, imgui.get_window_height() - 32))
            imgui.separator()

            if imgui.button('OK') and cls.versions:
                imgui.open_popup('Update mod?')
            
            if cls.versions and imgui.begin_popup_modal('Update mod?', flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
                if cls.download_state == DLState.DONE:
                    imgui.close_current_popup()
                    cls.download_state = DLState.IDLE
                imgui.begin_group()
                imgui.text('This will replace: ')
                imgui.text('with the version: ')
                imgui.end_group()

                imgui.same_line()

                imgui.begin_group()
                imgui.text_colored(cls.current_mod['version_name'], 1.0, 0.4, 0.4)
                imgui.text_colored(cls.versions[cls.selected].name, 0.4, 1.0, 0.4)
                imgui.end_group()
                
                imgui.separator()
                disable = cls.download_state != DLState.IDLE
                button_disable_color(disable)
                if imgui.button('OK', width=imgui.get_content_region_available_width() / 2 - imgui.STYLE_FRAME_PADDING) and not disable:
                    threading.Thread(target=cls.download_version).start()
                imgui.set_item_default_focus()
                imgui.same_line()
                if imgui.button('Cancel', width=imgui.get_content_region_available_width()) and not disable:
                    imgui.close_current_popup()
                button_disable_color(disable)
                imgui.end_popup()
            imgui.same_line()
            
            if imgui.button('Cancel'):
                cls.disable()

            with revert_cursor() as current_pos:
                imgui.set_cursor_pos((imgui.get_window_width() - 72, current_pos[1] - 23))
                imgui.push_style_color(imgui.COLOR_BUTTON, 0.9, 0.3, 0.3)
                imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, 0.9, 0.4, 0.4)
                imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, 1.0, 0.3, 0.4)
                if imgui.button('Remove', width=50):
                    imgui.open_popup('Remove mod')
                imgui.pop_style_color(3)

            if imgui.begin_popup_modal('Remove mod', flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
                imgui.text('Are you sure (this will also delete the .jar)')
                imgui.separator()
                if imgui.button('OK', width=imgui.get_content_region_available_width() / 2 - 20):
                    path = os.path.join(folder, cls.current_mod['file_name'])
                    if os.path.isfile(path): # just in case
                        os.remove(path)
                    data['mods'].remove(cls.current_mod)
                    cls.current_mod = None

                imgui.set_item_default_focus()
                imgui.same_line()

                if imgui.button('Cancel', width=imgui.get_content_region_available_width()):
                    imgui.close_current_popup()
                imgui.end_popup()
        else:
            cls.disable()
        imgui.end()

class SearchModW:
    download_state: DLState = DLState.IDLE
    
    query: Optional[str] = None
    results: Tuple[Addon] = tuple()

    @classmethod
    def init(cls):
        cls.query = ''

    @classmethod
    def disable(cls):
        cls.query = None
        cls.results = tuple()

    @classmethod
    @download_func()
    def search_mods(cls):
        cls.results = Addon.search_addon(cls.query)

    @classmethod
    def render(cls):
        if cls.query is None: return

        if imgui.begin('Search', closable=True)[1]:
            _, cls.query = imgui.input_text('##0n', cls.query, 256)
            imgui.same_line()

            disabled = cls.download_state == DLState.DOWNLOADING
            button_disable_color(disabled)
            if imgui.button('Search') and not disabled:
                threading.Thread(target=cls.search_mods).start()
            button_disable_color(disabled)
            
            if imgui.begin_child('search_results', border=True) and cls.results:
                for i, result in enumerate(cls.results):
                    button = MultiButton(i)
                    with button:
                        imgui.begin_group()

                        imgui.text(result.name)
                        imgui.text_colored(textwrap.shorten(result.summary, width=70), 0.82, 0.82, 0.82)

                        imgui.end_group()
                    if button:
                        imgui.set_next_window_focus()
                        AddModW.init(result)
            imgui.end_child()
        else:
            cls.disable()
        imgui.end()

class AddModW:
    download_state: DLState = DLState.IDLE

    mod: Optional[Addon] = None
    versions: Tuple[AddonFile] = tuple()
    selected: int = 0

    @classmethod
    def init(cls, mod: Addon):
        cls.mod = mod
    
    @classmethod
    def disable(cls):
        cls.mod = None
        cls.versions = tuple()
        cls.selected = 0

    @classmethod
    @download_func()
    def get_versions(cls):
        cls.versions = get_versions(cls.mod)

    @classmethod
    @download_func(use_done=True)
    def download_version(cls):
        af: AddonFile = cls.versions[cls.selected]
        af.download(folder)
        
        data['mods'].append({
            'name': cls.mod.name,
            'id': cls.mod.id,
            'url': cls.mod.url,
            'version_name': af.name,
            'file_name': af.file_name,
            'file_id': af.id,
            'icon': cls.mod.icon,
            'summary': cls.mod.summary
        })
        save_data()

    @classmethod
    def render(cls):
        if cls.mod is None: return

        if imgui.begin('Add mod', closable=True)[1]:
            imgui.text_colored(cls.mod.name, 1, 1, 1)
            imgui.push_text_wrap_pos(imgui.get_window_width())
            imgui.text_colored(cls.mod.summary, 0.82, 0.82, 0.82)
            imgui.pop_text_wrap_pos()
            imgui.separator()

            _, cls.selected = imgui.combo('Select version', cls.selected, [af.name for af in cls.versions])
            disabled = cls.download_state == DLState.DOWNLOADING
            button_disable_color(disabled)
            if imgui.button('Get versions') and not disabled:
                threading.Thread(target=cls.get_versions).start()
            button_disable_color(disabled)

            imgui.set_cursor_pos((0, imgui.get_window_height() - 32))
            imgui.separator()

            if imgui.button('Add'):
                imgui.open_popup('Downloading mod')
                threading.Thread(target=cls.download_version).start()
                
            if cls.versions and imgui.begin_popup_modal('Downloading mod', flags=imgui.WINDOW_ALWAYS_AUTO_RESIZE)[0]:
                if cls.download_state == DLState.DONE:
                    imgui.close_current_popup()
                    cls.download_state = DLState.IDLE
                imgui.text('Downloading... (progress bar soon)')
                imgui.end_popup()

            imgui.same_line()  
            if imgui.button('Cancel'):
                cls.disable()
        else:
            cls.disable()
        imgui.end()


def loop_body():                    # was: while helper.loop(): with helper:
    global data, folder
    if imgui.begin_main_menu_bar():
        if imgui.menu_item('New')[0]:
            data_path = easygui.filesavebox(msg='Create obsidian.json', default='obsidian.json', filetypes=['*.json'])
            if data_path:
                data = {'mods':[]}
                with disk_open(data_path, 'w') as file:
                    json.dump(data, file)
                folder = os.path.dirname(data_path)
        if imgui.menu_item('Open')[0]:
            data_path = easygui.fileopenbox(msg='Open obsidian.json', default='*.json', filetypes=['*.json'])
            if data_path:
                with disk_open(data_path, 'r') as file:
                    data = json.load(file)
                folder = os.path.dirname(data_path)
        imgui.end_main_menu_bar()

    if data is not None:
        MainW.render()
        EditModW.render()
        SearchModW.render()
        AddModW.render()


# ---- bridge
# Where the four windows sit on the 800 x 600 display, under the main menu bar: name -> (x, y, width, height).
PLACES = {
    'Main': (6, 26, 388, 280),
    'Edit mod': (402, 26, 392, 280),
    'Search': (6, 314, 388, 280),
    'Add mod': (402, 314, 392, 280),
}
POPUPS = {'update': ('Edit mod', 'Update mod?'), 'remove': ('Edit mod', 'Remove mod'),
          'downloading': ('Add mod', 'Downloading mod')}


def _clamp(value, count):
    return max(0, min(int(value), count - 1))


def _popups(shown):
    # A popup's id belongs to the window that opens it: open or close it inside that window, as its buttons do.
    want = POPUPS.get(STATE["popup"])
    for window, name in dict.fromkeys(POPUPS.values()):
        if window not in shown:
            continue
        x, y, w, h = PLACES[window]
        imgui.set_next_window_position(x, y, imgui.ALWAYS)
        imgui.set_next_window_size(w, h, imgui.ALWAYS)
        imgui.begin(window, closable=True)
        if (window, name) == want and not imgui.is_popup_open(name):
            imgui.open_popup(name)
        elif (window, name) != want and imgui.is_popup_open(name):
            if imgui.begin_popup_modal(name)[0]:
                imgui.close_current_popup()
                imgui.end_popup()
        imgui.end()


def draw():
    global data, folder
    data = {'mods': MODS[:max(0, int(STATE["mods"]))]} if STATE["file_open"] else None
    folder = MODS_FOLDER
    mods = data['mods'] if data else []
    busy = DLState.DOWNLOADING if STATE["busy"] else DLState.IDLE

    if mods and STATE["edit_mod"] >= 0:
        EditModW.init(_clamp(STATE["edit_mod"], len(mods)))
        EditModW.versions = get_versions(Addon.from_id(EditModW.current_mod['id'])) if STATE["versions"] else tuple()
        EditModW.selected = _clamp(STATE["edit_version"], max(1, len(EditModW.versions)))
    else:
        EditModW.disable()
    EditModW.download_state = busy

    SearchModW.query = str(STATE["search_query"]) if STATE["search_open"] else None
    SearchModW.results = RESULTS[:max(0, int(STATE["results"]))] if STATE["search_open"] else tuple()
    SearchModW.download_state = busy

    if STATE["add_mod"] >= 0:
        AddModW.init(RESULTS[_clamp(STATE["add_mod"], len(RESULTS))])
        AddModW.versions = get_versions(AddModW.mod) if STATE["versions"] else tuple()
        AddModW.selected = _clamp(STATE["add_version"], max(1, len(AddModW.versions)))
    else:
        AddModW.disable()
    AddModW.download_state = busy

    for name, (x, y, w, h) in PLACES.items():
        imgui.set_window_position_labeled(name, x, y, imgui.ALWAYS)
        imgui.set_window_size_named(name, w, h, imgui.ALWAYS)
    shown = {'Edit mod'} if EditModW.current_mod is not None else set()
    shown |= {'Add mod'} if AddModW.mod is not None else set()
    if data is not None:
        _popups(shown)
    if data is not None and STATE["popup"] not in POPUPS:
        # Focus as after a click on a mod in Main: "Edit mod" in front. Focusing would close an open pop up.
        shown |= {'Main'} | ({'Search'} if SearchModW.query is not None else set())
        for name in ('Main', 'Search', 'Add mod', 'Edit mod'):
            if name in shown:
                imgui.set_window_focus_labeled(name)

    edit, edit_selected, add, add_selected = EditModW.current_mod, EditModW.selected, AddModW.mod, AddModW.selected
    loop_body()                                         # the original

    if EditModW.current_mod is not edit:
        STATE["edit_mod"] = mods.index(EditModW.current_mod) if EditModW.current_mod in mods else -1
    if EditModW.selected != edit_selected:
        STATE["edit_version"] = EditModW.selected
    if AddModW.mod is not add:
        STATE["add_mod"] = RESULTS.index(AddModW.mod) if AddModW.mod in RESULTS else -1
    if AddModW.selected != add_selected:
        STATE["add_version"] = AddModW.selected
    STATE["search_open"] = SearchModW.query is not None
    if SearchModW.query is not None:
        STATE["search_query"] = SearchModW.query
