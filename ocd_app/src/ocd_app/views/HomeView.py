"""The main menu of the game."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.ProfilePopup import ProfilePopup
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.view_models.HomeViewModel import HomeAction, HomeMenuItem, HomeViewModel
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel
from ocd_app.views.AbcView import AbcView
from pygame import Surface
from pygame.event import Event
from pygame.font import Font
from pygame.rect import Rect


class HomeView(AbcView):
    """
    Main menu styled after the game's used-copper-and-pixel design.

    Swords appear around the hovered game buttons, and blood around the hovered Quit button.
    The profile icons at the top right show player 1, and player 2 in a party (coop).
    A click on them opens the profile popup, to invite a player.

    Attributes:
        view_model (HomeViewModel): The state of the menu.
        theme (Theme): The graphic charter.

    Methods:
        buttons (property) -> list[Button]:
            The menu buttons, as placed by the last draw.
        profile_center (property) -> tuple[int, int]:
            The center of the profile icon of player 1.
        draw(self) -> None:
            Draw the whole menu.
        handle_event(self, event: Event) -> None:
            Handle the hover and the clicks of the menu, Escape closes the game.
    """

    PROFILE_GAP: int = 64  # between the centers of the two profile icons
    NAME_LENGTH: int = 8  # characters of a pseudo shown under its icon

    def __init__(self, screen: Surface, navigation_manager : NavigationManager) -> None:
        """
        Create the menu, load the sword image, then draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.view_model = HomeViewModel(navigation_manager)
        self._profile_center = (0, 0)
        self._profile_centers: list[tuple[int, int]] = []
        self._profile_radius = 22
        self._popup: ProfilePopup | None = None
        self._title_font: Font
        self._body_font: Font
        self._small_font: Font
        self._buttons: list[Button] = []
        self.theme: Theme = navigation_manager.theme

        raw_sword = AssetManager.instance().get("attack")
        if raw_sword is None:
            raise FileNotFoundError("L'asset 'attack' est introuvable dans l'AssetManager.")
        self._sword_asset = pygame.transform.scale(raw_sword.convert_alpha(), (32, 32))
        self._mirrored_sword_asset = pygame.transform.flip(self._sword_asset, True, False)
        super().__init__(screen, navigation_manager)

    def _create_fonts(self) -> None:
        """Get the fonts of the title, the buttons and the footer."""
        self._title_font = self.theme.get_font(self.theme.GRID * 5)
        self._body_font = self.theme.get_font(self.theme.GRID * 2)
        self._small_font = self.theme.get_font(self.theme.GRID)

    def _draw_text(
        self, text: str, font: Font, color: tuple[int, int, int], position: tuple[int, int]
    ) -> None:
        """
        Draw a text at a position.

        Args:
            text (str): The text.
            font (Font): The font.
            color (tuple[int, int, int]): The color.
            position (tuple[int, int]): The top left corner of the text.
        """
        self.screen.blit(font.render(text, True, color), position)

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
        """
        Draw a sword on each side of a hovered button.

        Args:
            button_rect (Rect): The region of the button.
        """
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
        """Draw the whole menu from the state: frame, profile, title, buttons and footer."""
        self._create_fonts()
        width, height = self.screen.get_size()
        self.screen.fill(self.theme.CHARBON)

        margin = 0
        panel_rect = Rect(margin, margin, width - margin * 2, height - margin * 2)
        PixelFrame(panel_rect, self.theme).draw(self.screen)

        self._draw_profiles(width, margin)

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
            PixelFrame(rect, self.theme, fill, border, decorative_corners=False).draw(self.screen)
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
        if self._popup is not None:
            self._popup.draw(self.screen)

    def _draw_profiles(self, width: int, margin: int) -> None:
        """Draw one profile icon per player of the party, the pseudo under each one."""
        profiles = self.view_model.profiles
        right_center = (width - margin - 48, margin + 42)
        self._profile_centers = [
            (right_center[0] - (len(profiles) - 1 - index) * self.PROFILE_GAP, right_center[1])
            for index in range(len(profiles))
        ]
        self._profile_center = self._profile_centers[0]
        hovered = self.view_model.profile_hovered
        fill = self.theme.CUIVRE if hovered else self.theme.FER_NOIR
        border = self.theme.CUIVRE_CLAIR if hovered else self.theme.CUIVRE
        for (x, y), pseudo in zip(self._profile_centers, profiles, strict=True):
            pygame.draw.circle(self.screen, fill, (x, y), self._profile_radius)
            pygame.draw.circle(self.screen, border, (x, y), self._profile_radius, 1)
            pygame.draw.circle(self.screen, self.theme.OS_CLAIR, (x, y - 6), 5)
            pygame.draw.ellipse(self.screen, self.theme.OS_CLAIR, Rect(x - 10, y + 1, 20, 12))
            name = self._small_font.render(pseudo[: self.NAME_LENGTH], True, self.theme.GRIS_TEXTE)
            self.screen.blit(name, name.get_rect(midtop=(x, y + self._profile_radius + 4)))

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
        """Return the region of the profile icons and their pseudos, wide enough for the two players."""
        width = self.screen.get_width()
        left = width - 48 - self.PROFILE_GAP - self.PROFILE_GAP // 2 - self._profile_radius
        return Rect(left, 0, width - left, 42 + self._profile_radius + 4 + 2 * self.theme.GRID + 4)

    def _profile_hit(self, position: tuple[int, int]) -> bool:
        """Tell whether a position is on one of the profile icons."""
        x, y = position
        return any(
            (x - center_x) ** 2 + (y - center_y) ** 2 <= self._profile_radius**2
            for center_x, center_y in self._profile_centers
        )

    def _footer_area(self) -> Rect:
        """Return the footer line, where the message is shown."""
        width, height = self.screen.get_size()
        return Rect(0, height - 34, width, 24)

    # --- events ----------------------------------------------------------------

    def handle_event(self, event: Event) -> None:
        """
        Handle the hover and the clicks of the menu and the profile; Escape closes the game.
        While the profile popup is open, it receives every event.

        Args:
            event (Event): The Pygame event to process.
        """
        if self._popup is not None:
            self._handle_popup_event(self._popup, event)
            return
        if event.type == pygame.MOUSEMOTION:
            profile_hovered = self._profile_hit(event.pos)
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
                if self.view_model.activate_profile() is HomeAction.PROFILE:
                    self._open_popup()
            else:
                for button in self._buttons:
                    if button.click(event.pos):
                        break
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    # --- profile popup ---------------------------------------------------------------

    def _open_popup(self) -> None:
        """Open the profile popup over the menu."""
        view_model = ProfilePopupViewModel(session=self.view_model.session)
        self._popup = ProfilePopup(self.screen.get_rect().center, self.theme, view_model)
        # The mouse now belongs to the popup: nothing of the menu stays hovered.
        previous_button = self.view_model.hovered_button
        self.view_model.update_hover(-1, False)
        dirty = [self._popup.rect, self._profile_area()]
        button_area = self._button_area(previous_button)
        if button_area is not None:
            dirty.append(button_area)
        self.refresh_rects(dirty)

    def _handle_popup_event(self, popup: ProfilePopup, event: Event) -> None:
        """Give the event to the popup; on close, redraw the menu under it and the profiles (the party may have changed)."""
        dirty = popup.handle_event(event)
        if popup.closed:
            self._popup = None
            dirty = [popup.rect, self._profile_area()]
        self.refresh_rects(dirty)

    def _activate_button(self, index: int) -> None:
        """
        Run the action of a menu button.

        Args:
            index (int): The index of the button.
        """
        if index < 0:
            return
        action = self.view_model.activate_button(index)
        if action is HomeAction.QUIT:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return
        # Menu actions only change the footer message for now. A navigation to
        # another view redraws the whole screen by itself.
        if self.navigation_manager.current_view is self:
            self.refresh_rects([self._footer_area()])