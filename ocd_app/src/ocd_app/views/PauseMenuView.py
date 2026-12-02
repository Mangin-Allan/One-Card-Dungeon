"""The pause menu, opened from the game: resume, save or quit."""

from collections.abc import Callable
from typing import ClassVar

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.PauseMenuViewModel import PauseMenuMessage, PauseMenuViewModel
from ocd_app.views.AbcView import AbcView
from pygame.rect import Rect
from pygame.surface import Surface


class PauseMenuView(AbcView):
    """
    The settings popup of the game, shown above the game view: resume, save and exit, or exit.

    Attributes:
        PANEL_SIZE (tuple[int, int]): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        theme (Theme): The colors and the fonts to draw with.
        view_model (PauseMenuViewModel): The content and the actions of the popup.
        backdrop (Surface): A copy of the screen when the popup is created: the game behind.
        veil (Surface): The translucent layer that darkens the game behind the popup.
        panel (Rect): The position and the size of the popup.
        buttons (list[Button]): The buttons of the popup, the first one is the primary action.

    Methods:
        handle_event(self, event: pygame.event.Event) -> None:
            Run the actions that match a pygame event, redraw when the hovered button changes.
        draw(self) -> None:
            Draw the backdrop, the veil and the popup.
    """

    PANEL_SIZE: tuple[int, int] = (400, 300)
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID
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
        screen_size = screen.get_size()
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = view_model
        self.backdrop: Surface = screen.copy()
        self.veil = Surface(screen_size, pygame.SRCALPHA)
        self.veil.fill((*self.theme.CHARBON, 200))
        self.panel = Rect((0, 0), self.PANEL_SIZE)
        self.panel.center = (screen_size[0] // 2, screen_size[1] // 2)


        button_models = [
            ButtonModel("resume", self.i18n.getValue("pause_resume"), True),
            ButtonModel("save_and_exit", self.i18n.getValue("pause_save_and_exit"), False),
            ButtonModel("exit", self.i18n.getValue("pause_exit"), False),
        ]
        actions: dict[str, Callable[[], None]] = {
            "resume": view_model.resume,
            "save_and_exit": view_model.save_and_exit,
            "exit": view_model.exit,
        }
        step = self.theme.BUTTON_HEIGHT + self.BUTTON_GAP
        first_top = self.panel.bottom - 32 - len(button_models) * step + self.BUTTON_GAP
        self.buttons: list[Button] = []
        for index, model in enumerate(button_models):
            rect = Rect(0, 0, self.panel.width - 2 * self.SIDE_MARGIN, self.theme.BUTTON_HEIGHT)
            rect.centerx = self.panel.centerx
            rect.top = first_top + index * step
            self.buttons.append(Button(rect, self.theme, model.label, actions[model.action], primary=model.primary))

        self.title = self.theme.get_font(32).render(self.i18n.getValue("pause_title"), False, self.theme.OS_CLAIR)
        self.title_rect = self.title.get_rect(center=(self.panel.centerx, self.panel.top + 40))
        super().__init__(screen, navigation_manager)

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Run the actions that match a pygame event.
        A click runs the action of the button, Escape resumes the game.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        if self.view_model.leave_if_ended():
            return
        if event.type == pygame.MOUSEMOTION:
            self.refresh_rects([button.rect for button in self.buttons if button.update_hover(event.pos)])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.buttons:
                if button.click(event.pos):
                    if self.navigation_manager.current_view is self:
                        self.refresh()  # the game was not saved: show why
                    break
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.view_model.resume()

    def draw(self) -> None:
        """
        Draw the backdrop, darkened by the veil, then the popup.
        The backdrop is drawn again each time, so the translucent veil never piles up.
        """
        self.screen.blit(self.backdrop, (0, 0))
        self.screen.blit(self.veil, (0, 0))
        pygame.draw.rect(self.screen, (0, 0, 0), self.panel.move(0, 4))
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, self.panel)
        pygame.draw.rect(self.screen, self.theme.GRIS_BORD, self.panel, 2)
        pygame.draw.rect(self.screen, self.theme.CUIVRE, (self.panel.left + 32, self.panel.top, self.panel.width - 64, 2))
        self.screen.blit(self.title, self.title_rect)
        if self.view_model.message is not PauseMenuMessage.NONE:
            message_text = self.i18n.getValue(self.MESSAGE_KEYS[self.view_model.message])
            message = self.theme.get_font(self.theme.GRID * 2).render(
                message_text, False, self.theme.ROUGE_HORREUR_CLAIR
            )
            self.screen.blit(message, message.get_rect(center=(self.panel.centerx, self.title_rect.bottom + 18)))
        for button in self.buttons:
            button.draw(self.screen)
