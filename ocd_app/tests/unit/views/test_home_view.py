"""The main menu, described by nodes: the menu, the profile popup and the invite popup."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from typing import Any, TypeVar

import pygame
import pytest
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.services.RedrawCheck import (
    UpdateSpy,
    click,
    is_full_screen,
    key,
    make_view,
    motion,
    play,
)
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.views.home.InvitePopupView import InvitePopupView
from ocd_app.views.home.ProfilePopupView import ProfilePopupView
from ocd_app.views.HomeView import HomeView
from ocd_app.views.LeaderboardView import LeaderboardView
from ocd_app.views.PopupView import PopupView
from pygame.event import Event
from pygame.surface import Surface

P = TypeVar("P", bound=PopupView[Any])


@pytest.fixture
def screen(i18n_service: object) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((640, 480))
    yield surface
    pygame.quit()


def make_home(screen: Surface) -> HomeView:
    view = make_view(screen, HomeView)
    assert isinstance(view, HomeView)
    return view


def shown_popups(view: HomeView, kind: type[P]) -> list[P]:
    """The popups of a kind shown in the tree of the view."""
    return [node.view for node in view.root.walk() if isinstance(node, PopupHost) and isinstance(node.view, kind)]


def open_profile(view: HomeView) -> ProfilePopupView:
    view.handle_event(click(view.party_profiles.centers()[0]))
    popup = view.view_model.profile_popup.value
    assert popup is not None
    (shown,) = shown_popups(view, ProfilePopupView)
    assert shown.view_model is popup
    return shown


def test_the_menu_fits_the_screen_and_opens_the_screens(screen: Surface) -> None:
    view = make_home(screen)

    assert [button.label for button in view.buttons] == [
        "home_new_game_button",
        "home_load_game_button",
        "home_leaderboard_button",
        "home_setting_button",
        "home_quit_button",
    ]
    assert view.buttons[-1].rect.bottom <= screen.get_height() - 46

    view.handle_event(click(view.buttons[2].rect.center))

    assert isinstance(view.navigation_manager.current_view, LeaderboardView)


def test_an_administrator_sees_the_administration(screen: Surface) -> None:
    IAuthService.instance().session.is_admin = True

    view = make_home(screen)

    assert view.buttons[3].label == "home_admin_users_button"
    assert view.buttons[-1].rect.bottom <= screen.get_height() - 46


def test_escape_closes_the_game_but_first_the_profile_popup(screen: Surface) -> None:
    view = make_home(screen)
    open_profile(view)
    pygame.event.clear()

    view.handle_event(key(pygame.K_ESCAPE))
    assert view.view_model.profile_popup.value is None
    assert not pygame.event.get(pygame.QUIT)

    view.handle_event(key(pygame.K_ESCAPE))
    assert pygame.event.get(pygame.QUIT)


def test_the_menu_does_not_react_under_the_profile_popup(screen: Surface) -> None:
    view = make_home(screen)
    popup = open_profile(view)

    view.handle_event(click(view.buttons[0].rect.topleft))  # beside the popup
    view.handle_event(Event(pygame.TEXTINPUT, text="bob"))

    assert view.navigation_manager.current_view is view
    assert popup.query_field is not None and popup.query_field.text == "bob"


def test_an_invite_shows_who_invites_and_accepting_waits_for_the_lobby(
    screen: Surface, lobby: FakePartyService
) -> None:
    lobby.connected.value = False  # the lobby can't be reached for now
    view = make_home(screen)
    lobby.receive_invite(PartyInvite("i1", "a" * 32))

    (popup,) = shown_popups(view, InvitePopupView)
    assert "".join(popup.sender_text.lines) == f"{'A' * 32} INVITES YOU"
    assert popup.content.rect.contains(popup.accept_button.rect)
    assert popup.content.rect.contains(popup.decline_button.rect)

    view.handle_event(click(popup.accept_button.rect.center))

    assert lobby.invites.value == ()
    assert not shown_popups(view, InvitePopupView)
    assert view.view_model.joining.value  # the loading veil, until the lobby is reached
    lobby.connected.value = True
    assert not view.view_model.joining.value


def test_the_partner_appears_when_the_party_is_formed(screen: Surface, lobby: FakePartyService) -> None:
    view = make_home(screen)
    assert view.party_profiles.profiles == ("testplayer",)

    with UpdateSpy(screen) as spy:
        lobby.party = {"leader": "testplayer", "members": ["testplayer", "bob"]}  # a lobby message
        view.update(16)  # the frame pushes what changed

    assert view.party_profiles.profiles == ("testplayer", "bob")
    assert spy.rects and not is_full_screen(spy.rects, screen)


def test_the_popups_push_only_what_changes(screen: Surface, lobby: FakePartyService) -> None:
    view = make_home(screen)
    profile = view.party_profiles.centers()[0]

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(profile),
            click(profile),
            Event(pygame.TEXTINPUT, text="bob"),
            key(pygame.K_BACKSPACE),
            key(pygame.K_ESCAPE),  # closes the popup
        ])

    assert all(updates)
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_a_replaced_menu_keeps_no_binding(screen: Surface) -> None:
    view = make_home(screen)
    view_model = view.view_model
    open_profile(view)
    popup = view_model.profile_popup.value
    assert popup is not None

    view.handle_event(key(pygame.K_ESCAPE))
    assert popup.query.subscriber_count == 0  # the closed popup is released

    view.handle_event(click(view.buttons[2].rect.center))
    for value in (view_model.profiles, view_model.leader, view_model.message,
                  view_model.profile_popup, view_model.invite, view_model.invite_popup, view_model.joining):
        assert value.subscriber_count == 0


def test_a_replaced_menu_no_longer_follows_the_lobby(screen: Surface, lobby: FakePartyService) -> None:
    view = make_home(screen)
    open_profile(view)
    assert lobby.party_state.subscriber_count > 0

    view.dispose()

    for value in (lobby.party_state, lobby.invites, lobby.game_ready, lobby.connected,
                  lobby.invite_state, lobby.leave_state):
        assert value.subscriber_count == 0
