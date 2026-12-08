"""The New Game screen: character, difficulty and map file selection."""

import json
from collections.abc import Callable
from functools import partial
from importlib.resources import files
from pathlib import Path
from typing import Any, cast

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.LoadingOverlay import LoadingOverlay
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.FileDialogService import FILE_DIALOG_CLOSED, FileDialogService
from ocd_app.services.GameId import new_bot_game_id, new_game_id
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.services.Themes import Color, Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.NewGameViewModel import (
    Difficulty,
    NewGameConfig,
    NewGameViewModel,
)
from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher
from ocd_app.views.AbcView import AbcView
from ocd_app.views.GameView import GameView
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.models.board.Board import Board
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class NewGameView(AbcView):
    """
    Let the players choose their characters and the difficulty, then start a game.

    In solo mode (player_count=1), it launches a local LibGameManagerService, or a local
    LocalCoopGameManagerService once a bot partner is added: each row shows the label of its player,
    then a button (Human / AI for player 1, Add bot / Remove bot for player 2), then its character.
    In co-op mode (player_count=2), choices are synchronized in real time via IPartyService
    and only the party leader can start the game on the server.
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
    ARROWS_LEFT_X = 320
    BOT_BUTTON_HEIGHT = 32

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
        self.view_model = NewGameViewModel(player_count, navigation_manager)
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.buttons: list[Button] = []
        self.difficulty_buttons: dict[Difficulty, Button] = {}
        self._dialog_open = False
        self._dirty_on_click: dict[Button, Callable[[], list[Rect]]] = {}
        self.message = ""
        self._right_arrows_x = screen.get_width() - self.MARGIN - self.ARROW_SIZE

        self._partner_arrows: list[Button] = []
        self._add_character_buttons()
        self.bot_button = self._add_bot_button() if self.view_model.can_choose_bot else None
        self.partner_button = self._add_partner_button() if self.view_model.can_add_bot_partner else None
        self._add_difficulty_buttons(screen.get_width())
        self.start_button = self._add_start_button(screen.get_size())
        self._add_back_button()

        # En multijoueur, envoie la classe par défaut dès l'arrivée sur l'écran
        if self._is_multiplayer():
            service = IPartyService.instance()
            if hasattr(service, "select_class"):
                my_class = self.view_model.characters[self._my_slot_index()]
                service.select_class(my_class)

        self._loading: LoadingOverlay | None = None
        self.tasks = Tasks()  # the launch of the game, and the lobby followed in co-op
        super().__init__(screen, navigation_manager)

        if self._is_multiplayer():
            service = IPartyService.instance()
            self.tasks.watch(service.party_state, self._sync_party, now=False)
            self.tasks.watch(service.game_ready, self._on_game_ready, now=False)
            # What the lobby already says: at the first frame, not while the screen is being built.
            self.tasks.later(lambda: self._sync_party(IPartyService.instance().party))
            self.tasks.later(lambda: self._on_game_ready(IPartyService.instance().game_ready_event))

    def dispose(self) -> None:
        """The screen is replaced: the lobby is no longer followed, a late launch failure is ignored."""
        self.tasks.cancel()

    # --- multiplayer helpers -------------------------------------------------

    def _is_multiplayer(self) -> bool:
        return self.view_model.player_count > 1

    def _my_slot_index(self) -> int:
        if not self._is_multiplayer():
            return 0
        me = IAuthService.instance().session.player
        members = IPartyService.instance().party.get("members", [])
        return members.index(me) if me in members else 0

    def _is_leader(self) -> bool:
        if not self._is_multiplayer():
            return True
        me = IAuthService.instance().session.player
        leader = IPartyService.instance().party.get("leader")
        return leader == me

    def _player_label(self, player: int) -> str:
        if not self._is_multiplayer():
            return self.i18n.getValue("new_game_player").format(number=player + 1)
        members = IPartyService.instance().party.get("members", [])
        if 0 <= player < len(members):
            return members[player]
        return self.i18n.getValue("new_game_player").format(number=player + 1)

    # --- events & update -----------------------------------------------------

    def handle_event(self, event: Event) -> None:
        if self._loading is not None:
            return
        if event.type == FILE_DIALOG_CLOSED:
            self._dialog_open = False
            if event.path is not None:
                self.view_model.set_custom_file(event.path)
                if self._is_multiplayer():
                    self._sync_custom_map_to_server(event.path)
            self.refresh_rects(self._difficulty_dirty_rects())
            return

        if self._dialog_open:
            return
        if event.type == pygame.MOUSEMOTION:
            self._update_hover(event.pos)
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        for button in self.buttons:
            if button.enabled and button.click(event.pos):
                if self.navigation_manager.current_view is self:
                    self.refresh_rects(self._dirty_on_click[button]())
                return

    def update(self, dt_ms: int) -> None:
        """Animate the loading while the game server opens the game."""
        if self._loading is not None and self._loading.update(dt_ms):
            self.refresh()

    # --- the lobby (co-op) ---------------------------------------------------

    def _sync_party(self, party: dict[str, Any]) -> None:
        """Show the choices of the party as the lobby gives them: the classes and the difficulty."""
        dirty: list[Rect] = []

        # 1. Synchronise les classes sélectionnées par chaque joueur
        members = party.get("members", [])
        selected = party.get("selected_classes", {})
        for idx, pseudo in enumerate(members):
            if idx >= self.view_model.player_count:
                break
            cls_name = selected.get(pseudo)
            if cls_name in self.view_model.CHARACTERS:
                cls_idx = self.view_model.CHARACTERS.index(cls_name)
                if self.view_model.character_indices[idx] != cls_idx:
                    self.view_model.character_indices[idx] = cls_idx
                    dirty.extend(self._character_row_rects(idx))

        # 2. Synchronise la difficulté partagée ("EASY", "MEDIUM", "HARD", "PERSONALIZED")
        srv_diff = party.get("difficulty")
        if isinstance(srv_diff, str) and srv_diff in Difficulty.__members__:
            target_diff = Difficulty[srv_diff]
            if self.view_model.difficulty != target_diff:
                self.view_model.difficulty = target_diff
                dirty.extend(self._difficulty_dirty_rects())

        if dirty:
            self.refresh_rects(dirty)

    def _on_game_ready(self, ready_event: dict[str, Any] | None) -> None:
        """The game server opened the game: both players enter it."""
        if not ready_event:
            return
        IPartyService.instance().game_ready_event = None  # joined: no other screen joins it again
        self._enter_multiplayer_game(ready_event)

    def _on_launch_failed(self, error: Exception) -> None:
        """The game server could not open the game: the leader can try again."""
        self._loading = None
        self.message = f"{self.i18n.getValue('new_game_creation_error')}: {error}"
        self.refresh()

    def _update_hover(self, position: tuple[int, int]) -> None:
        self.refresh_rects(
            [button.rect for button in self.buttons if button.enabled and button.update_hover(position)]
        )

    # --- dirty regions -------------------------------------------------------

    def _character_row_rects(self, player: int) -> list[Rect]:
        return [Rect(0, self._row_y(player), self.screen.get_width(), self.ARROW_SIZE)]

    def _difficulty_dirty_rects(self) -> list[Rect]:
        first, *others = (button.rect for button in self.difficulty_buttons.values())
        buttons_area = first.unionall(others)
        file_line = Rect(0, self._difficulty_y() + 96, self.screen.get_width(), self.theme.GRID * 4)
        return [buttons_area, file_line, self.start_button.rect]

    # --- drawing -------------------------------------------------------------

    def draw(self) -> None:
        theme = self.theme
        self._draw_decor()
        self._draw_text(
            self.i18n.getValue("new_game_new_game"),
            theme.GRID * 5,
            theme.CUIVRE_TEXTE,
            midtop=(self.screen.get_width() // 2, self.TITLE_Y),
        )

        self._draw_text(
            self.i18n.getValue("new_game_character"),
            theme.GRID * 3,
            theme.OS_CLAIR,
            topleft=(self.MARGIN, self.CHARACTER_SECTION_Y),
        )
        for player, character in enumerate(self.view_model.characters):
            self._draw_character_row(player, character)

        self._draw_text(
            self.i18n.getValue("new_game_difficulty"),
            theme.GRID * 3,
            theme.OS_CLAIR,
            topleft=(self.MARGIN, self._difficulty_y()),
        )
        self._draw_custom_file()

        status_msg = self.message
        if not status_msg and self._is_multiplayer() and not self._is_leader():
            status_msg = self.i18n.getValue("new_game_multiplayer_waiting")
        if status_msg:
            self._draw_text(
                status_msg,
                theme.GRID * 2,
                theme.ROUGE_HORREUR_CLAIR if self.message else theme.CUIVRE_TEXTE,
                center=(self.screen.get_width() // 2, self.screen.get_height() - 12),
            )

        for difficulty, button in self.difficulty_buttons.items():
            button.selected = difficulty is self.view_model.difficulty

        self.start_button.enabled = self.view_model.can_start and self._is_leader()
        for button in self.buttons:
            if button.enabled:
                button.draw(self.screen)

        if self._loading is not None:
            self._loading.draw(self.screen)

    # --- buttons -------------------------------------------------------------

    def _add_character_buttons(self) -> None:
        my_slot = self._my_slot_index()
        for player in range(self._row_count()):
            for x, label, step in ((self.ARROWS_LEFT_X, "<", -1), (self._right_arrows_x, ">", 1)):
                rect = Rect(x, self._row_y(player), self.ARROW_SIZE, self.ARROW_SIZE)
                action = partial(self._cycle_character_click, player, step)
                button = Button(rect, self.theme, label, action)
                # En multijoueur, seul le joueur propriétaire de la ligne peut modifier sa classe
                button.enabled = (not self._is_multiplayer()) or (player == my_slot)
                if player >= self.view_model.player_count:  # la ligne du bot partenaire
                    button.enabled = self.view_model.bot_partner
                    self._partner_arrows.append(button)
                self.buttons.append(button)
                self._dirty_on_click[button] = partial(self._character_row_rects, player)

    def _row_button_rect(self, player: int) -> Rect:
        """The place of the button of a row (solo): between the label of the player and its arrows."""
        return Rect(
            self.MARGIN + self.LABEL_WIDTH,
            self._row_y(player) + (self.ARROW_SIZE - self.BOT_BUTTON_HEIGHT) // 2,
            self.BOT_BUTTON_WIDTH,
            self.BOT_BUTTON_HEIGHT,
        )

    def _add_bot_button(self) -> Button:
        """Add the button that chooses who plays player 1, the player or the bot, on its row (solo only)."""
        label = self.i18n.getValue(self.view_model.player_label_key)
        button = Button(self._row_button_rect(0), self.theme, label, self._toggle_bot)
        self.buttons.append(button)
        self._dirty_on_click[button] = lambda: [button.rect]
        return button

    def _add_partner_button(self) -> Button:
        """Add the button that adds or removes the bot partner, on the row of player 2 (solo only)."""
        label = self.i18n.getValue(self.view_model.partner_label_key)
        button = Button(self._row_button_rect(1), self.theme, label, self._toggle_partner)
        self.buttons.append(button)
        self._dirty_on_click[button] = lambda: [button.rect, *self._character_row_rects(1)]
        return button

    def _toggle_partner(self) -> None:
        """Add a bot as player 2 (it gets its own character row), or remove it."""
        self.view_model.toggle_bot_partner()
        if self.partner_button is not None:
            self.partner_button.label = self.i18n.getValue(self.view_model.partner_label_key)
        for arrow in self._partner_arrows:
            arrow.enabled = self.view_model.bot_partner

    def _toggle_bot(self) -> None:
        """The bot plays the game (with the chosen character and difficulty), or the player again."""
        self.view_model.toggle_bot()
        if self.bot_button is not None:
            self.bot_button.label = self.i18n.getValue(self.view_model.player_label_key)

    def _add_difficulty_buttons(self, width: int) -> None:
        difficulties = list(Difficulty)
        gap = self.theme.GRID
        button_width = (width - 2 * self.MARGIN - gap * (len(difficulties) - 1)) // len(difficulties)
        for index, difficulty in enumerate(difficulties):
            rect = Rect(
                self.MARGIN + index * (button_width + gap),
                self._difficulty_y() + 32,
                button_width,
                self.theme.BUTTON_HEIGHT,
            )
            action = partial(self._select_difficulty, difficulty)
            button = Button(rect, self.theme, self.i18n.getValue(f"new_game_{difficulty.value}"), action)
            self.difficulty_buttons[difficulty] = button
            self.buttons.append(button)
            self._dirty_on_click[button] = self._difficulty_dirty_rects

    def _add_back_button(self) -> None:
        """Add the "<" button in the top left corner, which goes back to the main menu."""
        button = Button(Rect(self.MARGIN, self.TITLE_Y, 56, 48), self.theme, "<", self.view_model.back)
        self.buttons.append(button)
        # Back leaves the screen: nothing to redraw here.
        self._dirty_on_click[button] = list

    def _add_start_button(self, screen_size: tuple[int, int]) -> Button:
        width, height = screen_size
        rect = Rect(width // 2 - 80, height - self.theme.BUTTON_HEIGHT - 24, 160, self.theme.BUTTON_HEIGHT)
        button = Button(rect, self.theme, self.i18n.getValue("new_game_start_button"), self._start, primary=True)
        self.buttons.append(button)
        self._dirty_on_click[button] = lambda: [button.rect]
        return button

    # --- actions -------------------------------------------------------------

    def _cycle_character_click(self, player: int, step: int) -> None:
        if self._is_multiplayer() and player != self._my_slot_index():
            return
        self.view_model.cycle_character(player, step)
        if self._is_multiplayer():
            service = IPartyService.instance()
            if hasattr(service, "select_class"):
                service.select_class(self.view_model.characters[player])

    def _select_difficulty(self, difficulty: Difficulty) -> None:
        self.view_model.select_difficulty(difficulty)
        if self.view_model.needs_custom_file:
            custom_file = self.view_model.custom_file
            self._dialog_open = True
            FileDialogService.open_json_file(custom_file.parent if custom_file else None)
        elif self._is_multiplayer():
            service = IPartyService.instance()
            if hasattr(service, "set_difficulty"):
                service.set_difficulty(difficulty.name)

    def _sync_custom_map_to_server(self, path: Path) -> None:
        try:
            custom_data = json.loads(path.read_text(encoding="utf-8"))
            service = IPartyService.instance()
            if hasattr(service, "set_difficulty"):
                service.set_difficulty(Difficulty.PERSONALIZED.name, custom_map_data=custom_data)
        except (OSError, ValueError, TypeError, KeyError) as e:
            error_label = self.i18n.getValue("new_game_invalid_map_file")
            self.message = f"{error_label}: {e}"

    def _start(self) -> None:
        config = self.view_model.build_config()

        if self._is_multiplayer():
            if not self._is_leader():
                self.message = self.i18n.getValue("new_game_only_leader_warn")
                return
            service = IPartyService.instance()
            if hasattr(service, "launch_game"):
                self._loading = LoadingOverlay(self.theme, self.i18n.getValue("new_game_creating_room"))
                # The game is entered when the lobby says it is ready (_on_game_ready).
                self.tasks.run(service.launch_game, lambda _room: None, self._on_launch_failed)
                self.refresh()
            return

        # --- Mode Solo local, avec ou sans bot partenaire ---
        map_path = self._resolve_map_path(config, folder=self.view_model.map_folder)
        if config.bot_partner:
            coop = LocalCoopGameManagerService.start(
                str(map_path), self.view_model.build_players(), new_bot_game_id(), self.view_model.build_partner()
            )
            coop.bot_driver = self.view_model.build_bot_driver(coop.manager, coop.turn)
            self.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, coop))
            return
        game_manager = LibGameManagerService.new_game(
            str(map_path), self.view_model.build_players(), new_game_id([])
        )
        game_manager.bot_driver = self.view_model.build_bot_driver(game_manager.manager)
        self.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, game_manager))

    def _enter_multiplayer_game(self, ready_event: dict[str, Any]) -> None:
        from ocd_lib.managers.GameManager import GameManager

        players = self.view_model.build_players()
        if self.view_model.difficulty is Difficulty.PERSONALIZED and self.view_model.custom_file is None:
            custom_map_data = ready_event.get("custom_map_data")
            if not isinstance(custom_map_data, dict):
                raise ValueError("A personalized multiplayer game needs map data.")
            map_data = cast(dict[str, Any], custom_map_data)
            initial_board = Board(GridLoader().load_data(map_data), players, 0)
            initial_board.createMap(0)
        else:
            config = self.view_model.build_config()
            map_path = self._resolve_map_path(config, folder="twoPlayer")
            initial_board = GameManager.new_game(str(map_path), players).board
        RemoteGameLauncher.open(self.navigation_manager, ready_event, initial_board)

    @staticmethod
    def _resolve_map_path(config: NewGameConfig, folder: str) -> Path:
        if config.custom_file is not None:
            return config.custom_file
        difficulty_dir = Path(str(files("ocd_lib") / "loaders" / "difficultyLevel"))
        if not difficulty_dir.exists():
            difficulty_dir = (
                Path(__file__).resolve().parents[4]
                / "ocd_lib"
                / "src"
                / "ocd_lib"
                / "loaders"
                / "difficultyLevel"
            )
        return difficulty_dir / folder / f"DifficultyMap{config.difficulty.value.title()}.json"

    # --- layout and drawing helpers ------------------------------------------

    def _row_y(self, player: int) -> int:
        return self.FIRST_ROW_Y + player * self.ROW_GAP

    def _row_count(self) -> int:
        """The character rows: the players of the screen, and in solo the row of the bot partner."""
        return self.view_model.player_count + (1 if self.view_model.can_add_bot_partner else 0)

    def _difficulty_y(self) -> int:
        return self._row_y(self._row_count()) + 24

    def _draw_text(self, text: str, size: int, color: Color, **anchor: tuple[int, int]) -> None:
        """
        Render a text with the theme font.

        Args:
            text (str): The text to display.
            size (int): The font size in pixels.
            color (Color): The color of the text.
            **anchor (tuple[int, int]): One Rect attribute placing the text, e.g. midtop=(x, y).
        """
        surface = self.theme.get_font(size).render(text, False, color)
        self.screen.blit(surface, surface.get_rect(**anchor))

    def _draw_character_row(self, player: int, character: str) -> None:
        preferred_size = self.theme.GRID * 2
        middle_y = self._row_y(player) + self.ARROW_SIZE // 2
        middle_x = (self.ARROWS_LEFT_X + self.ARROW_SIZE + self._right_arrows_x) // 2
        label = self._player_label(player)
        is_me = self._is_multiplayer() and player == self._my_slot_index()
        label_color = self.theme.CUIVRE_TEXTE if is_me else self.theme.GRIS_TEXTE

        character_font = self.theme.get_font(preferred_size)
        character_key = (
            "new_game_player_base"
            if character in {"player_base", "PlayerBase"}
            else f"new_game_{character.lower()}"
        )
        translated_character = self.i18n.getValue(character_key)
        character_rect = character_font.render(translated_character, False, self.theme.OS_CLAIR).get_rect(
            center=(middle_x, middle_y)
        )
        # En solo, le bouton de la ligne suit le libellé : il garde sa colonne
        label_right = self.MARGIN + self.LABEL_WIDTH if not self._is_multiplayer() else character_rect.left
        max_label_width = max(self.theme.GRID, label_right - self.MARGIN - self.theme.GRID)
        label_font = fit_text_font(
            label,
            self.theme.get_font,
            max_label_width,
            preferred_size,
            self.theme.GRID,
        )
        label_surface = label_font.render(label, False, label_color)
        self.screen.blit(
            label_surface,
            label_surface.get_rect(midleft=(self.MARGIN, middle_y)),
        )
        self._draw_text(translated_character, preferred_size, self.theme.OS_CLAIR, center=(middle_x, middle_y))

    def _draw_custom_file(self) -> None:
        if not self.view_model.needs_custom_file:
            return
        file = self.view_model.custom_file
        map_label = self.i18n.getValue("new_game_map")
        file_label = file.name if file else self.i18n.getValue("new_game_none_selected")
        label = f"{map_label}: {file_label}"
        color = self.theme.OS_CLAIR if file else self.theme.GRIS_TEXTE
        self._draw_text(
            label,
            self.theme.GRID * 2,
            color,
            topleft=(self.MARGIN, self._difficulty_y() + 100),
        )