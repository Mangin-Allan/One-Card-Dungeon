# pyright: reportPrivateUsage=false

from datetime import timedelta

import jwt
import pytest
from ocd_api_rest.shared.AuthManager import AuthManager


@pytest.fixture
def manager() -> AuthManager:
    return AuthManager("test-secret")


@pytest.fixture(autouse=True)
def reset_singleton(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(AuthManager, "_instance", None)


def test_get_instance_reads_secret_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_SECRET_KEY", "env-secret")

    instance = AuthManager.getInstance()

    assert instance.secret_key == "env-secret"
    assert AuthManager.getInstance() is instance


def test_get_instance_requires_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AUTH_SECRET_KEY", raising=False)

    with pytest.raises(OSError):
        AuthManager.getInstance()


def test_hash_password_is_salted(manager: AuthManager) -> None:
    first = manager.hash_password("pw")
    second = manager.hash_password("pw")

    assert first != second
    assert first.startswith("$argon2")


def test_passwords_are_hashed_with_the_light_argon2_settings(manager: AuthManager) -> None:
    assert "$argon2id$v=19$m=19456,t=2,p=1$" in manager.hash_password("pw")


def test_verify_password_accepts_right_password(manager: AuthManager) -> None:
    assert manager.verify_password("pw", manager.hash_password("pw"))


def test_verify_password_rejects_wrong_password(manager: AuthManager) -> None:
    assert not manager.verify_password("other", manager.hash_password("pw"))


def test_token_round_trip(manager: AuthManager) -> None:
    token = manager.create_acces_token("42")

    assert manager.decode_token(token) == "42"


def test_decode_token_rejects_other_secret(manager: AuthManager) -> None:
    token = AuthManager("other-secret").create_acces_token("42")

    with pytest.raises(ValueError):
        manager.decode_token(token)


def test_decode_token_rejects_expired_token(
    manager: AuthManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(AuthManager, "ACCESS_TOKEN_LIFETIME", timedelta(seconds=-1))
    token = manager.create_acces_token("42")

    with pytest.raises(ValueError):
        manager.decode_token(token)


def test_decode_token_rejects_token_without_subject(manager: AuthManager) -> None:
    token = jwt.encode(
        {"foo": "bar"}, "test-secret", algorithm="HS256"
    )

    with pytest.raises(ValueError):
        manager.decode_token(token)


def test_decode_token_rejects_garbage(manager: AuthManager) -> None:
    with pytest.raises(ValueError):
        manager.decode_token("not-a-token")


def test_refresh_tokens_are_random_and_long() -> None:
    first, second = AuthManager.create_refresh_token(), AuthManager.create_refresh_token()

    assert first != second
    assert len(first) >= 40


def test_a_refresh_token_is_stored_as_a_stable_hash() -> None:
    token = AuthManager.create_refresh_token()

    hashed = AuthManager.hash_refresh_token(token)

    assert hashed == AuthManager.hash_refresh_token(token)
    assert token not in hashed
    assert len(hashed) == 64


def test_the_access_token_is_shorter_than_the_refresh_token() -> None:
    assert AuthManager.ACCESS_TOKEN_LIFETIME < AuthManager.REFRESH_TOKEN_LIFETIME
