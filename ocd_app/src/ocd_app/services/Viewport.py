"""Place a canvas of fixed size in a window of any size, keeping its ratio (letterbox)."""

import math

from pygame import Rect

Size = tuple[int, int]
Point = tuple[int, int]


class Viewport:
    """
    The region of the window where the logical canvas is shown, and the conversions between both.

    The canvas is scaled as much as possible while keeping its ratio, and centered:
    the rest of the window stays as black bars.

    Attributes:
        logical_size (Size): The size of the canvas the views draw on.
        rect (Rect): The region of the window covered by the canvas (set by fit).
        scale (float): The number of window pixels for one canvas pixel.

    Methods:
        fit(self, window_size: Size) -> Rect:
            Place the canvas in a window of this size.
        to_logical(self, point: Point) -> Point:
            Convert a window point to a canvas point.
        to_window(self, rect: Rect) -> Rect:
            Convert a canvas region to the window region that covers it.
        clamp_window(self, window_size: Size) -> Size:
            Raise a window size to the minimum (the logical size).
    """

    def __init__(self, logical_size: Size) -> None:
        """
        Create a viewport, placed in a window of the logical size.

        Args:
            logical_size (Size): The size of the canvas the views draw on.
        """
        self.logical_size = logical_size
        self.scale = 1.0
        self.rect = Rect((0, 0), logical_size)

    def fit(self, window_size: Size) -> Rect:
        """
        Place the canvas in a window of this size.

        Args:
            window_size (Size): The size of the window.

        Returns:
            Rect: The region of the window covered by the canvas.
        """
        logical_width, logical_height = self.logical_size
        window_width, window_height = window_size
        self.scale = min(window_width / logical_width, window_height / logical_height)
        width, height = round(logical_width * self.scale), round(logical_height * self.scale)
        self.rect = Rect((window_width - width) // 2, (window_height - height) // 2, width, height)
        return self.rect

    def to_logical(self, point: Point) -> Point:
        """
        Convert a window point to a canvas point. A point in the bars is outside the canvas.

        Args:
            point (Point): The point in the window.

        Returns:
            Point: The point on the canvas.
        """
        x, y = point
        return (
            math.floor((x - self.rect.left) / self.scale),
            math.floor((y - self.rect.top) / self.scale),
        )

    def to_window(self, rect: Rect) -> Rect:
        """
        Convert a canvas region to the window region that covers all of it.

        Args:
            rect (Rect): The region on the canvas.

        Returns:
            Rect: The region in the window.
        """
        left = math.floor(rect.left * self.scale) + self.rect.left
        top = math.floor(rect.top * self.scale) + self.rect.top
        right = math.ceil(rect.right * self.scale) + self.rect.left
        bottom = math.ceil(rect.bottom * self.scale) + self.rect.top
        return Rect(left, top, right - left, bottom - top)

    def clamp_window(self, window_size: Size) -> Size:
        """
        Raise a window size to the minimum, which is the logical size.

        Args:
            window_size (Size): The size asked for the window.

        Returns:
            Size: The size, at least the logical size on each axis.
        """
        return (
            max(window_size[0], self.logical_size[0]),
            max(window_size[1], self.logical_size[1]),
        )
