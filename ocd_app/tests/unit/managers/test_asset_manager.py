from collections.abc import Generator
from pathlib import Path

import pygame
import pytest
from ocd_app.managers.AssetManager import AssetManager


@pytest.fixture(autouse=True)
def reset_singleton(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    monkeypatch.setattr(AssetManager, "_instance", None)
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


@pytest.fixture
def asset_directory(tmp_path: Path) -> Path:
    nested_directory = tmp_path / "nested"
    nested_directory.mkdir()

    image = pygame.Surface((8, 8))
    pygame.image.save(image, tmp_path / "hero.png")
    pygame.image.save(image, nested_directory / "floor.jpg")
    (tmp_path / "ignored.txt").write_text("not an image")

    return tmp_path


def test_initialize_loads_supported_images_recursively(asset_directory: Path) -> None:
    manager = AssetManager.instance(asset_directory)

    assert isinstance(manager.get("hero"), pygame.Surface)
    assert isinstance(manager.get("floor"), pygame.Surface)
    assert manager.get("ignored") is None
    assert manager.get("unknown") is None


def test_instance_returns_the_initialized_singleton(asset_directory: Path) -> None:
    manager = AssetManager.instance(asset_directory)

    assert AssetManager.instance() is manager
    assert AssetManager.instance(asset_directory) is manager


def test_instance_initializes_the_singleton(asset_directory: Path) -> None:
    manager = AssetManager.instance(asset_directory)

    assert manager is AssetManager.instance()


def test_initialize_rejects_a_missing_directory(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="does not exist"):
        AssetManager.instance(tmp_path / "missing")


def test_initialize_rejects_a_different_directory(
    asset_directory: Path, tmp_path: Path
) -> None:
    AssetManager.instance(asset_directory)
    other_directory = tmp_path / "other"
    other_directory.mkdir()

    with pytest.raises(ValueError, match="another directory"):
        AssetManager.instance(other_directory)


def test_load_rejects_duplicate_asset_names(tmp_path: Path) -> None:
    first_directory = tmp_path / "first"
    second_directory = tmp_path / "second"
    first_directory.mkdir()
    second_directory.mkdir()

    image = pygame.Surface((8, 8))
    pygame.image.save(image, first_directory / "tile.png")
    pygame.image.save(image, second_directory / "tile.jpg")

    with pytest.raises(ValueError, match="Duplicate asset name: tile"):
        AssetManager.instance(tmp_path)
