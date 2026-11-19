from ocd_lib.actions.interfaces.IAssignDiceAction import IAssignDiceAction
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StatePlayer import StatePlayer
from utils.create_map import sample_board


class MockAssignDiceAction(IAssignDiceAction):
    def execute(self, map: Map):
        return


class MockSkillAction(ISkillAction):
    def execute(self, map: Map) -> None:
        return


class MockIAction(IAction):
    def execute(self, map: Map) -> None:
        return


def test_validates_only_assign_dice_actions():
    state = StateAssignDice(sample_board())

    assert state.isValidAction(MockAssignDiceAction())
    assert not state.isValidAction(MockIAction())


def test_next_state_is_player():
    board = sample_board()

    assert StateAssignDice(board).next(board) is StatePlayer


def test_after_action_execution_accepts_an_assign_dice_action():
    board = sample_board()
    state = StateAssignDice(board)
    action = MockAssignDiceAction()

    state.after_action_execution(board, action)

    assert state.isValidAction(action)


def test_after_action_execution_ignores_other_actions():
    board = sample_board()
    state = StateAssignDice(board)

    state.after_action_execution(board, MockIAction())

    assert state.isValidAction(MockAssignDiceAction())


def test_accepts_a_skill_action_before_the_dice_are_assigned():
    state = StateAssignDice(sample_board())

    assert state.isValidAction(MockSkillAction(0))
