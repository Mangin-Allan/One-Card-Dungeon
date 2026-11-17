"""Ask the window manager to keep the ratio of the window when the player resizes it (X11 only).

pygame (SDL2) has no option for it, so the hint is given to X11 directly, through ctypes.
Elsewhere (Windows, Wayland, a maximized window...), LetterboxDisplay adds black bars instead.
"""

import ctypes
import ctypes.util

import pygame

_P_ASPECT = 1 << 7  # the flag of XSizeHints telling that min_aspect and max_aspect are set


class _Aspect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int)]


class _XSizeHints(ctypes.Structure):
    """The XSizeHints struct of Xlib, filled only with the ratio."""

    _fields_ = [
        ("flags", ctypes.c_long),
        ("x", ctypes.c_int), ("y", ctypes.c_int),
        ("width", ctypes.c_int), ("height", ctypes.c_int),
        ("min_width", ctypes.c_int), ("min_height", ctypes.c_int),
        ("max_width", ctypes.c_int), ("max_height", ctypes.c_int),
        ("width_inc", ctypes.c_int), ("height_inc", ctypes.c_int),
        ("min_aspect", _Aspect), ("max_aspect", _Aspect),
        ("base_width", ctypes.c_int), ("base_height", ctypes.c_int),
        ("win_gravity", ctypes.c_int),
    ]


def keep_aspect_ratio(width: int, height: int) -> bool:
    """
    Ask the window manager to keep the window at the ratio width / height, from a corner or an edge.

    Args:
        width (int): The width of the ratio.
        height (int): The height of the ratio.

    Returns:
        bool: True if the hint was given (X11), False otherwise (the window is then free).
    """
    if pygame.display.get_driver() != "x11":
        return False
    library = ctypes.util.find_library("X11")
    if library is None:
        return False
    xlib = ctypes.CDLL(library)
    xlib.XOpenDisplay.restype = ctypes.c_void_p
    xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    xlib.XSetWMNormalHints.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_XSizeHints)]
    xlib.XFlush.argtypes = [ctypes.c_void_p]
    xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]

    display = xlib.XOpenDisplay(None)
    if not display:
        return False
    ratio = _Aspect(width, height)
    min_width, min_height = width // 2, height // 2
    hints = _XSizeHints(flags=_P_ASPECT, min_aspect=ratio, max_aspect=ratio)
    hints.flags |= 1 << 4  # PMinSize: the window can not get smaller than half the canvas
    hints.min_width, hints.min_height = min_width, min_height
    xlib.XSetWMNormalHints(display, pygame.display.get_wm_info()["window"], ctypes.byref(hints))
    xlib.XFlush(display)
    xlib.XCloseDisplay(display)
    return True
