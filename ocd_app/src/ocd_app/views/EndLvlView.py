"""The popup shown when a level is cleared, to choose a reward."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.view_models.BotEvents import BOT_STEP_READY
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_app.views.AbcView import AbcView
from pygame.rect import Rect
from pygame.surface import Surface


class EndLevelView(AbcView):
    """
    Modal popup shown when StateEndLvl is reached to heal or upgrade a base stat.

    The game screen stays visible behind a dark veil. Once a reward is chosen, the next level starts.

    Attributes:
        PANEL_SIZE (tuple[int, int]): The size of the popup.
        SIDE_MARGIN (int): The margin inside the popup.
        theme (Theme): The graphic charter.
        view_model (EndLvlViewModel): The rewards.
        backdrop (Surface): The game screen, shown behind the popup.
        veil (Surface): The dark veil over the backdrop.
        panel (Rect): The region of the popup.
        buttons (list[Button]): The heal button and the four stat buttons.

    Methods:
        handle_event(self, event: Event) -> None:
            Handle the hover and the click of the reward buttons.
        draw(self) -> None:
            Draw the backdrop, the veil and the popup.
    """

    PANEL_SIZE = (540, 420)
    SIDE_MARGIN = 32

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        view_model: EndLvlViewModel,
        return_view: ViewFactory,
    ) -> None:
        """
        Create the popup over the current screen.

        Args:
            screen (Surface): The surface on which the view is displayed (its content becomes the backdrop).
            navigation_manager (NavigationManager): The manager used to change view.
            view_model (EndLvlViewModel): The rewards.
            return_view (ViewFactory): The screen opened once a reward is chosen.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model: EndLvlViewModel = view_model
        self._return_view: ViewFactory = return_view
        self.backdrop: Surface = screen.copy()

        screen_size = screen.get_size()
        self.veil = Surface(screen_size, pygame.SRCALPHA)
        self.veil.fill((*self.theme.CHARBON, 200))

        self.panel = Rect((0, 0), self.PANEL_SIZE)
        self.panel.center = (screen_size[0] // 2, screen_size[1] // 2)

        self.buttons: list[Button] = []

        # Bouton Heal
        heal_rect = Rect(
            self.panel.left + self.SIDE_MARGIN,
            self.panel.top + 88,
            self.panel.width - 2 * self.SIDE_MARGIN,
            self.theme.BUTTON_HEIGHT,
        )
        heal_button = Button(
            heal_rect,
            self.theme,
            self.i18n.getValue("end_level_heal_button").format(
                current_hp=self.view_model.current_hp,
                max_hp=self.view_model.max_hp,
            ),
            self._handle_heal,
            primary=True,
        )
        heal_button.enabled = self.view_model.can_heal
        self.buttons.append(heal_button)

        # 4 boutons pour les 4 stats de base (grille 2x2)
        self._stat_icons: dict[str, Surface] = {}
        col_gap = 16
        row_gap = 16
        btn_width = (self.panel.width - 2 * self.SIDE_MARGIN - col_gap) // 2
        btn_height = 64
        grid_top = heal_rect.bottom + 32

        for option in self.view_model.stat_options:
            icon = AssetManager.instance().get(option.icon_name)
            if icon is not None:
                self._stat_icons[option.key] = pygame.transform.scale(icon, (28, 28))

            col = option.index % 2
            row = option.index // 2
            rect = Rect(
                self.panel.left + self.SIDE_MARGIN + col * (btn_width + col_gap),
                grid_top + row * (btn_height + row_gap),
                btn_width,
                btn_height,
            )
            stat_button = Button(
                rect,
                self.theme,
                self.i18n.getValue(
                    f"end_level_stat_{option.key}_{'upgrade' if option.available else 'max'}"
                ).format(
                    value=option.value,
                ),
                lambda idx=option.index: self._handle_stat(idx),
            )
            # a dead player only heals, and a stat at its maximum can't go higher
            stat_button.enabled = self.view_model.can_choose_stat and option.available
            self.buttons.append(stat_button)

        title_font = self.theme.get_font(28)
        self._title = title_font.render(self.i18n.getValue("end_level_title"), False, self.theme.OS_CLAIR)
        self._title_rect = self._title.get_rect(midtop=(self.panel.centerx, self.panel.top + 20))
        subtitle = self.i18n.getValue(
            "end_level_dead_subtitle" if not self.view_model.can_choose_stat else "end_level_subtitle"
        )
        # Une phrase longue (le joueur mort, en français) prend une police plus petite pour rester dans la fenêtre
        subtitle_font = fit_text_font(
            subtitle, self.theme.get_font, self.panel.width - 2 * self.SIDE_MARGIN, 16, self.theme.GRID
        )
        self._subtitle = subtitle_font.render(subtitle, False, self.theme.CUIVRE_TEXTE)
        self._subtitle_rect = self._subtitle.get_rect(
            midtop=(self.panel.centerx, self.panel.top + 56)
        )

        super().__init__(screen, navigation_manager)

    def _handle_heal(self) -> None:
        """Apply the heal, then go back to the game."""
        self.view_model.choose_heal()
        self.navigation_manager.goto(self._return_view)

    def _handle_stat(self, stat_index: int) -> None:
        """
        Apply a stat upgrade, then go back to the game.

        Args:
            stat_index (int): The index of the chosen stat.
        """
        self.view_model.choose_stat(stat_index)
        self.navigation_manager.goto(self._return_view)

    def update(self, dt_ms: int) -> None:
        """Animations are frame-driven; bot rewards arrive through BOT_STEP_READY."""
        return

    def handle_event(self, event: pygame.event.Event) -> None:
        """
        Handle the hover and the click of the reward buttons.

        Args:
            event (pygame.event.Event): The Pygame event to process.
        """
        if self.view_model.is_bot_choice:
            if event.type == BOT_STEP_READY and self.view_model.update_bot(
                self.view_model.bot_delay_ms
            ):
                self.navigation_manager.goto(self._return_view)
            return  # le bot choisit : les boutons montrent les récompenses, sans être cliquables
        if event.type == pygame.MOUSEMOTION:
            changed = [
                btn.rect
                for btn in self.buttons
                if btn.enabled and btn.update_hover(event.pos)
            ]
            if changed:
                self.refresh_rects(changed)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for btn in self.buttons:
                if btn.enabled and btn.click(event.pos):
                    return

    def draw(self) -> None:
        """Draw the backdrop, the veil and the popup with its buttons."""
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
