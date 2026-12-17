from ocd_lib.interfaces.IAction import IAction


class ISkillAction(IAction):
    """
    An action by the player that will affect the board.
    It represent the skill of a player, used before the dice are assigned.
    Its implementation should be a single action.
    The parameters should be given in its constructor.
    The execution part is located in the execute function.

    Attributes:
        player (int): The index of the player who uses the skill.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
    """
    def __init__(self, player: int):
        self.player = player
