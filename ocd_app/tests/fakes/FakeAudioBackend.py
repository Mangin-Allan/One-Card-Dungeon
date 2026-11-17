from ocd_app.services.AudioManager import IAudioBackend, SoundEffect


class FakeAudioBackend(IAudioBackend):
    """
    An audio backend that records what it is asked to play, without any sound.

    Attributes:
        effects (list[tuple[SoundEffect, float]]): Every effect played, with its volume.
        music_volumes (list[float]): Every volume given to the music, in order.
        music_playing (bool): Whether the music was started and not stopped.
    """

    def __init__(self) -> None:
        self.effects: list[tuple[SoundEffect, float]] = []
        self.music_volumes: list[float] = []
        self.music_playing = False

    def play_effect(self, effect: SoundEffect, volume: float) -> None:
        self.effects.append((effect, volume))

    def play_music(self, volume: float) -> None:
        self.music_playing = True
        self.music_volumes.append(volume)

    def set_music_volume(self, volume: float) -> None:
        self.music_volumes.append(volume)

    def stop_music(self) -> None:
        self.music_playing = False

    @property
    def played(self) -> list[SoundEffect]:
        """The effects played, without their volume."""
        return [effect for effect, _ in self.effects]
