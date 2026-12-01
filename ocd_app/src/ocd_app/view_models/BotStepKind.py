"""What the bot does at one of its steps."""

from enum import Enum


class BotStepKind(Enum):
    """The kinds of step of the bot, each one done by the screen like a click of the player."""

    ROLL = "roll"
    ASSIGN = "assign"
    SKILL = "skill"  # les dés relancés par le skill, avant d'être placés (witch, barbarian)
    MOVE = "move"
    ATTACK = "attack"
    END_TURN = "end_turn"
    REWARD = "reward"
