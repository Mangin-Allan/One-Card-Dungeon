from collections.abc import Callable

import pygame
from ocd_app.services.Theme import Color, Theme
from ocd_app.surfaces.ButtonSurface import ButtonSurface
from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.EndGameViewModel import EndGameViewModel


class EndGameView:
    """
    The Victory / Defeat popup, shown above the in-game view.

    Attributes:
        PANEL_SIZE (tuple[int, int]): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        theme (Theme): The colors and the fonts to draw with.
        view_model (EndGameViewModel): The content of the popup.
        screen_size (tuple[int, int]): The size of the screen the popup is centered on.
        panel (pygame.Rect): The position and the size of the popup.
        buttons (list[tuple[str, ButtonSurface]]): The action and the button of each button.
        callbacks (dict[str, Callable[[], None]]): What to call for each action.
        veil (pygame.Surface): The translucent layer that darkens the view behind the popup.
        texts (list[tuple[pygame.Surface, pygame.Rect]]): The texts already rendered, with their position.

    Methods:
        handle_event(self, event: pygame.event.Event) -> None:
            Call the callbacks that match a pygame event.
        draw(self, screen: pygame.Surface) -> None:
            Draw the popup above what is already on the screen.
            The view behind has to be drawn again before each call: the veil is translucent
            and would pile up from one frame to the next.
    """

    PANEL_SIZE: tuple[int, int] = (480, 360)
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID

    def __init__(
        self,
        theme: Theme,
        screen_size: tuple[int, int],
        view_model: EndGameViewModel,
        on_replay: Callable[[], None],
        on_menu: Callable[[], None],
    ) -> None:
        """
        Create the popup.

        Args:
            theme (Theme): The colors and the fonts to draw with.
            screen_size (tuple[int, int]): The size of the screen the popup is centered on.
            view_model (EndGameViewModel): The content of the popup.
            on_replay (Callable[[], None]): Called when the player wants to play again.
            on_menu (Callable[[], None]): Called when the player wants to go back to the menu.
        """
        self.theme: Theme = theme
        self.view_model: EndGameViewModel = view_model
        self.callbacks: dict[str, Callable[[], None]] = {"replay": on_replay, "menu": on_menu}
        self.screen_size: tuple[int, int] = screen_size
        self.panel: pygame.Rect = pygame.Rect((0, 0), self.PANEL_SIZE)
        self.panel.center = (screen_size[0] // 2, screen_size[1] // 2)

        models: list[ButtonModel] = view_model.buttons
        step: int = theme.BUTTON_HEIGHT + self.BUTTON_GAP
        first_top: int = self.panel.bottom - 40 - len(models) * step
        self.buttons: list[tuple[str, ButtonSurface]] = []
        button_index: int
        model: ButtonModel
        for button_index, model in enumerate(models):
            rect: pygame.Rect = pygame.Rect(0, 0, self.panel.width - 2 * self.SIDE_MARGIN, theme.BUTTON_HEIGHT)
            rect.centerx = self.panel.centerx
            rect.top = first_top + button_index * step
            self.buttons.append((model.action, ButtonSurface(theme, model.label, rect, model.variant)))

        self.veil: pygame.Surface = pygame.Surface(screen_size, pygame.SRCALPHA)
        self.veil.fill((*theme.CHARBON, 200))

        # The view model never changes, so the texts are rendered only once.
        title_color: Color = theme.ROUILLE
        if view_model.won:
            title_color = theme.OS_CLAIR
        header: pygame.Surface = theme.get_font(14).render(view_model.header, False, theme.GRIS_TEXTE)
        title: pygame.Surface = theme.get_font(48).render(view_model.title, False, title_color)
        subtitle: pygame.Surface = theme.get_font(18).render(view_model.subtitle, False, theme.CUIVRE_TEXTE)
        self.texts: list[tuple[pygame.Surface, pygame.Rect]] = [
            (header, header.get_rect(topleft=(self.panel.left + 32, self.panel.top + 24))),
            (title, title.get_rect(center=(self.panel.centerx, self.panel.top + 100))),
            (subtitle, subtitle.get_rect(center=(self.panel.centerx, self.panel.top + 150))),
        ]

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Call the callbacks that match a pygame event.
        A click calls the action of the button, Enter or Space the primary action, Escape the menu.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        action: str
        button: ButtonSurface
        for action, button in self.buttons:
            if button.handle_event(event):
                self.callbacks[action]()
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.callbacks[self.buttons[0][0]]()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.callbacks["menu"]()

    def draw(self, screen: pygame.Surface) -> None:
        """
        Draw the popup above what is already on the screen, which is darkened.
        The view behind has to be drawn again before each call: the veil is translucent
        and would pile up from one frame to the next.

        Args:
            screen (pygame.Surface): The screen to draw on.
        """
        screen.blit(self.veil, (0, 0))

        pygame.draw.rect(screen, (0, 0, 0), self.panel.move(0, 4))
        pygame.draw.rect(screen, self.theme.FER_NOIR, self.panel)
        pygame.draw.rect(screen, self.theme.GRIS_BORD, self.panel, 2)
        accent: Color = self.theme.ROUILLE
        if self.view_model.won:
            accent = self.theme.VERT_DE_GRIS
        pygame.draw.rect(screen, accent, (self.panel.left + 32, self.panel.top, self.panel.width - 64, 2))

        text: pygame.Surface
        rect: pygame.Rect
        for text, rect in self.texts:
            screen.blit(text, rect)

        _action: str
        button: ButtonSurface
        for _action, button in self.buttons:
            button.draw(screen)
