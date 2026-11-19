# One card dungeun


## Conventions

variable : snake_case 
fonction : snake_case
classe : PascalCase
dossier : camelCase

## Vues

Debug du redraw : **F3** dans l'app (ou `OCD_DEBUG_REDRAW=1`) fait clignoter chaque zone redessinée (vert = petite zone, rouge = écran entier).

## pygame-ce

Le projet utilise [pygame-ce](https://pyga.me), le fork maintenu de pygame (même `import pygame`). Il ne peut pas cohabiter avec `pygame` dans le même venv : après avoir récupéré ce changement, recréer le venv avec `make clean && make`.

## Tests fonctionnels

`ocd_app/tests/functional/` joue des parcours complets comme un joueur (vraies vues, vraie navigation, sans fenêtre) avec `AppDriver` : `click(position)`, `press(K_ESCAPE)`, `wait(ms)`... Chaque étape vérifie aussi que la vue pousse bien tous les pixels qu'elle change (voir `RedrawCheck`).
## API REST

La documentation du filtrage, de `getAll`, de la pagination et des repositories
SQL est disponible dans [ocd_api_rest/README.md](ocd_api_rest/README.md).
