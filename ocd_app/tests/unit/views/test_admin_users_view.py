import os
from collections.abc import Iterator

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.services.HttpAdminService import AdminPlayer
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
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.AdminUsersViewModel import AdminUsersViewModel
from ocd_app.views.AdminUsersView import AdminUsersView
from ocd_app.views.HomeView import HomeView
from pygame.event import Event
from pygame.surface import Surface


class StubAdminService:
    """The accounts of the API, kept in memory."""

    def __init__(self, _auth: object) -> None:
        self.players = [
            AdminPlayer(1, "testplayer", True),
            AdminPlayer(2, "alice", False),
        ]
        self.password_updates: list[tuple[int, str]] = []

    def list_players(self) -> list[AdminPlayer]:
        return self.players.copy()

    def set_password(self, player_id: int, password: str) -> None:
        self.password_updates.append((player_id, password))

    def delete_player(self, player_id: int) -> None:
        self.players = [player for player in self.players if player.id != player_id]

    def set_admin_role(self, player_id: int, is_admin: bool) -> None:
        self.players = [
            AdminPlayer(player.id, player.username, is_admin) if player.id == player_id else player
            for player in self.players
        ]


@pytest.fixture
def screen(i18n_service: object) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((600, 466))  # the smallest window
    yield surface
    pygame.quit()


@pytest.fixture
def view(screen: Surface, monkeypatch: pytest.MonkeyPatch) -> AdminUsersView:
    """The admin screen, once the accounts are loaded."""
    monkeypatch.setattr("ocd_app.view_models.AdminUsersViewModel.HttpAdminService", StubAdminService)
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(lambda job: job()))  # the API answers at once
    IAuthService.instance().session.player = "testplayer"
    IAuthService.instance().session.is_admin = True
    view = make_view(screen, AdminUsersView)
    assert isinstance(view, AdminUsersView)
    settle(view)
    return view


def settle(view: AdminUsersView) -> None:
    """The game loop applies the answer of the API, then the frame pushes what changed."""
    assert MainThreadExecutor.run_pending() == 1
    view.update(16)


def text_input(text: str) -> Event:
    return Event(pygame.TEXTINPUT, text=text)


def test_the_actions_fit_the_smallest_window(view: AdminUsersView, screen: Surface) -> None:
    assert view.delete_button.rect.right <= screen.get_width() - view.MARGIN
    assert view.password_field.rect.right < view.set_button.rect.left
    assert [item.text for item in view.player_list.items] == ["testplayer  ·  admin_role", "alice"]


def test_the_allowed_actions_follow_the_selected_account(view: AdminUsersView) -> None:
    view.handle_event(click(view.player_list.items[0].rect.center))
    assert view.view_model.selected_id.value == 1
    assert view.player_list.items[0].selected
    assert view.delete_button.enabled is False  # not oneself

    view.handle_event(click(view.player_list.items[1].rect.center))
    assert view.delete_button.enabled is True
    assert view.role_button.label == "admin_promote"

    view.handle_event(click(view.role_button.rect.center))
    settle(view)
    assert view.role_button.label == "admin_demote"
    assert view.view_model.status.value == ("admin_promoted", None)


def test_the_password_is_typed_after_a_click_on_its_field(view: AdminUsersView) -> None:
    view.handle_event(click(view.player_list.items[1].rect.center))
    view.handle_event(text_input("ignored"))  # not focused yet
    assert view.view_model.password.value == ""

    view.handle_event(click(view.password_field.rect.center))
    view.handle_event(text_input("secret"))
    view.handle_event(key(pygame.K_BACKSPACE))
    assert view.password_field.text == "*****"
    assert view.set_button.enabled

    view.handle_event(key(pygame.K_RETURN))
    settle(view)
    service = view.view_model.service
    assert isinstance(service, StubAdminService)
    assert service.password_updates == [(2, "secre")]
    assert view.password_field.text == ""

    view.handle_event(click(view.player_list.items[0].rect.center))  # elsewhere: the field loses the keys
    assert not view.password_field.focused


def test_a_deletion_is_confirmed_then_escape_cancels_or_leaves(view: AdminUsersView) -> None:
    view.handle_event(click(view.player_list.items[1].rect.center))
    view.handle_event(click(view.delete_button.rect.center))
    assert view.confirm_button.visible and view.cancel_button.visible
    assert not view.delete_button.visible
    assert view.confirm_button.rect.width == view.set_button.rect.width  # in the place of the actions

    view.handle_event(key(pygame.K_ESCAPE))
    assert view.delete_button.visible
    assert view.navigation_manager.current_view is view

    view.handle_event(click(view.delete_button.rect.center))
    view.handle_event(click(view.confirm_button.rect.center))
    settle(view)
    assert [item.text for item in view.player_list.items] == ["testplayer  ·  admin_role"]
    assert view.view_model.status.value == ("admin_player_deleted", None)

    view.handle_event(key(pygame.K_ESCAPE))
    assert isinstance(view.navigation_manager.current_view, HomeView)


def test_the_wheel_scrolls_the_list_under_the_mouse(view: AdminUsersView) -> None:
    view.view_model.players.value = tuple(AdminPlayer(index, f"player{index}", False) for index in range(20))
    list_box = view.player_list

    view.handle_event(motion(list_box.rect.center))
    view.handle_event(Event(pygame.MOUSEWHEEL, x=0, y=-3))  # no position: where the mouse was seen last
    assert list_box.scroll == 3

    view.handle_event(click(list_box.items[3].rect.center))  # the first line shown
    assert view.view_model.selected_id.value == 3


def test_the_list_still_scrolls_in_a_taller_window(view: AdminUsersView) -> None:
    view.view_model.players.value = tuple(AdminPlayer(index, f"player{index}", False) for index in range(40))
    list_box = view.player_list

    view.resize(Surface((600, 1000)))
    view.handle_event(Event(pygame.MOUSEWHEEL, x=0, y=-2, pos=list_box.rect.center))

    assert list_box.visible_rows > 4
    assert list_box.scroll == 2


def test_the_scroll_bar_appears_when_the_accounts_do_not_fit(view: AdminUsersView) -> None:
    bar = view.scroll_bar
    assert not bar.scrollable  # two accounts

    view.view_model.players.value = tuple(AdminPlayer(index, f"player{index}", False) for index in range(20))

    assert bar.scrollable
    assert bar.rect.left == view.player_list.parent.rect.right + view.SCROLLBAR_GAP


def test_dragging_the_scroll_bar_scrolls_the_accounts_and_pushes_only_the_list(
    view: AdminUsersView, screen: Surface
) -> None:
    view.view_model.players.value = tuple(AdminPlayer(index, f"player{index}", False) for index in range(20))
    view.update(0)  # the new accounts are pushed: not under test
    bar = view.scroll_bar

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            click((bar.rect.centerx, bar.rect.bottom - 1)),
            motion((bar.rect.centerx, bar.rect.top)),
            Event(pygame.MOUSEBUTTONUP, pos=(bar.rect.centerx, bar.rect.top), button=1),
        ])

    assert view.player_list.scroll == 0
    assert not bar.dragging
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_the_screen_pushes_only_what_changes(view: AdminUsersView, screen: Surface) -> None:
    row = view.player_list.items[1].rect.center
    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(view.back_button.rect.center),
            motion((view.back_button.rect.centerx + 1, view.back_button.rect.centery)),
            motion(row),
            click(row),
            click(view.password_field.rect.center),
            text_input("abc"),
            click(view.delete_button.rect.center),
            key(pygame.K_ESCAPE),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_a_replaced_screen_keeps_no_binding(view: AdminUsersView) -> None:
    view_model: AdminUsersViewModel = view.view_model

    view.handle_event(click(view.back_button.rect.center))

    assert isinstance(view.navigation_manager.current_view, HomeView)
    assert view_model.players.subscriber_count == 0
    assert view_model.busy.subscriber_count == 0
    assert view_model.confirming_delete.subscriber_count == 0
