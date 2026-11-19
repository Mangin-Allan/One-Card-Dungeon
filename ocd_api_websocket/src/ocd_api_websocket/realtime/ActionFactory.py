from collections.abc import Callable
from ctypes import ArgumentError
from typing import Any, ClassVar

from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IAction import IAction

ActionBuilder = Callable[[int, dict[str, Any]], IAction]


class ActionFactory:
    """Convertit les messages JSON reçus en instances concrètes de IAction (ocd_lib)."""

    _builders: ClassVar[dict[str, ActionBuilder]] = {
        "ROLL_DICE": lambda player_idx, data: RollDiceAction(player=player_idx),
        "ASSIGN_DICE": lambda player_idx, data: AssignDiceAction(
            player=player_idx,
            move_dice_index=int(data["move_dice_index"]),
            attack_dice_index=int(data["attack_dice_index"]),
            defense_dice_index=int(data["defense_dice_index"]),
        ),
        "MOVE": lambda player_idx, data: MoveAction(
            player=player_idx,
            new_x=int(data["new_x"]),
            new_y=int(data["new_y"]),
        ),
        "ATTACK": lambda player_idx, data: AttackAction(
            player=player_idx,
            monster=int(data["monster"]),
        ),
        "REWARD_HP": lambda player_idx, data: RewardHpAction(player=player_idx),
        "REWARD_STAT": lambda player_idx, data: RewardStatAction(
                player=player_idx,
                range=int(data.get("range", 0)),
                attack=int(data.get("attack", 0)),
                defense=int(data.get("defense", 0)),
                move=int(data.get("move", 0)),
            ),
    }

    @classmethod
    def register(cls, action_name: str, builder: ActionBuilder) -> None:
        """Permet d'enregistrer de nouvelles actions sans modifier la classe (OCP)."""
        cls._builders[action_name] = builder

    @classmethod
    def build_action(cls, player_index: int, payload: dict[str, Any]) -> IAction:
        action_name = payload.get("action")
        if not action_name or action_name not in cls._builders:
            raise ArgumentError(f"Action inconnue ou manquante : '{action_name}'")

        try:
            return cls._builders[action_name](player_index, payload)
        except KeyError as e:
            raise ArgumentError(f"Paramètre manquant pour l'action '{action_name}' : {e.args[0]}")
        except (TypeError, ValueError) as e:
            raise ArgumentError(f"Format de paramètre invalide pour '{action_name}' : {e}")