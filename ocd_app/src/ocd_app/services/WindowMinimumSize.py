"""Forbid the player to make the window smaller than a size.

pygame 2.6 does not expose SDL_SetWindowMinimumSize, so it is called in the SDL library
loaded by pygame itself (the one in pygame.libs), through ctypes.
"""

import ctypes
import ctypes.util
from pathlib import Path

import pygame
from pygame._sdl2.video import Window


def _sdl_library() -> ctypes.CDLL | None:
    """The SDL2 library used by pygame: the bundled one first, the system one otherwise."""
    bundled = sorted((Path(pygame.__file__).parent.parent / "pygame.libs").glob("libSDL2-*.so*"))
    path = str(bundled[0]) if bundled else ctypes.util.find_library("SDL2")
    if path is None:
        return None
    try:
        return ctypes.CDLL(path)
    except OSError:
        return None


def set_minimum_size(size: tuple[int, int]) -> bool:
    """
    Forbid the window to get smaller than a size (the window manager enforces it while resizing).

    Args:
        size (tuple[int, int]): The minimum width and height, in pixels.

    Returns:
        bool: True if the minimum is set, False if SDL could not be reached (the window stays free).
    """
    sdl = _sdl_library()
    if sdl is None:
        return False
    sdl.SDL_GetWindowFromID.restype = ctypes.c_void_p
    sdl.SDL_GetWindowFromID.argtypes = [ctypes.c_uint32]
    sdl.SDL_SetWindowMinimumSize.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    window = sdl.SDL_GetWindowFromID(Window.from_display_module().id)
    if not window:
        return False
    sdl.SDL_SetWindowMinimumSize(window, *size)
    return True
