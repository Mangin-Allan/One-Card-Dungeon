"""The popup shown at the end of the game (victory or defeat)."""

from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.TemporaryView import TemporaryView


class EndGameView(AbcView):
    """
    The Victory / Defeat popup, shown above what was on the screen when the game ended.

    Attributes:
        PANEL_SIZE (tuple[int, int]): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        theme (Theme): The colors and the fonts to draw with, shared through the navigation manager.
        view_model (EndGameViewModel): The content of the popup.
        backdrop (pygame.Surface): A copy of the screen when the popup is created: the view behind.
        panel (pygame.Rect): The position and the size of the popup.
        buttons (list[Button]): The buttons of the popup, the first one is the primary action.
        actions (dict[str, Callable[[], None]]): What to do for each action of the view model.
        veil (pygame.Surface): The translucent layer that darkens the view behind the popup.
        texts (list[tuple[pygame.Surface, pygame.Rect]]): The texts already rendered, with their position.

    Methods:
        handle_event(self, event: pygame.event.Event) -> None:
            Run the actions that match a pygame event, redraw when the hovered button changes.
        draw(self) -> None:
            Draw the backdrop, the veil and the popup.
    """

    PANEL_SIZE: tuple[int, int] = (480, 360)
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID

    def __init__(
        self,
        screen: pygame.Surface,
        navigation_manager: NavigationManager,
        won: bool,
        level: int,
        replay_view: ViewFactory | None = None,
    ) -> None:
        """
        Create the popup and draw it.

        Args:
            screen (pygame.Surface): The surface on which the view is displayed.
                What it shows now becomes the darkened background of the popup.
            navigation_manager (NavigationManager): The manager used to change view.
            won (bool): If the game is won.
            level (int): The index (starting at 0) of the level where the game ended.
        """
        screen_size: tuple[int, int] = screen.get_size()
        self.theme: Theme = navigation_manager.theme
        self.view_model: EndGameViewModel = EndGameViewModel(won, level)
        self.backdrop: pygame.Surface = screen.copy()
        self.actions: dict[str, Callable[[], None]] = {"replay": self._replay, "menu": self._menu}
        self.panel: pygame.Rect = pygame.Rect((0, 0), self.PANEL_SIZE)
        self.panel.center = (screen_size[0] // 2, screen_size[1] // 2)

        models: list[ButtonModel] = self.view_model.buttons
        step: int = self.theme.BUTTON_HEIGHT + self.BUTTON_GAP
        first_top: int = self.panel.bottom - 40 - len(models) * step
        self.buttons: list[Button] = []
        button_index: int
        model: ButtonModel
        for button_index, model in enumerate(models):
            rect: pygame.Rect = pygame.Rect(0, 0, self.panel.width - 2 * self.SIDE_MARGIN, self.theme.BUTTON_HEIGHT)
            rect.centerx = self.panel.centerx
            rect.top = first_top + button_index * step
            self.buttons.append(Button(rect, self.theme, model.label, self.actions[model.action], primary=model.primary))

        self.veil: pygame.Surface = pygame.Surface(screen_size, pygame.SRCALPHA)
        self.veil.fill((*self.theme.CHARBON, 200))

        # The view model never changes, so the texts are rendered only once.
        title_color: Color = self.theme.ROUILLE
        if won:
            title_color = self.theme.OS_CLAIR
        header: pygame.Surface = self.theme.get_font(14).render(self.view_model.header, False, self.theme.GRIS_TEXTE)
        title: pygame.Surface = self.theme.get_font(48).render(self.view_model.title, False, title_color)
        subtitle: pygame.Surface = self.theme.get_font(18).render(self.view_model.subtitle, False, self.theme.CUIVRE_TEXTE)
        self.texts: list[tuple[pygame.Surface, pygame.Rect]] = [
            (header, header.get_rect(topleft=(self.panel.left + 32, self.panel.top + 24))),
            (title, title.get_rect(center=(self.panel.centerx, self.panel.top + 100))),
            (subtitle, subtitle.get_rect(center=(self.panel.centerx, self.panel.top + 150))),
        ]
        self.replay_view: ViewFactory | None = replay_view
        super().__init__(screen, navigation_manager)

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Run the actions that match a pygame event.
        A click runs the action of the button, Enter or Space the primary action, Escape the menu.
        Only the buttons whose hover state changed are redrawn.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        if event.type == pygame.MOUSEMOTION:
            self.refresh_rects([button.rect for button in self.buttons if button.update_hover(event.pos)])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.buttons:
                if button.click(event.pos):
                    break
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.buttons[0].on_click()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._menu()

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
        accent: Color = self.theme.ROUILLE
        if self.view_model.won:
            accent = self.theme.VERT_DE_GRIS
        pygame.draw.rect(self.screen, accent, (self.panel.left + 32, self.panel.top, self.panel.width - 64, 2))

        text: pygame.Surface
        rect: pygame.Rect
        for text, rect in self.texts:
            self.screen.blit(text, rect)

        button: Button
        for button in self.buttons:
            button.draw(self.screen)

    def _replay(self) -> None:
        """Play again."""
        if self.replay_view is not None:
            self.navigation_manager.goto(self.replay_view)

    def _menu(self) -> None:
        """Go back to the main menu."""
        # No home view exists yet: it will replace this placeholder.
        self.navigation_manager.goto(TemporaryView)
