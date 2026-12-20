"""Exercise the gallery against a private Source, including edits made in its editor."""
from types import SimpleNamespace

import pytest

from examples.style_gallery import Gallery
from meltygui import Source, effects
from meltygui.code.hotswap import _recompile_module


def library():
    original = Source(effects)
    original.file.ready(reading=True)
    return Gallery(Source(original.text, "gallery.py"))


def run(module, document):
    error = _recompile_module(module, document.text, document.path)
    if error:
        raise error


def test_gallery_tuning_round_trips_and_reset_is_local():
    gallery = library()
    gallery.fields["shadow"].update(offset=(-9., 7.), tint=(1.4, -0.1, 0.4), reach=42.)
    gallery.tune("shadow")
    gallery.fields["glass"]["zoom"] = 2.
    gallery.tune("glass")
    reopened = Gallery(gallery.source)
    reopened.run(run)
    assert reopened.fields == gallery.fields
    reopened.reset("shadow")
    assert reopened.fields["shadow"]["offset"] == (0., 6.)
    assert reopened.source.tree["glass"]["zoom"] == 2.
    assert effects.glass.values["zoom"] == (1.,)


def test_gallery_stack_tracks_order_bypass_and_source_edits():
    gallery = library()
    desk = SimpleNamespace(stack=["shadow", "blur"], bypass=False)
    before = gallery.active(desk)
    assert before is gallery.active(desk)
    desk.stack.reverse()
    assert gallery.active(desk) == before[::-1]
    desk.bypass = True
    assert gallery.active(desk) == ()
    desk.bypass = False
    gallery.source.tree["blur"]["radius"] = 17.
    gallery.run(run)
    assert gallery.active(desk)[0].values["radius"] == (17.,)
    assert gallery.fields["blur"]["radius"] == 17.
    desk.stack.clear()
    assert gallery.active(desk) == ()


def test_gallery_keeps_last_preview_after_incomplete_source():
    gallery = library()
    previous = gallery.looks
    gallery.source.text += "\nblur = "
    with pytest.raises(SyntaxError):
        gallery.run(run)
    assert gallery.looks is previous
