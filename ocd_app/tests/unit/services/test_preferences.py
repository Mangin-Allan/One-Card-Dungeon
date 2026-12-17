import json
from pathlib import Path

import pytest
from ocd_app.services.Preferences import Language, Preferences, PreferencesStore


def test_without_a_file_the_default_preferences_are_used(tmp_path: Path) -> None:
    preferences = PreferencesStore(tmp_path / "preferences.json")._load()

    assert preferences == Preferences(language=Language.FRENCH, music_volume=100, effects_volume=100)


def test_saved_preferences_are_read_back(tmp_path: Path) -> None:
    store = PreferencesStore(tmp_path / "preferences.json")
    saved = Preferences(language=Language.ENGLISH, music_volume=30, effects_volume=70)

    store.save(saved)

    assert store._load() == saved


def test_the_file_stores_the_language_by_its_code(tmp_path: Path) -> None:
    path = tmp_path / "preferences.json"

    PreferencesStore(path).save(Preferences(language=Language.ENGLISH, music_volume=30, effects_volume=70))

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "language": "en", "music_volume": 30, "effects_volume": 70,
    }


@pytest.mark.parametrize("content", ["", "not json", "[]", '{"language": 3}'])
def test_an_unreadable_file_falls_back_to_the_defaults(tmp_path: Path, content: str) -> None:
    path = tmp_path / "preferences.json"
    path.write_text(content, encoding="utf-8")

    assert PreferencesStore(path)._load() == Preferences()


def test_a_wrong_value_falls_back_to_its_default_only(tmp_path: Path) -> None:
    path = tmp_path / "preferences.json"
    path.write_text(json.dumps({"language": "de", "music_volume": 250, "effects_volume": 40}), encoding="utf-8")

    preferences = PreferencesStore(path)._load()

    assert preferences == Preferences(language=Language.FRENCH, music_volume=100, effects_volume=40)


def test_instance_returns_the_shared_store_and_keeps_saved_preferences_in_memory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(PreferencesStore, "_instance", None)
    path = tmp_path / "preferences.json"
    store = PreferencesStore.instance(path)
    saved = Preferences(Language.ENGLISH, 30, 70)
    store.save(saved)
    path.write_text("{}", encoding="utf-8")

    shared_store = PreferencesStore.instance()

    assert shared_store is store
    assert shared_store._load() == saved


def test_instance_rejects_a_different_file_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(PreferencesStore, "_instance", None)
    PreferencesStore.instance(tmp_path / "first.json")

    with pytest.raises(ValueError, match="another file path"):
        PreferencesStore.instance(tmp_path / "second.json")
