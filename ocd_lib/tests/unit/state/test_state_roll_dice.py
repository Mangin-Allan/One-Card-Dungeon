from ocd_lib.actions.interfaces.IRollDiceAction import IRollDiceAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateRollDice import StateRollDice
from utils.create_map import sample_board


class MockRollDiceAction(IRollDiceAction):
    def execute(self, map: Map):
        return


class MockIAction(IAction):
    def execute(self, map: Map) -> None:
        return


def test_execute_resets_every_player_dice():
    board = sample_board()
    for player in board.players:
        player.dices = (1, 2, 3)

    StateRollDice(board)

    assert all(player.dices == (0, 0, 0) for player in board.players)


def test_validates_only_roll_dice_actions():
    state = StateRollDice(sample_board())

    assert state.isValidAction(MockRollDiceAction(0))
    assert not state.isValidAction(MockIAction())


def test_after_action_execution_marks_player_as_rolled():
    board = sample_board()
    state = StateRollDice(board)
    action = MockRollDiceAction(0)

    state.after_action_execution(board, action)

    assert not state.isValidAction(action)
    assert state.players_rolled_dice == [0]


def test_after_action_execution_ignores_other_actions():
    board = sample_board()
    state = StateRollDice(board)

    state.after_action_execution(board, MockIAction())

    assert state.players_rolled_dice == []


def test_next_state_is_assign_dice():
    board = sample_board()

    assert StateRollDice(board).next(board) is StateAssignDice


def test_execute_starts_a_new_turn_for_every_player():
    board = sample_board()
    for player in board.players:
        player.attack_total = 9
        player.range_total = 9

    StateRollDice(board)

    assert all(player.attack_total == player.attack for player in board.players)
    assert all(player.range_total == player.range for player in board.players)
