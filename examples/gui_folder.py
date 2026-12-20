"""Type Alpha in Find, swap its ID and pick the matching button."""
import os
from pathlib import Path

if __name__ == "__main__":
    home = Path(__file__).resolve().parents[1] / ".venv" / "gui-folder"
    for kind in ("STATE", "CACHE", "CONFIG", "DATA"):
        os.environ[f"XDG_{kind}_HOME"] = str(home / kind.lower())

from meltygui import gui, imgui, os_window
from meltygui.model.folder_model import Folder
from meltygui.rust import draw_button, draw_str


def find(jobs, query):
    return [job for job in jobs.values() if query in job[1].casefold()]


jobs = Folder({0: (31, "Alpha"), 1: (49, "Beta"), 2: (85, "Beta")})
matches = jobs.files(find)


@gui(height=None)
def count(query: str):
    n = len(matches[query])
    imgui.text(f"{n} match" if n == 1 else f"{n} matches")


@gui(height=None)
def choices(input_value=None, query=""):
    for number, label in matches[query]:
        if draw_button(f"{label}   #{number}", key=number)[0]:
            return number != input_value, number
    return False, input_value


if __name__ == "__main__":
    @os_window
    def folder_search(query="", picked=None, draw_state=None):
        number, label = jobs[0]
        other = 72 if number == 31 else 31
        if draw_button(f"Swap #{number} to #{other}", width=None)[0]:
            jobs[0] = (other, label)
        imgui.same_line()
        imgui.text(f"Last pick  #{picked}" if picked is not None else "No pick yet")
        imgui.text("Find")
        imgui.same_line()
        changed, query = draw_str(query)
        if changed:
            draw_state.query = query
        count(query.casefold())
        changed, number = choices(picked, query=query.casefold())
        if changed:
            draw_state.picked = number
