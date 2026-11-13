"""TEMPLATE - a view that only redraws what changes. Copy it, rename it, keep its structure.

See templates/README.md for the rules. In short:
    1. the layout (rects, static texts) is computed once, in __init__;
    2. draw() draws the whole screen from the state only (view model + button states),
       it never reads the mouse, the clock or anything else;
    3. handle_event() changes the state, then calls refresh_rects() with the regions
       that changed, and nothing when nothing changed;
    4. after a navigation (goto), the view does not redraw itself anymore.
"""

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Color, Theme
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView
from pygame import Rect, Surface
from pygame.event import Event
from TemplateViewModel import TemplateAction, TemplateViewModel


class TemplateView(AbcView):
    """
    TEMPLATE - a screen with a value changed by "-" and "+", an option button and a Back button.

    Attributes:
        MARGIN, TITLE_Y, VALUE_Y, OPTION_Y (int): The layout, in pixels.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (TemplateViewModel): The state shown by the screen.
        minus_button, plus_button (Button): Lower / raise the value.
        option_button (Button): Switch the option, its label shows the state.
        back_button (Button): Leave the screen.
        buttons (list[Button]): Every button of the screen, in drawing order.

    Methods:
        handle_event(self, event: Event) -> None:
            Change the state from an event, then redraw only the regions that changed.
        draw(self) -> None:
            Draw the whole screen from the state.
    """

    MARGIN: int = 32
    TITLE_Y: int = 24
    VALUE_Y: int = 140
    OPTION_Y: int = 240

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen: compute the layout once, then let AbcView draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.view_model: TemplateViewModel = TemplateViewModel()
        width, height = screen.get_size()
        theme = self.theme

        # 1. Layout: every rect is computed here, once. draw() and the dirty
        #    regions use the same rects, so they always match.
        size = theme.BUTTON_HEIGHT
        self.minus_button: Button = Button(Rect(self.MARGIN, self.VALUE_Y, size, size), theme, "-", self._decrease)
        self.plus_button: Button = Button(
            Rect(width - self.MARGIN - size, self.VALUE_Y, size, size), theme, "+", self._increase
        )
        self.option_button: Button = Button(
            Rect(self.MARGIN, self.OPTION_Y, width - 2 * self.MARGIN, size), theme, "", self._toggle_option
        )
        back_rect = Rect(0, 0, 160, size)
        back_rect.midbottom = (width // 2, height - 3 * theme.GRID)
        self.back_button: Button = Button(back_rect, theme, "Back", self._back, primary=True)
        self.buttons: list[Button] = [self.minus_button, self.plus_button, self.option_button, self.back_button]
        # The region where the value is written, between "-" and "+".
        self._value_area: Rect = Rect(
            self.minus_button.rect.right, self.VALUE_Y, self.plus_button.rect.left - self.minus_button.rect.right, size
        )

        # 2. Static texts: rendered once, only blitted by draw().
        self._title = self._render("Template", theme.GRID * 5, theme.CUIVRE_TEXTE)
        self._title_rect = self._title.get_rect(midtop=(width // 2, self.TITLE_Y))

        self._sync_buttons()
        super().__init__(screen, navigation_manager)  # draws the whole screen once

    # --- events ----------------------------------------------------------------

    def handle_event(self, event: Event) -> None:
        """
        Change the state from an event, then redraw only the regions that changed.

        Args:
            event (Event): The Pygame event to process.
        """
        if event.type == pygame.MOUSEMOTION:
            # Only the buttons whose hover state changed (often none).
            self.refresh_rects([button.rect for button in self.buttons if button.update_hover(event.pos)])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.buttons:
                if button.click(event.pos):  # the button action redraws what it changed
                    return
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._back()

    # --- actions: change the state, then redraw what changed --------------------

    def _decrease(self) -> None:
        """Lower the value, redraw the value and the "-" / "+" buttons (they may be disabled)."""
        if self.view_model.change_value(-1):
            self._sync_buttons()
            self.refresh_rects([self._value_area, self.minus_button.rect, self.plus_button.rect])

    def _increase(self) -> None:
        """Raise the value, redraw the value and the "-" / "+" buttons (they may be disabled)."""
        if self.view_model.change_value(1):
            self._sync_buttons()
            self.refresh_rects([self._value_area, self.minus_button.rect, self.plus_button.rect])

    def _toggle_option(self) -> None:
        """Switch the option, redraw its button (its label changed)."""
        self.view_model.toggle_option()
        self._sync_buttons()
        self.refresh_rects([self.option_button.rect])

    def _back(self) -> None:
        """Leave the screen. The new view draws the whole screen: nothing to redraw here."""
        if self.view_model.back() is TemplateAction.BACK:
            self.navigation_manager.goto(HomeView)

    def _sync_buttons(self) -> None:
        """Copy the state of the view model into the buttons (enabled, label)."""
        self.minus_button.enabled = self.view_model.can_decrease
        self.plus_button.enabled = self.view_model.can_increase
        self.option_button.label = self.view_model.option_label

    # --- drawing -------------------------------------------------------------------

    def draw(self) -> None:
        """Draw the whole screen from the state only: background, texts, then buttons."""
        theme = self.theme
        self.screen.fill(theme.CHARBON)
        self.screen.blit(self._title, self._title_rect)

        value = self._render(self.view_model.value_label, theme.GRID * 3, theme.OS_CLAIR)
        self.screen.blit(value, value.get_rect(center=self._value_area.center))

        for button in self.buttons:
            button.draw(self.screen)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, True, color)
