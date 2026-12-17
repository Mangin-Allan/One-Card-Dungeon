"""The left part of the game screen: the map, and the panel of the partner under it."""

from __future__ import annotations

from ocd_app.ui.game.GameMap import GameMap
from ocd_app.ui.Node import Node
from pygame.rect import Rect


class BoardArea(Node):
    """
    Place the map in the top left corner, as large as it fits (never larger than its pictures,
    and keeping its shape), and the panel of the partner just under it, as wide as the area.

    Attributes:
        game_map (GameMap): The map.
        partner (Node | None): The panel of the partner, None in a solo game.
        gap (int): The space between the map and the panel.
        partner_height (int): The height of the panel.
    """

    def __init__(self, game_map: GameMap, partner: Node | None, *, gap: int, partner_height: int) -> None:
        """
        Create the area.

        Args:
            game_map (GameMap): The map.
            partner (Node | None): The panel of the partner, None in a solo game.
            gap (int): The space between the map and the panel.
            partner_height (int): The height of the panel.
        """
        self.game_map = game_map
        self.partner = partner
        self.gap = gap
        self.partner_height = partner_height
        super().__init__(children=[game_map] if partner is None else [game_map, partner])

    def layout_children(self) -> None:
        """The map takes what the panel leaves; the panel goes just under the map."""
        rect = self.rect
        reserved = 0 if self.partner is None else self.partner_height + self.gap
        map_width, map_height = self.game_map.natural_size
        scale = min(1.0, rect.width / map_width, max(0, rect.height - reserved) / map_height)
        size = (max(1, round(map_width * scale)), max(1, round(map_height * scale)))
        map_rect = Rect(rect.topleft, size)
        self.game_map.arrange(map_rect)
        if self.partner is not None:
            self.partner.arrange(Rect(rect.left, map_rect.bottom + self.gap, rect.width, self.partner_height))
