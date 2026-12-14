"""The popup that confirms the deletion of a save, on the Load Game screen."""

from __future__ import annotations

import pygame
from ocd_app.components.TextLayout import truncate_text
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.DeleteSavePopupViewModel import DeleteSavePopupViewModel
from ocd_app.views.PopupView import PopupView


class DeleteSavePopupView(PopupView[DeleteSavePopupViewModel]):
    """
    The save to delete (a long name is shortened), and two buttons: keep it, the primary action,
    or delete it. Escape keeps it.

    Attributes:
        WIDTH, HEIGHT (int): The size of the popup.
        name (str): The save as the row of the list shows it (its title, its kind and its time).
        cancel_button, delete_button (ButtonNode): The answers.
    """

    WIDTH: int = 420
    HEIGHT: int = 200

    def __init__(self, theme: Theme, view_model: DeleteSavePopupViewModel, name: str) -> None:
        """
        Create the popup.

        Args:
            theme (Theme): The graphic charter.
            view_model (DeleteSavePopupViewModel): The save to delete, and the answers.
            name (str): The save as the row of the list shows it.
        """
        self.i18n = InternationalisationService.getInstance()
        self.name = name
        super().__init__(theme, view_model)

    def compose(self) -> Node:
        """The title, the name of the save, then the two answers."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        name_size = 2 * theme.GRID
        name = truncate_text(self.name, theme.get_font(name_size), self.WIDTH - 48)
        self.cancel_button = ButtonNode(theme, text("load_cancel"), vm.cancel, primary=True)
        self.delete_button = ButtonNode(theme, text("load_delete"), vm.confirm)
        return Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.ROUILLE,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT,
            children=[
                Column(padding=Insets(24, 20, 24, 24), children=[
                    Label(
                        theme, text("load_delete_confirm_title"),
                        size=3 * theme.GRID, min_size=2 * theme.GRID, color=theme.OS_CLAIR, height=32,
                    ),
                    Spacer(height=8),
                    Label(theme, name, size=name_size, color=theme.CUIVRE_TEXTE, height=24),
                    Spacer(),
                    Row(height=theme.BUTTON_HEIGHT, gap=24, children=[self.cancel_button, self.delete_button]),
                ]),
                Shortcut(pygame.K_ESCAPE, vm.cancel),
            ],
        )
