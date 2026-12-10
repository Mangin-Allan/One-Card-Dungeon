"""The pictures of the game screen, taken from the AssetManager and scaled to their size on the screen."""

import pygame
from ocd_app.managers.AssetManager import AssetManager
from pygame.surface import Surface

STAT_NAMES: tuple[str, ...] = ("move", "attack", "defense", "range")  # the order of the stat cards
ICON_SIZE = 24


def picture(name: str, size: tuple[int, int]) -> Surface:
    """
    An asset scaled to a size.

    Args:
        name (str): The name of the asset.
        size (tuple[int, int]): Its size on the screen.

    Returns:
        Surface: A new surface.

    Raises:
        FileNotFoundError: If the asset is missing.
    """
    asset = AssetManager.instance().get(name)
    if asset is None:
        raise FileNotFoundError(f"Asset '{name}' was not found.")
    return pygame.transform.scale(asset, size)


def stat_icons() -> dict[str, Surface]:
    """The icon of each stat (move, attack, defense, range), by name."""
    return {name: picture(name, (ICON_SIZE, ICON_SIZE)) for name in STAT_NAMES}


def die_picture(value: int, size: int) -> Surface:
    """
    A black die showing a value.

    Args:
        value (int): Its face, from 1 to 6 (0: no pips, a die not rolled yet).
        size (int): Its side on the screen.

    Returns:
        Surface: A new surface.
    """
    die = picture("dice_black", (size, size))
    if value:
        die.blit(picture(f"pips_{value}", (size, size)), (0, 0))
    return die
