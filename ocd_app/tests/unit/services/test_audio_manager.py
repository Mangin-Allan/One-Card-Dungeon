from fakes.FakeAudioBackend import FakeAudioBackend
from ocd_app.services.AudioManager import AudioManager, SoundEffect
from ocd_app.services.Preferences import Preferences


def make(music: int = 100, effects: int = 100) -> tuple[AudioManager, FakeAudioBackend]:
    backend = FakeAudioBackend()
    return AudioManager(backend, Preferences(music_volume=music, effects_volume=effects)), backend


def test_effect_is_played_at_the_effects_volume() -> None:
    audio, backend = make(effects=70)

    audio.play(SoundEffect.MOVE)

    assert backend.effects == [(SoundEffect.MOVE, 0.7)]


def test_effect_is_not_played_when_effects_are_muted() -> None:
    audio, backend = make(effects=0)

    audio.play(SoundEffect.ATTACK)

    assert backend.effects == []


def test_music_starts_at_the_music_volume() -> None:
    audio, backend = make(music=50)

    audio.start_music()

    assert backend.music_playing
    assert backend.music_volumes == [0.5]


def test_music_does_not_start_when_muted() -> None:
    audio, backend = make(music=0)

    audio.start_music()

    assert not backend.music_playing


def test_new_preferences_change_the_music_volume() -> None:
    audio, backend = make(music=100)
    audio.start_music()

    audio.apply(Preferences(music_volume=30))

    assert backend.music_volumes[-1] == 0.3


def test_muting_the_music_stops_it_and_unmuting_starts_it_again() -> None:
    audio, backend = make(music=100)
    audio.start_music()

    audio.apply(Preferences(music_volume=0))
    assert not backend.music_playing

    audio.apply(Preferences(music_volume=40))
    assert backend.music_playing


def test_new_preferences_change_the_effects_volume() -> None:
    audio, backend = make(effects=100)

    audio.apply(Preferences(effects_volume=20))
    audio.play(SoundEffect.DICE)

    assert backend.effects == [(SoundEffect.DICE, 0.2)]


def test_silent_manager_plays_without_a_sound_device() -> None:
    audio = AudioManager.silent()

    audio.start_music()
    audio.play(SoundEffect.BLOCK)
