import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from genetic_trainer import evaluer_population


def main() -> None:
    # Un seul ProcessPoolExecutor réutilisé pour toutes les générations
    with ProcessPoolExecutor() as executor:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            if line == "EXIT":
                break

            payload = json.loads(line)
            genomes = [np.array(w, dtype=np.float32) for w in payload["genomes"]]
            seeds = payload["seeds"]

            # cartes : None pour les cartes d'entraînement, sinon {carte: poids} (validation par carte)
            fitnesses = evaluer_population(executor, genomes, seeds, payload.get("cartes"))
            sys.stdout.write(json.dumps(fitnesses) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
