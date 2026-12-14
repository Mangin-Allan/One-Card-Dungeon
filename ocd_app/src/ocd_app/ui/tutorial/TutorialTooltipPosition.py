"""Position a rules tutorial tooltip to avoid covering highlighted game regions."""

import pygame
from pygame.event import Event
from pygame.rect import Rect

from ocd_app.ui.Node import Node


class TutorialTooltipPosition(Node):
    """Place the tooltip in the screen corner with the least overlap with highlighted regions."""

    PADDING: int = 16
    DRAG_HANDLE_HEIGHT: int = 48

    def __init__(
        self,
        child: Node,
        targets: tuple[Node, ...],
    ) -> None:
        self.targets = targets
        self._drag_offset: tuple[int, int] | None = None
        self._dragged = False
        super().__init__(children=[child])

    def layout_children(self) -> None:
        child = self.children[0]
        child_width = min(child.width or self.rect.width, max(0, self.rect.width - 2 * self.PADDING))
        child_height = min(child.height or self.rect.height, max(0, self.rect.height - 2 * self.PADDING))
        if self._dragged:
            placement = self._clamp_to_screen(Rect(child.rect.topleft, (child_width, child_height)))
            child.arrange(placement)
            return

        screen_targets = tuple(target.rect for target in self.targets)
        candidates = (
            Rect(self.rect.left + self.PADDING, self.rect.top + self.PADDING, child_width, child_height),
            Rect(self.rect.right - self.PADDING - child_width, self.rect.top + self.PADDING, child_width, child_height),
            Rect(self.rect.left + self.PADDING, self.rect.bottom - self.PADDING - child_height, child_width, child_height),
            Rect(self.rect.right - self.PADDING - child_width, self.rect.bottom - self.PADDING - child_height, child_width, child_height),
        )
        placement = min(
            candidates,
            key=lambda candidate: sum(
                candidate.clip(target).width * candidate.clip(target).height
                for target in screen_targets
            ),
        )
        child.arrange(placement)

    def handle_event(self, event: Event) -> bool:
        child = self.children[0]
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            handle = Rect(child.rect.left, child.rect.top, child.rect.width, self.DRAG_HANDLE_HEIGHT)
            if handle.collidepoint(event.pos):
                self._drag_offset = event.pos[0] - child.rect.left, event.pos[1] - child.rect.top
                root = self.root
                if root is None:
                    self._drag_offset = None
                    return False
                root.capture(self)
                return True
        elif event.type == pygame.MOUSEMOTION and self._drag_offset is not None:
            self._move_to(event.pos[0] - self._drag_offset[0], event.pos[1] - self._drag_offset[1])
            return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._drag_offset is not None:
            self._drag_offset = None
            root = self.root
            if root is not None:
                root.capture(None)
            return True
        return False

    def _move_to(self, left: int, top: int) -> None:
        child = self.children[0]
        child.invalidate_tree()
        child.arrange(self._clamp_to_screen(Rect(left, top, *child.rect.size)))
        child.invalidate_tree()
        self._dragged = True

    def _clamp_to_screen(self, rect: Rect) -> Rect:
        rect.width = min(rect.width, max(0, self.rect.width - 2 * self.PADDING))
        rect.height = min(rect.height, max(0, self.rect.height - 2 * self.PADDING))
        rect.left = min(
            max(rect.left, self.rect.left + self.PADDING),
            max(self.rect.left + self.PADDING, self.rect.right - self.PADDING - rect.width),
        )
        rect.top = min(
            max(rect.top, self.rect.top + self.PADDING),
            max(self.rect.top + self.PADDING, self.rect.bottom - self.PADDING - rect.height),
        )
        return rect

    def on_disposed(self) -> None:
        if self._drag_offset is not None and self.root is not None:
            self.root.capture(None)
        self._drag_offset = None
