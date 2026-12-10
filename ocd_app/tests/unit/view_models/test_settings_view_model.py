from pathlib import Path
from unittest.mock import Mock

from ocd_app.services.Preferences import Language, Preferences, PreferencesStore
from ocd_app.view_models.SettingsViewModel import SettingsViewModel
from ocd_app.views.HomeView import HomeView


def make_view_model(tmp_path: Path, preferences: Preferences | None = None) -> tuple[SettingsViewModel, PreferencesStore]:
    store = PreferencesStore(tmp_path / "preferences.json")
    if preferences is not None:
        store.save(preferences)
    return SettingsViewModel(store), store


def test_the_screen_shows_the_saved_preferences(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.ENGLISH, 30, 70))

    assert view_model.language.value is Language.ENGLISH
    assert view_model.music_volume.value == 30
    assert view_model.effects_volume.value == 70


def test_choosing_a_language_keeps_it_for_the_next_launch(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path)

    changed = view_model.select_language(Language.ENGLISH)

    assert changed
    assert view_model.language.value is Language.ENGLISH
    assert store._load().language is Language.ENGLISH


def test_choosing_the_current_language_changes_nothing(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path)

    assert not view_model.select_language(Language.FRENCH)


def test_the_music_volume_goes_by_steps_of_ten_and_is_kept(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path, Preferences(Language.FRENCH, 50, 50))

    changed = view_model.change_music_volume(-1)

    assert changed
    assert view_model.music_volume.value == 40
    assert store._load().music_volume == 40


def test_the_effects_volume_is_set_apart_from_the_music(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path, Preferences(Language.FRENCH, 50, 50))

    view_model.change_effects_volume(1)

    assert store._load() == Preferences(Language.FRENCH, 50, 60)


def test_a_volume_can_not_go_above_one_hundred(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.FRENCH, 100, 100))

    assert not view_model.change_music_volume(1)
    assert not view_model.can_raise_music.value
    assert view_model.can_lower_music.value


def test_a_volume_can_not_go_below_zero(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.FRENCH, 0, 0))

    assert not view_model.change_effects_volume(-1)
    assert not view_model.can_lower_effects.value
    assert view_model.can_raise_effects.value


def test_back_goes_back_to_the_main_menu(tmp_path: Path) -> None:
    navigation = Mock()
    view_model = SettingsViewModel(PreferencesStore(tmp_path / "preferences.json"), Mock(), navigation)

    view_model.back()

    navigation.goto.assert_called_once_with(HomeView)


def test_a_new_volume_is_heard_at_once(tmp_path: Path) -> None:
    audio = Mock()
    view_model = SettingsViewModel(PreferencesStore(tmp_path / "preferences.json"), audio)

    view_model.change_effects_volume(-1)

    audio.apply.assert_called_once_with(view_model.preferences.value)


def test_the_derived_values_follow_a_change(tmp_path: Path) -> None:
    view_model, _ = make_view_model(tmp_path, Preferences(Language.FRENCH, 10, 50))
    values: list[int] = []
    can_lower: list[bool] = []
    view_model.music_volume.subscribe(values.append)
    view_model.can_lower_music.subscribe(can_lower.append)

    view_model.change_music_volume(-1)
    view_model.change_effects_volume(1)  # the music does not change: nothing more is told

    assert values == [0]
    assert can_lower == [False]


def test_the_language_is_saved_before_the_texts_are_translated_again(tmp_path: Path) -> None:
    view_model, store = make_view_model(tmp_path)
    seen: list[Language] = []
    view_model.language.subscribe(lambda _language: seen.append(store.preferences.language))

    view_model.select_language(Language.ENGLISH)

    assert seen == [Language.ENGLISH]
