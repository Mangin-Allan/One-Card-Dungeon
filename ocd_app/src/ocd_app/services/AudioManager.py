"""The sounds of the game: a background music and short sound effects, at the volumes of the preferences."""

from pathlib import Path
from typing import ClassVar

import pygame
from ocd_app.services.Preferences import MAX_VOLUME, Preferences
from ocd_app.services.SoundEffect import SoundEffect

MUSIC_FILE = "ambiance.wav"


class AudioManager:
    """
    Play the music and the sound effects of a folder with pygame.mixer, through one shared instance.

    Without a sound device or without a file, the sound is just not played: the game never stops for it.

    Attributes:
        preferences (Preferences): The current volumes.
        sounds (dict[SoundEffect, pygame.mixer.Sound]): The effects whose file could be loaded.

    Methods:
        instance(cls, folder: Path | None = None, preferences: Preferences | None = None) -> AudioManager:
            The shared manager, configured on the first call with a folder.
        play(self, effect: SoundEffect) -> None:
            Play a sound effect at the effects volume.
        start_music(self) -> None:
            Start the background music, in a loop.
        apply(self, preferences: Preferences) -> None:
            Use new volumes at once.
    """

    _instance: ClassVar["AudioManager | None"] = None

    def __init__(self, folder: Path | None, preferences: Preferences) -> None:
        """
        Start the mixer and load the sounds "<effect>.wav" and "ambiance.wav" of the folder.

        Args:
            folder (Path | None): The folder of the sounds, None for a silent manager.
            preferences (Preferences): The volumes to use.
        """
        self.preferences = preferences
        self.sounds: dict[SoundEffect, pygame.mixer.Sound] = {}
        self._music: Path | None = None
        if folder is None or not self._init_mixer():
            return
        for effect in SoundEffect:
            path = folder / f"{effect.value}.wav"
            if path.is_file():
                self.sounds[effect] = pygame.mixer.Sound(str(path))
        if (folder / MUSIC_FILE).is_file():
            self._music = folder / MUSIC_FILE

    @classmethod
    def instance(cls, folder: Path | None = None, preferences: Preferences | None = None) -> "AudioManager":
        """
        Get the shared manager. The app configures it once at launch with the folder of the sounds;
        without configuration (tests, a view tried alone) it is a silent manager.

        Args:
            folder (Path | None): The folder of the sounds, given once by the app.
            preferences (Preferences | None): The volumes, given with the folder.

        Returns:
            AudioManager: The shared manager.
        """
        if folder is not None:
            cls._instance = cls(folder, preferences or Preferences())
        elif cls._instance is None:
            cls._instance = cls(None, Preferences())
        return cls._instance

    def play(self, effect: SoundEffect) -> None:
        """
        Play a sound effect at the effects volume.

        Args:
            effect (SoundEffect): The effect to play.
        """
        sound = self.sounds.get(effect)
        if sound is not None and self.preferences.effects_volume > 0:
            sound.set_volume(self.preferences.effects_volume / MAX_VOLUME)
            sound.play()

    def start_music(self) -> None:
        """Start the background music, in a loop, at the music volume (0 plays it silently)."""
        if self._music is None:
            return
        pygame.mixer.music.load(str(self._music))
        pygame.mixer.music.set_volume(self.preferences.music_volume / MAX_VOLUME)
        pygame.mixer.music.play(loops=-1)

    def apply(self, preferences: Preferences) -> None:
        """
        Use new volumes at once.

        Args:
            preferences (Preferences): The new preferences.
        """
        self.preferences = preferences
        if self._music is not None:
            pygame.mixer.music.set_volume(preferences.music_volume / MAX_VOLUME)

    @staticmethod
    def _init_mixer() -> bool:
        """Start the mixer if needed. Returns False when there is no sound device."""
        if pygame.mixer.get_init():
            return True
        try:
            pygame.mixer.init()
        except pygame.error:
            return False
        return True
