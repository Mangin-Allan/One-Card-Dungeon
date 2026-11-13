# Templates de vue

Le dossier [`viewTemplate/`](viewTemplate/) contient une vue complète qui respecte nos règles :

| Fichier | Rôle |
|---|---|
| `TemplateViewModel.py` | L'état de l'écran et sa logique, **sans pygame** |
| `TemplateView.py` | La vue : layout, événements, dessin |
| `test_template_view_model.py` | Tests du view model (asserts simples) |
| `test_template_view.py` | Test de redraw : échoue si un événement modifie des pixels sans les envoyer à l'écran |

Les templates tournent avec les tests (`pytest` dans `ocd_app/`) : ils restent donc toujours valides.

Pour voir la vue template en vrai, avec le debugger de redraw déjà activé, lancer depuis la racine du dépôt :

```bash
.venv/bin/python ocd_app/templates/viewTemplate/run_template.py
```

`run_template.py` appelle `ocd_app.app.main(TemplateView)` : la même boucle que le jeu, mais qui démarre sur cette vue. On peut copier ce lanceur à côté d'une nouvelle vue pour l'essayer seule pendant qu'on la construit.

## Créer une nouvelle vue

1. Copier `TemplateViewModel.py` dans `src/ocd_app/view_models/` et `TemplateView.py` dans `src/ocd_app/views/`, puis les renommer (`MaVueViewModel`, `MaVue`).
2. Remplacer les imports locaux par ceux du package :
   `from TemplateViewModel import ...` devient `from ocd_app.view_models.MaVueViewModel import ...`.
3. Copier les deux tests dans `tests/unit/view_models/` et `tests/unit/views/`, et adapter la liste d'événements de `play(...)` aux interactions de l'écran.
4. Lancer `pytest`, `ruff check ocd_app/`, et vérifier qu'il n'y a aucune erreur Pylance (mode strict).
5. Lancer l'app, appuyer sur **F3** et bouger la souris / cliquer partout : rien ne doit être rouge, sauf au premier affichage et au changement de vue.

## Les règles d'une vue

1. **Le layout est calculé une seule fois, dans `__init__`.** Les rects des boutons et des zones, et les textes qui ne changent pas, sont calculés une fois. `draw()` et les zones à redessiner utilisent les mêmes rects, ils sont donc toujours cohérents.
2. **`draw()` dessine tout l'écran à partir de l'état uniquement** (view model + état des boutons). Il ne lit jamais la souris, l'heure ou autre chose. Le survol passe par `Button.update_hover(pos)`, qui stocke l'état dans `button.hovered`.
3. **`handle_event()` modifie l'état, puis appelle `refresh_rects([...])` avec les zones qui ont changé.** Si rien n'a changé, il n'appelle rien. On n'utilise jamais `pygame.display.update` / `flip` directement dans une vue, ni `refresh()` sauf pour un changement de tout l'écran.
4. **Après une navigation (`navigation_manager.goto(...)`), la vue ne redessine plus rien** : c'est la nouvelle vue qui dessine tout l'écran à sa création.
5. **Les animations passent par `update(dt_ms)`**, appelée à chaque frame par la boucle du jeu (elle ne fait rien par défaut dans `AbcView`). Elle fait avancer l'animation, puis appelle `refresh_rects` seulement avec ce qui a bougé, ou rien. Le temps vient de `dt_ms`, jamais de `pygame.time.get_ticks()` : les tests peuvent ainsi avancer le temps eux-mêmes (voir `DiceRollAnimation` et `DiceTray.update`).
6. **La logique va dans le view model** (bornes, règles, libellés), sans pygame, et elle est testée.
7. **Tout est typé** (Pylance strict) : attributs, paramètres, retours. Pas d'accès aux attributs `_privés` depuis les tests : exposer ce dont le test a besoin (attribut public ou propriété).

### Les motifs à réutiliser

```python
# Survol : seuls les boutons dont l'état change sont redessinés (souvent aucun).
if event.type == pygame.MOUSEMOTION:
    self.refresh_rects([b.rect for b in self.buttons if b.update_hover(event.pos)])

# Action : changer l'état, puis redessiner ce qui a changé, seulement si ça a changé.
def _increase(self) -> None:
    if self.view_model.change_value(1):
        self._sync_buttons()
        self.refresh_rects([self._value_area, self.minus_button.rect, self.plus_button.rect])
```

Une zone doit couvrir **tout** ce qui peut changer : un texte dont la longueur varie, des décorations autour d'un bouton (les épées et le sang de `HomeView`), un bouton dont l'état `enabled` dépend de la valeur. En cas d'oubli, le test de redraw échoue en indiquant l'événement fautif.

## Le debugger de redraw

`services/RedrawDebugger.py` intercepte `pygame.display.update` / `flip` :

- **F3** dans l'app l'active ou le désactive, et `OCD_DEBUG_REDRAW=1` l'active dès le lancement ;
- chaque zone envoyée à l'écran clignote : **vert** pour moins de 25 % de l'écran, **orange** jusqu'à 90 %, **rouge** pour l'écran entier ;
- la console affiche une ligne par événement : type, nombre d'appels, rects, pourcentage de l'écran.

## Pourquoi `draw()` redessine tout en mémoire

`refresh_rects` appelle `draw()` en entier, puis n'envoie à la fenêtre que les zones modifiées. L'envoi à la fenêtre est ce qui coûte, alors que le dessin en mémoire d'un menu prend moins de 0,5 ms. Dessiner seulement à l'intérieur des zones avec `set_clip` ne marche pas avec pygame 2.6 : les contours (`draw.rect` avec une épaisseur) et les lignes ne donnent alors pas les mêmes pixels, ce qui laisse des traits parasites aux bords des zones.
