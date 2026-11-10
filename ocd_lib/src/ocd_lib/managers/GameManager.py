from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.interfaces.IGamer import IGamer
from ocd_lib.interfaces.ILoader import ILoader
from ocd_lib.interfaces.ISaver import ISaver
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid


class GameManager:
    """
    The manager that runs the whole game.
    It links the board, the gamers and the entity managers together.

    Attributes:
        board (Board): The board that stores the whole game.
        gamers (list[IGamer]): The gamers that choose the actions to play.
        loader (ILoader): The loader used to load a saved game.
        saver (ISaver): The saver used to save the current game.
        player_manager (PlayerManager): The manager that handles the actions of the players.
        monster_manager (MonsterManager): The manager that handles the actions of the monsters.
        grid_loader (GridLoader): The loader used to load the grids of the game.
        level (int): The index of the level currently played.

    Methods:
        startGame(self) -> None:
            Start the game on the first level.
        _gameOver(self) -> None:
            End the game when the players lose.
        _endLevel(self) -> None:
            End the current level when the players win.
    """

    def __init__(
        self,
        board: Board,
        gamers: list[IGamer],
        loader_new_game: ILoader[Board],
        loader_maps: ILoader[list[Grid]],
        saver: ISaver[Board],
        player_manager: PlayerManager,
        monster_manager: MonsterManager,
        grid_loader: GridLoader,
    ):
        """
        Create a game manager.

        Args:
            board (Board): The board that stores the whole game.
            gamers (list[IGamer]): The gamers that choose the actions to play.
            loader (ILoader): The loader used to load a saved game.
            saver (ISaver): The saver used to save the current game.
            player_manager (PlayerManager): The manager that handles the actions of the players.
            monster_manager (MonsterManager): The manager that handles the actions of the monsters.
            grid_loader (GridLoader): The loader used to load the grids of the game.
        """
        self.board = board
        self.gamers = gamers
        self.loader_new_game = loader_new_game
        self.loader_maps = loader_maps
        self.saver = saver
        self.player_manager = player_manager
        self.monster_manager = monster_manager
        self.grid_loader = grid_loader

        self.level = 0

    def startGame(self) -> None:
        """
        Start the game on the first level.
        """
        self.level = -1

        while not self._gameOver() and not self._gameWin():
            self.level += 1
            self.board.createMap(self.level)
            if self.board.current_map is None:
                raise RuntimeError(f"Something whent wrong in createMap({self.level}) in Board")
            
            while not self._endLevel() and not self._gameOver():

                # tour des joueurs
                for gamer in self.gamers:
                    while True:
                        try:
                            gamer.rollDice().execute(self.board.current_map)
                            gamer.selectDice().execute(self.board.current_map)
                        except IActionError as e:
                            gamer.action_error(e)
                        else:
                            break
                    

                    while True:
                        try:
                            action = gamer.selectAction()
                            if action is None:
                                break
                            action.execute(self.board.current_map)
                        except IActionError as e:
                            gamer.action_error(e)
                
                # tour des monstres
                monster_dammage = self.monster_manager.attaque(self.board.current_map)
                for index, dammage in enumerate(monster_dammage):
                    player = self.board.current_map.players[index]
                    self.player_manager.takeDamage(dammage,player.defense_total,player)

                for player in list(self.board.players):
                    if player.hp > 0:
                        continue
                    self.board.players.remove(player)
                    self.board.current_map.players.remove(player)
                
            
        for gamer in self.gamers:
            gamer.game_ended(self._gameWin(),self.level)
                    


        # TODO: game loop (gamers' turns, then monsters' turn)

    def _gameOver(self) -> bool:
        """
        End the game when the players lose.
        """
        return all(
            player.hp <= 0
            for player in self.board.players
        )

    def _endLevel(self) -> bool:
        """
        End the current level when the players win.
        """
        if self.board.current_map is None:
            return True
        
        return all(
            monster.hp <= 0
            for monster in self.board.current_map.monsters
        )

    def _gameWin(self) -> bool:
        """
        The game is won when the last level is cleared.
        """
        return self.level == len(self.board.grids) - 1 and self._endLevel()
        
