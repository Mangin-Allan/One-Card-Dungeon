from ocd_lib.interfaces.IAction import IAction


class IRollDiceAction(IAction):
    """
    Action dedicated to roll/set the dices.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """