from ocd_lib.interfaces.IAction import IAction


class IGameOverAction(IAction):
    """
    An action by the player that will affect the board.
    It represent the state when the game is over.
    Its implementation should be a single action.
    The parameters should be given in its constructor.
    The execution part is located in the execute function.

    Attributes:
        None

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """