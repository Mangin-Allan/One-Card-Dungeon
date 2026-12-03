"""One step of the bot, for the screen to play it."""

from dataclasses import dataclass

from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_lib.interfaces.IAction import IAction


@dataclass(frozen=True)
class BotStep:
    """
    One step of the bot.

    Attributes:
        kind (BotStepKind): What the bot does.
        action (IAction | None): The action chosen by the bot (dice assignment, skill, move, attack,
            reward), None for a roll or the end of the turn.
        skill (IAction | None): The skill used with the dice assignment (the ranger's die on the
            range), None without one. Default: None
    """

    kind: BotStepKind
    action: IAction | None = None
    skill: IAction | None = None
