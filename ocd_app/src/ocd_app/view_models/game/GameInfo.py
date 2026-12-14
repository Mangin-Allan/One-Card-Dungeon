"""What the panels and the map of the game screen read from the game."""

from ocd_app.shared.IAuthService import IAuthService
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.model.Stats import Stats
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.state.StatePlayer import StatePlayer


class GameInfo:
    """
    What the panels and the map read from the game: the monster, the players and the zones of the map.

    Attributes:
        zones_hidden (bool): Whether the player has hidden the move and attack zones.

    Methods:
        turn_number, monster_name, monster_stats, player_stats, player_dice, grid_size (property):
            What the panels of the screen show.
        player_hp, player_base_stats (property):
            The hp and the stats without dice, for the end of level rewards.
        player_name, partner_name, partner_stats, partner_dice (property):
            Who plays, and what the panel of the other player shows.
        toggle_zones(self) -> None:
            Hide the zones, or show them again.
        move_zone (property) -> frozenset[tuple[int, int]]:
            The tiles the player can move to now (empty while the zones are hidden).
        attack_zone (property) -> frozenset[tuple[int, int]]:
            The tiles of the monsters the player can attack (empty while the zones are hidden).
        attackable_monsters(self) -> frozenset[tuple[int, int]]:
            The tiles of the monsters the player can attack, even with the zones hidden.
        get_monster_at(self, x: int, y: int) -> int | None:
            The live monster on a tile.
    """

    def __init__(self, context: GameContext) -> None:
        """
        Args:
            context (GameContext): The game seen by the screen.
        """
        self.context = context
        self.zones_hidden = False

    @property
    def turn_number(self) -> int:
        """The current turn, starting at 1 and kept with the game across screens."""
        return self.context.game_manager.board().turn_number

    @property
    def monster_name(self) -> str:
        """The name of the monster, which is also the name of its image."""
        return self.context.monster.name

    @property
    def monster_stats(self) -> Stats:
        """The stats of the monster."""
        monster = self.context.monster
        return Stats(monster.move, monster.attack, monster.defense, monster.range)

    @property
    def player_stats(self) -> Stats:
        """The stats of the player for this turn, with the dice."""
        player = self.context.player
        return Stats(player.move_total, player.attack_total, player.defense_total, player.range_total)

    @property
    def player_dice(self) -> tuple[int, int, int]:
        """The values of the three dice of the player."""
        return self.context.player.dices

    @property
    def grid_size(self) -> tuple[int, int]:
        """Return the grid size as (columns, rows)."""
        tiles = self.context.current_map.grid.tiles
        return len(tiles[0]), len(tiles)

    @property
    def player_hp(self) -> tuple[int, int]:
        """Return (current_hp, max_hp) of the player."""
        return self.context.player.hp, self.context.player.max_hp

    @property
    def player_base_stats(self) -> tuple[tuple[str, int], ...]:
        """Return the 4 base stats (key, value) without dice bonuses."""
        player = self.context.player
        return (
            ("move", player.move),
            ("attack", player.attack),
            ("defense", player.defense),
            ("range", player.range),
        )

    @property
    def player_name(self) -> str | None:
        """
        Pseudo of the player of this screen: the one sent by the game server in multiplayer,
        the one of the logged account in solo.
        """
        pseudos = self.context.game_manager.player_pseudos
        if 0 <= self.context.player_index < len(pseudos):
            return pseudos[self.context.player_index]
        return IAuthService.instance().session.player or None

    @property
    def partner_name(self) -> str:
        """
        Pseudo of the partner, or the name of their class.

        The pseudos come from the game server, in player order: the party of the lobby can't be
        used, as it is made again (solo) when the lobby connection is cut during the game.
        """
        p = self.context.partner
        if p is None:
            return ""
        pseudos = self.context.game_manager.player_pseudos
        partner_idx = 1 - self.context.player_index
        if 0 <= partner_idx < len(pseudos):
            return pseudos[partner_idx]
        return str(getattr(p, "name", type(p).__name__))

    @property
    def partner_stats(self) -> Stats:
        """Les stats totales du partenaire (toutes à 0 sans partenaire)."""
        p = self.context.partner
        if p is None:
            return Stats(0, 0, 0, 0)
        return Stats(p.move_total, p.attack_total, p.defense_total, p.range_total)

    @property
    def partner_dice(self) -> tuple[int, int, int]:
        """Les 3 dés actuels du partenaire."""
        p = self.context.partner
        return p.dices if p is not None else (0, 0, 0)

    def toggle_zones(self) -> None:
        """Hide the move and attack zones, or show them again."""
        self.zones_hidden = not self.zones_hidden

    @property
    def move_zone(self) -> frozenset[tuple[int, int]]:
        """The tiles the player can move to now: during their turn, within their move points,
        unless the zones are hidden."""
        if not self._zones_shown():
            return frozenset()
        return frozenset(VerifManager.reachable_tiles(self.context.player, self.context.current_map))

    @property
    def attack_zone(self) -> frozenset[tuple[int, int]]:
        """The tiles of the monsters the player can attack now (alive, in range and enough attack
        points for their defense), unless the zones are hidden."""
        if not self._zones_shown():
            return frozenset()
        return self.attackable_monsters()

    def _zones_shown(self) -> bool:
        context = self.context
        return context.is_state_active(StatePlayer) and not self.zones_hidden and context.is_my_action_turn()

    def attackable_monsters(self) -> frozenset[tuple[int, int]]:
        """
        The tiles of the monsters the player can attack: alive, in range, and enough attack points
        for their defense.

        Returns:
            frozenset[tuple[int, int]]: The tiles, even while the zones are hidden.
        """
        player, current_map = self.context.player, self.context.current_map
        return frozenset(
            (monster.posx, monster.posy)
            for monster in current_map.monsters
            if monster.hp > 0
            and player.attack_total >= monster.defense
            and VerifManager.is_in_range(player, monster, current_map)
        )

    def get_monster_at(self, x: int, y: int) -> int | None:
        """
        Return the index of a live monster at (x, y), or None if none found.

        Args:
            x (int): The column of the tile.
            y (int): The row of the tile.

        Returns:
            int | None: The index of the monster in the map.
        """
        for index, monster in enumerate(self.context.current_map.monsters):
            if monster.posx == x and monster.posy == y and monster.hp > 0:
                return index
        return None
