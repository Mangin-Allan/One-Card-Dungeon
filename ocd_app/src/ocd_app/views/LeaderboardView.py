"""The leaderboard screen. There is no database yet: it only shows its empty table."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.LeaderboardViewModel import (
    LeaderboardAction,
    LeaderboardViewModel,
)
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView
from pygame import Rect, Surface
from pygame.event import Event


class LeaderboardView(AbcView):
    """
    The leaderboard screen: a title, the table of the scores and a back button.

    Attributes:
        MARGIN (int): The space between the border of the window and the content.
        HEADER_HEIGHT (int): The height of the zone of the title.
        TABLE_WIDTH (int): The greatest width of the table.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (LeaderboardViewModel): The state shown by the screen.
        table_rect (Rect): The zone of the table of the scores.
        back_button (Button): Go back to the main menu.

    Methods:
        handle_event(self, event: Event) -> None:
            Go back with the back button or Escape, redraw the back button when hovered.
        draw(self) -> None:
            Draw the whole screen from the state.
    """

    MARGIN: int = 32
    HEADER_HEIGHT: int = 112
    TABLE_WIDTH: int = 560

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen: compute the layout once, then let AbcView draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.view_model: LeaderboardViewModel = LeaderboardViewModel()
        width, height = screen.get_size()

        table_width = min(self.TABLE_WIDTH, width - 2 * self.MARGIN)
        table_left = (width - table_width) // 2
        table_top = self.HEADER_HEIGHT + 16
        self.table_rect: Rect = Rect(table_left, table_top, table_width, height - table_top - self.MARGIN)
        self.back_button: Button = Button(Rect(self.MARGIN, self.MARGIN, 64, 56), self.theme, "<", self._back)

        self._title: Surface = self._render("LEADERBOARD", self.theme.GRID * 5, self.theme.OS_CLAIR)
        self._title_rect: Rect = self._title.get_rect(center=(width // 2, self.MARGIN + 34))
        self._empty_message: Surface = self._render(
            self.view_model.empty_message, self.theme.GRID * 3, self.theme.GRIS_TEXTE
        )
        self._entry_surfaces: list[Surface] = []
        self._category_surface: Surface = self._render(
            self.view_model.category_name, self.theme.GRID * 2, self.theme.OS_CLAIR
        )
        self._refresh_entries()
        super().__init__(screen, navigation_manager)

    def handle_event(self, event: Event) -> None:
        """
        Go back with the back button or Escape, redraw the back button when its hover changes.

        Args:
            event (Event): The Pygame event to process.
        """
        if event.type == pygame.MOUSEMOTION:
            if self.back_button.update_hover(event.pos):
                self.refresh_rects([self.back_button.rect])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.back_button.click(event.pos)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._back()
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            if event.key == pygame.K_LEFT:
                self.view_model.select_category(self.view_model.category_index - 1)
            else:
                self.view_model.next_category()
            self._refresh_entries()

    def _refresh_entries(self) -> None:
        """Refresh the category title and rendered leaderboard rows."""
        self._category_surface = self._render(
            self.view_model.category_name, self.theme.GRID * 2, self.theme.OS_CLAIR
        )
        self._entry_surfaces = [
            self._render(entry, self.theme.GRID * 2, self.theme.OS_CLAIR)
            for entry in self.view_model.entries
        ]
        self.refresh_rects([self.table_rect])

    def _back(self) -> None:
        """Go back to the main menu. The new view draws the whole screen: nothing to redraw here."""
        if self.view_model.back() is LeaderboardAction.BACK:
            self.navigation_manager.goto(HomeView)

    def draw(self) -> None:
        """Draw the whole screen from the state: background, title, back button, then the table."""
        theme = self.theme
        self._draw_decor()
        self.screen.blit(self._title, self._title_rect)
        self.back_button.draw(self.screen)

        PixelFrame(
            self.table_rect, theme, fill=theme.BOIS_SOMBRE, border=theme.CUIVRE, decorative_corners=False
        ).draw(self.screen)
        category_rect = self._category_surface.get_rect(
            midtop=(self.table_rect.centerx, self.table_rect.top + 16)
        )
        self.screen.blit(self._category_surface, category_rect)
        if not self.view_model.entries:
            self.screen.blit(self._empty_message, self._empty_message.get_rect(center=self.table_rect.center))
        else:
            top = self.table_rect.top + 56
            for entry_surface in self._entry_surfaces[:12]:
                entry_rect = entry_surface.get_rect(midtop=(self.table_rect.centerx, top))
                self.screen.blit(entry_surface, entry_rect)
                top += entry_surface.get_height() + 8

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, False, color)
