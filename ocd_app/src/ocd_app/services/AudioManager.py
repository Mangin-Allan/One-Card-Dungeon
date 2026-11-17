"""The sounds of the game: a background music and short sound effects, at the volumes of the preferences."""

from abc import ABC, abstractmethod
from enum import Enum

from ocd_app.services.Preferences import MAX_VOLUME, Preferences


class SoundEffect(Enum):
    """The sound effects of the game. The value is the name of the file in assets/sounds."""

    MOVE = "move"
    ATTACK = "attack"
    BLOCK = "block"
    DICE = "dice"


class IAudioBackend(ABC):
    """
    What really plays the sounds (pygame.mixer in the game, a fake in the tests).
    The volumes go from 0.0 to 1.0.

    Methods:
        play_effect(self, effect: SoundEffect, volume: float) -> None:
            Play a sound effect once.
        play_music(self, volume: float) -> None:
            Start the background music, in a loop.
        set_music_volume(self, volume: float) -> None:
            Change the volume of the music being played.
        stop_music(self) -> None:
            Stop the background music.
    """

    @abstractmethod
    def play_effect(self, effect: SoundEffect, volume: float) -> None:
        """Play a sound effect once."""

    @abstractmethod
    def play_music(self, volume: float) -> None:
        """Start the background music, in a loop."""

    @abstractmethod
    def set_music_volume(self, volume: float) -> None:
        """Change the volume of the music being played."""

    @abstractmethod
    def stop_music(self) -> None:
        """Stop the background music."""


class SilentAudioBackend(IAudioBackend):
    """A backend that plays nothing: no sound device, or the tests of the views."""

    def play_effect(self, effect: SoundEffect, volume: float) -> None:
        """Play nothing."""

    def play_music(self, volume: float) -> None:
        """Play nothing."""

    def set_music_volume(self, volume: float) -> None:
        """Play nothing."""

    def stop_music(self) -> None:
        """Play nothing."""


class AudioManager:
    """
    Play the music and the sound effects at the volumes chosen in the preferences.
    A volume at 0 mutes: the effect is not played, the music is stopped.

    Attributes:
        backend (IAudioBackend): What really plays the sounds.
        preferences (Preferences): The current volumes.

    Methods:
        silent(cls) -> AudioManager:
            A manager that plays nothing.
        play(self, effect: SoundEffect) -> None:
            Play a sound effect at the effects volume.
        start_music(self) -> None:
            Start the background music at the music volume.
        apply(self, preferences: Preferences) -> None:
            Use new volumes at once.
    """

    def __init__(self, backend: IAudioBackend, preferences: Preferences) -> None:
        """
        Create the manager. The music does not start before start_music.

        Args:
            backend (IAudioBackend): What really plays the sounds.
            preferences (Preferences): The volumes to use.
        """
        self.backend = backend
        self.preferences = preferences
        self._music_wanted = False
        self._music_playing = False

    @classmethod
    def silent(cls) -> "AudioManager":
        """
        Get a manager that plays nothing.

        Returns:
            AudioManager: A manager on a silent backend.
        """
        return cls(SilentAudioBackend(), Preferences())

    def play(self, effect: SoundEffect) -> None:
        """
        Play a sound effect at the effects volume, unless the effects are muted.

        Args:
            effect (SoundEffect): The effect to play.
        """
        if self.preferences.effects_volume > 0:
            self.backend.play_effect(effect, self.preferences.effects_volume / MAX_VOLUME)

    def start_music(self) -> None:
        """Start the background music at the music volume, unless the music is muted."""
        self._music_wanted = True
        self._sync_music()

    def apply(self, preferences: Preferences) -> None:
        """
        Use new volumes at once (the music being played changes its volume).

        Args:
            preferences (Preferences): The new preferences.
        """
        self.preferences = preferences
        self._sync_music()

    def _sync_music(self) -> None:
        """Start, stop or change the volume of the music to match the preferences."""
        if not self._music_wanted:
            return
        volume = self.preferences.music_volume / MAX_VOLUME
        if volume == 0:
            if self._music_playing:
                self.backend.stop_music()
                self._music_playing = False
        elif self._music_playing:
            self.backend.set_music_volume(volume)
        else:
            self.backend.play_music(volume)
            self._music_playing = True
