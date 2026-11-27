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

            # Une tâche par partie (génome, seed) : tous les cœurs de la machine travaillent
            fitnesses = evaluer_population(executor, genomes, seeds)
            sys.stdout.write(json.dumps(fitnesses) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()