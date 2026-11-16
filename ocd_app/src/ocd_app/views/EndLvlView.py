from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView


class EndLevelView(AbcView):
    """Modal popup shown when StateEndLvl is reached to heal or upgrade a base stat."""

    PANEL_SIZE = (540, 420)
    SIDE_MARGIN = 32

    def __init__(
        self,
        screen: pygame.Surface,
        navigation_manager: NavigationManager,
        current_hp: int,
        max_hp: int,
        base_stats: tuple[tuple[str, int, str], ...],
        on_heal: Callable[[], None],
        on_upgrade_stat: Callable[[tuple[int, int, int, int]], None],
        return_view: ViewFactory,
    ) -> None:
        """
        Args:
            current_hp: Current player HP.
            max_hp: Maximum player HP.
            base_stats: Tuple of (stat_key, value, icon_name) for the 4 base stats.
            on_heal: Callback executed when the Heal button is clicked.
            on_upgrade_stat: Callback executed with stat_key when a base stat is chosen.
            return_view: Factory returning to the active GameView after choice.
        """
        self.theme: Theme = navigation_manager.theme
        self.backdrop: pygame.Surface = screen.copy()
        self._on_heal = on_heal
        self._on_upgrade_stat = on_upgrade_stat
        self._return_view = return_view

        screen_size = screen.get_size()
        self.veil = pygame.Surface(screen_size, pygame.SRCALPHA)
        self.veil.fill((*self.theme.CHARBON, 200))

        self.panel = pygame.Rect((0, 0), self.PANEL_SIZE)
        self.panel.center = (screen_size[0] // 2, screen_size[1] // 2)

        self.buttons: list[Button] = []

        # Bouton Heal affichant les PV actuels
        heal_rect = pygame.Rect(
            self.panel.left + self.SIDE_MARGIN,
            self.panel.top + 88,
            self.panel.width - 2 * self.SIDE_MARGIN,
            self.theme.BUTTON_HEIGHT,
        )
        self.buttons.append(
            Button(
                heal_rect,
                self.theme,
                f"Heal (PV: {current_hp}/{max_hp})",
                self._choose_heal,
                primary=True,
            )
        )

        # 4 boutons pour les 4 stats de base (grille 2x2)
        self._stat_icons: dict[str, pygame.Surface] = {}
        col_gap = 16
        row_gap = 16
        btn_width = (self.panel.width - 2 * self.SIDE_MARGIN - col_gap) // 2
        btn_height = 64
        grid_top = heal_rect.bottom + 32

        for index, (stat_key, value, icon_name) in enumerate(base_stats):
            icon = AssetManager.instance().get(icon_name)
            if icon is not None:
                self._stat_icons[stat_key] = pygame.transform.scale(icon, (28, 28))

            col = index % 2
            row = index // 2
            rect = pygame.Rect(
                self.panel.left + self.SIDE_MARGIN + col * (btn_width + col_gap),
                grid_top + row * (btn_height + row_gap),
                btn_width,
                btn_height,
            )
            label = f"{stat_key.capitalize()} : {value}"
            self.buttons.append(
                Button(
                    rect,
                    self.theme,
                    label,
                    lambda idx=index: self._choose_stat(idx),
                )
            )

        title_font = self.theme.get_font(28)
        subtitle_font = self.theme.get_font(16)
        self._title = title_font.render("LEVEL CLEARED", False, self.theme.OS_CLAIR)
        self._title_rect = self._title.get_rect(midtop=(self.panel.centerx, self.panel.top + 20))
        self._subtitle = subtitle_font.render(
            "Choose a reward before the next floor", False, self.theme.CUIVRE_TEXTE
        )
        self._subtitle_rect = self._subtitle.get_rect(
            midtop=(self.panel.centerx, self.panel.top + 56)
        )

        super().__init__(screen, navigation_manager)

    def _choose_heal(self) -> None:
        self._on_heal()
        self.navigation_manager.goto(self._return_view)

    def _choose_stat(self, stat_index: int) -> None:
        delta = (
            1 if stat_index == 0 else 0,
            1 if stat_index == 1 else 0,
            1 if stat_index == 2 else 0,
            1 if stat_index == 3 else 0,
        )
        self._on_upgrade_stat(delta)
        self.navigation_manager.goto(self._return_view)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            changed = [btn.rect for btn in self.buttons if btn.update_hover(event.pos)]
            if changed:
                self.refresh_rects(changed)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for btn in self.buttons:
                if btn.click(event.pos):
                    return

    def draw(self) -> None:
        self.screen.blit(self.backdrop, (0, 0))
        self.screen.blit(self.veil, (0, 0))

        PixelFrame(
            self.panel,
            self.theme,
            fill=self.theme.FER_NOIR,
            border=self.theme.GRIS_BORD,
        ).draw(self.screen)

        self.screen.blit(self._title, self._title_rect)
        self.screen.blit(self._subtitle, self._subtitle_rect)

        for btn in self.buttons:
            btn.draw(self.screen)