"""Play the sounds of the game with pygame.mixer."""

from pathlib import Path

import pygame
from ocd_app.services.AudioManager import IAudioBackend, SoundEffect

MUSIC_FILE = "ambiance.wav"


class PygameAudioBackend(IAudioBackend):
    """
    Play the sound files of a folder with pygame.mixer.

    Each effect is the file "<effect value>.wav", the music is "ambiance.wav".
    Without a sound device or without a file, the matching sound is just not played:
    the game never stops because of the sound.

    Attributes:
        folder (Path): The folder of the sound files.

    Methods:
        loaded_effects (property) -> tuple[SoundEffect, ...]:
            The effects whose file could be loaded.
        has_music (property) -> bool:
            Whether the music file can be played.
    """

    def __init__(self, folder: Path) -> None:
        """
        Start the mixer and load the sound effects.

        Args:
            folder (Path): The folder of the sound files.
        """
        self.folder = folder
        self._effects: dict[SoundEffect, pygame.mixer.Sound] = {}
        self._music = folder / MUSIC_FILE
        self._ready = self._init_mixer()
        if self._ready:
            self._load_effects()

    @property
    def loaded_effects(self) -> tuple[SoundEffect, ...]:
        """The effects whose file could be loaded."""
        return tuple(self._effects)

    @property
    def has_music(self) -> bool:
        """Whether the music file can be played."""
        return self._ready and self._music.is_file()

    def play_effect(self, effect: SoundEffect, volume: float) -> None:
        """
        Play a sound effect once.

        Args:
            effect (SoundEffect): The effect to play.
            volume (float): From 0.0 to 1.0.
        """
        sound = self._effects.get(effect)
        if sound is not None:
            sound.set_volume(volume)
            sound.play()

    def play_music(self, volume: float) -> None:
        """
        Start the background music, in a loop.

        Args:
            volume (float): From 0.0 to 1.0.
        """
        if not self.has_music:
            return
        try:
            pygame.mixer.music.load(str(self._music))
        except pygame.error:
            return
        pygame.mixer.music.set_volume(volume)
        pygame.mixer.music.play(loops=-1)

    def set_music_volume(self, volume: float) -> None:
        """
        Change the volume of the music being played.

        Args:
            volume (float): From 0.0 to 1.0.
        """
        if self._ready:
            pygame.mixer.music.set_volume(volume)

    def stop_music(self) -> None:
        """Stop the background music."""
        if self._ready:
            pygame.mixer.music.stop()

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

    def _load_effects(self) -> None:
        """Load the file of each effect that exists and can be read."""
        for effect in SoundEffect:
            path = self.folder / f"{effect.value}.wav"
            if not path.is_file():
                continue
            try:
                self._effects[effect] = pygame.mixer.Sound(str(path))
            except pygame.error:
                continue
