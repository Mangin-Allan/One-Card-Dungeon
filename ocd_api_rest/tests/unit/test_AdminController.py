from unittest.mock import AsyncMock, MagicMock

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from ocd_api_rest.controllers.AdminController import AdminController
from ocd_api_rest.dtos.AdminPlayerDTOOut import AdminPlayerDTOOut
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.shared.AuthManager import AuthManager
import ocd_api_rest.shared.CurrentPlayer as current_player_module


def test_admin_routes_require_a_persisted_admin_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = AuthManager("test-secret")
    monkeypatch.setattr(AuthManager, "_instance", manager)
    repository = MagicMock()
    repository.get = AsyncMock(return_value=Player(
        id=7, username="admin", pwd_hash="hash", is_admin=True
    ))
    monkeypatch.setattr(
        current_player_module, "UserAuthRepository", lambda: repository
    )
    service = MagicMock()
    service.get_admin_players = AsyncMock(return_value=[
        AdminPlayerDTOOut(id=7, username="admin", is_admin=True)
    ])
    monkeypatch.setattr(AdminController, "_service", service)
    app = FastAPI()
    app.include_router(AdminController.router, prefix="/admin")
    client = TestClient(app)
    token = manager.create_acces_token("7")

    assert client.get("/admin/users").status_code == 401
    response = client.get(
        "/admin/users", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json() == [{"id": 7, "username": "admin", "is_admin": True}]
    service.get_admin_players.assert_awaited_once()


def test_regular_player_cannot_access_admin_routes(monkeypatch: pytest.MonkeyPatch) -> None:
    manager = AuthManager("test-secret")
    monkeypatch.setattr(AuthManager, "_instance", manager)
    repository = MagicMock()
    repository.get = AsyncMock(return_value=Player(
        id=7, username="alice", pwd_hash="hash", is_admin=False
    ))
    monkeypatch.setattr(
        current_player_module, "UserAuthRepository", lambda: repository
    )
    service = MagicMock()
    monkeypatch.setattr(AdminController, "_service", service)
    app = FastAPI()
    app.include_router(AdminController.router, prefix="/admin")
    client = TestClient(app)
    token = manager.create_acces_token("7")

    response = client.get(
        "/admin/users", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    service.get_admin_players.assert_not_called()


def test_admin_can_set_password_and_delete_accounts(monkeypatch: pytest.MonkeyPatch) -> None:
    manager = AuthManager("test-secret")
    monkeypatch.setattr(AuthManager, "_instance", manager)
    repository = MagicMock()
    repository.get = AsyncMock(return_value=Player(
        id=7, username="admin", pwd_hash="hash", is_admin=True
    ))
    monkeypatch.setattr(
        current_player_module, "UserAuthRepository", lambda: repository
    )
    service = MagicMock()
    service.change_password = AsyncMock()
    service.set_admin_role = AsyncMock()
    service.delete_player = AsyncMock()
    monkeypatch.setattr(AdminController, "_service", service)
    app = FastAPI()
    app.include_router(AdminController.router, prefix="/admin")
    client = TestClient(app)
    token = manager.create_acces_token("7")
    headers = {"Authorization": f"Bearer {token}"}

    password_response = client.put(
        "/admin/users/9/password", json={"password": "new-password"}, headers=headers
    )
    role_response = client.put(
        "/admin/users/9/role", json={"is_admin": True}, headers=headers
    )
    delete_response = client.delete("/admin/users/9", headers=headers)

    assert password_response.status_code == 204
    assert role_response.status_code == 204
    assert delete_response.status_code == 204
    service.change_password.assert_awaited_once_with(9, "new-password")
    service.set_admin_role.assert_awaited_once_with(9, True, 7)
    service.delete_player.assert_awaited_once_with(9, 7)


def test_last_admin_cannot_be_demoted_through_api(monkeypatch: pytest.MonkeyPatch) -> None:
    manager = AuthManager("test-secret")
    monkeypatch.setattr(AuthManager, "_instance", manager)
    repository = MagicMock()
    repository.get = AsyncMock(return_value=Player(
        id=7, username="admin", pwd_hash="hash", is_admin=True
    ))
    monkeypatch.setattr(
        current_player_module, "UserAuthRepository", lambda: repository
    )
    service = MagicMock()
    from ocd_api_rest.services.UserAuthService import PlayerAdminActionError

    service.set_admin_role = AsyncMock(
        side_effect=PlayerAdminActionError("The last administrator cannot be demoted")
    )
    monkeypatch.setattr(AdminController, "_service", service)
    app = FastAPI()
    app.include_router(AdminController.router, prefix="/admin")
    client = TestClient(app)
    token = manager.create_acces_token("7")

    response = client.put(
        "/admin/users/9/role",
        json={"is_admin": False},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
