"""The state of the settings screen, without pygame."""

from dataclasses import replace
from enum import Enum

from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.Preferences import (
    MAX_VOLUME,
    MIN_VOLUME,
    Language,
    Preferences,
    PreferencesStore,
)


class SettingsAction(Enum):
    """What the view has to do after an action of the view model."""

    NONE = "none"
    BACK = "back"


class SettingsViewModel:
    """
    The state of the settings screen: the language, the music volume and the sound effects volume.

    Each change is written in the preferences file at once, so nothing is lost if the game is closed.
    The new volumes are heard at once, and the shared translation service reads language changes immediately.

    Attributes:
        VOLUME_STEP (int): How much a volume changes for each click on "-" or "+".
        store (PreferencesStore): Where the preferences are read and written.
        preferences (Preferences): The current preferences.
        audio (AudioManager): The sounds of the game, given the new volumes.

    Methods:
        select_language(self, language: Language) -> bool:
            Choose the language of the game.
        change_music_volume(self, steps: int) -> bool:
            Raise or lower the music volume.
        change_effects_volume(self, steps: int) -> bool:
            Raise or lower the sound effects volume.
        back(self) -> SettingsAction:
            Ask to leave the screen.
    """

    VOLUME_STEP: int = 10

    def __init__(self, store: PreferencesStore, audio: AudioManager | None = None) -> None:
        """
        Create the state of the screen from the saved preferences.

        Args:
            store (PreferencesStore): Where the preferences are read and written.
            audio (AudioManager | None): The sounds of the game (the shared manager if not given).
        """
        self.store = store
        self.preferences: Preferences = store.preferences
        self.audio = AudioManager.instance() if audio is None else audio

    # --- language ----------------------------------------------------------------

    @property
    def language(self) -> Language:
        """
        Returns:
            Language: The language of the game.
        """
        return self.preferences.language

    def select_language(self, language: Language) -> bool:
        """
        Choose the language of the game, and keep it.

        Args:
            language (Language): The language chosen.

        Returns:
            bool: True if the language changed (the view only redraws in that case).
        """
        if language is self.preferences.language:
            return False
        self._keep(replace(self.preferences, language=language))
        return True

    # --- volumes -----------------------------------------------------------------

    @property
    def music_label(self) -> str:
        """
        Returns:
            str: The music volume as shown on the screen, for example "70%".
        """
        return f"{self.preferences.music_volume}%"

    @property
    def effects_label(self) -> str:
        """
        Returns:
            str: The sound effects volume as shown on the screen, for example "70%".
        """
        return f"{self.preferences.effects_volume}%"

    @property
    def can_lower_music(self) -> bool:
        """
        Returns:
            bool: Whether the music volume can still go down.
        """
        return self.preferences.music_volume > MIN_VOLUME

    @property
    def can_raise_music(self) -> bool:
        """
        Returns:
            bool: Whether the music volume can still go up.
        """
        return self.preferences.music_volume < MAX_VOLUME

    @property
    def can_lower_effects(self) -> bool:
        """
        Returns:
            bool: Whether the sound effects volume can still go down.
        """
        return self.preferences.effects_volume > MIN_VOLUME

    @property
    def can_raise_effects(self) -> bool:
        """
        Returns:
            bool: Whether the sound effects volume can still go up.
        """
        return self.preferences.effects_volume < MAX_VOLUME

    def change_music_volume(self, steps: int) -> bool:
        """
        Raise or lower the music volume by VOLUME_STEP for each step, within 0 and 100, and keep it.

        Args:
            steps (int): The number of steps, negative to lower the volume.

        Returns:
            bool: True if the volume changed (the view only redraws in that case).
        """
        volume = self._new_volume(self.preferences.music_volume, steps)
        if volume == self.preferences.music_volume:
            return False
        self._keep(replace(self.preferences, music_volume=volume))
        return True

    def change_effects_volume(self, steps: int) -> bool:
        """
        Raise or lower the sound effects volume by VOLUME_STEP for each step, within 0 and 100, and keep it.

        Args:
            steps (int): The number of steps, negative to lower the volume.

        Returns:
            bool: True if the volume changed (the view only redraws in that case).
        """
        volume = self._new_volume(self.preferences.effects_volume, steps)
        if volume == self.preferences.effects_volume:
            return False
        self._keep(replace(self.preferences, effects_volume=volume))
        return True

    def back(self) -> SettingsAction:
        """
        Ask to leave the screen.

        Returns:
            SettingsAction: BACK, the view does the navigation.
        """
        return SettingsAction.BACK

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

        Args:
            preferences (Preferences): The new preferences.
        """
        self.preferences = preferences
        self.store.save(preferences)
        self.audio.apply(preferences)
