from pathlib import Path

from fakes.FakeAudioBackend import FakeAudioBackend
from ocd_app.services.AudioManager import AudioManager, SoundEffect
from ocd_app.services.Preferences import Language, Preferences, PreferencesStore
from ocd_app.view_models.SettingsViewModel import SettingsAction, SettingsViewModel


def make_view_model(tmp_path: Path, preferences: Preferences | None = None) -> tuple[SettingsViewModel, PreferencesStore]:
    store = PreferencesStore(tmp_path / "preferences.json")
    if preferences is not None:
        store.save(preferences)
    return SettingsViewModel(store), store


def test_the_screen_shows_the_saved_preferences(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.ENGLISH, 30, 70))

    assert view_model.language is Language.ENGLISH
    assert view_model.music_label == "30%"
    assert view_model.effects_label == "70%"


def test_choosing_a_language_keeps_it_for_the_next_launch(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path)

    changed = view_model.select_language(Language.ENGLISH)

    assert changed
    assert view_model.language is Language.ENGLISH
    assert store.load().language is Language.ENGLISH


def test_choosing_the_current_language_changes_nothing(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path)

    assert not view_model.select_language(Language.FRENCH)


def test_the_music_volume_goes_by_steps_of_ten_and_is_kept(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path, Preferences(Language.FRENCH, 50, 50))

    changed = view_model.change_music_volume(-1)

    assert changed
    assert view_model.music_label == "40%"
    assert store.load().music_volume == 40


def test_the_effects_volume_is_set_apart_from_the_music(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path, Preferences(Language.FRENCH, 50, 50))

    view_model.change_effects_volume(1)

    assert store.load() == Preferences(Language.FRENCH, 50, 60)


def test_a_volume_can_not_go_above_one_hundred(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.FRENCH, 100, 100))

    assert not view_model.change_music_volume(1)
    assert not view_model.can_raise_music
    assert view_model.can_lower_music


def test_a_volume_can_not_go_below_zero(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.FRENCH, 0, 0))

    assert not view_model.change_effects_volume(-1)
    assert not view_model.can_lower_effects
    assert view_model.can_raise_effects


def test_back_asks_to_leave_the_screen(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path)

    assert view_model.back() is SettingsAction.BACK


def test_a_new_volume_is_heard_at_once(tmp_path: Path) -> None:
    backend = FakeAudioBackend()
    store = PreferencesStore(tmp_path / "preferences.json")
    view_model = SettingsViewModel(store, AudioManager(backend, store.load()))

    view_model.change_effects_volume(-1)
    view_model.audio.play(SoundEffect.DICE)

    assert backend.effects == [(SoundEffect.DICE, 0.9)]
