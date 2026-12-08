"""The badge of a player in the main menu: their icon and their pseudo under it."""

from __future__ import annotations

from collections.abc import Callable

from ocd_app.services.Themes import Theme
from ocd_app.ui.controls.Paragraph import Paragraph
from ocd_app.ui.Node import Node
from ocd_app.views.home.ProfileIcon import ProfileIcon
from pygame.rect import Rect


class ProfileBadge(Node):
    """
    One player: the icon, the pseudo under it (wrapped to the width of the badge, it may go
    below the rectangle).

    Attributes:
        icon (ProfileIcon): The round icon.
        name (Paragraph): The pseudo.
    """

    def __init__(self, theme: Theme, on_click: Callable[[], object], *, top: int, name_gap: int) -> None:
        """
        Create the badge of a player (its pseudo is given later by ``PartyProfiles``).

        Args:
            theme (Theme): The graphic charter.
            on_click (Callable[[], object]): Called when the icon is clicked.
            top (int): The space between the top edge and the center of the icon.
            name_gap (int): The space between the disc and the pseudo.
        """
        self.icon = ProfileIcon(theme, on_click)
        self.name = Paragraph(theme, "", size=theme.GRID * 2, color=theme.GRIS_TEXTE, valign="top")
        super().__init__(children=[self.icon, self.name])
        self._top = top
        self._name_gap = name_gap

    def layout_children(self) -> None:
        center = (self.rect.centerx, self.rect.top + self._top)
        self.icon.arrange(Rect(0, 0, ProfileIcon.SIZE, ProfileIcon.SIZE).move_to(center=center))  # ring included
        name_top = center[1] + ProfileIcon.RADIUS + self._name_gap
        self.name.arrange(Rect(self.rect.left, name_top, self.rect.width, max(0, self.rect.bottom - name_top)))
