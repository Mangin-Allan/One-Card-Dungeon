from types import SimpleNamespace
from unittest.mock import Mock

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Session import Session
from ocd_app.services.Themes import Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.views.HomeView import HomeView
from ocd_app.views.LoginView import LoginView


def test_logout_button_dissolves_party_and_returns_to_login_even_when_request_fails(
    monkeypatch,
) -> None:
    pygame.init()
    try:
        auth = Mock(spec=IAuthService)
        auth.session = Session(player="Alice", partner="Bob")
        party_service = Mock(spec=IPartyService)
        party_service.party = {"members": ["Alice", "Bob"]}
        party_service.leave_party_and_wait.return_value = False
        navigation = Mock(spec=NavigationManager)

        monkeypatch.setattr(IAuthService, "instance", Mock(return_value=auth))
        monkeypatch.setattr(IPartyService, "instance", Mock(return_value=party_service))
        reset_party = Mock()
        monkeypatch.setattr(IPartyService, "reset", reset_party)

        view = HomeView.__new__(HomeView)
        view.navigation_manager = navigation
        view.view_model = SimpleNamespace(
            session=auth.session,
            profile_hovered=False,
        )
        view._loading = None
        view._invite_popup = None
        view._popup = None
        view._buttons = []
        theme = Theme()
        rect = HomeView.LOGOUT_BUTTON_RECT.copy()
        view._logout_button = Button(rect, theme, "LOG OUT", view._logout)

        view.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)
        )

        party_service.leave_party_and_wait.assert_called_once_with()
        auth.logout.assert_called_once_with()
        reset_party.assert_called_once_with()
        navigation.goto.assert_called_once_with(LoginView)
    finally:
        pygame.quit()
