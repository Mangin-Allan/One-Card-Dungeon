import os
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from ocd_app.services.AudioManager import SoundEffect
from ocd_app.services.PygameAudioBackend import PygameAudioBackend

SOUNDS = Path(__file__).resolve().parents[3] / "assets" / "sounds"


@pytest.fixture(autouse=True)
def dummy_audio() -> Iterator[None]:
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    yield
    pygame.mixer.quit()


def test_every_sound_effect_has_a_file() -> None:
    backend = PygameAudioBackend(SOUNDS)

    assert set(backend.loaded_effects) == set(SoundEffect)


def test_the_music_has_a_file() -> None:
    assert PygameAudioBackend(SOUNDS).has_music


def test_missing_files_give_a_silent_backend(tmp_path: Path) -> None:
    backend = PygameAudioBackend(tmp_path)

    backend.play_effect(SoundEffect.MOVE, 1.0)
    backend.play_music(1.0)
    backend.set_music_volume(0.5)
    backend.stop_music()

    assert backend.loaded_effects == ()
    assert not backend.has_music
