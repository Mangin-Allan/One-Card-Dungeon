from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.IAuthService import IAuthService


def test_the_test_account_can_log_in() -> None:
    assert FakeAuthService().login("testplayer", "testmdp") is AuthResult.OK


def test_a_wrong_password_is_refused() -> None:
    assert FakeAuthService().login("testplayer", "nope") is AuthResult.WRONG_CREDENTIALS


def test_an_unknown_pseudo_is_refused() -> None:
    assert FakeAuthService().login("ghost", "testmdp") is AuthResult.WRONG_CREDENTIALS


def test_a_registered_player_can_log_in() -> None:
    auth = FakeAuthService()

    assert auth.register("alice", "secret") is AuthResult.OK
    assert auth.login("alice", "secret") is AuthResult.OK


def test_a_taken_pseudo_can_not_be_registered() -> None:
    assert FakeAuthService().register("testplayer", "other") is AuthResult.PSEUDO_TAKEN


def test_a_login_opens_the_session() -> None:
    auth = FakeAuthService()

    auth.login("testplayer", "testmdp")

    assert auth.session.player == "testplayer"


def test_a_refused_login_keeps_the_session_closed() -> None:
    auth = FakeAuthService()

    auth.login("testplayer", "nope")

    assert auth.session.player is None


def test_the_service_is_shared() -> None:
    assert IAuthService.instance() is IAuthService.instance()
