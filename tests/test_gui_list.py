"""`draw_list` (view/common/list_view.py): 10,000 IDs whose titles repeat in pairs, a search, the
keyboard, and an `item` view whose star button is its own."""
import meltygui.core.windowing.window_constants as glfw
from editor_host import Host
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.list_view import draw_list
from meltygui.view.common.value_view import LEAD

ROW = 13.0 + 2.0 * LEAD             # box_row() at the test context's font
TASKS = tuple(range(10_000))
LEFT, TOP, WIDTH, HEIGHT = 10.0, 10.0, 200.0, 200.0
RUNS = []
STARS = set()


def title(task):
    return f"Job {task // 2}"


@gui(height=None)
def starred(input_value: int, width=0.0, height=0.0):
    RUNS.append(input_value)
    pressed, _ = draw_button("*" if input_value in STARS else "+", width=24.0, height=height)
    if pressed:
        STARS.symmetric_difference_update({input_value})


def app(input_value=None, options=TASKS, search_text='', item=None):
    return draw_list(input_value, name='jobs', options=options, label=title, search_text=search_text, item=item,
                     left=LEFT, top=TOP, width=WIDTH, height=HEIGHT)


def errors(host):
    return [host.cache.invocations[n][0] for n in host.cache.graph.windows()]


def at(row):
    return LEFT + 60.0, TOP + row * ROW + ROW * 0.5


def test_duplicate_titles_stay_two_rows_and_the_keyboard_reaches_the_last():
    host = Host(app, input_value=0)
    host.click(*at(1))
    assert host.arguments['input_value'] == 1          # Job 0 again, the second ID
    host.frame(keys=[(glfw.KEY_END, 0)])
    assert host.arguments['input_value'] == 9999
    host.frame(keys=[(glfw.KEY_UP, 0)])
    assert host.arguments['input_value'] == 9998
    host.click(LEFT + 60.0, TOP + HEIGHT - ROW * 0.5)  # the last row in sight, scrolled to the end
    assert host.arguments['input_value'] == 9999
    assert not errors(host)
    host.close()


def test_the_pointer_drags_the_thumb_to_the_last_row():
    host = Host(app, input_value=0)
    thumb = LEFT + WIDTH - 3.0
    host.frame((thumb, TOP + 5.0), True)
    host.frame((thumb, TOP + HEIGHT * 0.5))
    host.frame((thumb, TOP + HEIGHT + 80.0), False)    # released past the bottom edge in the run that moved it
    assert host.arguments['input_value'] == 0          # the thumb selects nothing
    host.click(LEFT + 60.0, TOP + HEIGHT - ROW * 0.5)
    assert host.arguments['input_value'] == 9999
    assert not errors(host)
    host.close()


def test_search_keeps_matching_ids_and_empty_lists_draw():
    host = Host(app, input_value=None, search_text='job 4999')
    host.click(*at(1))
    assert host.arguments['input_value'] == 9999
    host.frame(search_text='nothing')
    host.click(*at(0))
    assert host.result[0] is False
    host.frame(options=(), search_text='')
    host.click(*at(0))
    assert host.result == (False, 9999)
    host.close()


def test_an_item_draws_only_rows_in_sight_and_its_button_selects_nothing():
    RUNS.clear()
    host = Host(app, input_value=0, item=starred)
    shown = len(RUNS)
    assert 0 < shown <= HEIGHT // ROW + 2
    for _ in range(5):
        host.frame()
    assert len(RUNS) == shown                          # nothing runs at rest
    host.click(LEFT + 10.0, at(3)[1])                  # the star of row 3
    assert 3 in STARS and host.arguments['input_value'] == 0
    host.click(*at(3))                                 # the rest of row 3
    assert host.arguments['input_value'] == 3
    host.close()


def test_a_list_selection_toggles_in_place():
    chosen = []
    host = Host(app, input_value=chosen)
    host.click(*at(1))
    assert host.arguments['input_value'] is chosen and chosen == [1]
    host.click(*at(3))
    assert chosen == [1, 3]
    host.click(*at(1))
    assert chosen == [3] and host.arguments['input_value'] is chosen
    assert not errors(host)
    host.close()


def test_a_press_below_the_last_row_selects_nothing():
    host = Host(app, input_value=None, search_text='job 4999')
    host.click(*at(5))
    assert host.arguments['input_value'] is None
    host.close()


def test_a_reorder_in_place_shows_the_new_order():
    jobs = [0, 1, 2, 3]
    host = Host(app, input_value=None, options=jobs, search_text='job')
    jobs.reverse()
    host.click(*at(0))
    assert host.arguments['input_value'] == 3
    host.close()
