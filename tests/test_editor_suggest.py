"""Suggestion, snippet and import flows of the native editor (no window)."""
from meltygui.core.runtime.toggles import Toggles, Snippet
from meltygui.editor.rows import Numbers
from meltygui.editor import edit, marks, suggest
from meltygui.editor.editor import Editor
from meltygui.editor.syntax import tools


def session(text, caret=None):
    tools()
    ed = Editor(text)
    ed.sync()
    ed.doc.select(len(text) if caret is None else caret)
    return ed


def type_in(ed, text, **options):
    for char in text:
        ed.step = None
        edit.insert(ed.doc, char)
        ed.step = None
        ed.sync()
        ed.suggest.refresh(ed, True, **options)


def test_scope_names_rank_and_accept_replaces_the_whole_word():
    ed = session('def run(counter, other):\n    return \n', caret=len('def run(counter, other):\n    return '))
    type_in(ed, 'cou')
    assert ed.suggest.rows[0] == ('counter', 'param') or ed.suggest.rows[0][0] == 'counter'
    assert ed.suggest.accept(ed) == 'counter'
    assert ed.doc.line(1) == '    return counter' and not ed.suggest.open
    ed.doc.select(ed.doc.caret - 4)
    ed.suggest.refresh(ed, False, explicit=True)
    assert ed.suggest.open and ed.suggest.prefix == 'cou'
    ed.suggest.index = [name for name, _ in ed.suggest.rows].index('counter')
    ed.suggest.accept(ed)
    assert ed.doc.line(1) == '    return counter', 'the tail of the old word is replaced, not doubled'


def test_suggestions_stay_closed_in_comments_and_on_complete_symbols():
    ed = session('value = 1\n# val')
    ed.suggest.refresh(ed, True)
    assert not ed.suggest.open
    ed = session('value = 1\nvalue')
    ed.suggest.refresh(ed, True)
    assert not ed.suggest.open
    ed.suggest.refresh(ed, False, explicit=True)
    assert ('value', 'name') in ed.suggest.rows or any(name == 'value' for name, _ in ed.suggest.rows)


def test_helpers_read_a_window_of_a_long_text_and_answer_in_text_offsets(monkeypatch):
    """Far into a long text the caret helpers are given a window (`Document.near`):
    anchors, the armed snippet and the signature must still be offsets of the text."""
    monkeypatch.setattr(Toggles.TextEditor, 'AC_SNIPPETS', {'#[': Snippet('tint', '# [tint=($0)]')})
    head = ''.join(f'filler_{n} = {n}\n' for n in range(2000))
    ed = session(head + 'def run(counter, other):\n    return \n')
    ed.doc.select(ed.doc.size - 1)
    assert ed.doc.near(ed.doc.caret)[1] > 10000
    type_in(ed, 'cou')
    assert ed.suggest.anchor == ed.doc.caret - 3 and ed.suggest.prefix == 'cou' and ed.suggest.rows[0][0] == 'counter'
    assert ed.suggest.accept(ed) == 'counter' and ed.doc.line(2001) == '    return counter'
    type_in(ed, ' #[')
    assert ed.suggest.rows == [('tint', 'snip')] and ed.suggest.bag.site == (ed.doc.caret - 2, '#[')
    type_in(ed, 't')
    assert ed.suggest.rows == [('tint', 'snip')] and ed.suggest.prefix == 't', 'the armed trigger holds while its filter is typed'
    ed.suggest.accept(ed)
    assert ed.doc.line(2001) == '    return counter # [tint=()]'


def test_candidates_are_the_names_the_caret_sees():
    text = ('import os\nLIMIT = 3\n\nclass Shape:\n    sides = 4\n\n    def area(self, scale):\n        width = 2\n'
            '        \n        later = 1\n\ndef other(unseen):\n    hidden = 1\n')
    ed = session(text)
    names = dict(ed.names(8))
    assert names['self'] == names['scale'] == 'param' and names['width'] == 'local' and names['os'] == 'module'
    assert names['LIMIT'] == 'var' and names['Shape'] == 'class' and names['other'] == 'function'
    assert not {'sides', 'area', 'unseen', 'hidden'} & set(names), 'class attributes and other scopes are out of sight'
    assert names['later'] == 'name', 'a name bound further down is only a word seen nearby'
    assert dict(ed.names(4))['sides'] == 'var' and 'area' in dict(ed.names(5)), 'a class body sees its own names'
    assert [name for name, _ in ed.names(8, 'SC')] == ['scale'] and ed.names(8, 'zzz') == []
    # A statement being typed below a body, indented into it, is in that body.
    assert dict(ed.names(13, ''))['LIMIT'] == 'var' and 'hidden' not in dict(ed.names(13))
    ed.doc.replace(ed.doc.size, ed.doc.size, '    ')
    ed.sync()
    assert dict(ed.names(13))['hidden'] == 'local' and dict(ed.names(13))['unseen'] == 'param'
    # Names typed since the last reading are read once typing rests.
    ed.doc.replace(0, 0, 'fresh = 1\n')
    ed.sync()
    assert 'fresh' not in dict(ed.names(14)) and dict(ed.names(14))['hidden'] == 'local', 'lines are mapped to the reading'
    ed.source.settle()
    assert ed.land() and dict(ed.names(14))['fresh'] == 'var'


def test_a_custom_source_supplies_the_rows():
    ed = session('x = ')
    type_in(ed, 'al', source=lambda text, anchor, prefix, dot: [('alpha', 'var'), ('beta', 'var'), ('alto', 'var')])
    assert [name for name, _ in ed.suggest.rows] == ['alpha', 'alto']
    ed.suggest.step(1)
    ed.suggest.accept(ed)
    assert ed.doc.text == 'x = alto'


def test_members_of_a_loaded_imported_module():
    ed = session('import os.path as paths\nfrom os import path\nx = ')
    type_in(ed, 'paths.jo')
    assert ed.suggest.rows[0][0] == 'join'
    rows, receiver, owner = suggest.loaded_members(session('from os import path\npath.'), 25)
    import os
    assert rows and receiver == 'path' and owner is os.path
    assert suggest.loaded_members(session('import nothing_loaded\nnothing_loaded.'), 37) == ([], '', None)
    assert suggest.loaded_members(session('def f():\n    import os\n    os.'), 30)[0], 'an import inside the function'


def shown(ed, name):
    """(tint, suffix) the suggestion list shows for the row called `name`."""
    menu = ed.suggest
    return menu.extra([row[0] for row in menu.rows].index(name))


def test_a_row_shows_the_parameters_of_what_it_names_and_the_tint_its_definition_states(monkeypatch):
    text = 'import os\n\ndef area(self, side, scale=1):\n    return side\n\nclass Shape:\n    pass\n\nvalue = 3\n'
    ed = session(text)
    ed.put('tints', marks.tints([(2, 0, 0, .9, .2, .1), (5, 0, 0, .1, .5, .9)]))
    read = []
    parameters = ed.source.parameters
    monkeypatch.setattr(ed.source, 'parameters', lambda line: read.append(line) or parameters(line))
    type_in(ed, 'are')
    assert shown(ed, 'area') == ((.9, .2, .1), '(side, scale)'), 'the source\'s facts and the tint mark on its line, without self'
    assert shown(ed, 'area') and read == [2], 'read once for a list'
    type_in(ed, '\nSha')
    assert shown(ed, 'Shape') == ((.1, .5, .9), ''), 'a class has its tint and no parameter list'
    type_in(ed, '\nval')
    assert shown(ed, 'value') == (None, '')
    type_in(ed, '\nisinst')
    assert shown(ed, 'isinstance')[1].startswith('('), 'a builtin, from the loaded object'
    type_in(ed, '\nos.getc')
    assert ed.suggest.wide() >= suggest.HINT and not ed.suggest.notes, 'the width leaves room for parameter lists without reading one'
    assert shown(ed, 'getcwd') == (None, '()') and ed.suggest.scope[2] is os_module(), 'a member of a loaded module'
    type_in(ed, '\nos.pat')
    assert shown(ed, 'path') == (None, ''), 'what is not tagged as a method is never read off the object'
    assert suggest.cut(['a'] * 40).endswith('...)') and len(suggest.cut(['a'] * 40)) == suggest.HINT


def os_module():
    import os
    return os


def test_the_tints_of_a_receivers_members_come_from_the_rosters_tables(tmp_path):
    from meltygui.model.roster_model import Roster
    (tmp_path / 'settings.py').write_text('class Options:\n    class Editor:  # [tint=(0.9, 0.5, 0.1)]\n        size = 3\n\n'
                                          '    class Menu:\n        pass\n\n    depth = 2  # [tint=(0.2, 0.9, 0.2)]\n')
    (tmp_path / 'app.py').write_text('from settings import Options\nOptions.\n')
    roster = Roster(str(tmp_path), paths=[str(tmp_path / 'settings.py'), str(tmp_path / 'app.py')], roots=[str(tmp_path)])
    try:
        roster.settle()
        assert suggest.tinted(roster, str(tmp_path / 'app.py'), 'Options') == {'Editor': (.9, .5, .1), 'depth': (.2, .9, .2)}
        assert suggest.tinted(roster, str(tmp_path / 'app.py'), 'Options.Editor') == {}
        assert suggest.tinted(roster, str(tmp_path / 'app.py'), 'nowhere') == {}
    finally:
        roster.close()


def test_snippet_rows_insert_their_template_with_the_caret_at_the_stop(monkeypatch):
    monkeypatch.setattr(Toggles.TextEditor, 'AC_SNIPPETS', {'#[': Snippet('tint', '# [tint=($0)]')})
    ed = session('')
    type_in(ed, '#[')
    assert ed.suggest.rows == [('tint', 'snip')]
    ed.suggest.accept(ed)
    assert ed.doc.text == '# [tint=()]' and ed.doc.caret == len('# [tint=(')


def test_an_import_shortcut_row_completes_the_name_and_adds_its_import():
    ed = session('import os\n\nvalue = ')
    type_in(ed, 'dict_conver')
    names = dict(ed.suggest.rows)
    assert names.get('dict_conversion') == 'auto_import'
    ed.suggest.index = [name for name, _ in ed.suggest.rows].index('dict_conversion')
    ed.suggest.accept(ed)
    lines = ed.doc.text.split('\n')
    assert 'from meltygui.core.conversion import dict_conversion' in lines
    assert lines[-1] == 'value = dict_conversion' and ed.doc.caret == len(ed.doc.text)
    from meltygui.state.core_undo import UndoManager
    UndoManager.undo()
    assert ed.doc.text == 'import os\n\nvalue = dict_conver', 'the name and its import are one step'


def test_import_fix_inserts_after_the_import_block_and_keeps_the_caret():
    ed = session('import os\n\nx = np.zeros(3)\n', caret=15)
    assert suggest.fix_import(ed, 'import numpy as np')
    assert ed.doc.text == 'import os\nimport numpy as np\n\nx = np.zeros(3)\n'
    assert ed.doc.text[ed.doc.caret:ed.doc.caret + 2] == 'np'
    assert not suggest.fix_import(ed, 'import numpy as np')
    assert ed.sync() and ed.rows.count == 5


def test_marks_from_parameters():
    numbers = Numbers()
    found = marks.problems([(3, 'a'), (3, 'b'), (1, 'c')], {3: ('import x',)}, numbers)
    assert [(line, mark.shape) for line, mark in found.on(0, 9)] == [
        (0, 'under'), (0, 'chip'), (0, 'error'), (2, 'under'), (2, 'chip'), (2, 'error')]
    assert found.on(2)[2][1].data == ('a; b', ['import x']) and found.on(0)[2][1].data == ('c', [])
    assert [line for line, _ in marks.problems(SyntaxError('bad', ('x', 3, 1, 'x')), None, numbers).on(0, 9)] == [2, 2, 2]

    class Store:
        __live_values__ = {('line:2#total',): 3, ('line:2#mean',): 1.5, ('other',): 1, ('line:9#big',): object()}
    found = marks.values(Store, numbers)
    assert [(mark.data.name, mark.data.text) for _, mark in found.on(1)] == [('total', '3'), ('mean', '1.5')]
    assert found.on(8)[0][1].data.text is None
    assert marks.values(Store, Numbers(2)).on(0)[0][1].data.name == 'total' and marks.values(None, numbers) is None
    assert marks.breaks([3, 1, 3]).on(0, 9) == [(1, marks.Mark('dot')), (3, marks.Mark('dot'))]
    assert [mark.shape for _, mark in marks.pause(3, numbers).on(2)] == ['band', 'arrow'] and marks.pause(None, numbers) is None
    diff = Numbers(table=[10, 11, None, 12, 40])
    assert [diff.number(line) for line in range(6)] == [10, 11, None, 12, 40, None] and diff.line(12) == 3 and diff.line(13) is None
    assert Numbers(120).number(0) == 120 and Numbers(120).line(125) == 5 and Numbers(120).line(7) is None
    assert Numbers(120).digits(900) == 4 and diff.digits(3) == 5
    found = marks.tints([(1, 0, 0, 1, 0, 0), (1, 4, 1, 1, 0, 0)], version=4)
    assert found.version == 4 and found.on(0, 9) == [(1, marks.Mark('tint', 0, None, (1, 0, 0))),
                                                     (1, marks.Mark('wash', 4, 5, (1, 0, 0)))]


def test_a_menu_keeps_its_selection_among_the_rows_shown():
    menu = suggest.Menu()
    menu.set([(f'row {n}', 'tag') for n in range(25)])
    assert menu.open and (menu.index, menu.first) == (0, 0) and menu.extra(3) == (None, '')
    menu.step(-1)
    assert (menu.index, menu.first) == (24, 15), 'around the end, and into view'
    menu.step(1)
    assert (menu.index, menu.first) == (0, 0)
    menu.page(1)
    menu.page(1)
    assert (menu.index, menu.first) == (20, 11)
    menu.page(5)
    assert (menu.index, menu.first) == (24, 15)
    menu.scroll(-4)
    assert (menu.index, menu.first) == (24, 11), 'the wheel moves the rows, not the selection'
    menu.point(2)
    assert menu.index == 13
    menu.scroll(-99)
    menu.point(40)
    assert (menu.index, menu.first) == (24, 0)
    menu.set(menu.rows[:5])
    assert (menu.index, menu.first) == (4, 0) and menu.picked is None
