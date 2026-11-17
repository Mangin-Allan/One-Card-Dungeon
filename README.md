# One card dungeun


## Conventions

variable : snake_case 
fonction : snake_case
classe : PascalCase
dossier : camelCase

## Vues

Pour créer une vue, partir du template et suivre ses règles : voir [ocd_app/templates/README.md](ocd_app/templates/README.md).

Debug du redraw : **F3** dans l'app (ou `OCD_DEBUG_REDRAW=1`) fait clignoter chaque zone redessinée (vert = petite zone, rouge = écran entier).

## pygame-ce

Le projet utilise [pygame-ce](https://pyga.me), le fork maintenu de pygame (même `import pygame`). Il ne peut pas cohabiter avec `pygame` dans le même venv : après avoir récupéré ce changement, recréer le venv avec `make clean && make`.
