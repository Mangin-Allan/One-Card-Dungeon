"""Position a tutorial tooltip to avoid covering highlighted game regions."""

from pygame.rect import Rect

from ocd_app.ui.Node import Node


class TutorialTooltipPosition(Node):
    """Place the tooltip in the screen corner with the least overlap with highlighted regions."""

    PADDING: int = 16

    def __init__(
        self,
        child: Node,
        targets: tuple[Node, ...],
    ) -> None:
        self.targets = targets
        super().__init__(children=[child])

    def layout_children(self) -> None:
        child = self.children[0]
        child_width = min(child.width or self.rect.width, max(0, self.rect.width - 2 * self.PADDING))
        child_height = min(child.height or self.rect.height, max(0, self.rect.height - 2 * self.PADDING))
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
