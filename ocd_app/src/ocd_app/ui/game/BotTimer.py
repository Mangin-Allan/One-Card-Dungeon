"""The clock of the bots of the game screen: an invisible node."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.ui.Node import Node, Prop
from ocd_app.view_models.BotEvents import BOT_STEP_READY
from pygame.event import Event


class BotTimer(Node):
    """
    The clock of the bots (the bot that plays the game, the bot partner), so that nothing is polled
    at each frame: it sets the pygame timer of BOT_STEP_READY to their delay (0 stops it: a game
    without bot), and calls ``on_step`` at each tick. The timer goes on after the screen (the bot
    chooses its reward in the popup of the end of the level).

    Attributes:
        on_step (Callable[[], object]): Called at each tick, on the thread of the game loop.
    """

    def __init__(self, delay_ms: Prop[int], on_step: Callable[[], object]) -> None:
        """
        Create the clock.

        Args:
            delay_ms (Prop[int]): The delay between two ticks (0: no tick), followed from the view model.
            on_step (Callable[[], object]): Called at each tick.
        """
        super().__init__(width=0, height=0)
        self.on_step = on_step
        self._delay_ms = -1
        self.bind_prop(delay_ms, self.set_delay)

    def set_delay(self, delay_ms: int) -> None:
        """Tick at another pace (the bot plays faster), or stop with 0."""
        if delay_ms != self._delay_ms:
            self._delay_ms = delay_ms
            pygame.time.set_timer(BOT_STEP_READY, delay_ms)

    def handle_event(self, event: Event) -> bool:
        """A tick of the timer: the bots play."""
        if event.type == BOT_STEP_READY:
            self.on_step()
            return True
        return False
