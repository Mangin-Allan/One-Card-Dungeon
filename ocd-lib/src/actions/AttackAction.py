from collections.abc import Callable

from actions.errors.MonsterNotExiste import MonsterNotExiste
from actions.errors.NotEnoughAttack import NotEnoughAttack
from actions.errors.NotInRange import NotInRange
from actions.errors.PlayerNotAlive import PlayerNotAlive
from actions.errors.PlayerNotExiste import PlayerNotExiste
from interfaces.IAction import IAction
from interfaces.IActionError import IActionError
from managers.MonsterManager import MonsterManager
from managers.VerifManager import VerifManager
from models.board.Map import Map


class AttackAction(IAction):
    """
    Make a player attack a monster.

    Attributes:
        player (int): The index of the player which will perform the attack.
        monster (int): The targeted monster.
        player_not_existe (Callable[[IActionError], None] | None): Called when
            the player index is invalid.
        monster_not_existe (Callable[[IActionError], None] | None): Called when
            the monster index is invalid.
        player_not_alive (Callable[[IActionError], None] | None): Called when
            the player cannot attack because they are dead.
        not_in_range (Callable[[IActionError], None] | None): Called when the
            monster is out of range.
        not_enough_attack (Callable[[IActionError], None] | None): Called when
            the player does not have enough attack.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
    """

    def __init__(
        self,
        player: int,
        monster: int,
        player_not_existe: Callable[[IActionError], None] | None = None,
        monster_not_existe: Callable[[IActionError], None] | None = None,
        player_not_alive: Callable[[IActionError], None] | None = None,
        not_in_range: Callable[[IActionError], None] | None = None,
        not_enough_attack: Callable[[IActionError], None] | None = None,
    ):
        """
        Create an action that validates the request, then attacks the monster.

        Args:
            player (int): The index of the player performing the attack.
            monster (int): The targeted monster.
            player_not_existe: Callback for an invalid player index.
            monster_not_existe: Callback for an invalid monster index.
            player_not_alive: Callback for a dead player.
            not_in_range: Callback for a monster out of range.
            not_enough_attack: Callback for insufficient attack.
        """
        self.player = player
        self.monster = monster
        self.player_not_existe = player_not_existe
        self.monster_not_existe = monster_not_existe
        self.player_not_alive = player_not_alive
        self.not_in_range = not_in_range
        self.not_enough_attack = not_enough_attack

    def execute(self, map: Map) -> None:
        """
        Apply the attack to the map or report the first validation error.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        if self.player < 0 or self.player >= len(map.players):
            if self.player_not_existe is not None:
                self.player_not_existe(PlayerNotExiste(self.player))
            return
        if self.monster < 0 or self.monster >= len(map.monsters):
            if self.monster_not_existe is not None:
                self.monster_not_existe(MonsterNotExiste(self.monster))
            return

        player = map.players[self.player]
        monster = map.monsters[self.monster]

        if player.hp <= 0:
            if self.player_not_alive is not None:
                self.player_not_alive(PlayerNotAlive(self.player))
            return

        if not VerifManager.is_in_range(player, monster, map):
            if self.not_in_range is not None:
                self.not_in_range(NotInRange(self.monster))
            return

        if player.attack_total < monster.defense:
            if self.not_enough_attack is not None:
                self.not_enough_attack(NotEnoughAttack(self.player, monster.defense))
            return

        MonsterManager().takeDamage(monster.defense, monster.defense, monster)
        player.attack_total -= monster.defense

        
