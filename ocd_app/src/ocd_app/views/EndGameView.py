"""The popup shown at the end of the game (victory or defeat)."""

from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Color, Theme
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_app.view_models.EndGameViewModel import EndGameViewModel, EndGameWaitingStatus
from ocd_app.views.AbcView import AbcView
from ocd_app.views.GameView import NETWORK_STATE_UPDATED
from pygame.rect import Rect
from pygame.surface import Surface


class EndGameView(AbcView):
    """
    The Victory / Defeat popup, shown above what was on the screen when the game ended.

    Attributes:
        PANEL_SIZE (tuple[int, int]): The size of the popup.
        SIDE_MARGIN (int): The space between the popup and its buttons, on each side.
        BUTTON_GAP (int): The space between two buttons.
        theme (Theme): The colors and the fonts to draw with, shared through the navigation manager.
        view_model (EndGameViewModel): The content of the popup.
        backdrop (Surface): A copy of the screen when the popup is created: the view behind.
        panel (Rect): The position and the size of the popup.
        buttons (list[Button]): The buttons of the popup, the first one is the primary action.
        actions (dict[str, Callable[[], None]]): What to do for each action of the view model.
        veil (Surface): The translucent layer that darkens the view behind the popup.
        texts (list[tuple[Surface, Rect]]): The texts already rendered, with their position.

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
        screen: Surface,
        navigation_manager: NavigationManager,
        won: bool,
        level: int,
        game_manager: IGameManagerService | None = None,
    ) -> None:
        """
        Create the popup and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
                What it shows now becomes the darkened background of the popup.
            navigation_manager (NavigationManager): The manager used to change view.
            won (bool): If the game is won.
            level (int): The index (starting at 0) of the level where the game ended.
            game_manager (IGameManagerService | None): The game that ended: in multiplayer,
                player 1 chooses for both and player 2 waits.
        """
        screen_size: tuple[int, int] = screen.get_size()
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model: EndGameViewModel = EndGameViewModel(won, level, navigation_manager, game_manager)
        self.backdrop: Surface = screen.copy()
        self.actions: dict[str, Callable[[], None]] = {"replay": self._replay, "menu": self.view_model.menu}
        self.panel: Rect = Rect((0, 0), self.PANEL_SIZE)
        self.panel.center = (screen_size[0] // 2, screen_size[1] // 2)
        self.buttons: list[Button] = []
        self._build_buttons()

        self.veil: Surface = Surface(screen_size, pygame.SRCALPHA)
        self.veil.fill((*self.theme.CHARBON, 200))

        # The view model never changes, so the texts are rendered only once.
        title_color: Color = self.theme.ROUILLE
        if won:
            title_color = self.theme.OS_CLAIR
        outcome = "victory" if won else "defeat"
        header: Surface = self.theme.get_font(14).render(
            self.i18n.getValue(f"end_game_header_{outcome}"), False, self.theme.GRIS_TEXTE
        )
        title: Surface = self.theme.get_font(48).render(
            self.i18n.getValue(f"end_game_title_{outcome}"), False, title_color
        )
        if won:
            subtitle_key = "end_game_victory_singular" if level == 0 else "end_game_victory_plural"
            subtitle = self.i18n.getValue(subtitle_key).format(levels=level + 1)
        else:
            subtitle = self.i18n.getValue("end_game_defeat_subtitle").format(level=level + 1)
        subtitle_surface: Surface = self.theme.get_font(18).render(subtitle, False, self.theme.CUIVRE_TEXTE)
        self.texts: list[tuple[Surface, Rect]] = [
            (header, header.get_rect(topleft=(self.panel.left + 32, self.panel.top + 24))),
            (title, title.get_rect(center=(self.panel.centerx, self.panel.top + 100))),
            (subtitle_surface, subtitle_surface.get_rect(center=(self.panel.centerx, self.panel.top + 150))),
        ]
        super().__init__(screen, navigation_manager)

    def _build_buttons(self) -> None:
        """Create the buttons of the view model: none while the player waits (multiplayer)."""
        if self.view_model.waiting_status is not None:
            self.buttons = []
            return
        labels = {
            "replay": self.i18n.getValue("end_game_play_again" if self.view_model.won else "end_game_try_again"),
            "menu": self.i18n.getValue("end_game_main_menu"),
        }
        step: int = self.theme.BUTTON_HEIGHT + self.BUTTON_GAP
        first_top: int = self.panel.bottom - 40 - len(labels) * step
        self.buttons = []
        for button_index, (action, label) in enumerate(labels.items()):
            rect: Rect = Rect(0, 0, self.panel.width - 2 * self.SIDE_MARGIN, self.theme.BUTTON_HEIGHT)
            rect.centerx = self.panel.centerx
            rect.top = first_top + button_index * step
            self.buttons.append(Button(rect, self.theme, label, self.actions[action], primary=action == "replay"))

    def _replay(self) -> None:
        """Start a new game; only redraw the waiting popup if it remains the current view."""
        self.view_model.replay()
        if self.view_model.waiting_status is not None and self.navigation_manager.current_view is self:
            self._build_buttons()
            self.refresh()

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Run the actions that match a pygame event.
        A click runs the action of the button, Enter or Space the primary action, Escape the menu.
        Only the buttons whose hover state changed are redrawn.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        if event.type == NETWORK_STATE_UPDATED:
            self.view_model.on_network_update()
        elif event.type == pygame.MOUSEMOTION:
            self.refresh_rects([button.rect for button in self.buttons if button.update_hover(event.pos)])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.buttons:
                if button.click(event.pos):
                    break
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.buttons:
            self.buttons[0].on_click()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.view_model.menu()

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

        text: Surface
        rect: Rect
        for text, rect in self.texts:
            self.screen.blit(text, rect)

        button: Button
        for button in self.buttons:
            button.draw(self.screen)
        waiting_status = self.view_model.waiting_status
        if waiting_status is not None:
            waiting_key = (
                "end_game_restarting"
                if waiting_status is EndGameWaitingStatus.RESTARTING
                else "end_game_waiting_for_player_one"
            )
            waiting_text = self.i18n.getValue(waiting_key)
            waiting: Surface = self.theme.get_font(18).render(waiting_text, False, self.theme.GRIS_TEXTE)
            self.screen.blit(waiting, waiting.get_rect(center=(self.panel.centerx, self.panel.bottom - 70)))
