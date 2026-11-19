"""The New Game screen: character, difficulty and map file selection."""

from collections.abc import Callable
from functools import partial
from importlib.resources import files
from pathlib import Path

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.FileDialogService import FILE_DIALOG_CLOSED, FileDialogService
from ocd_app.services.GameId import new_game_id
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.NewGameViewModel import Difficulty, NewGameViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.GameView import GameView
from pygame import Rect, Surface
from pygame.event import Event


class NewGameView(AbcView):
    """
    Let the players choose their characters and the difficulty, then start a game.

    Attributes:
        MARGIN (int): Space between the window border and the content, in pixels.
        TITLE_Y, CHARACTER_SECTION_Y, FIRST_ROW_Y, ROW_GAP (int): Vertical layout.
        ARROW_SIZE (int): Side of the "<" and ">" buttons.
        ARROWS_LEFT_X (int): X of the "<" buttons (the ">" ones are on the right border).
        view_model (NewGameViewModel): The choices made on the screen.
        theme (Theme): The graphic charter, shared through the navigation manager.
        buttons (list[Button]): Every button of the screen, in drawing order.
        difficulty_buttons (dict[Difficulty, Button]): The difficulty buttons, by difficulty.
        start_button (Button): The button starting the game.
    """

    MARGIN = 32
    TITLE_Y = 24
    CHARACTER_SECTION_Y = 88
    FIRST_ROW_Y = 120
    ROW_GAP = 56
    ARROW_SIZE = 44
    ARROWS_LEFT_X = 200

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
        self.buttons: list[Button] = []
        self.difficulty_buttons: dict[Difficulty, Button] = {}
        self._dialog_open = False
        # For each button, the regions its click changes (redrawn after the click).
        self._dirty_on_click: dict[Button, Callable[[], list[Rect]]] = {}
        self.message = ""
        self._right_arrows_x = screen.get_width() - self.MARGIN - self.ARROW_SIZE

        self._add_character_buttons()
        self._add_difficulty_buttons(screen.get_width())
        self.start_button = self._add_start_button(screen.get_size())
        self._add_back_button()
        super().__init__(screen, navigation_manager)

    def handle_event(self, event: Event) -> None:
        """
        Forward a left click to the buttons, and redraw only the regions the click changed.

        A mouse move only redraws the buttons whose hover state changed.

        When the file dialog is closed, keep the chosen file. Clicks are ignored while it is open.

        Args:
            event (Event): The Pygame event to process.
        """
        if event.type == FILE_DIALOG_CLOSED:
            self._dialog_open = False
            if event.path is not None:  # cancelling keeps the previous file
                self.view_model.set_custom_file(event.path)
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
            if button.click(event.pos):
                if self.navigation_manager.current_view is self:  # Start may have changed the view
                    self.refresh_rects(self._dirty_on_click[button]())
                return

    def _update_hover(self, position: tuple[int, int]) -> None:
        """Redraw the buttons that were or are now under the mouse, only when it changes."""
        self.refresh_rects([button.rect for button in self.buttons if button.update_hover(position)])

    # --- dirty regions -------------------------------------------------------

    def _character_row_rects(self, player: int) -> list[Rect]:
        """Return the regions changed by a "<" or ">" click: the whole row of the player."""
        return [Rect(0, self._row_y(player), self.screen.get_width(), self.ARROW_SIZE)]

    def _difficulty_dirty_rects(self) -> list[Rect]:
        """Return the regions changed by a difficulty choice.

        That is the difficulty buttons (selection), the map file line (shown or not)
        and the Start button (enabled or not).
        """
        first, *others = (button.rect for button in self.difficulty_buttons.values())
        buttons_area = first.unionall(others)
        file_line = Rect(0, self._difficulty_y() + 96, self.screen.get_width(), self.theme.GRID * 4)
        return [buttons_area, file_line, self.start_button.rect]

    def draw(self) -> None:
        """Render the texts, then the buttons in their current state."""
        theme = self.theme
        self._draw_decor()
        self._draw_text("New Game", theme.GRID * 5, theme.CUIVRE_TEXTE,
                        midtop=(self.screen.get_width() // 2, self.TITLE_Y))

        self._draw_text("Character", theme.GRID * 3, theme.OS_CLAIR,
                        topleft=(self.MARGIN, self.CHARACTER_SECTION_Y))
        for player, character in enumerate(self.view_model.characters):
            self._draw_character_row(player, character)

        self._draw_text("Difficulty", theme.GRID * 3, theme.OS_CLAIR,
                        topleft=(self.MARGIN, self._difficulty_y()))
        self._draw_custom_file()
        if self.message:
            self._draw_text(
                self.message,
                theme.GRID * 2,
                theme.ROUGE_HORREUR_CLAIR,
                center=(self.screen.get_width() // 2, self.screen.get_height() - 12),
            )

        for difficulty, button in self.difficulty_buttons.items():
            button.selected = difficulty is self.view_model.difficulty
        self.start_button.enabled = self.view_model.can_start
        for button in self.buttons:
            button.draw(self.screen)

    # --- buttons -----------------------------------------------------------

    def _add_character_buttons(self) -> None:
        """Add a "<" and a ">" button on the row of each player."""
        for player in range(self.view_model.player_count):
            for x, label, step in ((self.ARROWS_LEFT_X, "<", -1), (self._right_arrows_x, ">", 1)):
                rect = Rect(x, self._row_y(player), self.ARROW_SIZE, self.ARROW_SIZE)
                action = partial(self.view_model.cycle_character, player, step)
                button = Button(rect, self.theme, label, action)
                self.buttons.append(button)
                self._dirty_on_click[button] = partial(self._character_row_rects, player)

    def _add_difficulty_buttons(self, width: int) -> None:
        """Add one button per difficulty, side by side and sharing the width equally."""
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
            button = Button(rect, self.theme, difficulty.value, action)
            self.difficulty_buttons[difficulty] = button
            self.buttons.append(button)
            self._dirty_on_click[button] = self._difficulty_dirty_rects

    def _add_back_button(self) -> None:
        """Add the "<" button in the top left corner, which goes back to the main menu."""
        button = Button(Rect(self.MARGIN, self.TITLE_Y, 56, 48), self.theme, "<", self.view_model.back)
        self.buttons.append(button)
        # Back leaves the screen: nothing to redraw here.
        self._dirty_on_click[button] = lambda: []

    def _add_start_button(self, screen_size: tuple[int, int]) -> Button:
        """Add the Start button, centered at the bottom of the screen, and return it."""
        width, height = screen_size
        rect = Rect(width // 2 - 80, height - self.theme.BUTTON_HEIGHT - 24, 160, self.theme.BUTTON_HEIGHT)
        button = Button(rect, self.theme, "Start", self._start, primary=True)
        self.buttons.append(button)
        # Start leaves the screen when it works; when it does not, only the button may change.
        self._dirty_on_click[button] = lambda: [button.rect]
        return button

    # --- actions -----------------------------------------------------------

    def _select_difficulty(self, difficulty: Difficulty) -> None:
        """Choose a difficulty, and ask for the map file if it needs one."""
        self.view_model.select_difficulty(difficulty)
        if self.view_model.needs_custom_file:
            custom_file = self.view_model.custom_file
            self._dialog_open = True
            FileDialogService.open_json_file(custom_file.parent if custom_file else None)

    def _start(self) -> None:
        """Validate the choices and leave the screen."""
        config = self.view_model.build_config()
        if self.view_model.player_count > 1:
            self.message = "MULTIPLAYER - COMING SOON"
            return

        map_path = config.custom_file
        if map_path is None:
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
            map_path = (
                difficulty_dir
                / "onePlayer"
                / f"DifficultyMap{config.difficulty.value.title()}.json"
            )
        # No pseudo yet: they will go in the identifier once the players can choose one.
        game_manager = LibGameManagerService.new_game(str(map_path), self.view_model.build_players(), new_game_id([]))
        self.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, game_manager))

    # --- layout and drawing helpers -----------------------------------------

    def _row_y(self, player: int) -> int:
        """Return the Y of the character row of a player (0 for the first one)."""
        return self.FIRST_ROW_Y + player * self.ROW_GAP

    def _difficulty_y(self) -> int:
        """Return the Y of the Difficulty heading, below the character rows."""
        return self._row_y(self.view_model.player_count) + 24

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
        """Draw the label of a player and the character currently chosen, between the arrows."""
        size = self.theme.GRID * 2
        middle_y = self._row_y(player) + self.ARROW_SIZE // 2
        middle_x = (self.ARROWS_LEFT_X + self.ARROW_SIZE + self._right_arrows_x) // 2
        self._draw_text(f"Player {player + 1}", size, self.theme.GRIS_TEXTE,
                        midleft=(self.MARGIN, middle_y))
        self._draw_text(character, size, self.theme.OS_CLAIR, center=(middle_x, middle_y))

    def _draw_custom_file(self) -> None:
        """Show the chosen map file, when the difficulty needs one."""
        if not self.view_model.needs_custom_file:
            return
        file = self.view_model.custom_file
        label = f"Map: {file.name}" if file else "Map: none selected"
        color = self.theme.OS_CLAIR if file else self.theme.GRIS_TEXTE
        self._draw_text(label, self.theme.GRID * 2, color,
                        topleft=(self.MARGIN, self._difficulty_y() + 100))
