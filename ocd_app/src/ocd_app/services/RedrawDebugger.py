"""Debug tool that shows which screen regions are pushed to the display.

It works like the "paint flashing" option of browser devtools: every call to
``pygame.display.update`` / ``pygame.display.flip`` is intercepted, the updated
regions flash with a colored outline for a short time, and a summary is printed
in the console for each event that caused a redraw.

Colors depend on the share of the screen that was updated:
    green  -> small region (< 25 %)
    orange -> medium region (< 90 %)
    red    -> (almost) the whole screen

Usage (see app.py):
    debugger = RedrawDebugger(enabled=True)
    debugger.install()
    ...
    debugger.begin_event(event)
    navigator.current_view.handle_event(event)
    debugger.end_event()
    ...
    debugger.tick()  # once per frame, clears the expired flashes

It can be toggled at runtime with ``debugger.toggle()`` (bound to F3 in app.py),
or enabled at launch with the environment variable ``OCD_DEBUG_REDRAW=1``.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeAlias, TypeGuard, cast

import pygame
from pygame.display import get_surface
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

# One rect, as pygame accepts it: Rect, (x, y, w, h) or ((x, y), (w, h)).
RectValue: TypeAlias = Rect | tuple[int, int, int, int] | tuple[tuple[int, int], tuple[int, int]]
# What pygame.display.update accepts: one rect, several rects, or None (whole screen).
UpdateArgument: TypeAlias = RectValue | Sequence[RectValue | None] | None

SMALL_AREA_RATIO = 0.25
FULL_AREA_RATIO = 0.90


def _display_surface() -> Surface | None:
    return get_surface()


@dataclass
class _Flash:
    """A region currently highlighted on the display."""

    rect: Rect
    expires_at: float


class RedrawDebugger:
    """Highlight and log every region pushed to the display.

    Attributes:
        enabled (bool): Whether updates are highlighted and logged.
        flash_duration (float): How long (in seconds) a region stays highlighted.
        log (bool): Whether a summary is printed in the console.
    """

    ENV_VARIABLE: str = "OCD_DEBUG_REDRAW"

    COLOR_SMALL: tuple[int, int, int] = (60, 220, 90)
    COLOR_MEDIUM: tuple[int, int, int] = (255, 165, 0)
    COLOR_FULL: tuple[int, int, int] = (235, 40, 40)

    def __init__(self, enabled: bool | None = None, flash_duration: float = 0.25, log: bool = True) -> None:
        """Create the debugger (it does nothing until ``install`` is called).

        Args:
            enabled (bool | None): Initial state. None reads the OCD_DEBUG_REDRAW variable.
            flash_duration (float): How long (in seconds) a region stays highlighted.
            log (bool): Whether a summary is printed in the console.
        """
        if enabled is None:
            enabled = os.environ.get(self.ENV_VARIABLE, "0") not in {"", "0", "false", "False"}
        self.enabled: bool = enabled
        self.flash_duration: float = flash_duration
        self.log: bool = log
        self._installed: bool = False
        self._original_update: Callable[..., None] = pygame.display.update
        self._original_flip: Callable[[], None] = pygame.display.flip
        self._flashes: list[_Flash] = []
        self._font: pygame.font.Font | None = None
        self._current_event: str | None = None
        self._event_rects: list[Rect] = []
        self._event_calls: int = 0
        self._total_calls: int = 0

    # ------------------------------------------------------------------ setup

    def install(self) -> None:
        """Wrap ``pygame.display.update`` and ``pygame.display.flip``."""
        if self._installed:
            return
        self._original_update = pygame.display.update
        self._original_flip = pygame.display.flip
        # setattr: the wrappers do not have the exact overloads of the pygame stubs.
        pygame.display.update = self._update
        pygame.display.flip = self._flip
        self._installed = True

    def uninstall(self) -> None:
        """Restore the original pygame display functions."""
        if not self._installed:
            return
        pygame.display.update = self._original_update
        pygame.display.flip = self._original_flip
        self._installed = False

    def toggle(self) -> None:
        """Enable or disable the highlighting and logging."""
        self.enabled = not self.enabled
        if not self.enabled:
            self._clear_all_flashes()
        print(f"[redraw] debugger {'ON' if self.enabled else 'OFF'}")

    # ------------------------------------------------------- event bracketing

    def begin_event(self, event: Event) -> None:
        """Mark the start of an event, to attribute the next updates to it.

        Args:
            event (Event): The event about to be handled.
        """
        self.begin(pygame.event.event_name(event.type))

    def begin(self, origin: str) -> None:
        """Mark the start of something that may redraw (an event, the frame update...).

        Args:
            origin (str): The name shown in the log, e.g. "update" for the animations.
        """
        self._current_event = origin
        self._event_rects = []
        self._event_calls = 0

    def end_event(self) -> None:
        """Print what the event made the display update (if anything)."""
        screen = _display_surface()
        if self.enabled and self.log and self._event_calls and screen is not None:
            print(self._summary(self._current_event or "?", self._event_calls, self._event_rects, screen))
        self._current_event = None
        self._event_rects = []
        self._event_calls = 0

    # ---------------------------------------------------------------- per frame

    def tick(self) -> None:
        """Remove the expired flashes. Call it once per frame."""
        if not self._flashes:
            return
        now = time.monotonic()
        expired = [flash for flash in self._flashes if flash.expires_at <= now]
        if not expired:
            return
        self._flashes = [flash for flash in self._flashes if flash.expires_at > now]
        # The screen surface holds the clean content: pushing it erases the outline.
        self._original_update([flash.rect for flash in expired])

    # ---------------------------------------------------------------- wrappers

    def _update(self, rectangle: UpdateArgument = None) -> None:
        """
        Record the pushed regions, then push them with a flash when enabled.

        Args:
            rectangle (UpdateArgument): What pygame.display.update was given (None for the whole screen).
        """
        screen = _display_surface()
        if not self.enabled or screen is None:  # None: no window yet
            # pygame-ce ignores update(None): a full update has to stay update().
            if rectangle is None:
                self._original_update()
            else:
                self._original_update(rectangle)
            return
        rects = self._normalize(rectangle, screen)
        self._record(rects, screen)
        self._push_with_flash(rects, screen)

    def _flip(self) -> None:
        """Record a push of the whole screen, then push it with a flash when enabled."""
        screen = _display_surface()
        if not self.enabled or screen is None:  # None: no window yet
            self._original_flip()
            return
        rects = [screen.get_rect()]
        self._record(rects, screen)
        self._push_with_flash(rects, screen)

    # ----------------------------------------------------------------- helpers

    @staticmethod
    def _normalize(rectangle: UpdateArgument, screen: Surface) -> list[Rect]:
        """Turn any argument accepted by ``display.update`` into a list of on-screen Rects."""
        if rectangle is None:
            return [screen.get_rect()]
        if RedrawDebugger._is_rect_value(rectangle):
            candidates: list[RectValue | None] = [rectangle]
        else:
            candidates = list(cast(Sequence[RectValue | None], rectangle))
        screen_rect = screen.get_rect()
        rects: list[Rect] = []
        for candidate in candidates:
            if candidate is None:
                continue
            rect = RedrawDebugger._rect_from_value(candidate).clip(screen_rect)
            if rect.width and rect.height:
                rects.append(rect)
        return rects

    @staticmethod
    def _is_rect_value(value: object) -> TypeGuard[RectValue]:
        """Distinguish a single rect tuple from a sequence of rects."""
        if isinstance(value, Rect):
            return True
        if not isinstance(value, tuple):
            return False
        values = cast(tuple[object, ...], value)
        if len(values) == 4:
            return all(isinstance(coordinate, int) for coordinate in values)
        return (
            len(values) == 2
            and all(
                RedrawDebugger._is_position_or_size(pair)
                for pair in values
            )
        )

    @staticmethod
    def _is_position_or_size(value: object) -> bool:
        if not isinstance(value, tuple):
            return False
        pair = cast(tuple[object, ...], value)
        return len(pair) == 2 and all(isinstance(coordinate, int) for coordinate in pair)

    @staticmethod
    def _rect_from_value(value: RectValue) -> Rect:
        """Convert each supported pygame rect representation without relying on broad stubs."""
        if isinstance(value, Rect):
            return value.copy()
        if len(value) == 2:
            position, size = value
            return Rect(position[0], position[1], size[0], size[1])
        left, top, width, height = value
        return Rect(left, top, width, height)

    def _record(self, rects: list[Rect], screen: Surface) -> None:
        """
        Count a push, and log it at once if it happens outside of an event.

        Args:
            rects (list[Rect]): The pushed regions.
            screen (Surface): The display surface.
        """
        self._total_calls += 1
        if self._current_event is None:
            # Update made outside of an event (initial draw, timer...): log it directly.
            if self.log:
                print(self._summary("outside event", 1, rects, screen))
            return
        self._event_calls += 1
        self._event_rects.extend(rects)

    def _summary(self, origin: str, calls: int, rects: list[Rect], screen: Surface) -> str:
        """
        Build the log line of one event.

        Args:
            origin (str): What caused the pushes (the event name, "update"...).
            calls (int): The number of pushes.
            rects (list[Rect]): The pushed regions.
            screen (Surface): The display surface.

        Returns:
            str: The line: origin, number of pushes, part of the screen and the regions.
        """
        screen_area = screen.get_width() * screen.get_height()
        pixels = sum(rect.width * rect.height for rect in rects)
        ratio: float = pixels / screen_area if screen_area else 0.0
        tag = "FULL" if ratio >= FULL_AREA_RATIO else "partial"
        details = ", ".join(f"({r.x},{r.y} {r.width}x{r.height})" for r in rects[:6])
        if len(rects) > 6:
            details += f", ... +{len(rects) - 6}"
        return (
            f"[redraw #{self._total_calls}] {origin}: {calls} update call(s), "
            f"{len(rects)} rect(s), {pixels} px = {ratio:.1%} of screen [{tag}] -> {details}"
        )

    def _color_for(self, rect: Rect, screen: Surface) -> tuple[int, int, int]:
        """
        Choose the flash color of a region from its size: green, orange, or red for the whole screen.

        Args:
            rect (Rect): The pushed region.
            screen (Surface): The display surface.
        """
        ratio = (rect.width * rect.height) / (screen.get_width() * screen.get_height())
        if ratio >= FULL_AREA_RATIO:
            return self.COLOR_FULL
        if ratio >= SMALL_AREA_RATIO:
            return self.COLOR_MEDIUM
        return self.COLOR_SMALL

    def _push_with_flash(self, rects: list[Rect], screen: Surface) -> None:
        """Draw the outlines, push them to the display, then restore the screen pixels.

        The outlines only live on the display, never in the screen surface, so the
        views keep drawing on clean content.
        """
        if not rects:
            self._original_update([])
            return
        backups = [(rect, screen.subsurface(rect).copy()) for rect in rects]

        # Everything is drawn clipped to its rect: only those pixels are restored after.
        previous_clip = screen.get_clip()
        try:
            for rect in rects:
                screen.set_clip(rect)
                color = self._color_for(rect, screen)
                overlay = Surface(rect.size, pygame.SRCALPHA)
                overlay.fill((*color, 45))
                screen.blit(overlay, rect)
                pygame.draw.rect(screen, color, rect, 3)
                label = self._render_label(rect, screen, color)
                if label is not None:
                    screen.blit(label, (rect.x + 5, rect.y + 5))
        finally:
            screen.set_clip(previous_clip)

        self._original_update(rects)

        for rect, backup in backups:
            screen.blit(backup, rect)

        expires_at = time.monotonic() + self.flash_duration
        self._flashes.extend(_Flash(rect, expires_at) for rect in rects)

    def _render_label(self, rect: Rect, screen: Surface, color: tuple[int, int, int]) -> Surface | None:
        """
        Render the label of a flash (push number, size, part of the screen), if the region is big enough.

        Args:
            rect (Rect): The pushed region.
            screen (Surface): The display surface.
            color (tuple[int, int, int]): The background color of the label.

        Returns:
            Surface | None: The label, or None for a too small region.
        """
        if rect.width < 40 or rect.height < 16:
            return None
        if self._font is None:
            self._font = pygame.font.Font(None, 16)
        ratio = (rect.width * rect.height) / (screen.get_width() * screen.get_height())
        text = f"#{self._total_calls} {rect.width}x{rect.height} ({ratio:.0%})"
        label = self._font.render(text, True, (255, 255, 255), color)
        return label

    def _clear_all_flashes(self) -> None:
        if self._flashes and self._installed:
            self._original_update([flash.rect for flash in self._flashes])
        self._flashes = []
