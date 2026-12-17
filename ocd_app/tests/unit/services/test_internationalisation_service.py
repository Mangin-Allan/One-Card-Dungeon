from unittest.mock import Mock

import pytest
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Preferences import Language, Preferences, PreferencesStore


def test_translations_follow_language_changes_in_the_shared_preferences(monkeypatch: pytest.MonkeyPatch) -> None:
    store = Mock(spec=PreferencesStore)
    store.preferences = Preferences(language=Language.FRENCH)
    monkeypatch.setattr(PreferencesStore, "instance", classmethod(lambda _cls: store))
    service = InternationalisationService("unused")
    service._i18n = {
        Language.FRENCH: {"settings_title": "PARAMÈTRES"},
        Language.ENGLISH: {"settings_title": "SETTINGS"},
    }

    assert service.getValue("settings_title") == "PARAMÈTRES"

    store.preferences = Preferences(language=Language.ENGLISH)

    assert service._pref.language is Language.ENGLISH
    assert service.getValue("settings_title") == "SETTINGS"
