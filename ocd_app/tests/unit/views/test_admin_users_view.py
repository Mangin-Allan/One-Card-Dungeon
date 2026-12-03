import os
import threading
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.services.HttpAdminService import AdminPlayer
from ocd_app.services.RedrawCheck import make_view
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.view_models.AdminUsersViewModel import AdminUsersViewModel
from ocd_app.views.AdminUsersView import AdminUsersView
from pygame.surface import Surface


@pytest.fixture
def screen() -> Surface:
    pygame.init()
    surface = pygame.display.set_mode((600, 466))
    yield surface
    pygame.quit()


def test_admin_view_fits_minimum_window_and_confirms_shared_save_deletion(
    screen: Surface, monkeypatch: pytest.MonkeyPatch, i18n_service: object
) -> None:
    loaded = threading.Event()
    deleted = threading.Event()
    role_changed = threading.Event()

    class StubAdminService:
        def __init__(self, _auth: object) -> None:
            self.deleted: list[int] = []
            self.players = [
                AdminPlayer(1, "testplayer", True),
                AdminPlayer(2, "alice", False),
            ]

        def list_players(self) -> list[AdminPlayer]:
            loaded.set()
            return self.players.copy()

        def delete_player(self, player_id: int) -> None:
            self.deleted.append(player_id)
            self.players = [player for player in self.players if player.id != player_id]
            deleted.set()

        def set_admin_role(self, player_id: int, is_admin: bool) -> None:
            self.players = [
                AdminPlayer(player.id, player.username, is_admin)
                if player.id == player_id
                else player
                for player in self.players
            ]
            role_changed.set()

    monkeypatch.setattr(
        "ocd_app.view_models.AdminUsersViewModel.HttpAdminService", StubAdminService
    )
    IAuthService.instance().session.player = "testplayer"
    IAuthService.instance().session.is_admin = True
    view = make_view(screen, AdminUsersView)
    assert isinstance(view, AdminUsersView)
    assert loaded.wait(timeout=2)
    _wait_for_result(view.view_model)
    view.update(0)

    assert view._delete_button.rect.right <= screen.get_width()
    assert view._role_button.rect.right <= screen.get_width()
    view.view_model.players = [
        AdminPlayer(1, "testplayer", True),
        AdminPlayer(2, "alice", False),
    ]
    view.view_model.selected_id = 1
    view.view_model.password = "new-password"
    view.draw()
    assert view._delete_button.enabled is False

    view.view_model.selected_id = 2
    view.draw()
    assert view._delete_button.enabled is True
    assert view._role_button.label == view.i18n.getValue("admin_promote")
    view.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=view._role_button.rect.center
        )
    )
    assert role_changed.wait(timeout=2)
    _wait_for_result(view.view_model)
    view.update(0)
    assert next(player for player in view.view_model.players if player.id == 2).is_admin

    view.draw()
    view.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=view._role_button.rect.center
        )
    )
    assert role_changed.wait(timeout=2)
    _wait_for_result(view.view_model)
    view.update(0)
    assert not next(player for player in view.view_model.players if player.id == 2).is_admin

    view._ask_delete()
    assert view.view_model.confirming_delete is True
    assert view.view_model.status_key == "admin_demoted"

    view._delete_selected()
    assert deleted.wait(timeout=2)
    _wait_for_result(view.view_model)
    view.update(0)

    assert view.view_model.selected_id is None
    assert view.view_model.status_key == "admin_player_deleted"


def _wait_for_result(view_model: AdminUsersViewModel) -> None:
    deadline = time.monotonic() + 2
    while view_model._result is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert view_model._result is not None
