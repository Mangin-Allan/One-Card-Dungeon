from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.IAuthService import IAuthService
from ocd_app.services.IPartyService import IPartyService
from ocd_app.services.Session import Session
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel


def make() -> tuple[ProfilePopupViewModel, Session]:
    session = Session(player="testplayer")
    return ProfilePopupViewModel(FakePartyService(["testplayer", "alice", "bob", "alicia"]), session), session


def test_the_popup_lists_the_other_players_at_first() -> None:
    view_model, _ = make()

    assert view_model.results == ("alice", "bob", "alicia")


def test_typing_filters_the_players() -> None:
    view_model, _ = make()

    view_model.type_text("ali")

    assert view_model.results == ("alice", "alicia")


def test_erasing_widens_the_search_again() -> None:
    view_model, _ = make()
    view_model.type_text("z")

    view_model.erase()

    assert view_model.results == ("alice", "bob", "alicia")


def test_the_results_are_limited_to_what_fits_in_the_popup() -> None:
    view_model = ProfilePopupViewModel(FakePartyService([f"p{i}" for i in range(20)]), Session())

    assert len(view_model.results) == ProfilePopupViewModel.MAX_RESULTS


def test_inviting_a_player_creates_the_party() -> None:
    view_model, session = make()

    assert view_model.invite(1)
    assert session.partner == "bob"


def test_an_invalid_result_index_does_nothing() -> None:
    view_model, session = make()

    assert not view_model.invite(99)
    assert session.partner is None


def test_without_arguments_the_shared_services_are_used() -> None:
    view_model = ProfilePopupViewModel()

    assert view_model.party_service is IPartyService.instance()
    assert view_model.session is IAuthService.instance().session
