"""A dimmed game view with the regions relevant to the current tutorial step highlighted."""

import pygame
from pygame.surface import Surface

from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable


class TutorialSpotlight(Node):
    """Dim the screen and cut windows around the interface regions highlighted by the tutorial."""

    PAUSE_ALPHA = 200
    TUTORIAL_ALPHA = 72

    def __init__(
        self,
        theme: Theme,
        tutorial_step: Readable[int | None],
        targets_by_name: dict[str, tuple[Node, ...]],
        step_targets: tuple[str, ...],
    ) -> None:
        self.theme = theme
        self._targets_by_name = targets_by_name
        self._step_targets = step_targets
        self._step: int | None = None
        super().__init__()
        self.bind(tutorial_step, self._set_step)

    def _set_step(self, step: int | None) -> None:
        if step != self._step:
            self._step = step
            self.invalidate()

    def draw(self, surface: Surface) -> None:
        shade = Surface(self.rect.size, pygame.SRCALPHA)
        alpha = self.PAUSE_ALPHA if self._step is None else self.TUTORIAL_ALPHA
        shade.fill((*self.theme.CHARBON, alpha))
        targets: tuple[Node, ...] = ()
        if self._step is not None and 0 <= self._step < len(self._step_targets):
            target_name = self._step_targets[self._step]
            targets = self._targets_by_name.get(target_name, ())
            for node in targets:
                target = node.rect.clip(self.rect)
                local_target = target.move(-self.rect.left, -self.rect.top).inflate(10, 10)
                pygame.draw.rect(shade, (0, 0, 0, 0), local_target)
        surface.blit(shade, self.rect.topleft)
        for node in targets:
            pygame.draw.rect(surface, self.theme.CUIVRE_CLAIR, node.rect.inflate(4, 4), width=3)
