"""The preferences of the player (language, sound), kept in a JSON file between two launches."""

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import cast


class Language(Enum):
    """The languages of the game. The value is the code written in the file."""

    FRENCH = "fr"
    ENGLISH = "en"


MIN_VOLUME = 0
MAX_VOLUME = 100


@dataclass(frozen=True)
class Preferences:
    """
    The preferences of the player.

    Attributes:
        language (Language): The language of the texts of the game.
        music_volume (int): The volume of the background music, from 0 to 100.
        effects_volume (int): The volume of the sound effects (dice, attacks...), from 0 to 100.
    """

    language: Language = Language.FRENCH
    music_volume: int = MAX_VOLUME
    effects_volume: int = MAX_VOLUME


class PreferencesStore:
    """
    Read and write the preferences in a JSON file.

    The file is never trusted: if it is missing or unreadable, the default preferences are used,
    and a wrong value only falls back to its own default.

    Attributes:
        path (Path): The JSON file of the preferences.

    Methods:
        load(self) -> Preferences:
            Read the preferences from the file.
        save(self, preferences: Preferences) -> None:
            Write the preferences in the file.
    """

    def __init__(self, path: Path) -> None:
        """
        Create a store.

        Args:
            path (Path): The JSON file of the preferences.
        """
        self.path = path

    def load(self) -> Preferences:
        """
        Read the preferences from the file.

        Returns:
            Preferences: The saved preferences, or the defaults for what can't be read.
        """
        try:
            raw_data: object = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return Preferences()
        if not isinstance(raw_data, dict):
            return Preferences()
        data = cast(dict[str, object], raw_data)

        defaults = Preferences()
        language = self._load_language(data.get("language"), defaults.language)
        music_volume = self._load_volume(data.get("music_volume"), defaults.music_volume)
        effects_volume = self._load_volume(data.get("effects_volume"), defaults.effects_volume)
        return Preferences(language=language, music_volume=music_volume, effects_volume=effects_volume)

    def save(self, preferences: Preferences) -> None:
        """
        Write the preferences in the file.

        Args:
            preferences (Preferences): The preferences to keep.
        """
        data: dict[str, object] = {
            "language": preferences.language.value,
            "music_volume": preferences.music_volume,
            "effects_volume": preferences.effects_volume,
        }
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @staticmethod
    def _load_language(value: object, default: Language) -> Language:
        """
        Read a language code.

        Args:
            value (object): The value found in the file.
            default (Language): The language used if the value is not a known code.

        Returns:
            Language: The language of the code.
        """
        for language in Language:
            if language.value == value:
                return language
        return default

    @staticmethod
    def _load_volume(value: object, default: int) -> int:
        """
        Read a volume.

        Args:
            value (object): The value found in the file.
            default (int): The volume used if the value is not an integer from 0 to 100.

        Returns:
            int: The volume.
        """
        if not isinstance(value, int) or isinstance(value, bool):
            return default
        if value < MIN_VOLUME or value > MAX_VOLUME:
            return default
        return value
