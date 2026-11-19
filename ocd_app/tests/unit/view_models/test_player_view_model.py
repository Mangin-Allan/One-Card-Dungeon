import pytest
from fakes.FakeGameManagerService import FakeGameManagerService
from ocd_app.view_models.BarbarianPlayerViewModel import BarbarianPlayerViewModel
from ocd_app.view_models.DiceAssignmentRangerViewModel import (
    DiceAssignmentRangerViewModel,
)
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from ocd_app.view_models.PlayerViewModelFactory import PlayerViewModelFactory
from ocd_app.view_models.RangerPlayerViewModel import RangerPlayerViewModel
from ocd_app.view_models.RerollPlayerViewModel import RerollPlayerViewModel
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.StateAssignDice import StateAssignDice


def build(character: str, hp: int = 6) -> tuple[FakeGameManagerService, PlayerViewModel]:
    """A game whose only player is of the given character, with the dice (1, 2, 3) to assign."""
    tiles = [[Tile(True, False, True), Tile(True, True, False)]]
    player = PlayerFactory.create_default(character)
    player.hp = hp
    player.dices = (1, 2, 3)
    current_map = Map(grid=Grid(tiles=tiles, monster=Monster(5, 2, 2, 1, 1, 1, 0, "Goblin")), players=[player])
    gm = FakeGameManagerService(current_map, StateAssignDice)
    return gm, PlayerViewModelFactory.create(gm, 0)


@pytest.mark.parametrize(
    ("character", "view_model_class"),
    [
        ("PlayerBase", PlayerViewModel),
        ("Paladin", PlayerViewModel),  # no skill yet
        ("Witch", RerollPlayerViewModel),
        ("Barbarian", BarbarianPlayerViewModel),
        ("Ranger", RangerPlayerViewModel),
    ],
)
def test_the_factory_gives_the_view_model_of_the_character(character: str, view_model_class: type) -> None:
    _, vm = build(character)

    assert type(vm) is view_model_class


def test_a_player_without_skill_assigns_the_dice_normally() -> None:
    gm, vm = build("PlayerBase")

    assert not vm.has_reroll_skill
    assert not vm.can_reroll
    assert not vm.reroll()
    assert type(vm.new_dice_assignment()) is DiceAssignmentViewModel
    assert gm.executed == []


def test_the_witch_rolls_her_dice_again_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_lib.actions.player_actions.WitchAction.randint", lambda a, b: 6)
    gm, vm = build("Witch")
    assert vm.has_reroll_skill and vm.can_reroll

    assert vm.reroll()

    assert gm.map.players[0].dices == (6, 6, 6)
    assert not vm.can_reroll
    assert not vm.reroll()


def test_the_barbarian_rolls_his_dice_again_only_at_one_hp() -> None:
    gm, healthy = build("Barbarian", hp=2)
    _, wounded = build("Barbarian", hp=1)

    assert healthy.has_reroll_skill and not healthy.can_reroll
    assert not healthy.reroll()
    assert gm.executed == []
    assert wounded.can_reroll


def test_the_ranger_gets_the_range_slot_while_the_skill_is_available() -> None:
    gm, vm = build("Ranger")

    assert not vm.has_reroll_skill
    assert type(vm.new_dice_assignment()) is DiceAssignmentRangerViewModel

    gm.map.players[0].skill_available = False

    assert type(vm.new_dice_assignment()) is DiceAssignmentViewModel


def test_the_new_dice_assignment_holds_the_rolled_dice() -> None:
    _, vm = build("PlayerBase")

    assert vm.new_dice_assignment().dices == (1, 2, 3)
