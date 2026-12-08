"""
Entraînement distribué en mode duo (deux bots, cartes twoPlayer, vecteur duo) :

    python test_ia/distributed_trainer_duo.py PlayerBase --depart simulations/simulation_013/checkpoints_population/population_gen_100.json
        Medium, depuis les 20 meilleurs génomes d'une sim solo de la classe (toute version du vecteur), en couples.
        --depart accepte aussi une sim duo : un checkpoint de population, ou son best_genome.json.
    python test_ia/distributed_trainer_duo.py PlayerBase
        Easy, depuis des poids aléatoires (ce qui y est appris ne sert presque pas en Medium).
    python test_ia/distributed_trainer_duo.py PlayerBase --carte Medium
        La carte imposée (Easy, Medium ou Hard), ici depuis des poids aléatoires.

Le mode est choisi avant d'importer le reste : le convertor lit OCD_MODE à l'import pour fixer la
taille du vecteur, et les workers SSH le reçoivent dans leur commande.
"""

import os
import sys

os.environ["OCD_MODE"] = "duo"
if "--depart" in sys.argv:
    position = sys.argv.index("--depart")
    os.environ["OCD_DEPART_DUO"] = sys.argv[position + 1]
    del sys.argv[position : position + 2]
if "--carte" in sys.argv:
    position = sys.argv.index("--carte")
    os.environ["OCD_CARTE_DUO"] = sys.argv[position + 1]
    del sys.argv[position : position + 2]

from distributed_trainer import main  # noqa: E402  (après le choix du mode)

if __name__ == "__main__":
    main()
