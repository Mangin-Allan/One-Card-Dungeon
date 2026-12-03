"""
Entraînement distribué en mode duo (deux bots, cartes twoPlayer, vecteur duo) :

    python test_ia/distributed_trainer_duo.py Barbarian

Le mode est choisi avant d'importer le reste : le convertor lit OCD_MODE à l'import pour fixer la
taille du vecteur, et les workers SSH le reçoivent dans leur commande.
"""

import os

os.environ["OCD_MODE"] = "duo"

from distributed_trainer import main  # noqa: E402  (après le choix du mode)

if __name__ == "__main__":
    main()
