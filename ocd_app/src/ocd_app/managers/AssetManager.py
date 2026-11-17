"""Centralized loading and access to the game's graphical assets."""

from pathlib import Path
from typing import ClassVar

import pygame
from pygame.surface import Surface


class AssetManager:
    """
    Load and cache application assets through one shared instance (singleton).

    Each image is found by the name of its file without the extension: "orc" for "orc.png".

    Attributes:
        SUPPORTED_EXTENSIONS (frozenset[str]): The image extensions that are loaded.

    Methods:
        instance(cls, assets_directory: str | Path | None = None) -> AssetManager:
            Get the shared instance, created on the first call.
        load(self) -> None:
            Load every image of the directory.
        get(self, asset_name: str) -> Surface | None:
            Get an image by its name.
    """

    _instance: ClassVar["AssetManager | None"] = None
    SUPPORTED_EXTENSIONS: ClassVar[frozenset[str]] = frozenset(
        {".bmp", ".jpg", ".jpeg", ".png", ".webp"}
    )

    def _initialize(self, assets_directory: str | Path) -> None:
        """
        Set the directory and the empty cache (used instead of __init__ by the singleton).

        Args:
            assets_directory (str | Path): The directory searched for images.
        """
        self._assets_directory = Path(assets_directory)
        self._assets: dict[str, Surface] = {}
        self._loaded = False


    @classmethod
    def instance(cls, assets_directory: str | Path | None = None) -> "AssetManager":
        """
        Return the singleton, initializing it when necessary.

        Args:
            assets_directory (str | Path | None): The directory of the images, required on the first call.

        Returns:
            AssetManager: The shared instance.

        Raises:
            ValueError: If the first call has no directory, or a later call gives another directory.
        """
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
        """
        Return the asset identified by its filename stem, if it exists.

        Args:
            asset_name (str): The name of the file without extension, for example "orc".

        Returns:
            Surface | None: The image, or None if there is no such asset.
        """
        return self._assets.get(asset_name)
