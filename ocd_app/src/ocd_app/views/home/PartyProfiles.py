"""The profiles at the top right of the main menu: player 1, and player 2 in a party."""

from __future__ import annotations

from collections.abc import Callable

from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from ocd_app.views.home.ProfileBadge import ProfileBadge
from ocd_app.views.home.ProfileIcon import ProfileIcon
from pygame.rect import Rect


class PartyProfiles(Node):
    """
    One ``ProfileBadge`` per player, against the right edge of the rectangle, player 1 first;
    the leader of the party is circled in gold.

    A badge is added when a player joins for the first time, then only hidden when they leave.

    Attributes:
        GAP (int): The space between the centers of two icons (also the width of a pseudo).
        RIGHT (int): The space between the right edge and the center of the last icon.
        TOP (int): The space between the top edge and the centers of the icons.
        NAME_GAP (int): The space between an icon and the pseudo under it.
        badges (list[ProfileBadge]): The badges, shown or not, player 1 first.
        on_click (Callable[[], object]): Called when an icon is clicked.
    """

    GAP: int = 80
    RIGHT: int = 48
    TOP: int = 42
    NAME_GAP: int = 4
    packs_children = True  # a player who leaves: the other badges move to the right

    def __init__(
        self,
        theme: Theme,
        profiles: Prop[tuple[str, ...]],
        leader: Prop[str | None],
        on_click: Callable[[], object],
        *,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        """
        Create the badges.

        Args:
            theme (Theme): The graphic charter.
            profiles (Prop[tuple[str, ...]]): The pseudos, player 1 first.
            leader (Prop[str | None]): The pseudo of the leader of the party (None alone).
            on_click (Callable[[], object]): Called when an icon is clicked.
            width (int | None): The width asked to the parent (room for two icons by default).
            height (int | None): The height asked to the parent (the icons and their ring).
        """
        icon_bottom = self.TOP + ProfileIcon.SIZE // 2
        super().__init__(
            width=self.RIGHT + self.GAP + self.GAP // 2 + ProfileIcon.RADIUS if width is None else width,
            height=icon_bottom if height is None else height,
        )
        self.theme = theme
        self.on_click = on_click
        self.badges: list[ProfileBadge] = []
        self._profiles: tuple[str, ...] = ()
        self._leader: str | None = None
        self.bind_prop(profiles, self.set_profiles)
        self.bind_prop(leader, self.set_leader)

    @property
    def profiles(self) -> tuple[str, ...]:
        """The pseudos shown."""
        return self._profiles

    def set_profiles(self, profiles: tuple[str, ...]) -> None:
        """Show other players (one joined or left the party)."""
        if profiles == self._profiles:
            return
        self._profiles = profiles
        while len(self.badges) < len(profiles):
            self.badges.append(self.add(ProfileBadge(self.theme, self.on_click, top=self.TOP, name_gap=self.NAME_GAP)))
        for index, badge in enumerate(self.badges):
            badge.visible = index < len(profiles)
            if badge.visible:
                badge.name.set_text(profiles[index])
        self._circle_leader()

    def set_leader(self, leader: str | None) -> None:
        """Circle another leader."""
        if leader != self._leader:
            self._leader = leader
            self._circle_leader()

    def _circle_leader(self) -> None:
        for pseudo, badge in zip(self._profiles, self.badges, strict=False):
            badge.icon.set_leader(pseudo == self._leader)

    def centers(self) -> list[tuple[int, int]]:
        """The center of each icon, player 1 first."""
        count = len(self._profiles)
        right, y = self.rect.right - self.RIGHT, self.rect.top + self.TOP
        return [(right - (count - 1 - index) * self.GAP, y) for index in range(count)]

    def layout_children(self) -> None:
        for badge, (x, _) in zip(self.badges, self.centers(), strict=False):
            # The root only redraws our rectangle: the pseudos below it are redrawn here.
            badge.invalidate_tree()
            badge.arrange(Rect(x - self.GAP // 2, self.rect.top, self.GAP, self.rect.height))
            badge.invalidate_tree()
