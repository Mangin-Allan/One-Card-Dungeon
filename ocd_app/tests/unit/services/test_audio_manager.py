import os
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.Preferences import Preferences
from ocd_app.services.SoundEffect import SoundEffect

SOUNDS = Path(__file__).resolve().parents[3] / "assets" / "sounds"


@pytest.fixture(autouse=True)
def dummy_audio(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    monkeypatch.setattr(AudioManager, "_instance", None)
    yield
    pygame.mixer.quit()


def test_every_sound_effect_has_a_file() -> None:
    assert set(AudioManager(SOUNDS, Preferences()).sounds) == set(SoundEffect)


def test_an_effect_is_played_at_the_effects_volume() -> None:
    audio = AudioManager(SOUNDS, Preferences(effects_volume=70))

    audio.play(SoundEffect.MOVE)

    assert audio.sounds[SoundEffect.MOVE].get_volume() == pytest.approx(0.7, abs=0.01)


def test_new_preferences_change_the_music_volume() -> None:
    audio = AudioManager(SOUNDS, Preferences(music_volume=100))
    audio.start_music()

    audio.apply(Preferences(music_volume=30))

    assert pygame.mixer.music.get_volume() == pytest.approx(0.3, abs=0.01)


def test_a_missing_folder_gives_a_silent_manager(tmp_path: Path) -> None:
    audio = AudioManager(tmp_path, Preferences())

    audio.start_music()
    audio.play(SoundEffect.DICE)

    assert audio.sounds == {}


def test_the_configured_manager_is_shared() -> None:
    configured = AudioManager.instance(SOUNDS, Preferences())

    assert AudioManager.instance() is configured
    assert set(configured.sounds) == set(SoundEffect)


def test_without_configuration_the_shared_manager_is_silent() -> None:
    audio = AudioManager.instance()

    audio.start_music()
    audio.play(SoundEffect.DICE)

    assert audio.sounds == {}
    assert AudioManager.instance() is audio
