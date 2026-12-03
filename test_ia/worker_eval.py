import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from genetic_trainer import evaluer_paires

# Cœurs laissés libres sur chaque machine pour les étudiants qui y travaillent (le worker tourne déjà
# en priorité basse, nice 19).
COEURS_LIBRES = 4


def main() -> None:
    """
    Joue les paires (génome, seed) envoyées par distributed_trainer, une demande par ligne.
    Au démarrage, annonce le nombre de cœurs utilisés : le maître règle la taille des lots dessus.
    """
    coeurs = max(1, (os.cpu_count() or 1) - COEURS_LIBRES)
    # Un seul ProcessPoolExecutor réutilisé pour toutes les générations
    with ProcessPoolExecutor(max_workers=coeurs) as executor:
        sys.stdout.write(json.dumps({"coeurs": coeurs}) + "\n")
        sys.stdout.flush()
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            if line == "EXIT":
                break

            payload = json.loads(line)
            genomes = [np.array(w, dtype=np.float32) for w in payload["genomes"]]
            paires = [(int(i), int(seed)) for i, seed in payload["paires"]]

            # cartes : None pour les cartes d'entraînement, sinon {carte: poids} (validation par carte)
            scores = evaluer_paires(executor, genomes, paires, payload.get("cartes"))
            sys.stdout.write(json.dumps(scores) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
