"""The state of the settings screen, without pygame."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.Preferences import (
    MAX_VOLUME,
    MIN_VOLUME,
    Language,
    Preferences,
    PreferencesStore,
)
from ocd_app.ui.Observable import Observable, Readable

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class SettingsViewModel:
    """
    The state of the settings screen: the language, the music volume and the sound effects volume.

    Each change is written in the preferences file at once, so nothing is lost if the game is closed.
    The new volumes are heard at once, and the shared translation service reads language changes immediately.

    Attributes:
        VOLUME_STEP (int): How much a volume changes for each click on "-" or "+".
        store (PreferencesStore): Where the preferences are read and written.
        navigation_manager (NavigationManager | None): Used to leave the screen (None in some tests).
        audio (AudioManager): The sounds of the game, given the new volumes.
        preferences (Observable[Preferences]): The current preferences; the values below follow them.
        language (Readable[Language]): The language of the game.
        music_volume, effects_volume (Readable[int]): The volumes, between 0 and 100.
        can_lower_music, can_raise_music, can_lower_effects, can_raise_effects (Readable[bool]):
            Whether a volume can still go down or up.

    Methods:
        select_language(self, language: Language) -> bool:
            Choose the language of the game.
        change_music_volume(self, steps: int) -> bool:
            Raise or lower the music volume.
        change_effects_volume(self, steps: int) -> bool:
            Raise or lower the sound effects volume.
        back(self) -> None:
            Go back to the main menu.
    """

    VOLUME_STEP: int = 10

    def __init__(
        self,
        store: PreferencesStore,
        audio: AudioManager | None = None,
        navigation_manager: NavigationManager | None = None,
    ) -> None:
        """
        Create the state of the screen from the saved preferences.

        Args:
            store (PreferencesStore): Where the preferences are read and written.
            audio (AudioManager | None): The sounds of the game (the shared manager if not given).
            navigation_manager (NavigationManager | None): Used to leave the screen.
        """
        self.store = store
        self.navigation_manager = navigation_manager
        self.audio = AudioManager.instance() if audio is None else audio
        self.preferences: Observable[Preferences] = Observable(store.preferences)
        self.language: Readable[Language] = self.preferences.map(lambda p: p.language)
        self.music_volume: Readable[int] = self.preferences.map(lambda p: p.music_volume)
        self.effects_volume: Readable[int] = self.preferences.map(lambda p: p.effects_volume)
        self.can_lower_music: Readable[bool] = self.preferences.map(lambda p: p.music_volume > MIN_VOLUME)
        self.can_raise_music: Readable[bool] = self.preferences.map(lambda p: p.music_volume < MAX_VOLUME)
        self.can_lower_effects: Readable[bool] = self.preferences.map(lambda p: p.effects_volume > MIN_VOLUME)
        self.can_raise_effects: Readable[bool] = self.preferences.map(lambda p: p.effects_volume < MAX_VOLUME)

    # --- language ----------------------------------------------------------------

    def select_language(self, language: Language) -> bool:
        """
        Choose the language of the game, and keep it.

        Args:
            language (Language): The language chosen.

        Returns:
            bool: True if the language changed (the view only redraws in that case).
        """
        preferences = self.preferences.value
        if language is preferences.language:
            return False
        self._keep(replace(preferences, language=language))
        return True

    # --- volumes -----------------------------------------------------------------

    def change_music_volume(self, steps: int) -> bool:
        """
        Raise or lower the music volume by VOLUME_STEP for each step, within 0 and 100, and keep it.

        Args:
            steps (int): The number of steps, negative to lower the volume.

        Returns:
            bool: True if the volume changed (the view only redraws in that case).
        """
        preferences = self.preferences.value
        volume = self._new_volume(preferences.music_volume, steps)
        if volume == preferences.music_volume:
            return False
        self._keep(replace(preferences, music_volume=volume))
        return True

    def change_effects_volume(self, steps: int) -> bool:
        """
        Raise or lower the sound effects volume by VOLUME_STEP for each step, within 0 and 100, and keep it.

        Args:
            steps (int): The number of steps, negative to lower the volume.

        Returns:
            bool: True if the volume changed (the view only redraws in that case).
        """
        preferences = self.preferences.value
        volume = self._new_volume(preferences.effects_volume, steps)
        if volume == preferences.effects_volume:
            return False
        self._keep(replace(preferences, effects_volume=volume))
        return True

    def back(self) -> None:
        """Go back to the main menu."""
        if self.navigation_manager is None:
            return
        # Imported here: the main menu opens this screen.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)

    # --- helpers -----------------------------------------------------------------

    def _new_volume(self, volume: int, steps: int) -> int:
        """
        Compute a volume moved by some steps, kept within 0 and 100.

        Args:
            volume (int): The current volume.
            steps (int): The number of steps, negative to lower the volume.

        Returns:
            int: The new volume.
        """
        new_volume = volume + steps * self.VOLUME_STEP
        if new_volume < MIN_VOLUME:
            return MIN_VOLUME
        if new_volume > MAX_VOLUME:
            return MAX_VOLUME
        return new_volume

    def _keep(self, preferences: Preferences) -> None:
        """
        Use new preferences and write them in the file.

        They are saved before the observers are told: the translations read the language from the
        store, so the texts translated again show the new language.

        Args:
            preferences (Preferences): The new preferences.
        """
        self.store.save(preferences)
        self.audio.apply(preferences)
        self.preferences.value = preferences
