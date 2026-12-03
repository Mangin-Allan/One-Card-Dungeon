from unittest.mock import Mock

import pytest
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.HttpAdminService import (
    AdminPlayer,
    AdminRequestError,
    HttpAdminService,
)


def make_service(status: int = 200, body: object = None) -> tuple[HttpAdminService, Mock]:
    auth = FakeAuthService()
    auth.session.token = "admin-token"
    client = Mock()
    client.request.return_value = (status, body)
    return HttpAdminService(auth, client), client


def test_list_players_sends_admin_token_and_parses_public_fields() -> None:
    service, client = make_service(
        200, [{"id": 1, "username": "alice", "is_admin": False}]
    )

    assert service.list_players() == [AdminPlayer(1, "alice", False)]
    client.request.assert_called_once_with("GET", "/admin/users", None, "admin-token")


@pytest.mark.parametrize("method,args,expected", [
    ("set_password", (3, "new-password"), ("PUT", "/admin/users/3/password", {"password": "new-password"})),
    ("set_admin_role", (3, True), ("PUT", "/admin/users/3/role", {"is_admin": True})),
    ("delete_player", (3,), ("DELETE", "/admin/users/3", None)),
])
def test_admin_mutations_accept_empty_success_responses(
    method: str, args: tuple[object, ...], expected: tuple[object, ...]
) -> None:
    service, client = make_service(204)

    getattr(service, method)(*args)

    assert client.request.call_args.args[:3] == expected


def test_failed_admin_request_is_not_reported_as_success() -> None:
    service, _ = make_service(403, None)

    with pytest.raises(AdminRequestError) as error:
        service.list_players()

    assert error.value.status_code == 403
