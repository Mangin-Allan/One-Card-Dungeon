"""The leaderboard screen. There is no database yet: it only shows its empty table."""

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.ListBox import ListBox
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.TextRow import TextRow
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.view_models.LeaderboardViewModel import LeaderboardViewModel
from ocd_app.views.ComposedView import ComposedView
from pygame.surface import Surface


class LeaderboardView(ComposedView):
    """
    The leaderboard screen: a title, the table of the scores and a back button (or Escape).

    Attributes:
        MARGIN (int): The space between the border of the window and the content.
        HEADER_HEIGHT (int): The height of the zone of the title.
        TABLE_WIDTH (int): The greatest width of the table.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (LeaderboardViewModel): The state shown by the screen.
        table (Panel): The table of the scores.
        empty_message (Label): Shown in the table while there is no score.
        back_button (ButtonNode): Go back to the main menu.
    """

    MARGIN: int = 32
    HEADER_HEIGHT: int = 112
    TABLE_WIDTH: int = 560

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = LeaderboardViewModel(navigation_manager)
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The back button and the title, then the table."""
        theme, vm, i18n = self.theme, self.view_model, self.i18n.getValue
        grid = theme.GRID
        self.back_button = ButtonNode(theme, "<", vm.back, width=64, height=56)
        self.empty_message = Label(
            theme,
            i18n("leader_board_no_score"),
            size=3 * grid,
            color=theme.GRIS_TEXTE,
            visible=vm.entries.map(lambda entries: not entries),
        )
        self.table = Panel(
            theme,
            fill=theme.BOIS_SOMBRE,
            border=theme.CUIVRE,
            width=self.TABLE_WIDTH,
            children=[
                ListBox(vm.entries.map(lambda entries: tuple(TextRow(theme, entry) for entry in entries))),
                self.empty_message,
            ],
        )
        return Decor(theme, children=[
            Align(
                Label(theme, i18n("leader_board_title"), size=5 * grid, color=theme.OS_CLAIR, height=68),
                anchor="top",
                margin=Insets(top=self.MARGIN),
            ),
            Align(self.back_button, anchor="top-left", margin=Insets.all(self.MARGIN)),
            Align(
                self.table,
                anchor="top",
                margin=Insets(self.MARGIN, self.HEADER_HEIGHT + 16, self.MARGIN, self.MARGIN),
            ),
            Shortcut(pygame.K_ESCAPE, vm.back),
        ])
