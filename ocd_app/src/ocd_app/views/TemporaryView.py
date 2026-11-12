from random import randint

from ocd_app.views.AbcView import AbcView
from pygame.event import Event


class TemporaryView(AbcView):
    def handle_event(self, event: Event) -> None:
        print(event)
        self.navigation_manager.goto(TemporaryView)

    def draw(self) -> None:
        self.screen.fill((randint(0,255), randint(0,255), randint(0,255)))