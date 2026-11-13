from pathlib import Path

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.view_models.HomeViewModel import HomeAction, HomeMenuItem, HomeViewModel
from ocd_app.views.AbcView import AbcView
from pygame import Surface
from pygame.event import Event
from pygame.font import Font
from pygame.rect import Rect


class HomeView(AbcView):
    """Main menu styled after the game's used-copper-and-pixel design."""

    def __init__(self, screen: Surface, navigation_manager : NavigationManager) -> None:
        self.view_model = HomeViewModel()
        self._profile_center = (0, 0)
        self._profile_radius = 22
        self._title_font: Font
        self._body_font: Font
        self._small_font: Font
        self._buttons: list[Button] = []
        asset_path = (
            Path(__file__).resolve().parents[3]
            / "assets"
            / "collections_sprites"
            / "attack.png"
        )
        self.theme: Theme = navigation_manager.theme
        self._sword_asset = pygame.image.load(asset_path).convert_alpha()
        self._sword_asset = pygame.transform.scale(self._sword_asset, (32, 32))
        self._mirrored_sword_asset = pygame.transform.flip(self._sword_asset, True, False)
        super().__init__(screen, navigation_manager)

    def _create_fonts(self) -> None:
        self._title_font = self.theme.get_font(self.theme.GRID * 5)
        self._body_font = self.theme.get_font(self.theme.GRID * 2)
        self._small_font = self.theme.get_font(self.theme.GRID)

    def _draw_text(
        self, text: str, font: Font, color: tuple[int, int, int], position: tuple[int, int]
    ) -> None:
        self.screen.blit(font.render(text, True, color), position)

    def _draw_pixel_frame(
        self,
        rect: Rect,
        fill: tuple[int, int, int],
        border: tuple[int, int, int],
        decorative_corners: bool = True,
    ) -> None:
        """Draw the stepped double-line frame used by the pixel-art interface."""
        pygame.draw.rect(self.screen, fill, rect)
        frame_border = border if not decorative_corners else self.theme.GRIS_BORD
        pygame.draw.rect(self.screen, frame_border, rect, 3)
        inner = rect.inflate(-8, -8)
        pygame.draw.rect(self.screen, border, inner, 1)
        if not decorative_corners:
            return

        corner_size = min(18, rect.width // 6, rect.height // 3)
        left, top, right, bottom = rect.left, rect.top, rect.right - 1, rect.bottom - 1
        copper_corners = [
            ((left + 5, top + corner_size), (left + 5, top + 5), (left + corner_size, top + 5)),
            ((right - corner_size, top + 5), (right - 5, top + 5), (right - 5, top + corner_size)),
            ((left + 5, bottom - corner_size), (left + 5, bottom - 5), (left + corner_size, bottom - 5)),
            ((right - corner_size, bottom - 5), (right - 5, bottom - 5), (right - 5, bottom - corner_size)),
        ]
        for first, middle, last in copper_corners:
            pygame.draw.line(self.screen, self.theme.CUIVRE_CLAIR, first, middle, 3)
            pygame.draw.line(self.screen, self.theme.CUIVRE_CLAIR, middle, last, 3)

        square_size = 4
        corner_squares = (
            Rect(left + 10, top + 10, square_size, square_size),
            Rect(right - 13, top + 10, square_size, square_size),
            Rect(left + 10, bottom - 13, square_size, square_size),
            Rect(right - 13, bottom - 13, square_size, square_size),
        )
        for square in corner_squares:
            pygame.draw.rect(self.screen, self.theme.CUIVRE_CLAIR, square)

        teal_segments = [
            ((right - 42, top + 5), (right - 24, top + 5)),
            ((left + 24, bottom - 5), (left + 42, bottom - 5)),
        ]
        for start, end in teal_segments:
            pygame.draw.line(self.screen, self.theme.VERT_DE_GRIS, start, end, 3)

    def _draw_blood_splatter(self, button_rect: Rect) -> None:
        """Draw fixed pixel-like blood drops around the hovered quit button."""
        blood = self.theme.ROUGE_HORREUR_CLAIR
        dark_blood = self.theme.ROUGE_HORREUR
        left, top, right, bottom = button_rect.left, button_rect.top, button_rect.right, button_rect.bottom

        drops = (
            (left + 18, top - 8, 4),
            (left + 37, top - 4, 2),
            (right - 22, top - 7, 3),
            (right + 8, top + 16, 3),
            (right + 4, bottom - 10, 2),
            (left - 7, bottom - 14, 3),
            (left + 58, bottom + 7, 3),
        )
        for x, y, radius in drops:
            pygame.draw.circle(self.screen, blood, (x, y), radius)

        pygame.draw.polygon(
            self.screen,
            dark_blood,
            ((left + 74, top - 2), (left + 81, top - 2), (left + 77, top + 9)),
        )
        pygame.draw.polygon(
            self.screen,
            blood,
            ((right - 55, bottom - 1), (right - 47, bottom - 1), (right - 51, bottom + 13)),
        )

    def _draw_hover_swords(self, button_rect: Rect) -> None:
        sword_y = button_rect.centery - self._sword_asset.get_height() // 2
        left_sword = Rect(
            button_rect.left - self._sword_asset.get_width() - 12,
            sword_y,
            self._sword_asset.get_width(),
            self._sword_asset.get_height(),
        )
        right_sword = Rect(
            button_rect.right + 12,
            sword_y,
            self._mirrored_sword_asset.get_width(),
            self._mirrored_sword_asset.get_height(),
        )
        self.screen.blit(self._mirrored_sword_asset, left_sword)
        self.screen.blit(self._sword_asset, right_sword)

    def draw(self) -> None:
        self._create_fonts()
        width, height = self.screen.get_size()
        self.screen.fill(self.theme.CHARBON)

        margin = 0
        panel_rect = Rect(margin, margin, width - margin * 2, height - margin * 2)
        self._draw_pixel_frame(panel_rect, self.theme.FER_NOIR, self.theme.GRIS_BORD)

        self._profile_center = (width - margin - 48, margin + 42)
        profile_fill = self.theme.CUIVRE if self.view_model.profile_hovered else self.theme.FER_NOIR
        profile_border = self.theme.CUIVRE_CLAIR if self.view_model.profile_hovered else self.theme.CUIVRE
        pygame.draw.circle(self.screen, profile_fill, self._profile_center, self._profile_radius)
        pygame.draw.circle(
            self.screen, profile_border, self._profile_center, self._profile_radius, 1
        )
        head_center = (self._profile_center[0], self._profile_center[1] - 6)
        pygame.draw.circle(self.screen, self.theme.OS_CLAIR, head_center, 5)
        pygame.draw.ellipse(
            self.screen,
            self.theme.OS_CLAIR,
            Rect(self._profile_center[0] - 10, self._profile_center[1] + 1, 20, 12),
        )

        title_lines = ("ONE CARD", "DUNGEON")
        for line_index, title_line in enumerate(title_lines):
            title_surface = self._title_font.render(title_line, True, self.theme.OS_CLAIR)
            title_rect = title_surface.get_rect(
                center=(width // 2, margin + 92 + line_index * self.theme.GRID * 5)
            )
            self.screen.blit(title_surface, title_rect)
        button_width = min(390, width - margin * 4)
        gap = self.theme.GRID
        first_y = margin + 202
        footer_y = height - margin - 30
        available_height = footer_y - first_y - self.theme.GRID * 2
        button_height = min(
            self.theme.BUTTON_HEIGHT,
            max(self.theme.GRID * 4, (available_height - gap * 4) // len(self.view_model.menu_items)),
        )
        button_x = (width - button_width) // 2
        self._buttons = []

        for index, item in enumerate(self.view_model.menu_items):
            label = item.value
            rect = Rect(button_x, first_y + index * (button_height + gap), button_width, button_height)
            button = Button(
                rect,
                self.theme,
                label,
                lambda index=index: self._activate_button(index),
            )
            self._buttons.append(button)
            hovered = index == self.view_model.hovered_button
            is_quit = item is HomeMenuItem.QUIT
            fill = (
                self.theme.ROUGE_HORREUR if is_quit and hovered else
                self.theme.CUIVRE if hovered else self.theme.BOIS_SOMBRE
            )
            border = (
                self.theme.ROUGE_HORREUR_CLAIR if is_quit and hovered else
                self.theme.CUIVRE_CLAIR if hovered else self.theme.CUIVRE
            )
            self._draw_pixel_frame(rect, fill, border, decorative_corners=False)
            label_surface = self._body_font.render(label, True, self.theme.OS_CLAIR)
            self.screen.blit(label_surface, label_surface.get_rect(center=rect.center))
            if hovered and item in {HomeMenuItem.NEW_GAME, HomeMenuItem.LOAD_GAME}:
                self._draw_hover_swords(rect)
            if is_quit and hovered:
                self._draw_blood_splatter(rect)

        self._draw_text("© ONE CARD DUNGEON", self._small_font, self.theme.GRIS_TEXTE, (margin + 30, footer_y))
        if self.view_model.message:
            message = self._small_font.render(self.view_model.message, True, self.theme.CUIVRE_TEXTE)
            self.screen.blit(message, message.get_rect(midright=(width - margin - 30, footer_y + 6)))

    @property
    def buttons(self) -> list[Button]:
        """The menu buttons, as placed by the last draw."""
        return self._buttons

    @property
    def profile_center(self) -> tuple[int, int]:
        """The center of the profile icon, as placed by the last draw."""
        return self._profile_center

    # --- dirty regions -------------------------------------------------------

    def _button_area(self, index: int) -> Rect | None:
        """Return the region of a button, with the hover decorations (swords, blood) around it."""
        if not 0 <= index < len(self._buttons):
            return None
        sword_reach = self._sword_asset.get_width() + 12
        # Blood drops go up to 12 px above and 13 px below the button, swords on the sides.
        return self._buttons[index].rect.inflate(2 * sword_reach + 4, 2 * 14)

    def _profile_area(self) -> Rect:
        """Return the region of the profile icon."""
        radius = self._profile_radius + 2
        return Rect(self._profile_center[0] - radius, self._profile_center[1] - radius, 2 * radius, 2 * radius)

    def _footer_area(self) -> Rect:
        """Return the footer line, where the message is shown."""
        width, height = self.screen.get_size()
        return Rect(0, height - 34, width, 24)

    # --- events ----------------------------------------------------------------

    def handle_event(self, event: Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            profile_x, profile_y = self._profile_center
            mouse_x, mouse_y = event.pos
            profile_hovered = (
                (mouse_x - profile_x) ** 2 + (mouse_y - profile_y) ** 2
                <= self._profile_radius**2
            )
            hovered_button = next(
                (index for index, button in enumerate(self._buttons) if button.contains(event.pos)),
                -1,
            )
            previous_button = self.view_model.hovered_button
            previous_profile = self.view_model.profile_hovered
            if hovered_button == previous_button and profile_hovered == previous_profile:
                return  # nothing visible changed
            self.view_model.update_hover(hovered_button, profile_hovered)
            dirty: list[Rect] = []
            if hovered_button != previous_button:
                dirty += [area for area in (self._button_area(previous_button),
                                            self._button_area(hovered_button)) if area]
            if profile_hovered != previous_profile:
                dirty.append(self._profile_area())
            self.refresh_rects(dirty)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.view_model.profile_hovered:
                self.view_model.activate_profile()
                self.refresh_rects([self._footer_area()])
            else:
                for button in self._buttons:
                    if button.click(event.pos):
                        break
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def _activate_button(self, index: int) -> None:
        if index < 0:
            return
        action = self.view_model.activate_button(index)
        if action is HomeAction.QUIT:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return
        if index == 1:
            from ocd_app.views.LoadGameView import LoadGameView

            self.navigation_manager.goto(LoadGameView)
            return
        # Menu actions only change the footer message for now. A navigation to
        # another view redraws the whole screen by itself.
        if self.navigation_manager.current_view is self:
            self.refresh_rects([self._footer_area()])