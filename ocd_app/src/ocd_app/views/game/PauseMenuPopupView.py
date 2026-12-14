"""The pause menu and rules tutorial, composed over the game screen."""

from __future__ import annotations

from typing import ClassVar

import pygame

from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Dynamic import Dynamic
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.ui.tutorial.TutorialBody import TutorialBody
from ocd_app.ui.tutorial.TutorialTooltipPosition import TutorialTooltipPosition
from ocd_app.view_models.PauseMenuViewModel import PauseMenuMessage, PauseMenuViewModel
from ocd_app.views.PopupView import PopupView


class PauseMenuPopupView(PopupView[PauseMenuViewModel]):
    """
    The popup opened by the gear of the game, over the game screen: resume, read the rules, save or exit.

    The message and tutorial follow the view model; the buttons redraw themselves on hover.
    """

    WIDTH: int = 400
    HEIGHT: int = 360
    TUTORIAL_WIDTH: int = 368
    TUTORIAL_HEIGHT: int = 256
    SIDE_MARGIN: int = 48
    BUTTON_GAP: int = 2 * Theme.GRID
    TUTORIAL_STEPS: ClassVar[tuple[tuple[str, str, str], ...]] = (
        ("tutorial_map_title", "tutorial_map_text", "map"),
        ("tutorial_energy_title", "tutorial_energy_text", "energy"),
        ("tutorial_movement_title", "tutorial_movement_text", "map"),
        ("tutorial_attack_title", "tutorial_attack_text", "combat"),
        ("tutorial_monsters_title", "tutorial_monsters_text", "monsters"),
        ("tutorial_level_title", "tutorial_level_text", "level"),
        ("tutorial_classes_title", "tutorial_classes_text", "player"),
        ("tutorial_victory_title", "tutorial_victory_text", "map"),
    )
    MESSAGE_KEYS: ClassVar[dict[PauseMenuMessage, str]] = {
        PauseMenuMessage.SAVE_FAILED: "pause_save_failed",
    }

    def __init__(
        self,
        theme: Theme,
        view_model: PauseMenuViewModel,
        tutorial_targets: dict[str, tuple[Node, ...]] | None = None,
    ) -> None:
        self.i18n = InternationalisationService.getInstance()
        self.tutorial_targets = {} if tutorial_targets is None else tutorial_targets
        self.buttons: list[ButtonNode] = []
        super().__init__(theme, view_model)

    def compose(self) -> Node:
        """Place the pause panel or tutorial over the full-screen modal layer."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        self.buttons = [
            ButtonNode(theme, text("pause_resume"), vm.resume, primary=True),
            ButtonNode(theme, text("pause_rules"), vm.start_tutorial),
            ButtonNode(theme, text("pause_save_and_exit"), vm.save_and_exit),
            ButtonNode(theme, text("pause_exit"), vm.exit),
        ]
        panel = Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.CUIVRE_CLAIR,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT,
            children=[
                Column(padding=Insets(top=2 * theme.GRID), gap=theme.GRID // 2, children=[
                    Label(theme, text("pause_title"), size=32, color=theme.OS_CLAIR, height=48),
                    Label(
                        theme,
                        vm.message.map(self._message_text),
                        size=2 * theme.GRID,
                        color=theme.ROUGE_HORREUR_CLAIR,
                        height=20,
                    ),
                ]),
                Column(
                    padding=Insets(self.SIDE_MARGIN, 0, self.SIDE_MARGIN, 4 * theme.GRID),
                    gap=self.BUTTON_GAP,
                    children=[Spacer(), *self.buttons],
                ),
            ],
            visible=vm.tutorial_step.map(lambda step: step is None),
        )
        return Node(children=[
            Align(panel),
            Dynamic(vm.tutorial_step, self._tutorial_overlay),
            Shortcut(pygame.K_ESCAPE, self._escape),
        ])

    def _tutorial_overlay(self, step: int | None) -> Node | None:
        """Build one scrollable tutorial step and place it away from its highlighted regions."""
        if step is None:
            return None

        title_key, body_key, target_name = self.TUTORIAL_STEPS[step]
        targets = self.tutorial_targets.get(target_name, ())
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        button_width = (self.TUTORIAL_WIDTH - 32 - 40 - 12) // 3
        previous = ButtonNode(
            theme,
            text("tutorial_previous"),
            vm.previous_tutorial_step,
            enabled=step > 0,
            width=button_width,
            height=44,
        )
        next_button = ButtonNode(
            theme,
            text("tutorial_next"),
            lambda: vm.next_tutorial_step(len(self.TUTORIAL_STEPS)),
            width=button_width,
            height=44,
        )
        finish = ButtonNode(
            theme,
            text("tutorial_finish"),
            vm.finish_tutorial,
            width=button_width,
            height=44,
        )
        progress = Label(
            theme,
            f"{step + 1}/{len(self.TUTORIAL_STEPS)}",
            size=2 * theme.GRID,
            color=theme.GRIS_TEXTE,
            width=40,
            height=44,
        )
        tooltip = Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.CUIVRE_CLAIR,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.TUTORIAL_WIDTH,
            height=self.TUTORIAL_HEIGHT,
            children=[
                Column(padding=Insets.all(16), gap=6, children=[
                    Label(theme, text(title_key), size=3 * theme.GRID, color=theme.CUIVRE_TEXTE, height=26),
                    TutorialBody(theme, text(body_key)),
                    Row(gap=4, height=44, children=[previous, next_button, progress, finish]),
                ]),
            ],
        )
        return TutorialTooltipPosition(tooltip, targets)

    def _escape(self) -> None:
        """Escape closes the tutorial first; otherwise it resumes the game."""
        if self.view_model.tutorial_step.value is not None:
            self.view_model.finish_tutorial()
        else:
            self.view_model.resume()

    def _message_text(self, message: PauseMenuMessage) -> str:
        """The text of a message of the view model (nothing for NONE)."""
        key = self.MESSAGE_KEYS.get(message)
        return "" if key is None else self.i18n.getValue(key)
