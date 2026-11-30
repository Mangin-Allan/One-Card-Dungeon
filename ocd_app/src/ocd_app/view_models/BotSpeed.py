"""How fast the bot plays when the player watches it."""

from enum import Enum


class BotSpeed(Enum):
    """The speeds of the bot. The value is the delay between two of its actions, in milliseconds."""

    NORMAL = 700
    FAST = 250

    @property
    def delay_ms(self) -> int:
        """The delay between two actions of the bot, in milliseconds."""
        return self.value

    @property
    def label(self) -> str:
        """The text of the speed button."""
        return "x1" if self is BotSpeed.NORMAL else "x2"
