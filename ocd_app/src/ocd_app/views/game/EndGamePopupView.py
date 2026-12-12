"""The popup shown at the end of the game (victory or defeat)."""

from __future__ import annotations

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.PopupView import PopupView


class EndGamePopupView(PopupView[EndGameViewModel]):
    """
    The Victory / Defeat popup, over the game screen as it was when the game ended.

    While the player waits for player 1 (online multiplayer), a text says so instead of the
    buttons, and an icon at the top right leaves the party. Otherwise, Enter or Space plays again
    and Escape goes back to the main menu.

    Attributes:
        WIDTH, HEIGHT (int): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        BUTTONS_BOTTOM (int): The space between the last button and the bottom of the popup.
        WAITING_BOTTOM (int): The space between the waiting text and the bottom of the popup.
        LEAVE_SIZE, LEAVE_ICON_SIZE (int): The size of the button that leaves the party, and of its icon.
        buttons (list[ButtonNode]): The buttons of the popup, the first one is the primary action.
        leave_button (ButtonNode): The icon that leaves the party, shown to a player who waits.
    """

    WIDTH: int = 480
    HEIGHT: int = 360
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID
    BUTTONS_BOTTOM: int = 5 * Theme.GRID + BUTTON_GAP
    WAITING_BOTTOM: int = 58
    LEAVE_SIZE: int = 40
    LEAVE_ICON_SIZE: int = 24

    def __init__(self, theme: Theme, view_model: EndGameViewModel) -> None:
        """
        Create the popup.

        Args:
            theme (Theme): The graphic charter.
            view_model (EndGameViewModel): The content and the actions of the popup.
        """
        self.i18n = InternationalisationService.getInstance()
        super().__init__(theme, view_model)

    def compose(self) -> Node:
        """The texts of the outcome, the buttons (or what is waited for), and the shortcuts."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        outcome = "victory" if vm.won else "defeat"
        self.buttons = [
            ButtonNode(
                theme, text("end_game_play_again" if vm.won else "end_game_try_again"), vm.replay, primary=True
            ),
            ButtonNode(theme, text("end_game_main_menu"), vm.menu),
        ]
        self.leave_button = ButtonNode(
            theme,
            "",
            vm.leave_party,
            icon=self._leave_icon(),
            width=self.LEAVE_SIZE,
            height=self.LEAVE_SIZE,
            visible=vm.waits_for_player_one,
        )
        return Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.VERT_DE_GRIS if vm.won else theme.ROUILLE,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT,
            children=[
                Column(padding=Insets(32, 24, 32, 0), children=[
                    Label(
                        theme, text(f"end_game_header_{outcome}"),
                        size=14, color=theme.GRIS_TEXTE, align="left", height=20,
                    ),
                    Spacer(height=24),
                    Label(
                        theme, text(f"end_game_title_{outcome}"),
                        size=48, color=theme.OS_CLAIR if vm.won else theme.ROUILLE, height=64,
                    ),
                    Spacer(height=6),
                    Label(theme, self._subtitle(), size=18, color=theme.CUIVRE_TEXTE, height=24),
                ]),
                Column(
                    padding=Insets(self.SIDE_MARGIN, 0, self.SIDE_MARGIN, self.BUTTONS_BOTTOM),
                    gap=self.BUTTON_GAP,
                    visible=not vm.waits_for_player_one,
                    children=[Spacer(), *self.buttons],
                ),
                Align(
                    Label(
                        theme,
                        text("end_game_waiting_for_player_one") if vm.waits_for_player_one else "",
                        size=18,
                        color=theme.GRIS_TEXTE,
                        height=24,
                    ),
                    anchor="bottom",
                    margin=Insets(bottom=self.WAITING_BOTTOM),
                ),
                Align(self.leave_button, anchor="top-right", margin=Insets.all(2 * theme.GRID)),
                Shortcut((pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE), vm.replay),
                Shortcut(pygame.K_ESCAPE, vm.menu),
            ],
        )

    def _subtitle(self) -> str:
        """The levels cleared (victory) or the level of the death (defeat)."""
        vm, text = self.view_model, self.i18n.getValue
        if vm.won:
            key = "end_game_victory_singular" if vm.level == 0 else "end_game_victory_plural"
            return text(key).format(levels=vm.level + 1)
        return text("end_game_defeat_subtitle").format(level=vm.level + 1)

    def _leave_icon(self) -> pygame.Surface:
        """The logout picture of the assets, at the size of the icon."""
        raw = AssetManager.instance().get("logout")
        if raw is None:
            raise FileNotFoundError("L'asset 'logout' est introuvable dans l'AssetManager.")
        return pygame.transform.scale(raw.convert_alpha(), (self.LEAVE_ICON_SIZE, self.LEAVE_ICON_SIZE))
