"""What the player of the game screen waits for."""

from enum import Enum


class WaitingButtonStatus(Enum):
    """What the player waits for, shown in place of the action button."""

    RECONNECTING = "reconnecting"
    SPECTATING = "spectating"
    WAITING_FOR_PARTNER = "waiting_for_partner"
    PARTNER_TURN = "partner_turn"
    MONSTER_TURN = "monster_turn"  # multiplayer: the turn is ended, the server makes the monsters play
