"""The New Game screen: character, difficulty and map file selection."""

from functools import partial
from typing import ClassVar

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Loading import Loading
from ocd_app.ui.controls.Modal import Modal
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node, Prop
from ocd_app.ui.Observable import Readable, computed
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.NewGameViewModel import (
    Difficulty,
    NewGameMessage,
    NewGameNotice,
    NewGameViewModel,
)
from ocd_app.views.ComposedView import ComposedView
from pygame.surface import Surface


class NewGameView(ComposedView):
    """
    Let the players choose their characters and the difficulty, then start a game.

    In solo mode (player_count=1), each row shows the label of its player, then a button (Human /
    AI for player 1, Add bot / Remove bot for player 2), then its character between two arrows.
    In co-op mode (player_count=2), each player changes their own row only (the choices are shared
    through the lobby) and only the party leader sees the start button.
    The personalized difficulty asks for a map file: the screen waits while the dialog is open.

    Attributes:
        MARGIN, TITLE_Y, CHARACTER_SECTION_Y, FIRST_ROW_Y, ROW_GAP, ARROW_SIZE, LABEL_WIDTH,
        BOT_BUTTON_WIDTH, ARROWS_LEFT_X, BOT_BUTTON_HEIGHT, START_WIDTH (int): The layout, in pixels.
        theme (Theme): The graphic charter.
        view_model (NewGameViewModel): The choices, the lobby and the start of the game.
    """

    MARGIN = 32
    TITLE_Y = 24
    CHARACTER_SECTION_Y = 88
    FIRST_ROW_Y = 120
    ROW_GAP = 56
    ARROW_SIZE = 44
    # Ligne d'un joueur : son libellé, le bouton Humain/IA ou Ajouter un bot (solo), puis les flèches
    LABEL_WIDTH = 104
    BOT_BUTTON_WIDTH = 168
    NOTICE_KEYS: ClassVar[dict[NewGameNotice, str]] = {
        NewGameNotice.INVALID_MAP_FILE: "new_game_invalid_map_file",
        NewGameNotice.FILE_DIALOG_FAILED: "new_game_file_dialog_failed",
        NewGameNotice.CREATION_ERROR: "new_game_creation_error",
        NewGameNotice.ONLY_LEADER: "new_game_only_leader_warn",
        NewGameNotice.WAITING_FOR_LEADER: "new_game_multiplayer_waiting",
    }
    ARROWS_LEFT_X = 320
    BOT_BUTTON_HEIGHT = 32
    START_WIDTH = 160

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        player_count: int = 1,
    ) -> None:
        """
        Create the screen and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
            player_count (int): Number of players of the game (1 or 2).
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = NewGameViewModel(player_count, navigation_manager)
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The title, the rows of the characters, the difficulties, the start button and the message."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        grid = theme.GRID
        row_count = vm.player_count + (1 if vm.can_add_bot_partner else 0)
        rows: list[Node] = []
        for player in range(row_count):
            if rows:
                rows.append(Spacer(height=self.ROW_GAP - self.ARROW_SIZE))
            rows.append(self._character_row(player))
        back_button = ButtonNode(theme, "<", vm.back, width=56, height=48)
        difficulty_buttons = [
            ButtonNode(
                theme,
                text(f"new_game_{difficulty.value}"),
                partial(vm.choose_difficulty, difficulty),
                selected=self._chosen(difficulty),
                enabled=vm.is_leader,  # in co-op, only the leader chooses the difficulty
            )
            for difficulty in Difficulty
        ]
        start_button = ButtonNode(
            theme, text("new_game_start_button"), vm.start, primary=True, width=self.START_WIDTH, visible=vm.start_shown
        )
        section = 3 * grid
        content = Column(padding=Insets(self.MARGIN, self.TITLE_Y, self.MARGIN, 0), children=[
            Node(height=48, children=[
                Label(theme, text("new_game_new_game"), size=5 * grid, color=theme.CUIVRE_TEXTE),
                Align(back_button, anchor="left"),
            ]),
            Spacer(height=self.CHARACTER_SECTION_Y - self.TITLE_Y - 48),
            Label(theme, text("new_game_character"), size=section, color=theme.OS_CLAIR, align="left", height=section),
            Spacer(height=self.FIRST_ROW_Y - self.CHARACTER_SECTION_Y - section),
            *rows,
            Spacer(height=self.ROW_GAP - self.ARROW_SIZE + 24),
            Label(theme, text("new_game_difficulty"), size=section, color=theme.OS_CLAIR, align="left", height=section),
            Spacer(height=grid),
            Row(height=theme.BUTTON_HEIGHT, gap=grid, children=difficulty_buttons),
            Spacer(height=2 * grid),
            Label(
                theme,
                computed(self._file_text, vm.custom_file, vm.map_from_leader),
                size=2 * grid,
                color=computed(
                    lambda: theme.GRIS_TEXTE if vm.custom_file.value is None and not vm.map_from_leader.value
                    else theme.OS_CLAIR,
                    vm.custom_file,
                    vm.map_from_leader,
                ),
                align="left",
                height=20,
                visible=self._chosen(Difficulty.PERSONALIZED),
            ),
        ])
        return Decor(theme, children=[
            content,
            Align(start_button, anchor="bottom", margin=Insets(bottom=24)),
            Align(
                Label(
                    theme,
                    vm.message.map(self._message_text),
                    size=2 * grid,
                    color=vm.message.map(self._message_color),
                    height=24,
                ),
                anchor="bottom",
            ),
            Shortcut(pygame.K_ESCAPE, vm.back),
            Modal(visible=vm.choosing_file),  # the file dialog is open: the screen waits for it
            Loading(theme, text("new_game_creating_room"), visible=vm.launching),
        ])

    def _character_row(self, player: int) -> Node:
        """
        The row of a player: its label, its button (solo), then its character between two arrows.
        In solo, the row of the bot partner only shows its button until the partner is added.
        """
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        size = 2 * theme.GRID
        default_label = text("new_game_player").format(number=player + 1)
        label: Prop[str]
        label_color: Prop[Color] = theme.GRIS_TEXTE
        if vm.is_multiplayer:
            label = vm.members.map(lambda members: members[player] if player < len(members) else default_label)
            label_color = vm.my_slot.map(lambda slot: theme.CUIVRE_TEXTE if slot == player else theme.GRIS_TEXTE)
            arrows_shown: Prop[bool] = vm.my_slot.map(lambda slot: slot == player)
            label_width = self.ARROWS_LEFT_X - self.MARGIN
        elif player >= vm.player_count:  # the row of the bot partner
            label = vm.bot_partner.map(lambda added: default_label if added else "")
            arrows_shown = vm.bot_partner
            label_width = self.LABEL_WIDTH
        else:
            label = default_label
            arrows_shown = True
            label_width = self.LABEL_WIDTH
        left = ButtonNode(
            theme, "<", partial(vm.choose_character, player, -1),
            width=self.ARROW_SIZE, height=self.ARROW_SIZE, visible=arrows_shown,
        )
        right = ButtonNode(
            theme, ">", partial(vm.choose_character, player, 1),
            width=self.ARROW_SIZE, height=self.ARROW_SIZE, visible=arrows_shown,
        )
        children: list[Node] = [
            Label(
                theme, label, size=size, min_size=theme.GRID, color=label_color, align="left",
                width=label_width - theme.GRID,
            ),
            Spacer(width=theme.GRID),
        ]
        if not vm.is_multiplayer:
            children += [self._row_button(player), Spacer(width=self.ARROWS_LEFT_X - self.MARGIN - label_width - self.BOT_BUTTON_WIDTH)]
        # The arrows keep their place when hidden: the character stays centered between them.
        return Row(height=self.ARROW_SIZE, children=[
            *children,
            Node(width=self.ARROW_SIZE, children=[left]),
            Label(theme, self._character_text(player), size=size, color=theme.OS_CLAIR),
            Node(width=self.ARROW_SIZE, children=[right]),
        ])

    def _row_button(self, player: int) -> ButtonNode:
        """The button of a solo row: who plays player 1 (the player or the bot), or the bot partner."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        if player == 0:
            return ButtonNode(
                theme, vm.bot.map(lambda bot: text("new_game_ai" if bot else "new_game_human")), vm.toggle_bot,
                width=self.BOT_BUTTON_WIDTH, height=self.BOT_BUTTON_HEIGHT,
            )
        return ButtonNode(
            theme, vm.bot_partner.map(lambda added: text("new_game_remove_bot" if added else "new_game_add_bot")), vm.toggle_bot_partner,
            width=self.BOT_BUTTON_WIDTH, height=self.BOT_BUTTON_HEIGHT,
        )

    def _character_text(self, player: int) -> Readable[str]:
        """The translated character of a player (nothing on the row of a bot partner not added)."""
        vm = self.view_model

        def name() -> str:
            if player >= vm.game_player_count:
                return ""
            character = vm.character_of(player)
            key = "new_game_player_base" if character == "PlayerBase" else f"new_game_{character.lower()}"
            return self.i18n.getValue(key)

        return computed(name, vm.character_indices, vm.bot_partner)

    def _chosen(self, difficulty: Difficulty) -> Readable[bool]:
        """Whether a difficulty is the chosen one."""
        return self.view_model.difficulty.map(lambda chosen: chosen is difficulty)

    def _file_text(self) -> str:
        """The map file of the personalized difficulty, or that none is chosen yet (the guest gets the leader's)."""
        vm, text = self.view_model, self.i18n.getValue
        if vm.map_from_leader.value:
            name = text("new_game_map_from_leader")
        else:
            file = vm.custom_file.value
            name = text("new_game_none_selected") if file is None else file.name
        return f"{text('new_game_map')}: {name}"

    def _message_text(self, message: NewGameMessage) -> str:
        """The text of a message of the view model (empty: no message)."""
        if message.notice is None:
            return ""
        return self.i18n.getValue(self.NOTICE_KEYS[message.notice])

    def _message_color(self, message: NewGameMessage) -> Color:
        return self.theme.ROUGE_HORREUR_CLAIR if message.error else self.theme.CUIVRE_TEXTE
