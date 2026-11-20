from ctypes import ArgumentError
from typing import Any
from unittest.mock import MagicMock

import pytest
from ocd_api_websocket.realtime.ActionFactory import ActionFactory
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IAction import IAction


class TestActionFactory:
    """Tests unitaires pour la conversion de payloads JSON en actions ocd_lib."""

    # --- Cas nominaux --------------------------------------------------------

    def test_build_roll_dice_action(self) -> None:
        action = ActionFactory.build_action(0, {"action": "ROLL_DICE"})

        assert isinstance(action, RollDiceAction)
        assert action.player == 0

    def test_build_assign_dice_action(self) -> None:
        payload: dict[str, Any] = {
            "action": "ASSIGN_DICE",
            "move_dice_index": 0,
            "attack_dice_index": 2,
            "defense_dice_index": 1,
        }
        action = ActionFactory.build_action(1, payload)

        assert isinstance(action, AssignDiceAction)
        assert action.player == 1
        assert action.move_dice_index == 0
        assert action.attack_dice_index == 2
        assert action.defense_dice_index == 1

    def test_build_assign_dice_converts_numeric_strings(self) -> None:
        payload: dict[str, Any] = {
            "action": "ASSIGN_DICE",
            "move_dice_index": "1",
            "attack_dice_index": "0",
            "defense_dice_index": "2",
        }
        action = ActionFactory.build_action(0, payload)

        assert isinstance(action, AssignDiceAction)
        assert (action.move_dice_index, action.attack_dice_index, action.defense_dice_index) == (1, 0, 2)

    def test_build_move_action(self) -> None:
        payload: dict[str, Any] = {"action": "MOVE", "new_x": 4, "new_y": 7}
        action = ActionFactory.build_action(0, payload)

        assert isinstance(action, MoveAction)
        assert action.player == 0
        assert action.new_x == 4
        assert action.new_y == 7

    def test_build_attack_action(self) -> None:
        payload: dict[str, Any] = {"action": "ATTACK", "monster": 2}
        action = ActionFactory.build_action(1, payload)

        assert isinstance(action, AttackAction)
        assert action.player == 1
        assert action.monster == 2

    def test_build_reward_hp_action(self) -> None:
        action = ActionFactory.build_action(0, {"action": "REWARD_HP"})

        assert isinstance(action, RewardHpAction)
        assert action.player == 0

    def test_build_reward_stat_action_all_fields(self) -> None:
        payload: dict[str, Any] = {
            "action": "REWARD_STAT",
            "range": 1,
            "attack": 2,
            "defense": 0,
            "move": 1,
        }
        action = ActionFactory.build_action(1, payload)

        assert isinstance(action, RewardStatAction)
        assert action.player == 1
        assert action.range == 1
        assert action.attack == 2
        assert action.defense == 0
        assert action.move == 1

    def test_build_reward_stat_action_defaults_to_zero(self) -> None:
        action = ActionFactory.build_action(0, {"action": "REWARD_STAT", "attack": 1})

        assert isinstance(action, RewardStatAction)
        assert action.range == 0
        assert action.attack == 1
        assert action.defense == 0
        assert action.move == 0

    # --- Extensibilité (register) --------------------------------------------

    def test_register_custom_action(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ActionFactory, "_builders", dict(ActionFactory._builders))
        mock_action = MagicMock(spec=IAction)

        ActionFactory.register("CUSTOM_SKILL", lambda idx, data: mock_action)
        result = ActionFactory.build_action(0, {"action": "CUSTOM_SKILL"})

        assert result is mock_action

    # --- Cas d'erreur --------------------------------------------------------

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"action": ""},
            {"action": None},
            {"action": "UNKNOWN_ACTION"},
        ],
    )
    def test_build_action_unknown_or_missing_action_raises(self, payload: dict[str, Any]) -> None:
        with pytest.raises(ArgumentError, match="Action inconnue ou manquante"):
            ActionFactory.build_action(0, payload)

    @pytest.mark.parametrize(
        ("payload", "missing_key"),
        [
            ({"action": "MOVE", "new_x": 3}, "new_y"),
            ({"action": "MOVE", "new_y": 5}, "new_x"),
            ({"action": "ATTACK"}, "monster"),
            ({"action": "ASSIGN_DICE", "move_dice_index": 0, "attack_dice_index": 1}, "defense_dice_index"),
        ],
    )
    def test_build_action_missing_parameter_raises(self, payload: dict[str, Any], missing_key: str) -> None:
        with pytest.raises(ArgumentError, match=f"Paramètre manquant.*{missing_key}"):
            ActionFactory.build_action(0, payload)

    @pytest.mark.parametrize(
        "payload",
        [
            {"action": "MOVE", "new_x": "not_an_int", "new_y": 2},
            {"action": "MOVE", "new_x": None, "new_y": 2},
            {"action": "ATTACK", "monster": "invalid"},
            {"action": "ASSIGN_DICE", "move_dice_index": "x", "attack_dice_index": 1, "defense_dice_index": 2},
            {"action": "REWARD_STAT", "attack": "invalid"},
        ],
    )
    def test_build_action_invalid_parameter_type_raises(self, payload: dict[str, Any]) -> None:
        with pytest.raises(ArgumentError, match="Format de paramètre invalide"):
            ActionFactory.build_action(0, payload)