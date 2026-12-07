from ctypes import ArgumentError

from ocd_lib.actions.interfaces.IAssignDiceAction import IAssignDiceAction
from ocd_lib.actions.interfaces.IEndLvlAction import IEndLVLAction
from ocd_lib.actions.interfaces.IPlayerAction import IPlayerAction
from ocd_lib.actions.interfaces.IRollDiceAction import IRollDiceAction
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


class CoopTurn:
    """
    The order of the turns of a game with several players, as the game server plays it, without
    any network: every living player rolls, then assigns its dice, then the players play one after
    the other, then the monsters. A dead player skips its turns until the heal of the next level,
    and the next level starts once every player has chosen its reward.

    Attributes:
        game (GameManager): The game.
        active_player (int): The player who moves and attacks now (player state).
        rolled (list[int]): The players who rolled their dice this turn.
        assigned (list[int]): The players who assigned their dice this turn.
        rewarded (list[int]): The players who chose their reward of the end of the level.

    Methods:
        alive_players(self) -> list[int]:
            The players still alive.
        execute(self, action: IAction) -> None:
            Execute the action of a player, and go to the next state once everyone has done it.
        end_turn(self, player: int) -> None:
            End the phase of a player: its moves and attacks, the monsters, or the end of the level.
        waits_for(self, player: int) -> bool:
            Whether the game waits for an action of this player now.
    """

    def __init__(self, game: GameManager) -> None:
        """
        Start the turns of a game, at the roll of the dice.

        Args:
            game (GameManager): The game.
        """
        self.game = game
        self.active_player = 0
        self.rolled: list[int] = []
        self.assigned: list[int] = []
        self.rewarded: list[int] = []

    def alive_players(self) -> list[int]:
        """The indexes of the players still alive."""
        return [index for index, player in enumerate(self.game.board.players) if player.hp > 0]

    def execute(self, action: IAction) -> None:
        """
        Execute the action of a player. An action already done this turn (roll, assignment, reward)
        is ignored, like the game server does; the game goes to the next state once every living
        player has done it.

        Args:
            action (IAction): The action, with the index of its player.

        Raises:
            ArgumentError: If a move or an attack is not done by the active player, or the state refuses it.
            IActionError: If the rules refuse the action.
        """
        player = int(getattr(action, "player", -1))
        match action:
            case IRollDiceAction():
                if player in self.rolled:
                    return
                self.game.execute(action)
                self.rolled.append(player)
                if set(self.alive_players()) <= set(self.rolled) and isinstance(self.game.state, StateRollDice):
                    self.game.next()
            case IAssignDiceAction():
                if player in self.assigned:
                    return
                self.game.execute(action)
                self.assigned.append(player)
                if set(self.alive_players()) <= set(self.assigned) and isinstance(self.game.state, StateAssignDice):
                    self.active_player = min(self.alive_players(), default=0)
                    self.game.next()
            case ISkillAction():
                if player in self.assigned:
                    return
                self.game.execute(action)
            case IEndLVLAction():
                if player in self.rewarded:
                    return
                self.game.execute(action)
                self.rewarded.append(player)
                self._start_next_level_once_rewarded()
            case IPlayerAction() if isinstance(self.game.state, StatePlayer) and player != self.active_player:
                raise ArgumentError("It is not the turn of this player.")
            case _:
                self.game.execute(action)
        self._end_if_everyone_is_dead()

    def end_turn(self, player: int) -> None:
        """
        End the phase of a player. In the player state, the next living player plays, or the monsters
        once the last one has played (or once the room is cleared). After the monsters, a new turn
        starts. At the end of the level, the next one starts once every player is rewarded.
        Nothing happens during the dice phases: they end once every player has done its part.

        Args:
            player (int): The index of the player.

        Raises:
            ArgumentError: If the player ends the turn of another player.
        """
        match self.game.state:
            case StateRollDice() | StateAssignDice():
                return
            case StatePlayer() if player != self.active_player:
                raise ArgumentError("It is not the turn of this player.")
            case StatePlayer():
                current_map = self.game.board.current_map
                monsters_left = current_map is not None and any(m.hp > 0 for m in current_map.monsters)
                following = [index for index in self.alive_players() if index > self.active_player]
                if monsters_left and following:
                    self.active_player = following[0]
                    return
                self._new_turn()
                self.game.next()
            case StateEndLvl():
                self._start_next_level_once_rewarded()
            case _:
                self.game.next()
        self._end_if_everyone_is_dead()

    def waits_for(self, player: int) -> bool:
        """
        Whether the game waits for an action of this player now: its roll, its assignment, its moves
        and attacks, or its reward. A dead player only chooses its reward.

        Args:
            player (int): The index of the player.

        Returns:
            bool: True if the player has something to do.
        """
        match self.game.state:
            case StateEndLvl():
                return player not in self.rewarded
            case _ if player not in self.alive_players():
                return False
            case StateRollDice():
                return player not in self.rolled
            case StateAssignDice():
                return player not in self.assigned
            case StatePlayer():
                return player == self.active_player
            case _:
                return False

    def _new_turn(self) -> None:
        """Forget who rolled and assigned: a new turn starts after the monsters."""
        self.active_player = 0
        self.rolled.clear()
        self.assigned.clear()

    def _start_next_level_once_rewarded(self) -> None:
        """At the end of the level, start the next one once every player has chosen its reward."""
        if not isinstance(self.game.state, StateEndLvl):
            return
        if not set(range(len(self.game.board.players))) <= set(self.rewarded):
            return
        self._new_turn()
        self.rewarded.clear()
        self.game.next()

    def _end_if_everyone_is_dead(self) -> None:
        """The monsters killed everyone: the game is lost without waiting for an action."""
        if isinstance(self.game.state, StateMonster) and not self.alive_players():
            self.game.next()
