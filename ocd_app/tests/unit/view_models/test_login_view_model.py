from collections.abc import Callable

import pytest
from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField
from ocd_app.view_models.LoginViewModel import LoginMessage, LoginViewModel


@pytest.fixture(autouse=True)
def request_now(monkeypatch: pytest.MonkeyPatch) -> None:
    """The request sent in a thread runs at once; its answer waits for the game loop (answer())."""
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(lambda job: job()))


def answer() -> None:
    """The game loop applies the answer of the API."""
    MainThreadExecutor.run_pending()


def make() -> tuple[LoginViewModel, Session]:
    auth = FakeAuthService()
    return LoginViewModel(auth), auth.session


def fill(view_model: LoginViewModel, pseudo: str, password: str) -> None:
    view_model.focus(LoginField.PSEUDO)
    view_model.type_text(pseudo)
    view_model.focus(LoginField.PASSWORD)
    view_model.type_text(password)


def test_the_screen_starts_on_login_with_the_pseudo_field() -> None:
    view_model, _ = make()

    assert view_model.mode.value is AuthMode.LOGIN
    assert view_model.focused.value is LoginField.PSEUDO
    assert view_model.pseudo.value == view_model.password.value == ""


def test_typed_text_goes_in_the_focused_field() -> None:
    view_model, _ = make()

    fill(view_model, "bob", "pw")

    assert view_model.pseudo.value == "bob"
    assert view_model.password.value == "pw"


def test_the_password_is_hidden() -> None:
    view_model, _ = make()
    fill(view_model, "bob", "abc")

    assert view_model.password_display.value == "***"


def test_tab_goes_to_the_next_field_and_back() -> None:
    view_model, _ = make()

    view_model.focus_next()
    assert view_model.focused.value is LoginField.PASSWORD
    view_model.focus_next()
    assert view_model.focused.value is LoginField.PSEUDO


def test_erase_removes_the_last_character() -> None:
    view_model, _ = make()
    view_model.type_text("bob")

    assert view_model.erase()
    assert view_model.pseudo.value == "bo"


def test_erase_in_an_empty_field_changes_nothing() -> None:
    view_model, _ = make()

    assert not view_model.erase()


def test_pseudo_is_limited_to_32_characters() -> None:
    view_model, _ = make()
    long_pseudo = "a" * 40

    view_model.type_text(long_pseudo)

    assert view_model.pseudo.value == "a" * 32
    assert LoginViewModel.MAX_PSEUDO_LENGTH == 32


def test_password_keeps_its_existing_length_limit() -> None:
    view_model, _ = make()
    view_model.focus(LoginField.PASSWORD)

    view_model.type_text("a" * 40)

    assert len(view_model.password.value) == LoginViewModel.MAX_PASSWORD_LENGTH


def test_control_characters_are_ignored() -> None:
    view_model, _ = make()

    assert not view_model.type_text("\r\t")
    assert view_model.pseudo.value == ""


def test_the_test_account_logs_in_and_opens_the_session() -> None:
    view_model, session = make()
    fill(view_model, "testplayer", "testmdp")

    assert view_model.submit()
    answer()
    assert session.player == "testplayer"
    assert view_model.message.value is LoginMessage.NONE


def test_wrong_credentials_show_a_message_and_clear_the_password() -> None:
    view_model, session = make()
    fill(view_model, "testplayer", "bad")

    assert view_model.submit()
    answer()
    assert view_model.message.value is LoginMessage.WRONG_CREDENTIALS
    assert view_model.password.value == ""
    assert session.player is None


def test_empty_fields_are_refused_before_asking_the_server() -> None:
    view_model, _ = make()

    assert not view_model.submit()
    assert view_model.message.value is LoginMessage.CREDENTIALS_REQUIRED


def test_register_creates_the_account_and_opens_the_session() -> None:
    view_model, session = make()
    view_model.toggle_mode()
    fill(view_model, "alice", "secret")

    assert view_model.mode.value is AuthMode.REGISTER
    assert view_model.submit()
    answer()
    assert session.player == "alice"


def test_register_with_a_taken_pseudo_shows_a_message() -> None:
    view_model, _ = make()
    view_model.toggle_mode()
    fill(view_model, "testplayer", "x")

    assert view_model.submit()
    answer()
    assert view_model.message.value is LoginMessage.PSEUDO_TAKEN


def test_switching_mode_clears_the_message() -> None:
    view_model, _ = make()
    view_model.submit()

    view_model.toggle_mode()

    assert view_model.message.value is LoginMessage.NONE


def test_without_service_the_shared_one_is_used() -> None:
    assert LoginViewModel().auth is IAuthService.instance()


def test_an_expired_session_is_told_once_on_the_login_screen() -> None:
    auth = FakeAuthService()
    auth.expire()

    assert LoginViewModel(auth).message.value is LoginMessage.SESSION_EXPIRED
    assert auth.session.expired is False
    assert LoginViewModel(auth).message.value is LoginMessage.NONE


def test_the_request_is_sent_in_the_background_without_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    # Hashing the password takes the API a while (Argon2): waiting for it froze the game.
    jobs: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(jobs.append))
    view_model, session = make()
    fill(view_model, "testplayer", "testmdp")

    assert view_model.submit()
    assert view_model.sending.value is True
    answer()
    assert view_model.sending.value is True  # no answer yet
    assert view_model.submit() is False  # one request at a time
    assert len(jobs) == 1

    jobs[0]()  # the API answers, in the thread of the request
    assert view_model.sending.value is True  # applied by the game loop, not by the thread
    answer()

    assert view_model.sending.value is False
    assert session.player == "testplayer"


def test_an_answer_that_comes_after_the_screen_left_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    jobs: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(jobs.append))
    navigation = Mock()
    view_model = LoginViewModel(FakeAuthService(), navigation)
    fill(view_model, "testplayer", "testmdp")
    view_model.submit()

    view_model.tasks.cancel()  # the screen is replaced (ComposedView.dispose)
    jobs[0]()
    answer()

    navigation.goto.assert_not_called()
    assert view_model.sending.value is True


def test_an_unreachable_server_shows_a_message(monkeypatch: pytest.MonkeyPatch) -> None:
    view_model, _ = make()
    monkeypatch.setattr(view_model.auth, "login", lambda pseudo, password: AuthResult.SERVER_UNREACHABLE)
    fill(view_model, "bob", "pw")
    view_model.submit()
    answer()

    assert view_model.message.value is LoginMessage.SERVER_UNREACHABLE


def test_once_logged_in_the_main_menu_opens() -> None:
    from unittest.mock import Mock

    from ocd_app.views.HomeView import HomeView

    navigation = Mock()
    view_model = LoginViewModel(FakeAuthService(), navigation)
    fill(view_model, "testplayer", "testmdp")
    view_model.submit()

    answer()

    navigation.goto.assert_called_once_with(HomeView)


def test_a_refused_login_stays_on_the_screen() -> None:
    from unittest.mock import Mock

    navigation = Mock()
    view_model = LoginViewModel(FakeAuthService(), navigation)
    fill(view_model, "testplayer", "bad")
    view_model.submit()

    answer()

    navigation.goto.assert_not_called()
    assert view_model.sending.value is False
