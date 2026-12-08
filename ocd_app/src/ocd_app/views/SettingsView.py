"""The settings screen: the language, the music volume and the sound effects volume."""

from collections.abc import Callable, Iterable
from typing import ClassVar

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Preferences import Language, PreferencesStore
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable
from ocd_app.ui.Row import Row
from ocd_app.view_models.SettingsViewModel import SettingsViewModel
from ocd_app.views.ComposedView import ComposedView
from pygame.surface import Surface


class SettingsView(ComposedView):
    """
    The settings screen: one row for the language, one for the music, one for the sound effects.

    The texts follow the chosen language at once: each one is translated again when it changes.

    Attributes:
        MARGIN (int): The space between the border of the window and the content.
        HEADER_HEIGHT (int): The height of the zone of the title.
        ROW_WIDTH, ROW_HEIGHT, ROW_GAP (int): The size of a row, and the space between two rows.
        SMALL_BUTTON_SIZE (int): The size of the "-" and "+" buttons.
        LANGUAGE_NAMES (dict[Language, str]): Each language written in its own language.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (SettingsViewModel): The state shown by the screen.
        title (Label): The title of the screen.
        row_labels (list[Label]): The names of the language, music and sound effects rows.
        language_buttons (dict[Language, ButtonNode]): One button per language, the chosen one is selected.
        music_minus_button, music_plus_button (ButtonNode): Lower / raise the music volume.
        effects_minus_button, effects_plus_button (ButtonNode): Lower / raise the sound effects volume.
        back_button (ButtonNode): Go back to the main menu.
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
        Create the screen and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = SettingsViewModel(PreferencesStore.instance(), navigation_manager=navigation_manager)
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The back button and the title, then the three rows."""
        theme, vm, size = self.theme, self.view_model, self.SMALL_BUTTON_SIZE
        grid = theme.GRID
        self.title = Label(theme, self._translated("settings_title"), size=5 * grid, color=theme.OS_CLAIR, height=68)
        self.row_labels = [
            Label(theme, self._translated(key), size=3 * grid, color=theme.OS_CLAIR, align="left")
            for key in ("settings_language", "settings_music", "settings_sound_effects")
        ]
        self.language_buttons = {
            language: ButtonNode(
                theme,
                self.LANGUAGE_NAMES[language],
                self._select(language),
                selected=vm.language.map(self._is(language)),
                width=self.LANGUAGE_BUTTON_WIDTH,
                height=size,
            )
            for language in Language
        }
        self.music_minus_button = ButtonNode(
            theme, "-", lambda: vm.change_music_volume(-1), enabled=vm.can_lower_music, width=size, height=size
        )
        self.music_plus_button = ButtonNode(
            theme, "+", lambda: vm.change_music_volume(1), enabled=vm.can_raise_music, width=size, height=size
        )
        self.effects_minus_button = ButtonNode(
            theme, "-", lambda: vm.change_effects_volume(-1), enabled=vm.can_lower_effects, width=size, height=size
        )
        self.effects_plus_button = ButtonNode(
            theme, "+", lambda: vm.change_effects_volume(1), enabled=vm.can_raise_effects, width=size, height=size
        )
        self.back_button = ButtonNode(theme, "<", vm.back, width=64, height=56)
        language_row, music_row, effects_row = self.row_labels
        return Decor(theme, children=[
            Align(self.title, anchor="top", margin=Insets(top=self.MARGIN)),
            Align(self.back_button, anchor="top-left", margin=Insets.all(self.MARGIN)),
            Align(
                Column(width=self.ROW_WIDTH, gap=self.ROW_GAP, children=[
                    self._row(language_row, self.language_buttons.values(), gap=grid),
                    self._row(music_row, [self.music_minus_button, self._value(vm.music_volume), self.music_plus_button]),
                    self._row(
                        effects_row,
                        [self.effects_minus_button, self._value(vm.effects_volume), self.effects_plus_button],
                    ),
                ]),
                anchor="top",
                margin=Insets(self.MARGIN, self.HEADER_HEIGHT + 16, self.MARGIN, self.MARGIN),
            ),
            Shortcut(pygame.K_ESCAPE, vm.back),
        ])

    def _row(self, label: Label, controls: Iterable[Node], *, gap: int = 0) -> Node:
        """A row of the screen: its name at the left, its controls against the right edge."""
        theme = self.theme
        return Panel(
            theme,
            fill=theme.BOIS_SOMBRE,
            border=theme.CUIVRE,
            height=self.ROW_HEIGHT,
            children=[Row(padding=Insets(18, 0, 16, 0), gap=gap, children=[label, *controls])],
        )

    def _value(self, value: Readable[int]) -> Label:
        """A volume, between its "-" and "+" buttons, shown with its %."""
        theme = self.theme
        return Label(theme, value.map(lambda val: f"{val}%"), size=3 * theme.GRID, color=theme.OS_CLAIR, width=self.VALUE_WIDTH)

    def _translated(self, key: str) -> Readable[str]:
        """A text translated again each time the language changes."""
        return self.view_model.language.map(lambda _language: self.i18n.getValue(key))

    def _select(self, language: Language) -> Callable[[], bool]:
        return lambda: self.view_model.select_language(language)

    @staticmethod
    def _is(language: Language) -> Callable[[Language], bool]:
        return lambda chosen: chosen is language
