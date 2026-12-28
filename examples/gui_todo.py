"""Add a task, edit its title or right-click the row to remove it. Reopen to resume."""
from typing import ClassVar

from meltygui import context_menu, gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_function, draw_str


@save
class Todo:
    items: ClassVar[dict] = {
        "1": {"title": "Write the guide", "done": True},
        "2": {"title": "Test it", "done": False},
    }
    filter = "All"
    next = 3


def add(title: str = "New task"):
    Todo.items[str(Todo.next)] = {"title": title, "done": False}
    Todo.next += 1


def remove(task_id, cache):
    del Todo.items[task_id]
    cache.invalidate(Todo.items)


@context_menu({"Delete": remove})
@gui(height=None)
def task(input_value: dict, task_id: str, cache):
    checked, input_value["done"] = draw_bool(input_value["done"], width=72)
    imgui.same_line()
    edited, input_value["title"] = draw_str(input_value["title"])
    return checked or edited, input_value


@gui(scroll=True)
def tasks(input_value: dict, show="All"):
    changed = False
    visible = 0
    for key, item in input_value.items():
        if show == "All" or item["done"] == (show == "Done"):
            edited, _ = task(item, task_id=key, key=key)
            changed |= edited
            visible += 1
    if not visible:
        imgui.text({"All": "No tasks", "Open": "No open tasks", "Done": "No completed tasks"}[show])
    return changed, input_value


@os_window
def todo(cache):
    added, _ = draw_function(add, label="Add task")
    if added:
        cache.invalidate(Todo.items)
        if Todo.filter == "Done":
            Todo.filter = "All"
    _, Todo.filter = draw_dropdown(Todo.filter, choices=("All", "Open", "Done"), width=160)
    tasks(Todo.items, show=Todo.filter)
