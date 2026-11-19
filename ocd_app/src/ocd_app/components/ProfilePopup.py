"""The profile popup of the home screen: a search bar and the players found, a click invites one."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel
from pygame import Rect, Surface
from pygame.event import Event


class ProfilePopup:
    """
    A popup drawn over the home screen. It does not draw on the display itself:
    handle_event returns the regions that changed, and the view redraws them.

    Attributes:
        WIDTH, HEIGHT, ROW_HEIGHT (int): The layout, in pixels.
        rect (Rect): Where the popup is drawn.
        theme (Theme): The graphic charter.
        view_model (ProfilePopupViewModel): The search.
        closed (bool): Set when the popup has to close (X, Escape, or a player invited).
        search_rect (Rect): The search bar.
        result_buttons (list[Button]): One button per possible result.
        close_button (Button): Close the popup.

    Methods:
        handle_event(self, event: Event) -> list[Rect]:
            Change the state from an event.
        draw(self, surface: Surface) -> None:
            Draw the popup from its state.
    """

    WIDTH: int = 400
    HEIGHT: int = 300
    ROW_HEIGHT: int = 36

    def __init__(self, center: tuple[int, int], theme: Theme, view_model: ProfilePopupViewModel) -> None:
        """
        Create the popup and compute its layout once.

        Args:
            center (tuple[int, int]): The center of the popup on the screen.
            theme (Theme): The graphic charter.
            view_model (ProfilePopupViewModel): The search.
        """
        self.theme = theme
        self.view_model = view_model
        self.closed = False
        self.rect = Rect(0, 0, self.WIDTH, self.HEIGHT)
        self.rect.center = center
        grid = theme.GRID
        inner = self.rect.inflate(-4 * grid, -4 * grid)
        self._title_pos = inner.topleft
        self.close_button = Button(Rect(inner.right - 4 * grid, inner.top, 4 * grid, 4 * grid), theme, "X", self._close)
        self.search_rect = Rect(inner.left, inner.top + 6 * grid, inner.width, 5 * grid)
        self.result_buttons = [
            Button(
                Rect(inner.left, self.search_rect.bottom + grid + index * (self.ROW_HEIGHT + grid // 2),
                     inner.width, self.ROW_HEIGHT),
                theme,
                "",
                lambda index=index: self._invite(index),
            )
            for index in range(ProfilePopupViewModel.MAX_RESULTS)
        ]
        self._sync()

    def handle_event(self, event: Event) -> list[Rect]:
        """
        Change the state from an event.

        Args:
            event (Event): The Pygame event to process.

        Returns:
            list[Rect]: The regions to redraw.
        """
        buttons = [self.close_button, *self.result_buttons]
        if event.type == pygame.MOUSEMOTION:
            return [button.rect for button in buttons if button.enabled and button.update_hover(event.pos)]
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in buttons:
                if button.enabled and button.click(event.pos):
                    break
            return []
        if event.type == pygame.TEXTINPUT and self.view_model.type_text(event.text):
            self._sync()
            return [self.rect]
        if event.type == pygame.KEYDOWN and event.key == pygame.K_BACKSPACE and self.view_model.erase():
            self._sync()
            return [self.rect]
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._close()
        return []

    def _invite(self, index: int) -> None:
        """Invite a player: the popup closes once the party is created."""
        self.closed = self.view_model.invite(index)

    def _close(self) -> None:
        """Ask the view to close the popup."""
        self.closed = True

    def _sync(self) -> None:
        """Show one button per result, hide the others."""
        results = self.view_model.results
        for index, button in enumerate(self.result_buttons):
            button.enabled = index < len(results)
            button.label = f"+ {results[index]}" if button.enabled else ""

    def draw(self, surface: Surface) -> None:
        """
        Draw the popup from its state.

        Args:
            surface (Surface): Where the popup is drawn.
        """
        theme = self.theme
        PixelFrame(self.rect, theme, theme.FER_NOIR, theme.CUIVRE_CLAIR).draw(surface)
        surface.blit(self._render("INVITE A PLAYER", theme.GRID * 3, theme.CUIVRE_TEXTE), self._title_pos)
        PixelFrame(self.search_rect, theme, theme.CHARBON, theme.CUIVRE, decorative_corners=False).draw(surface)
        query = self._render(self.view_model.query + "_", theme.GRID * 2, theme.OS_CLAIR)
        surface.blit(query, query.get_rect(midleft=(self.search_rect.left + theme.GRID, self.search_rect.centery)))
        if not self.view_model.results:
            none = self._render("NO PLAYER FOUND", theme.GRID * 2, theme.GRIS_TEXTE)
            surface.blit(none, none.get_rect(midtop=(self.rect.centerx, self.result_buttons[0].rect.top + 8)))
        self.close_button.draw(surface)
        for button in self.result_buttons:
            if button.enabled:
                button.draw(surface)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, False, color)
