from ocd_lib.interfaces.IAction import IAction


class IRewardAction(IAction):
    """
    Action dedicated to reward the player.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """