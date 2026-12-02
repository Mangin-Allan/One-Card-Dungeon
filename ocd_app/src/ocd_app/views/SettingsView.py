"""The settings screen: the language, the music volume and the sound effects volume."""

from collections.abc import Callable
from typing import ClassVar

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Preferences import Language, PreferencesStore
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.SettingsViewModel import SettingsAction, SettingsViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class SettingsView(AbcView):
    """
    The settings screen: one row for the language, one for the music, one for the sound effects.

    Attributes:
        MARGIN (int): The space between the border of the window and the content.
        HEADER_HEIGHT (int): The height of the zone of the title.
        ROW_WIDTH, ROW_HEIGHT, ROW_GAP (int): The size of a row, and the space between two rows.
        SMALL_BUTTON_SIZE (int): The size of the "-" and "+" buttons.
        LANGUAGE_NAMES (dict[Language, str]): Each language written in its own language.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (SettingsViewModel): The state shown by the screen.
        row_rects (list[Rect]): The language, music and sound effects rows.
        language_buttons (dict[Language, Button]): One button per language, the chosen one is selected.
        music_minus_button, music_plus_button (Button): Lower / raise the music volume.
        effects_minus_button, effects_plus_button (Button): Lower / raise the sound effects volume.
        back_button (Button): Go back to the main menu.
        buttons (list[Button]): Every button of the screen, in drawing order.

    Methods:
        handle_event(self, event: Event) -> None:
            Change the state from an event, then redraw only the regions that changed.
        draw(self) -> None:
            Draw the whole screen from the state.
    """

    MARGIN: int = 32
    HEADER_HEIGHT: int = 112
    ROW_WIDTH: int = 560
    ROW_HEIGHT: int = 80
    ROW_GAP: int = 16
    SMALL_BUTTON_SIZE: int = 44
    VALUE_WIDTH: int = 72
    LANGUAGE_BUTTON_WIDTH: int = 124
    LANGUAGE_NAMES: ClassVar[dict[Language, str]] = {Language.FRENCH: "FRANÇAIS", Language.ENGLISH: "ENGLISH"}

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen: compute the layout once, then let AbcView draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.view_model: SettingsViewModel = SettingsViewModel(
            PreferencesStore.instance()
        )
        width, _ = screen.get_size()
        theme = self.theme
        self.i18n = InternationalisationService.getInstance()

        # 1. Layout: the three rows, then the controls at the right of each row.
        row_width = min(self.ROW_WIDTH, width - 2 * self.MARGIN)
        row_left = (width - row_width) // 2
        self.row_rects: list[Rect] = []
        for index in range(3):
            top = self.HEADER_HEIGHT + 16 + index * (self.ROW_HEIGHT + self.ROW_GAP)
            self.row_rects.append(Rect(row_left, top, row_width, self.ROW_HEIGHT))
        language_row, music_row, effects_row = self.row_rects

        self.language_buttons: dict[Language, Button] = {}
        right = language_row.right - 16
        for language in reversed(list(Language)):
            rect = Rect(0, 0, self.LANGUAGE_BUTTON_WIDTH, self.SMALL_BUTTON_SIZE)
            rect.midright = (right, language_row.centery)
            self.language_buttons[language] = Button(
                rect, theme, self.LANGUAGE_NAMES[language], self._make_language_action(language)
            )
            right = rect.left - 8

        self.music_minus_button, self.music_plus_button, self._music_value_area = self._create_volume_controls(
            music_row, self._lower_music, self._raise_music
        )
        self.effects_minus_button, self.effects_plus_button, self._effects_value_area = (
            self._create_volume_controls(effects_row, self._lower_effects, self._raise_effects)
        )
        self.back_button: Button = Button(Rect(self.MARGIN, self.MARGIN, 64, 56), theme, "<", self._back)
        self.buttons: list[Button] = [
            *self.language_buttons.values(),
            self.music_minus_button,
            self.music_plus_button,
            self.effects_minus_button,
            self.effects_plus_button,
            self.back_button,
        ]

        # 2. Text labels are rendered once per selected language, then blitted by draw().
        self._title, self._row_labels = self._render_localized_text()
        self._title_rect = self._title.get_rect(center=(width // 2, self.MARGIN + 34))

        self._sync_buttons()
        super().__init__(screen, navigation_manager)  # draws the whole screen once

    def _create_volume_controls(
        self, row: Rect, on_lower: Callable[[], None], on_raise: Callable[[], None]
    ) -> tuple[Button, Button, Rect]:
        """
        Place the "-" button, the value and the "+" button at the right of a row.

        Args:
            row (Rect): The row of the volume.
            on_lower (Callable[[], None]): The action of the "-" button.
            on_raise (Callable[[], None]): The action of the "+" button.

        Returns:
            tuple[Button, Button, Rect]: The "-" button, the "+" button, and the zone of the value between them.
        """
        size = self.SMALL_BUTTON_SIZE
        plus_rect = Rect(0, 0, size, size)
        plus_rect.midright = (row.right - 16, row.centery)
        value_area = Rect(0, 0, self.VALUE_WIDTH, size)
        value_area.midright = (plus_rect.left, row.centery)
        minus_rect = Rect(0, 0, size, size)
        minus_rect.midright = (value_area.left, row.centery)
        minus_button = Button(minus_rect, self.theme, "-", on_lower)
        plus_button = Button(plus_rect, self.theme, "+", on_raise)
        return minus_button, plus_button, value_area

    # --- events ----------------------------------------------------------------

    def handle_event(self, event: Event) -> None:
        """
        Change the state from an event, then redraw only the regions that changed.

        Args:
            event (Event): The Pygame event to process.
        """
        if event.type == pygame.MOUSEMOTION:
            changed: list[Rect] = []
            for button in self.buttons:
                if button.enabled and button.update_hover(event.pos):
                    changed.append(button.rect)
            self.refresh_rects(changed)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.buttons:
                if button.click(event.pos):  # the button action redraws what it changed
                    return
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._back()

    # --- actions: change the state, then redraw what changed --------------------

    def _make_language_action(self, language: Language) -> Callable[[], None]:
        """Build the action of a language button (a function per button, to keep its language)."""

        def select() -> None:
            if self.view_model.select_language(language):
                self._sync_buttons()
                dirty_rects = self._sync_localized_text(self._title_rect.center)
                dirty_rects.extend(button.rect for button in self.language_buttons.values())
                self.refresh_rects(dirty_rects)

        return select

    def _lower_music(self) -> None:
        if self.view_model.change_music_volume(-1):
            self._sync_buttons()
            self.refresh_rects([self.row_rects[1]])

    def _raise_music(self) -> None:
        if self.view_model.change_music_volume(1):
            self._sync_buttons()
            self.refresh_rects([self.row_rects[1]])

    def _lower_effects(self) -> None:
        if self.view_model.change_effects_volume(-1):
            self._sync_buttons()
            self.refresh_rects([self.row_rects[2]])

    def _raise_effects(self) -> None:
        if self.view_model.change_effects_volume(1):
            self._sync_buttons()
            self.refresh_rects([self.row_rects[2]])

    def _back(self) -> None:
        """Go back to the main menu. The new view draws the whole screen: nothing to redraw here."""
        if self.view_model.back() is SettingsAction.BACK:
            self.navigation_manager.goto(HomeView)

    def _sync_buttons(self) -> None:
        """Copy the state of the view model into the buttons (selected language, enabled "-" / "+")."""
        for language, button in self.language_buttons.items():
            button.selected = language is self.view_model.language
        self.music_minus_button.enabled = self.view_model.can_lower_music
        self.music_plus_button.enabled = self.view_model.can_raise_music
        self.effects_minus_button.enabled = self.view_model.can_lower_effects
        self.effects_plus_button.enabled = self.view_model.can_raise_effects

    def _sync_localized_text(self, title_center: tuple[int, int]) -> list[Rect]:
        """Render labels again and return the old and new text areas to refresh."""
        dirty_rects = [self._title_rect.copy()]
        dirty_rects.extend(
            label.get_rect(midleft=(row.left + 18, row.centery))
            for row, label in zip(self.row_rects, self._row_labels)
        )

        self._title, self._row_labels = self._render_localized_text()
        self._title_rect = self._title.get_rect(center=title_center)
        dirty_rects.append(self._title_rect.copy())
        dirty_rects.extend(
            label.get_rect(midleft=(row.left + 18, row.centery))
            for row, label in zip(self.row_rects, self._row_labels)
        )
        return dirty_rects

    def _render_localized_text(self) -> tuple[Surface, list[Surface]]:
        """Render the title and row labels using the current language."""
        theme = self.theme
        title = self._render(self.i18n.getValue("settings_title"), theme.GRID * 5, theme.OS_CLAIR)
        row_labels = [
            self._render(self.i18n.getValue("settings_language"), theme.GRID * 3, theme.OS_CLAIR),
            self._render(self.i18n.getValue("settings_music"), theme.GRID * 3, theme.OS_CLAIR),
            self._render(self.i18n.getValue("settings_sound_effects"), theme.GRID * 3, theme.OS_CLAIR),
        ]
        return title, row_labels

    # --- drawing -------------------------------------------------------------------

    def draw(self) -> None:
        """Draw the whole screen from the state only: background, title, rows, then buttons."""
        theme = self.theme
        self._draw_decor()
        self.screen.blit(self._title, self._title_rect)

        for row, label in zip(self.row_rects, self._row_labels):
            PixelFrame(row, theme, fill=theme.BOIS_SOMBRE, border=theme.CUIVRE, decorative_corners=False).draw(
                self.screen
            )
            self.screen.blit(label, label.get_rect(midleft=(row.left + 18, row.centery)))

        music = self._render(self.view_model.music_label, theme.GRID * 3, theme.OS_CLAIR)
        self.screen.blit(music, music.get_rect(center=self._music_value_area.center))
        effects = self._render(self.view_model.effects_label, theme.GRID * 3, theme.OS_CLAIR)
        self.screen.blit(effects, effects.get_rect(center=self._effects_value_area.center))

        for button in self.buttons:
            button.draw(self.screen)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, False, color)
