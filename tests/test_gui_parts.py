"""Parts (core/rendering/gui_parts.py): a view says what its drawing shows with `part`, another asks
`where` a value is drawn and what is `pointed` at. No GL: each test declares public `@gui` views
under a headless window, feeds it pointer samples (`Stage.step`) and reads what the bodies recorded."""
import pytest

from meltygui import part, pointed, shown, where
from meltygui.core.rendering.gui_prototype import _window, gui
from meltygui.core.rendering.gui_window_prototype import _GuiWindow


class Stage:
    """A headless window, the pointer it is fed and the runs of its views: `runs` counts them by name."""

    def __init__(self):
        self.window = _GuiWindow(graphics=False)
        self.cache = self.window.cache
        self.position = (900.0, 900.0)
        self.down = (False,) * 5
        self.runs = {}
        self.root = None

    def ran(self, name):
        self.runs[name] = self.runs.get(name, 0) + 1

    def step(self, position=None, down=None):
        """One frame with the pointer at `position` and the buttons `down` held. Returns the runs it took, by view name."""
        if position is not None:
            self.position = position
        if down is not None:
            self.down = tuple(down) + (False,) * (5 - len(down))
        self.runs = {}
        cache = self.cache
        token = _window.set(self.window)
        try:
            cache.imgui_input.process(self)
            cache.flush()
            with cache.frame():
                self.root()
            cache.flush()
        finally:
            _window.reset(token)
        return dict(self.runs)

    def settle(self, position=None, down=None):
        """Frames until one runs nothing. Returns the runs they took together."""
        total = {}
        for _ in range(8):
            runs = self.step(position, down)
            if not runs:
                return total
            for name, count in runs.items():
                total[name] = total.get(name, 0) + count
        raise AssertionError(f'views keep running: {runs}')

    # What `ImGuiInput.process` reads of ImGui's IO.
    mouse_pos = property(lambda self: self.position)
    mouse_down = property(lambda self: self.down)
    mouse_wheel = mouse_wheel_horizontal = 0.0
    keys_down = ()
    key_ctrl = key_shift = key_alt = key_super = False


@pytest.fixture
def stage():
    stage = Stage()
    yield stage
    stage.window.close()


def rects(spots):
    return [(spot.x, spot.y, spot.width, spot.height) for spot in spots]


def test_an_app_without_parts_holds_no_table(stage):
    @gui
    def plain(input_value: object):
        stage.ran('plain')

    stage.root = lambda: plain(None, left=0.0, top=0.0, width=100.0, height=100.0)
    stage.settle()
    assert stage.cache.parts is None
    assert 0 not in stage.cache.regions


def test_where_answers_in_the_asking_views_coordinates_and_follows_the_part(stage):
    star = {'name': 'Vega'}
    at = [10.0]
    answers = []

    @gui
    def chart(input_value: list):
        stage.ran('chart')
        for item in input_value:
            part(item, at[0], 20.0, 6.0, 8.0)

    @gui
    def reader(input_value: object):
        stage.ran('reader')
        answers.append(rects(where(star)))

    stars = [star]

    def root():
        chart(stars, left=100.0, top=50.0, width=200.0, height=200.0)
        reader(None, left=400.0, top=10.0, width=100.0, height=100.0)

    stage.root = root
    stage.settle()
    # The chart's corner is 300 left of the reader's and 40 below it.
    assert answers[-1] == [(-290.0, 60.0, 6.0, 8.0)]
    assert stage.settle() == {}                     # idle: nothing runs

    at[0] = 30.0
    stage.cache.invalidate(stars)
    runs = stage.settle()
    assert runs == {'chart': 1, 'reader': 1}
    assert answers[-1] == [(-270.0, 60.0, 6.0, 8.0)]

    # The chart ran again and drew the same: the reader has nothing new to draw.
    stage.cache.invalidate(stars)
    assert stage.settle() == {'chart': 1}


def test_a_view_call_is_a_part_and_a_view_narrows_the_answer(stage):
    vega, deneb = {'name': 'Vega'}, {'name': 'Deneb'}
    answers = {}

    @gui
    def row(input_value: dict):
        stage.ran('row')

    @gui
    def roster(input_value: list):
        for at, item in enumerate(input_value):
            row(item, key=item['name'], left=0.0, top=at * 30.0, width=120.0, height=30.0)

    @gui
    def chart(input_value: list):
        part(input_value[0], 5.0, 5.0, 4.0, 4.0)

    @gui
    def reader(input_value: object):
        answers['all'] = rects(where(vega))
        answers['roster'] = rects(where(vega, roster))
        answers['chart'] = rects(where(vega, chart))
        answers['deneb'] = rects(where(deneb))

    stars = [vega, deneb]

    def root():
        chart(stars, left=0.0, top=0.0, width=100.0, height=100.0)
        roster(stars, left=100.0, top=0.0, width=120.0, height=100.0)
        reader(None, left=0.0, top=200.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert answers['chart'] == [(5.0, -195.0, 4.0, 4.0)]
    assert answers['roster'] == [(100.0, -200.0, 120.0, 30.0)]
    assert answers['all'] == answers['chart'] + answers['roster']
    assert answers['deneb'] == [(100.0, -170.0, 120.0, 30.0)]


def test_numbers_and_tuples_name_by_value(stage):
    answers = {}

    @gui
    def grid(input_value: object):
        for row in range(2):
            for column in range(2):
                part((row, column), column * 10.0, row * 10.0, 10.0, 10.0)
        part(1, 50.0, 0.0, 5.0, 5.0)
        part(True, 60.0, 0.0, 5.0, 5.0)

    @gui
    def reader(input_value: object):
        answers['cell'] = rects(where((1, 0)))
        answers['one'] = rects(where(1))
        answers['true'] = rects(where(True))
        answers['missing'] = rects(where((2, 2)))

    def root():
        grid(None, left=0.0, top=0.0, width=100.0, height=100.0)
        reader(None, left=0.0, top=0.0, width=100.0, height=100.0)

    stage.root = root
    stage.settle()
    assert answers == {'cell': [(0.0, 10.0, 10.0, 10.0)], 'one': [(50.0, 0.0, 5.0, 5.0)],
                       'true': [(60.0, 0.0, 5.0, 5.0)], 'missing': []}


def test_pointed_is_the_innermost_part_and_runs_its_reader_on_a_change(stage):
    vega, deneb = {'name': 'Vega'}, {'name': 'Deneb'}
    stars = [vega, deneb]
    seen = []

    @gui(listen=())             # it only paints: without this a view runs for the pointer's moves over it
    def chart(input_value: list):
        stage.ran('chart')
        part(input_value[0], 10.0, 10.0, 20.0, 20.0)
        part(input_value[1], 20.0, 20.0, 20.0, 20.0)       # drawn later: on top where they overlap

    @gui
    def field(input_value: float):
        pass

    @gui
    def row(input_value: dict):
        field(1.5, left=0.0, top=0.0, width=60.0, height=30.0)

    inside = []

    @gui
    def reader(input_value: object):
        stage.ran('reader')
        spot = pointed()
        seen.append(None if spot is None else (spot.value, spot.x, spot.y, spot.width, spot.height))
        inside.append([found and found.value for found in (pointed(chart), pointed(row))])

    def root():
        chart(stars, left=0.0, top=0.0, width=100.0, height=100.0)
        row(deneb, left=100.0, top=0.0, width=120.0, height=30.0)
        reader(None, left=0.0, top=100.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert seen[-1] is None
    stage.settle((15.0, 15.0))
    assert seen[-1] == (vega, 10.0, -90.0, 20.0, 20.0)
    assert stage.settle((16.0, 16.0)) == {}                 # within the same part: nobody runs
    assert inside[-1] == [vega, None]                       # narrowed to a view: the topmost one in it
    stage.settle((25.0, 25.0))
    assert seen[-1][0] is deneb                             # the overlap is the later part's
    stage.settle((90.0, 90.0))
    assert seen[-1] == (stars, 0.0, -100.0, 100.0, 100.0)   # no part there: the chart, given the list
    stage.settle((130.0, 10.0))
    assert seen[-1] == (deneb, 100.0, -100.0, 120.0, 30.0)  # the field shows a number: its row is the part
    assert inside[-1] == [None, deneb]
    stage.settle((900.0, 900.0))
    assert seen[-1] is None
    assert 'chart' not in stage.runs


def test_a_spot_says_whether_the_pointer_is_on_it_once_the_reader_reads_that(stage):
    vega, deneb = {'name': 'Vega', 'group': 'Lyra'}, {'name': 'Deneb', 'group': 'Cygnus'}
    stars = [vega, deneb]
    lit = []
    follow = [False]

    @gui(listen=())
    def chart(input_value: list):
        for at, item in enumerate(input_value):
            part(item, at * 40.0, 0.0, 20.0, 20.0)

    @gui(listen=())
    def field(input_value: float):
        pass

    @gui(listen=())
    def row(input_value: dict):
        field(1.5, left=0.0, top=0.0, width=60.0, height=30.0)

    @gui(listen=())
    def heading(input_value: str):
        pass

    @gui(listen=())
    def roster(input_value: list):
        heading('Lyra', key='Lyra', left=0.0, top=0.0, width=120.0, height=20.0)
        for at, item in enumerate(input_value):
            row(item, key=item['name'], left=0.0, top=20.0 + at * 30.0, width=120.0, height=30.0)

    @gui(listen=())
    def reader(input_value: list, follow=False):
        stage.ran('reader')
        names = []
        for item in input_value:
            spots = where(item) + where(item['group'], roster)
            if follow and any(spot.pointed for spot in spots):
                names.append(item['name'])
        lit.append(names)

    def root():
        chart(stars, left=0.0, top=0.0, width=100.0, height=100.0)
        roster(stars, left=100.0, top=0.0, width=120.0, height=100.0)
        reader(stars, follow=follow[0], left=0.0, top=100.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    # A reader that never reads `pointed` is not run for the pointer.
    assert stage.settle((45.0, 5.0)) == {}
    follow[0] = True
    stage.settle()
    assert lit[-1] == ['Deneb']                             # found on the first run that reads it
    stage.settle((5.0, 5.0))
    assert lit[-1] == ['Vega']
    assert stage.settle((6.0, 6.0)) == {}                   # the same part: nobody runs
    stage.settle((130.0, 35.0))
    assert lit[-1] == ['Vega']                              # over the field in Vega's row: the row is pointed at
    stage.settle((130.0, 65.0))
    assert lit[-1] == ['Deneb']
    stage.settle((130.0, 5.0))
    assert lit[-1] == ['Vega']                              # the heading given 'Lyra', by its text
    stage.settle((900.0, 900.0))
    assert lit[-1] == []


def test_reveal_scrolls_a_hidden_place_into_sight_and_the_reader_sees_it_there(stage):
    stars = [{'name': f'star {at}'} for at in range(10)]
    last = stars[-1]
    seen = []
    turn = [False]

    @gui(listen=())
    def row(input_value: dict):
        pass

    @gui(scroll=True, listen=())
    def roster(input_value: list):
        for at, item in enumerate(input_value):
            row(item, key=item['name'], left=0.0, top=at * 30.0, width=120.0, height=30.0)

    @gui(listen=())
    def reader(input_value: object, turn=False):
        stage.ran('reader')
        spot, = where(last, roster)
        seen.append((spot.y, spot.visible))
        if turn:
            spot.reveal()

    def root():
        roster(stars, left=0.0, top=0.0, width=120.0, height=100.0)
        reader(None, turn=turn[0], left=200.0, top=0.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert seen[-1] == (270.0, False)                       # below the 100 the roster shows
    turn[0] = True
    stage.settle()
    y, visible = seen[-1]
    assert visible and 0.0 <= y and y + 30.0 <= 100.0       # scrolled by the least that shows it all
    scroller = next(node for node, record in stage.cache.records.items() if record[2].__name__ == 'roster')
    assert stage.cache.graph.state(scroller).scroll_offset[1] == 200.0     # 300 of rows, 100 shown
    assert stage.settle() == {}                             # in sight: revealing again moves nothing


def test_a_block_is_measured_from_what_it_adds_to_the_draw_list(stage):
    """`with part(value):` reads the vertices the block added. The binding's draw list in a
    headless frame stands in for a view's capture: the layout of a vertex is what is checked."""
    import meltygui_imgui as imgui
    star = {'name': 'Vega'}
    answers = []

    @gui(listen=())
    def chart(input_value: dict):
        draw = imgui.get_window_draw_list()
        draw.add_rect_filled(0.0, 0.0, 500.0, 400.0, (0.0, 0.0, 0.0, 1.0))      # before the block: not the part
        with part(input_value):
            draw.add_rect_filled(40.0, 60.0, 70.0, 80.0, (1.0, 1.0, 1.0, 1.0))
            draw.add_rect_filled(50.0, 50.0, 60.0, 90.0, (1.0, 1.0, 1.0, 1.0))
        with part('nothing'):
            pass
        draw.add_rect_filled(0.0, 0.0, 5.0, 5.0, (1.0, 1.0, 1.0, 1.0))          # after it: not the part

    @gui(listen=())
    def reader(input_value: object):
        answers.append((rects(where(star, chart)), where('nothing')))

    def root():
        chart(star, left=0.0, top=0.0, width=500.0, height=400.0)
        reader(None, left=0.0, top=0.0, width=50.0, height=50.0)

    stage.root = root
    imgui.new_frame()
    imgui.begin('draw list', flags=imgui.WINDOW_NO_SAVED_SETTINGS)      # nothing of it goes to imgui.ini
    try:
        stage.step()
    finally:
        imgui.end()
        imgui.end_frame()
    # The box around both shapes of the block. (Not also the chart given the star: it marked where the star is.)
    assert answers[-1] == ([(40.0, 50.0, 30.0, 40.0)], [])


def test_a_view_declared_through_is_drawn_over_the_others_and_takes_no_pointer_from_them(stage):
    star = {'name': 'Vega'}
    stars = [star]
    presses, lit, what = [], [], []

    @gui
    def chart(input_value: list, event=None):
        if event.left_mouse_down():
            presses.append((event.x, event.y))
        part(input_value[0], 10.0, 10.0, 20.0, 20.0)

    @gui(through=True)
    def over(input_value: dict):
        stage.ran('over')
        lit.append(any(spot.pointed for spot in where(input_value, chart)))
        spot = pointed()
        what.append(spot and spot.value)

    def root():
        chart(stars, left=0.0, top=0.0, width=100.0, height=100.0)
        over(star, left=0.0, top=0.0, width=100.0, height=100.0)

    stage.root = root
    stage.settle()
    stage.settle((15.0, 15.0))
    assert lit[-1] and what[-1] is star             # the part under it: the view over it is looked through
    assert stage.settle((16.0, 16.0)) == {}         # the pointer's moves over it run it for nothing
    stage.settle((16.0, 16.0), down=(True,))
    assert presses == [(16.0, 16.0)]                # the press went through to the chart
    stage.settle((80.0, 80.0), down=(True,))
    assert lit[-1]                                  # held: it stays on the part the press was on
    stage.settle((80.0, 80.0), down=())
    assert not lit[-1] and what[-1] is stars        # released: where it is now, the chart given the list


def test_a_nested_part_is_found_from_a_floating_window_and_from_its_own_caller(stage):
    star = {'name': 'Vega'}
    answers = {}

    @gui(listen=())
    def dot(input_value: dict):
        part(input_value, 2.0, 3.0, 4.0, 5.0)

    @gui(listen=())
    def group(input_value: dict):
        dot(input_value, left=10.0, top=20.0, width=30.0, height=30.0)

    @gui(listen=())
    def card(input_value: dict):
        answers['card'] = rects(where(input_value, dot))

    @gui(listen=())
    def host(input_value: dict):
        group(input_value, left=100.0, top=50.0, width=60.0, height=60.0)
        card(input_value, melty_window=True, initial={'left': 300.0, 'top': 200.0, 'width': 80.0, 'height': 40.0})
        answers['host'] = rects(where(input_value, dot))       # after the views it called: this run's places

    stage.root = lambda: host(star, left=5.0, top=7.0, width=500.0, height=400.0)
    stage.settle()
    # The part two views down, in the host's coordinates.
    assert answers['host'] == [(112.0, 73.0, 4.0, 5.0)]
    # The same from inside the floating window: its content starts 300 right of the host's
    # corner and 228 below it, under the window's 28 px title strip.
    assert answers['card'] == [(-188.0, -155.0, 4.0, 5.0)]


def test_a_row_given_another_object_moves_the_answer_and_an_unrelated_run_does_not_look_again(stage):
    vega, deneb = {'name': 'Vega'}, {'name': 'Deneb'}
    order = [vega, deneb]
    answers = []
    looks = []

    @gui(listen=())
    def row(input_value: dict):
        pass

    @gui(listen=())
    def roster(input_value: list):
        for at, item in enumerate(input_value):         # keyed by place: a reorder gives each row another star
            row(item, key=at, left=0.0, top=at * 30.0, width=120.0, height=30.0)

    @gui(listen=())
    def clock(input_value: int):
        stage.ran('clock')

    @gui(listen=())
    def reader(input_value: object):
        stage.ran('reader')
        answers.append(rects(where(vega, roster)))

    tick = [0]

    def root():
        roster(order, left=0.0, top=0.0, width=120.0, height=100.0)
        clock(tick[0], left=0.0, top=120.0, width=50.0, height=20.0)
        reader(None, left=0.0, top=200.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert answers[-1] == [(0.0, -200.0, 120.0, 30.0)]
    parts = stage.cache.parts
    stale = parts.stale
    parts.stale = lambda reader: looks.append(reader) or stale(reader)
    tick[0] = 1
    assert stage.settle() == {'clock': 1} and not looks     # a view that tells and shows nothing ran: no look
    order.reverse()
    stage.cache.invalidate(order)
    stage.settle()
    assert answers[-1] == [(0.0, -170.0, 120.0, 30.0)]


def test_within_narrows_to_the_views_given_a_value_and_shown_lists_what_is_marked_there(stage):
    """Two calls of one view cannot be told apart by the view: by what each was given they can."""
    old, new = {'text': 'old'}, {'text': 'new'}
    answers = {}

    @gui(listen=())
    def page(input_value: dict, first=0):
        for row in range(3):
            part((input_value, first + row), 0.0, row * 20.0, 100.0, 20.0)

    @gui(listen=())
    def reader(input_value: object):
        answers['line'] = rects(where((old, 5), old)) + rects(where((new, 5), new))
        answers['mixed'] = rects(where((old, 5), new))
        answers['old'] = sorted(spot.value[1] for spot in shown(old))
        answers['new'] = sorted(spot.value[1] for spot in shown(new))
        answers['page'] = len(shown(page))
        answers['all'] = len(shown())

    first = [4, 5]

    def root():
        page(old, key='old', first=first[0], left=0.0, top=0.0, width=100.0, height=60.0)
        page(new, key='new', first=first[1], left=200.0, top=0.0, width=100.0, height=60.0)
        reader(None, left=0.0, top=100.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert answers == {'line': [(0.0, -80.0, 100.0, 20.0), (200.0, -100.0, 100.0, 20.0)], 'mixed': [],
                       'old': [4, 5, 6], 'new': [5, 6, 7], 'page': 6, 'all': 6}
    first[0] = 5                                    # one page shows other lines: the list follows
    stage.settle()
    assert answers['old'] == [5, 6, 7] and answers['line'][0] == (0.0, -100.0, 100.0, 20.0)


def test_scroll_moves_the_view_around_a_spot_and_tells_the_view_that_asked_whether_it_scrolled(stage):
    """A list that draws only the rows in sight has to run when it is scrolled from outside, as for the wheel."""
    stars = [{'name': f'star {at}'} for at in range(40)]
    seen = []
    want = [None]

    @gui(listen=())
    def row(input_value: dict):
        pass

    @gui(scroll=True)
    def roster(input_value: list, height=0.0, scroll_offset=(0.0, 0.0), event=None):
        event.scrolled()                            # asked: a scroll runs this view, which declares the rows in sight
        stage.ran('roster')
        first = int(scroll_offset[1] // 30.0)
        for at in range(first, min(first + int(height // 30.0) + 2, len(input_value))):
            row(input_value[at], key=at, left=0.0, top=at * 30.0, width=120.0, height=30.0)

    @gui(listen=())
    def reader(input_value: object, want=None):
        spots = [spot for star in stars for spot in where(star, roster)]
        seen.append(sorted((spot.value['name'], spot.y) for spot in spots if spot.visible))
        if want is not None and spots:
            # Put the row of `want` at this view's top, from whichever row is drawn: 30 a row.
            near = spots[0]
            down = near.y + (want - stars.index(near.value)) * 30.0
            if down:
                near.scroll(0.0, down)

    def root():
        roster(stars, left=0.0, top=0.0, width=120.0, height=90.0)
        reader(None, want=want[0], left=200.0, top=0.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert seen[-1] == [('star 0', 0.0), ('star 1', 30.0), ('star 2', 60.0)]
    want[0] = 20                                    # far out of sight: no row of it is declared yet
    assert stage.settle().get('roster', 0) >= 1     # the roster ran for the scroll, as for the wheel
    scroller = next(node for node, record in stage.cache.records.items() if record[2].__name__ == 'roster')
    assert stage.cache.graph.state(scroller).scroll_offset[1] == 600.0
    assert seen[-1] == [('star 20', 0.0), ('star 21', 30.0), ('star 22', 60.0)]



def test_a_view_that_asks_is_asked_about_in_turn(stage):
    """A fourth view about the third: where the third drew something, which only the third decides."""
    vega, deneb = {'name': 'Vega'}, {'name': 'Deneb'}
    stars = [vega, deneb]
    notes = []

    @gui(listen=())
    def chart(input_value: list):
        for at, item in enumerate(input_value):
            part(item, at * 40.0, 0.0, 20.0, 20.0)

    @gui(through=True)
    def third(input_value: list):
        stage.ran('third')
        for item in input_value:
            for spot in where(item, chart):
                if spot.pointed:                    # its own rule: the fourth is not told it
                    part(item, spot.x - 3.0, spot.y - 3.0, spot.width + 6.0, spot.height + 6.0)

    @gui(through=True)
    def fourth(input_value: list):
        stage.ran('fourth')
        notes.append([(item['name'], spot.x, spot.y, spot.width) for item in input_value for spot in where(item, third)])

    def root():
        chart(stars, left=0.0, top=0.0, width=100.0, height=100.0)
        third(stars, left=0.0, top=0.0, width=100.0, height=100.0)
        fourth(stars, left=0.0, top=0.0, width=100.0, height=100.0)

    stage.root = root
    stage.settle()
    assert notes[-1] == []
    stage.settle((45.0, 5.0))
    assert notes[-1] == [('Deneb', 37.0, -3.0, 26.0)]       # where the third drew it, 3 around the chart's part
    stage.settle((5.0, 5.0))
    assert notes[-1] == [('Vega', -3.0, -3.0, 26.0)]
    stage.settle((900.0, 900.0))
    assert notes[-1] == []
    # The pointer is still on the chart's part under both views: neither takes it.
    stage.settle((5.0, 5.0))
    assert pointed_value(stage) is vega


def pointed_value(stage):
    """What `pointed()` answers a view with now, asked outside any view."""
    under = stage.cache.parts.under
    return under[0][2] if under else None


def test_parts_go_when_the_body_stops_telling_and_when_the_view_goes(stage):
    star = {'name': 'Vega'}
    show = {'part': True, 'chart': True}
    answers = []

    @gui
    def chart(input_value: dict):
        if show['part']:
            part(input_value, 1.0, 2.0, 3.0, 4.0)

    @gui
    def reader(input_value: object):
        answers.append(rects(where(star)))

    def root():
        if show['chart']:
            chart(star, left=0.0, top=0.0, width=50.0, height=50.0)
        reader(None, left=0.0, top=0.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    assert answers[-1] == [(1.0, 2.0, 3.0, 4.0)]            # where the chart, given the star, marked it
    show['part'] = False
    stage.cache.invalidate(star)
    stage.settle()
    assert answers[-1] == [(0.0, 0.0, 50.0, 50.0)]          # it marks nothing now: the view given the star is the place
    show['chart'] = False
    stage.settle()
    assert answers[-1] == []
    assert not stage.cache.parts.held and not stage.cache.parts.names


def test_a_reader_that_stops_asking_is_left_alone(stage):
    star = {'name': 'Vega'}
    ask = [True]
    at = [0.0]

    @gui
    def chart(input_value: dict):
        part(input_value, at[0], 0.0, 5.0, 5.0)

    @gui
    def reader(input_value: object, flag=True):
        stage.ran('reader')
        if flag:
            where(star)
            pointed()

    def root():
        chart(star, left=0.0, top=0.0, width=50.0, height=50.0)
        reader(None, flag=ask[0], left=0.0, top=60.0, width=50.0, height=50.0)

    stage.root = root
    stage.settle()
    ask[0] = False
    assert stage.settle() == {'reader': 1}
    at[0] = 9.0
    stage.cache.invalidate(star)
    assert 'reader' not in stage.settle((2.0, 2.0))
    assert not stage.cache.parts.asked and not stage.cache.parts.pointers


LATE = r'''
import sys
sys.path.insert(0, 'tests')
import conftest  # noqa: F401  (the headless imgui context)
from meltygui.core.rendering import gui_parts
from meltygui.core.rendering.gui_parts import part
from meltygui.core.rendering.gui_prototype import _window, gui
from meltygui.core.rendering.gui_window_prototype import _GuiWindow

window = _GuiWindow(graphics=False)
cache = window.cache
star = {'name': 'Vega'}
runs, answers, ask = [], [], [False]


@gui(listen=())
def chart(input_value: dict):
    runs.append('chart')
    part(input_value, 1.0, 2.0, 3.0, 4.0)


@gui(listen=())
def reader(input_value: object, ask=False):
    if ask:
        answers.append([(spot.x, spot.y) for spot in gui_parts.where(star, chart)])


class IO:
    mouse_pos = (900.0, 900.0); mouse_down = (False,) * 5; mouse_wheel = mouse_wheel_horizontal = 0.0
    keys_down = (); key_ctrl = key_shift = key_alt = key_super = False


def frame():
    token = _window.set(window)
    try:
        cache.imgui_input.process(IO)
        cache.flush()
        with cache.frame():
            chart(star, left=10.0, top=20.0, width=50.0, height=50.0)
            reader(None, ask=ask[0], left=0.0, top=0.0, width=50.0, height=50.0)
        cache.flush()
    finally:
        _window.reset(token)


frame(); frame()
assert gui_parts.ARMED == [False] and cache.parts is None and runs == ['chart'], (gui_parts.ARMED, cache.parts, runs)
ask[0] = True
for _ in range(4):
    frame()
assert gui_parts.ARMED == [True] and runs == ['chart', 'chart'], runs
assert answers[-1] == [(11.0, 22.0)], answers
window.close()
print('late arming ok: unarmed marks kept nothing; the first question ran the teller once more:', answers[-1])
'''


def test_marks_keep_nothing_until_something_asks_and_a_first_question_in_a_frame_runs_the_tellers_again():
    """Its own process: this one armed `part` when it imported `where` above."""
    import subprocess
    import sys
    from pathlib import Path
    done = subprocess.run([sys.executable, '-c', LATE], cwd=Path(__file__).parent.parent, capture_output=True, text=True)
    assert done.returncode == 0 and 'late arming ok' in done.stdout, done.stderr[-600:]
