"""Centralized loading and access to the game's graphical assets."""

from pathlib import Path
from typing import ClassVar

import pygame
from pygame.surface import Surface


class AssetManager:
    """Load and cache application assets through one shared instance."""

    _instance: ClassVar["AssetManager | None"] = None
    SUPPORTED_EXTENSIONS: ClassVar[frozenset[str]] = frozenset(
        {".bmp", ".jpg", ".jpeg", ".png", ".webp"}
    )

    def _initialize(self, assets_directory: str | Path) -> None:
        self._assets_directory = Path(assets_directory)
        self._assets: dict[str, Surface] = {}
        self._loaded = False


    @classmethod
    def instance(cls, assets_directory: str | Path | None = None) -> "AssetManager":
        """Return the singleton, initializing it when necessary."""
        if cls._instance is None:
            if assets_directory is None:
                raise ValueError("AssetManager must be initialized with a directory.")
            cls._instance = super().__new__(cls)
            cls._instance._initialize(assets_directory)
            cls._instance.load()
        elif (
            assets_directory is not None
            and cls._instance._assets_directory != Path(assets_directory)
        ):
            raise ValueError(
                "AssetManager is already configured with another directory."
            )
        return cls._instance

    def load(self) -> None:
        """Load every supported image in the configured directory recursively."""
        if self._loaded:
            return
        if not self._assets_directory.is_dir():
            raise FileNotFoundError(
                f"Asset directory does not exist: {self._assets_directory}"
            )

        for path in sorted(self._assets_directory.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
                continue

            asset_name = path.stem
            if asset_name in self._assets:
                raise ValueError(f"Duplicate asset name: {asset_name}")
            self._assets[asset_name] = pygame.image.load(str(path))

        self._loaded = True

    def get(self, asset_name: str) -> Surface | None:
        """Return the asset identified by its filename stem, if it exists."""
        return self._assets.get(asset_name)
