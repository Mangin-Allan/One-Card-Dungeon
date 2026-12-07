"""The pause menu, opened from the game: resume, save or quit."""

from typing import ClassVar

import pygame
from pygame.event import Event
from pygame.surface import Surface

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Picture import Picture
from ocd_app.ui.controls.PopupFrame import PopupFrame
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.PauseMenuViewModel import PauseMenuMessage, PauseMenuViewModel
from ocd_app.views.ComposedView import ComposedView


class PauseMenuView(ComposedView):
    """
    The settings popup of the game, shown above the game view: resume, save and exit, or exit.

    The view only describes the popup; the message follows the view model, the buttons redraw
    themselves on hover, and Escape resumes the game.

    Attributes:
        PANEL_SIZE (tuple[int, int]): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        theme (Theme): The colors and the fonts to draw with.
        view_model (PauseMenuViewModel): The content and the actions of the popup.
        game (Surface): The game as it was when the popup opened, without the veil: the source of
            the backdrop, kept to build it again when the screen changes shape.
        backdrop (Surface): The game behind the popup, fitted to the screen and darkened.
        buttons (list[ButtonNode]): The buttons of the popup, the first one is the primary action.
    """

    PANEL_SIZE: tuple[int, int] = (400, 300)
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID
    VEIL_ALPHA: int = 200
    MESSAGE_KEYS: ClassVar[dict[PauseMenuMessage, str]] = {
        PauseMenuMessage.SAVE_FAILED: "pause_save_failed",
    }

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        view_model: PauseMenuViewModel,
    ) -> None:
        """
        Create the popup and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
                What it shows now becomes the darkened background of the popup.
            navigation_manager (NavigationManager): The manager used to change view.
            view_model (PauseMenuViewModel): The content and the actions of the popup.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = view_model
        self.game: Surface = screen.copy()
        self.backdrop: Surface = self._make_backdrop(screen.get_size())
        self._backdrop_picture = Picture(self.backdrop)
        self.buttons: list[ButtonNode] = []
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The darkened game, the popup in the middle, and Escape to resume."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        self.buttons = [
            ButtonNode(theme, text("pause_resume"), vm.resume, primary=True),
            ButtonNode(theme, text("pause_save_and_exit"), vm.save_and_exit),
            ButtonNode(theme, text("pause_exit"), vm.exit),
        ]
        width, height = self.PANEL_SIZE
        return Node(children=[
            self._backdrop_picture,
            Align(
                PopupFrame(theme, width=width, height=height, children=[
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
                ]),
                anchor="center",
            ),
            Shortcut(pygame.K_ESCAPE, vm.resume),
        ])

    def _message_text(self, message: PauseMenuMessage) -> str:
        """The text of a message of the view model (nothing for NONE)."""
        key = self.MESSAGE_KEYS.get(message)
        return "" if key is None else self.i18n.getValue(key)

    def handle_event(self, event: Event) -> None:
        """Go back to the main menu if the other player has left the game, otherwise let the tree act."""
        if self.view_model.leave_if_ended():
            return
        super().handle_event(event)

    def resize(self, screen: Surface) -> bool:
        """
        Keep the popup on a screen of another shape: the backdrop is made again from the game.

        The popup must not be created again: it would take the new screen, which already shows
        the popup and its veil, as the game behind, and darken it once more.
        """
        self.backdrop = self._make_backdrop(screen.get_size())
        self._backdrop_picture.set_surface(self.backdrop)
        return super().resize(screen)

    def _make_backdrop(self, size: tuple[int, int]) -> Surface:
        """
        The game scaled to cover a screen (centered, keeping its proportions), then darkened.
        The veil is blended once: one blit per drawing instead of two full screen ones.
        """
        game_width, game_height = self.game.get_size()
        scale = max(size[0] / game_width, size[1] / game_height)
        scaled_size = (max(1, round(game_width * scale)), max(1, round(game_height * scale)))
        scaled = self.game if scaled_size == self.game.get_size() else pygame.transform.smoothscale(self.game, scaled_size)
        backdrop = Surface(size)
        backdrop.blit(scaled, scaled.get_rect(center=backdrop.get_rect().center))
        veil = Surface(size, pygame.SRCALPHA)
        veil.fill((*self.theme.CHARBON, self.VEIL_ALPHA))
        backdrop.blit(veil, (0, 0))
        return backdrop
