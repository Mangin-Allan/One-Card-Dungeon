"""A screen that shows a single popup, to test a popup view as a screen of the app shows it."""

from typing import Any

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.ui.Node import Node
from ocd_app.views.ComposedView import ComposedView
from ocd_app.views.PopupView import PopupView
from pygame.surface import Surface


class PopupScreen(ComposedView):
    """
    A screen whose only content is a popup, over the darkened background of the screens, as the
    game screen shows its popups (``PopupHost(popup, veil=True)``): the redraws and the disposal of
    the popup are those of the app.

    Attributes:
        popup (PopupView[Any]): The popup shown.
    """

    def __init__(self, screen: Surface, navigation_manager: NavigationManager, popup: PopupView[Any]) -> None:
        self.popup = popup
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        return Decor(self.popup.theme, children=[PopupHost(self.popup, veil=True)])
