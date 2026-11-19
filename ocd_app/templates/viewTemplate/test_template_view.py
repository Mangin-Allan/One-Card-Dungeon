"""TEMPLATE - every view gets this test: it fails if an event changes pixels it does not push.

Copy it with the view, replace TemplateView, and list the events of the screen.
"""

from pathlib import Path

from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.RedrawCheck import (
    UpdateSpy,
    click,
    is_full_screen,
    key,
    make_view,
    motion,
    play,
)
from ocd_app.views.HomeView import HomeView
from pygame import K_ESCAPE, Surface
from TemplateView import TemplateView

ASSETS_DIRECTORY = Path(__file__).resolve().parents[2] / "assets"


def test_template_view_pushes_only_what_changes(screen: Surface) -> None:
    view = make_view(screen, TemplateView)
    assert isinstance(view, TemplateView)
    minus = view.minus_button.rect.center
    option = view.option_button.rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(minus),
            motion((minus[0] + 1, minus[1])),  # same button: nothing to redraw
            click(minus),
            click(option),
            click((5, 5)),  # no button: nothing to redraw
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert updates[4] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_template_view_disables_minus_at_the_minimum(screen: Surface) -> None:
    view = make_view(screen, TemplateView)
    assert isinstance(view, TemplateView)
    minus = view.minus_button.rect.center

    with UpdateSpy(screen) as spy:
        play(view, spy, [click(minus)] * 6)

    assert view.view_model.value == 0
    assert not view.minus_button.enabled


def test_escape_goes_back_to_the_home_view(screen: Surface) -> None:
    AssetManager.instance(str(ASSETS_DIRECTORY))  # the home view loads its images
    view = make_view(screen, TemplateView)

    with UpdateSpy(screen):
        view.handle_event(key(K_ESCAPE))

    assert isinstance(view.navigation_manager.current_view, HomeView)
