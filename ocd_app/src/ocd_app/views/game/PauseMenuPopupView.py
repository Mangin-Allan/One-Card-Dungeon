"""The pause menu, opened from the game: resume, save or quit."""

from __future__ import annotations

from typing import ClassVar

import pygame
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.PauseMenuViewModel import PauseMenuMessage, PauseMenuViewModel
from ocd_app.views.PopupView import PopupView


class PauseMenuPopupView(PopupView[PauseMenuViewModel]):
    """
    The popup opened by the gear of the game, over the game screen: resume, save and exit, or exit.

    The message follows the view model, the buttons redraw themselves on hover, and Escape resumes
    the game.

    Attributes:
        WIDTH, HEIGHT (int): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        buttons (list[ButtonNode]): The buttons of the popup, the first one is the primary action.
    """

    WIDTH: int = 400
    HEIGHT: int = 300
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID
    MESSAGE_KEYS: ClassVar[dict[PauseMenuMessage, str]] = {
        PauseMenuMessage.SAVE_FAILED: "pause_save_failed",
    }

    def __init__(self, theme: Theme, view_model: PauseMenuViewModel) -> None:
        """
        Create the popup.

        Args:
            theme (Theme): The graphic charter.
            view_model (PauseMenuViewModel): The content and the actions of the popup.
        """
        self.i18n = InternationalisationService.getInstance()
        super().__init__(theme, view_model)

    def compose(self) -> Node:
        """The title and the message at the top, the three buttons at the bottom, and Escape to resume."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        self.buttons = [
            ButtonNode(theme, text("pause_resume"), vm.resume, primary=True),
            ButtonNode(theme, text("pause_save_and_exit"), vm.save_and_exit),
            ButtonNode(theme, text("pause_exit"), vm.exit),
        ]
        return Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.CUIVRE_CLAIR,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT,
            children=[
                Column(padding=Insets(top=2 * theme.GRID), gap=theme.GRID // 2, children=[
                    Label(theme, text("pause_title"), size=32, color=theme.OS_CLAIR, height=48),
                    Label(
                        theme,
                        vm.message.map(self._message_text),
                        size=2 * theme.GRID,
                        color=theme.ROUGE_HORREUR_CLAIR,
                        height=20,
                    ),
                ]),
                Column(
                    padding=Insets(self.SIDE_MARGIN, 0, self.SIDE_MARGIN, 4 * theme.GRID),
                    gap=self.BUTTON_GAP,
                    children=[Spacer(), *self.buttons],
                ),
                Shortcut(pygame.K_ESCAPE, vm.resume),
            ],
        )

    def _message_text(self, message: PauseMenuMessage) -> str:
        """The text of a message of the view model (nothing for NONE)."""
        key = self.MESSAGE_KEYS.get(message)
        return "" if key is None else self.i18n.getValue(key)
