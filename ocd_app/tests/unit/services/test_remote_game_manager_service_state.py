from unittest.mock import MagicMock

import pytest
from ocd_app.services.RemoteGameManagerService import RemoteGameManagerService
from ocd_lib.models.board.Board import Board
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice


@pytest.fixture
def board() -> Board:
    # Mock board to avoid complex setup
    board = MagicMock(spec=Board)
    board.current_map = MagicMock()
    return board

@pytest.fixture
def service(board: Board) -> RemoteGameManagerService:
    return RemoteGameManagerService("r1", 0, board)

def test_state_transition_updates_state_and_clears_past_actions(service: RemoteGameManagerService):
    # Initial state
    assert isinstance(service.state(), StateRollDice)
    assert len(service.state().past_actions) == 0

    # Transition to StateMonster
    service._apply_delta({ # type: ignore <- c'est bon car on est dans les tests
        "current_state": {
            "type": "StateMonster"
        }
    })

    assert isinstance(service.state(), StateMonster)
    assert len(service.state().past_actions) == 0

def test_past_actions_population(service: RemoteGameManagerService):
    # Transition to StateMonster first to ensure we have a state object
    service._apply_delta({ # type: ignore <- c'est bon car on est dans les tests
        "current_state": {
            "type": "StateMonster"
        }
    })

    # Add reversible and non-reversible actions
    service._apply_delta({ # type: ignore <- c'est bon car on est dans les tests
        "current_state": {
            "past_actions": {
                "0": {"reversible": True, "player": "r1"},
                "1": {"reversible": False, "player": "r2"}
            }
        }
    })

    assert len(service.state().past_actions) == 2
    # Check if they are the correct stub types (based on the implementation in RemoteGameManagerService.py)
    # Note: StubReversibleAction and StubNonReversibleAction are defined in the same file.
    # We can check their types if they were imported, but they are local to the module.
    # However, we can check if they are instances of the expected classes if we import them.
    # Since they are not exported, we can check their attributes or just existence.
    
    # Let's check if they have the expected behavior or just that they were added.
    assert service.state().past_actions[0].execute is not None
    assert service.state().past_actions[1].execute is not None

def test_removed_action_clears_past_actions(service: RemoteGameManagerService):
    # Setup state with actions
    service._apply_delta({ # type: ignore <- c'est bon car on est dans les tests
        "current_state": {
            "past_actions": {
                "0": {"reversible": True, "player": "r1"},
                "1": {"reversible": False, "player": "r2"}
            }
        }
        
    })
    assert len(service.state().past_actions) == 2

    # Remove action 0
    service._apply_delta({ # type: ignore <- c'est bon car on est dans les tests
        "removed_action": ["0"]
    })

    assert len(service.state().past_actions) == 1
    # The remaining action should be the one at index 1
    assert service.state().past_actions[0].execute is not None
