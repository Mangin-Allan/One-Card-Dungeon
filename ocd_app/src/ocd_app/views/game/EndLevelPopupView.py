"""The popup shown when a level is cleared, to choose a reward."""

from __future__ import annotations

from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Modal import Modal
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel, StatRewardOption
from ocd_app.views.PopupView import PopupView


class EndLevelPopupView(PopupView[EndLvlViewModel]):
    """
    The rewards of a cleared level, over the game screen: heal, or +1 on a base stat.

    Once a reward is chosen, the view model tells the game screen, which closes the popup. When the
    bot plays, it chooses at the ticks of its timer (the game screen passes them on): the buttons
    show the rewards, but a layer over the popup keeps them from reacting.

    Attributes:
        WIDTH, HEIGHT (int): The size of the popup.
        SIDE_MARGIN (int): The margin inside the popup.
        STAT_GAP (int): The space between two stat buttons.
        STAT_HEIGHT (int): The height of a stat button.
        buttons (list[ButtonNode]): The heal button and the four stat buttons.
    """

    WIDTH: int = 540
    HEIGHT: int = 420
    SIDE_MARGIN: int = 32
    STAT_GAP: int = 2 * Theme.GRID
    STAT_HEIGHT: int = 64

    def __init__(self, theme: Theme, view_model: EndLvlViewModel) -> None:
        """
        Create the popup.

        Args:
            theme (Theme): The graphic charter.
            view_model (EndLvlViewModel): The rewards.
        """
        self.i18n = InternationalisationService.getInstance()
        super().__init__(theme, view_model)

    def compose(self) -> Node:
        """The title, the heal button and the 2x2 stat buttons."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        heal = ButtonNode(
            theme,
            text("end_level_heal_button").format(current_hp=vm.current_hp, max_hp=vm.max_hp),
            vm.choose_heal,
            primary=True,
            enabled=vm.can_heal,
        )
        stats = [self._stat_button(option) for option in vm.stat_options]
        self.buttons = [heal, *stats]
        subtitle = text("end_level_subtitle" if vm.can_choose_stat else "end_level_dead_subtitle")
        return Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.CUIVRE_CLAIR,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT,
            children=[
                Column(padding=Insets(self.SIDE_MARGIN, 20, self.SIDE_MARGIN, 0), children=[
                    Label(theme, text("end_level_title"), size=28, color=theme.OS_CLAIR, height=36),
                    # A long sentence (the dead player, in French) takes a smaller font to stay in the popup.
                    Label(theme, subtitle, size=16, min_size=theme.GRID, color=theme.CUIVRE_TEXTE, height=24),
                    Spacer(height=8),
                    heal,
                    Spacer(height=32),
                    Row(gap=self.STAT_GAP, height=self.STAT_HEIGHT, children=stats[:2]),
                    Spacer(height=self.STAT_GAP),
                    Row(gap=self.STAT_GAP, height=self.STAT_HEIGHT, children=stats[2:]),
                ]),
                # The bot chooses: the buttons show the rewards without reacting.
                *([Modal()] if vm.is_bot_choice else []),
            ],
        )

    def _stat_button(self, option: StatRewardOption) -> ButtonNode:
        """The button of a stat: +1, or its maximum (a dead player only heals)."""
        label = self.i18n.getValue(f"end_level_stat_{option.key}_{'upgrade' if option.available else 'max'}")
        return ButtonNode(
            self.theme,
            label.format(value=option.value),
            lambda: self.view_model.choose_stat(option.index),
            enabled=self.view_model.can_choose_stat and option.available,
            height=self.STAT_HEIGHT,
        )
