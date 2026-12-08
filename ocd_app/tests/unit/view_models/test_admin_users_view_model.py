import time

from ocd_app.services.HttpAdminService import AdminPlayer
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.view_models.AdminUsersViewModel import AdminUsersViewModel


class StubAdminService:
    def __init__(self) -> None:
        self.players = [
            AdminPlayer(1, "admin", True),
            AdminPlayer(2, "alice", False),
        ]
        self.password_updates: list[tuple[int, str]] = []
        self.role_updates: list[tuple[int, bool]] = []
        self.deleted: list[int] = []

    def list_players(self) -> list[AdminPlayer]:
        return self.players.copy()

    def set_password(self, player_id: int, password: str) -> None:
        self.password_updates.append((player_id, password))

    def set_admin_role(self, player_id: int, is_admin: bool) -> None:
        self.role_updates.append((player_id, is_admin))
        self.players = [
            AdminPlayer(player.id, player.username, is_admin)
            if player.id == player_id
            else player
            for player in self.players
        ]

    def delete_player(self, player_id: int) -> None:
        self.deleted.append(player_id)
        self.players = [player for player in self.players if player.id != player_id]


def make_view_model() -> tuple[AdminUsersViewModel, StubAdminService]:
    auth = IAuthService.instance()
    auth.session.player = "admin"
    auth.session.is_admin = True
    service = StubAdminService()
    view_model = AdminUsersViewModel(auth=auth, service=service)
    _wait_for_result(view_model)
    assert view_model.update()
    return view_model, service


def test_admin_view_model_loads_players_and_checks_allowed_actions() -> None:
    view_model, _ = make_view_model()

    assert [player.username for player in view_model.players.value] == ["admin", "alice"]
    assert view_model.selected_player is None
    assert not view_model.can_delete.value

    view_model.select_row(1)

    assert view_model.selected_player == view_model.players.value[1]
    assert view_model.can_delete.value
    assert view_model.can_toggle_admin_role.value
    assert view_model.role_button_key.value == "admin_promote"


def test_admin_view_model_promotes_and_demotes_selected_account() -> None:
    view_model, service = make_view_model()
    view_model.select_row(1)

    assert view_model.toggle_admin_role()
    _wait_for_result(view_model)
    assert view_model.update()
    assert service.role_updates == [(2, True)]
    assert view_model.selected_player is not None
    assert view_model.selected_player.is_admin
    assert view_model.role_button_key.value == "admin_demote"

    assert view_model.toggle_admin_role()
    _wait_for_result(view_model)
    assert view_model.update()
    assert service.role_updates == [(2, True), (2, False)]
    assert view_model.selected_player is not None
    assert not view_model.selected_player.is_admin


def test_admin_view_model_protects_self_and_last_admin() -> None:
    view_model, _ = make_view_model()

    view_model.select_row(0)
    assert not view_model.can_delete.value
    assert not view_model.can_toggle_admin_role.value
    assert not view_model.ask_delete()
    assert not view_model.delete_selected()

    view_model.players.value = (view_model.players.value[0],)
    view_model.selected_id.value = 1
    assert not view_model.can_toggle_admin_role.value


def test_admin_view_model_handles_password_entry_and_update() -> None:
    view_model, service = make_view_model()
    view_model.select_row(1)

    assert view_model.type_password("new-password-too-long")
    assert len(view_model.password.value) == view_model.MAX_PASSWORD_LENGTH
    assert view_model.can_set_password.value
    assert view_model.erase_password()
    assert view_model.set_password()
    _wait_for_result(view_model)
    assert view_model.update()
    assert service.password_updates == [(2, "new-password-to")]
    assert view_model.password.value == ""
    assert view_model.status_key.value == "admin_password_changed"


def test_admin_view_model_confirms_and_deletes_selected_player() -> None:
    view_model, service = make_view_model()
    view_model.select_row(1)

    assert view_model.ask_delete()
    assert view_model.confirming_delete.value
    assert view_model.cancel_delete()
    assert not view_model.confirming_delete.value
    assert view_model.ask_delete()
    assert view_model.delete_selected()
    _wait_for_result(view_model)
    assert view_model.update()

    assert service.deleted == [2]
    assert view_model.selected_id.value is None
    assert view_model.status_key.value == "admin_player_deleted"


def _wait_for_result(view_model: AdminUsersViewModel) -> None:
    deadline = time.monotonic() + 2
    while view_model._result is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert view_model._result is not None


def test_admin_view_model_tells_the_status_line_what_happens() -> None:
    view_model, _ = make_view_model()
    view_model.select_row(1)

    assert view_model.status.value == ("admin_loaded", None)
    view_model.ask_delete()
    assert view_model.status.value == ("admin_delete_warning", None)
    view_model.delete_selected()
    assert view_model.status.value == ("admin_delete_warning", None)  # until the API answers
    _wait_for_result(view_model)
    view_model.update()
    assert view_model.status.value == ("admin_player_deleted", None)


def test_admin_view_model_shows_the_status_of_a_failed_request() -> None:
    from ocd_app.services.HttpAdminService import AdminRequestError

    view_model, service = make_view_model()
    view_model.select_row(1)

    def refuse(player_id: int, is_admin: bool) -> None:
        raise AdminRequestError(403)

    service.set_admin_role = refuse  # type: ignore[method-assign]
    assert view_model.toggle_admin_role()
    _wait_for_result(view_model)
    assert view_model.update()

    assert view_model.status.value == ("admin_request_failed", 403)
    assert view_model.busy.value is False


def test_escape_cancels_the_deletion_then_leaves_the_screen() -> None:
    from unittest.mock import Mock

    view_model, _ = make_view_model()
    navigation = Mock()
    view_model.navigation_manager = navigation
    view_model.select_row(1)
    view_model.ask_delete()

    view_model.escape()
    assert view_model.confirming_delete.value is False
    navigation.goto.assert_not_called()

    view_model.escape()
    navigation.goto.assert_called_once()
