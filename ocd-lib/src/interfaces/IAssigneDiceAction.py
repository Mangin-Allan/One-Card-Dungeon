from interfaces.IAction import IAction


class IAssigneDiceAction(IAction):
    """
    Action dedicated to assigne the dices.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """