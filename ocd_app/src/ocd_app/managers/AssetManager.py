"""Centralized loading and access to the game's graphical assets."""

from pathlib import Path
from random import choice
from typing import ClassVar

import pygame
from pygame.surface import Surface


class AssetManager:
    """Load and cache application assets through one shared instance."""

    _instance: ClassVar["AssetManager | None"] = None
    SUPPORTED_EXTENSIONS: ClassVar[frozenset[str]] = frozenset(
        {".bmp", ".jpg", ".jpeg", ".png", ".webp"}
    )

    def __init__(self, assets_directory: str | Path) -> None:
        self._assets_directory = Path(assets_directory)
        self._assets: dict[str, Surface] = {}
        self._assets_by_folder: dict[str, list[Surface]] = {}
        self._loaded = False

    @classmethod
    def initialize(cls, assets_directory: str | Path) -> "AssetManager":
        """Create the shared manager and load assets from ``assets_directory``."""
        directory = Path(assets_directory)
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.__init__(directory)
        elif cls._instance._assets_directory != directory:
            raise ValueError(
                "AssetManager is already configured with another directory."
            )

        cls._instance.load()
        return cls._instance

    @classmethod
    def instance(cls) -> "AssetManager":
        """Return the initialized application-wide manager."""
        if cls._instance is None:
            raise RuntimeError("AssetManager must be initialized before use.")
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
            image = pygame.image.load(str(path))
            self._assets[asset_name] = image
            folder_name = path.parent.name
            self._assets_by_folder.setdefault(folder_name, []).append(image)

        self._loaded = True

    def get(self, asset_name: str) -> Surface | None:
        """Return the asset identified by its filename stem, if it exists."""
        return self._assets.get(asset_name)

    def get_random_from_folder(self, folder_name: str) -> Surface | None:
        """Return a random cached asset from a folder, if one is available."""
        assets = self._assets_by_folder.get(folder_name, [])
        return choice(assets) if assets else None
