from ocd_app.services.AuthService import AuthResult, FakeAuthService
from ocd_app.services.Session import Session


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


def test_a_new_session_has_no_player() -> None:
    assert Session().player is None


def test_a_session_keeps_the_logged_player_until_logout() -> None:
    session = Session()

    session.login("alice")
    assert session.player == "alice"

    session.logout()
    assert session.player is None
