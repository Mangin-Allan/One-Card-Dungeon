import json
from pathlib import Path
from typing import Any, ClassVar, TypeGuard

from ocd_app.services.Preferences import Language, Preferences, PreferencesStore


class InternationalisationService:


    I18N_FOLDER = "i18n"
    _instance: ClassVar["InternationalisationService | None"] = None

    def __init__(self, assets_directory: str | Path) -> None:
        self._assets_directory = Path(assets_directory)
        self._assets_directory = self._assets_directory / self.I18N_FOLDER
        self._i18n: dict[Language, dict[str, str]] = {}
        self.store = PreferencesStore.instance()

    @property
    def _pref(self) -> Preferences:
        """The current preferences, read from the shared store."""
        return self.store.preferences

    def _is_dict_str_str(self, val: Any) -> TypeGuard[dict[str, str]]:
        return (
            isinstance(val, dict)
            and all(isinstance(k, str) and isinstance(v, str) for k, v in val.items()) # pyright: ignore[reportUnknownVariableType] <- ok car on le vérifie justement ici
        )

    def _load(self):
        if not self._assets_directory.is_dir():
            raise FileNotFoundError(
                f"Asset directory does not exist: {self._assets_directory}"
            )

        for language in Language:
            path = self._assets_directory / (language.value + ".json")
            if not path.is_file():
                raise FileNotFoundError(
                    f"{language} language file not found : {path}"
                )

            with open(path,"r") as file:
                data = json.load(file)
                if not self._is_dict_str_str(data): 
                    raise ValueError(f"Json data of the file {path} is invalid.")
                self._i18n[language] = data

    @classmethod
    def getInstance(cls, assets_directory: str | Path | None = None) -> "InternationalisationService":
        if cls._instance is None:
            if assets_directory is None:
                raise ValueError("InternationalisationService must be initialized with a directory.")
            cls._instance = cls(assets_directory)
            cls._instance._load()
        elif (
            assets_directory is not None
            and cls._instance._assets_directory
            != Path(assets_directory) / cls.I18N_FOLDER
        ):
            raise ValueError(
                "InternationalisationService is already configured with another directory."
            )
        return  cls._instance

    def getValue(self, key: str) -> str:
        language = self._pref.language
        if key not in self._i18n[language]:
            raise ValueError(f"key {key} not defined for language {language}")
        return self._i18n[language][key]