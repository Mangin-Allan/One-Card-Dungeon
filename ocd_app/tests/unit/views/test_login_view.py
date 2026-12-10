"""The login screen, described by nodes."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Callable, Iterator

import pygame
import pytest
from ocd_app.services.RedrawCheck import (
    UpdateSpy,
    click,
    is_full_screen,
    key,
    make_view,
    motion,
    play,
)
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField
from ocd_app.views.HomeView import HomeView
from ocd_app.views.LoginView import LoginView
from pygame.event import Event
from pygame.surface import Surface


@pytest.fixture
def screen(i18n_service: object) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((640, 480))
    yield surface
    pygame.quit()


@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], None]]:
    """The requests sent to the API, run when the test decides (the answer comes later)."""
    sent: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(sent.append))
    return sent


def make_login(screen: Surface) -> LoginView:
    view = make_view(screen, LoginView)
    assert isinstance(view, LoginView)
    return view


def type_text(view: LoginView, text: str) -> None:
    view.handle_event(Event(pygame.TEXTINPUT, text=text))


def test_the_typed_text_goes_to_the_focused_field(screen: Surface) -> None:
    view = make_login(screen)

    type_text(view, "bob")
    view.handle_event(key(pygame.K_TAB))
    type_text(view, "pw")
    view.handle_event(click(view.fields[LoginField.PSEUDO].rect.center))
    view.handle_event(key(pygame.K_BACKSPACE))

    assert view.fields[LoginField.PSEUDO].text == "bo"
    assert view.fields[LoginField.PSEUDO].focused
    assert view.fields[LoginField.PASSWORD].text == "**"
    assert not view.fields[LoginField.PASSWORD].focused


def test_the_toggle_switches_to_registration(screen: Surface) -> None:
    view = make_login(screen)

    view.handle_event(click(view.toggle_button.rect.center))

    assert view.view_model.mode.value is AuthMode.REGISTER
    assert view.submit_button.label == "auth_register_title"
    assert view.toggle_button.label == "auth_register_tab"


def test_an_empty_form_says_what_is_missing(screen: Surface) -> None:
    view = make_login(screen)

    view.handle_event(key(pygame.K_RETURN))

    assert view.view_model.message.value.value == "credentials_required"


def test_the_screen_waits_for_the_api_then_opens_the_main_menu(
    screen: Surface, jobs: list[Callable[[], None]]
) -> None:
    view = make_login(screen)
    type_text(view, "testplayer")
    view.handle_event(key(pygame.K_TAB))
    type_text(view, "testmdp")

    view.handle_event(key(pygame.K_KP_ENTER))
    view.handle_event(key(pygame.K_TAB))  # nothing can be typed under the loading
    view.update(16)
    assert view.view_model.focused.value is LoginField.PASSWORD
    assert view.navigation_manager.current_view is view

    jobs[0]()  # the API answers
    MainThreadExecutor.run_pending()  # applied by the game loop

    assert isinstance(view.navigation_manager.current_view, HomeView)


def test_a_screen_left_before_the_answer_ignores_it(screen: Surface, jobs: list[Callable[[], None]]) -> None:
    view = make_login(screen)
    type_text(view, "testplayer")
    view.handle_event(key(pygame.K_TAB))
    type_text(view, "testmdp")
    view.handle_event(key(pygame.K_RETURN))

    view.dispose()  # the screen is replaced before the API answers
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert view.navigation_manager.current_view is view


def test_a_refused_login_stays_with_its_message(screen: Surface, jobs: list[Callable[[], None]]) -> None:
    view = make_login(screen)
    type_text(view, "testplayer")
    view.handle_event(key(pygame.K_TAB))
    type_text(view, "bad")
    view.handle_event(key(pygame.K_RETURN))

    jobs[0]()
    MainThreadExecutor.run_pending()

    assert view.navigation_manager.current_view is view
    assert view.fields[LoginField.PASSWORD].text == ""  # cleared
    assert view.view_model.sending.value is False


def test_the_screen_pushes_only_what_changes(screen: Surface) -> None:
    view = make_login(screen)
    submit = view.submit_button.rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(submit),
            motion((submit[0] + 1, submit[1])),  # same button: nothing to redraw
            Event(pygame.TEXTINPUT, text="bob"),
            key(pygame.K_TAB),
            click(submit),  # no password: the message appears
            click(view.toggle_button.rect.center),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_a_replaced_screen_keeps_no_binding(screen: Surface) -> None:
    view = make_login(screen)
    view_model = view.view_model

    view.dispose()

    for value in (view_model.mode, view_model.focused, view_model.pseudo, view_model.password,
                  view_model.message, view_model.sending):
        assert value.subscriber_count == 0
