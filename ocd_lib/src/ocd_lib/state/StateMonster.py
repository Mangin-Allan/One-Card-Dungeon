from ocd_lib.actions.interfaces.IMonsterAction import IMonsterAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState


class StateMonster(AbcState):
    """
    Represent the phase in which monsters attack the active players.

    Attributes:
        monster_manager (MonsterManager): The manager that handle the monsters behavior.
        player_manager (PlayerManager): The manager that handle the players behavior.
    """

    monster_manager = MonsterManager()
    player_manager = PlayerManager()

    def move(self, board: Board) -> None:
        """Move the monsters on the current map."""
        if board.current_map is not None:
            self.monster_manager.move(board.current_map)

    def _execute(self, board: Board):
        """
        Move the monsters and apply their damage.

        A dead player stays on the map, so the index of each player never changes (it is how the
        multiplayer server knows who plays): the monsters ignore it, and the heal reward of the
        end of level brings it back.
        """
        if board.current_map == None:
            raise ValueError(
                "The board's current map is empty durring the StateMonster phase"
            )
        self.move(board)
        monster_dammage = self.monster_manager.attaque(board.current_map)
        for index, dammage in enumerate(monster_dammage):
            player = board.current_map.players[index]
            # attaque() renvoie la somme des attaques des monstres : la défense s'applique une seule fois ici
            self.player_manager.takeDamage(dammage, player.defense_total, player)

    def isValidAction(self, action: IAction) -> bool:
        """Return whether ``action`` is a monster action."""
        return isinstance(action, IMonsterAction)

    def next(self, board: Board) -> type[AbcState]:
        """Return the game-over state if no player is alive, else the dice-rolling phase."""
        from ocd_lib.state.StateGameOver import StateGameOver
        from ocd_lib.state.StateRollDice import StateRollDice

        if all(player.hp <= 0 for player in board.players):
            return StateGameOver

        return StateRollDice

    def after_action_execution(self, board: Board, action: IAction):
        """Handle a completed monster action."""
        return
