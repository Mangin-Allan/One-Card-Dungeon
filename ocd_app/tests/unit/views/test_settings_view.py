"""The settings screen, described by nodes."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from ocd_app.services.Preferences import Language, Preferences, PreferencesStore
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
from ocd_app.views.SettingsView import SettingsView
from pygame.surface import Surface


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> PreferencesStore:
    monkeypatch.setattr(PreferencesStore, "_instance", None)
    store = PreferencesStore.instance(tmp_path / "preferences.json")
    store.save(Preferences(Language.FRENCH, 10, 50))
    return store


@pytest.fixture
def screen(i18n_service: object, store: PreferencesStore) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((600, 466))  # the smallest window
    yield surface
    pygame.quit()


def make_settings(screen: Surface) -> SettingsView:
    view = make_view(screen, SettingsView)
    assert isinstance(view, SettingsView)
    return view


def test_the_rows_fit_the_smallest_window(screen: Surface) -> None:
    view = make_settings(screen)

    row = view.row_labels[0].parent
    assert row is not None
    assert row.rect.left >= SettingsView.MARGIN
    assert row.rect.right <= screen.get_width() - SettingsView.MARGIN
    assert view.language_buttons[Language.FRENCH].rect.right < view.language_buttons[Language.ENGLISH].rect.left


def test_a_volume_at_its_bottom_disables_its_minus_button(screen: Surface, store: PreferencesStore) -> None:
    view = make_settings(screen)
    assert view.music_minus_button.enabled

    view.handle_event(click(view.music_minus_button.rect.center))

    assert not view.music_minus_button.enabled
    assert store.preferences.music_volume == 0
    view.handle_event(click(view.effects_plus_button.rect.center))
    assert store.preferences.effects_volume == 60


def test_the_chosen_language_is_selected(screen: Surface, store: PreferencesStore) -> None:
    view = make_settings(screen)
    assert view.language_buttons[Language.FRENCH].selected

    view.handle_event(click(view.language_buttons[Language.ENGLISH].rect.center))

    assert view.language_buttons[Language.ENGLISH].selected
    assert not view.language_buttons[Language.FRENCH].selected
    assert store.preferences.language is Language.ENGLISH


def test_escape_and_the_back_button_open_the_main_menu(screen: Surface) -> None:
    view = make_settings(screen)
    view.handle_event(key(pygame.K_ESCAPE))
    assert isinstance(view.navigation_manager.current_view, HomeView)

    view = make_settings(screen)
    view.handle_event(click(view.back_button.rect.center))
    assert isinstance(view.navigation_manager.current_view, HomeView)


def test_the_screen_pushes_only_what_changes(screen: Surface) -> None:
    view = make_settings(screen)
    plus = view.music_plus_button.rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(plus),
            motion((plus[0] + 1, plus[1])),  # same button: nothing to redraw
            click(plus),
            click(view.music_minus_button.rect.center),
            click(view.language_buttons[Language.ENGLISH].rect.center),
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_a_replaced_screen_keeps_no_binding(screen: Surface) -> None:
    view = make_settings(screen)
    preferences = view.view_model.preferences
    assert preferences.subscriber_count > 0

    view.dispose()

    assert preferences.subscriber_count == 0
