import json
import os
import sys
import threading
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from genetic_trainer import evaluer_paires

# Cœurs laissés libres sur chaque machine pour les étudiants qui y travaillent (le worker tourne déjà
# en priorité basse, nice 19).
COEURS_LIBRES = 4


def main() -> None:
    """
    Joue les lots de paires (génome, seed) envoyés par distributed_trainer, une demande par ligne.
    Au démarrage, annonce le nombre de cœurs utilisés : le maître règle la taille des lots dessus.
    Plusieurs lots peuvent être en cours à la fois : chacun est joué dans son thread, ses parties
    passent dans le même pool de processus, et sa réponse porte son numéro (dans l'ordre où ils finissent).
    Les cœurs libérés par un lot presque fini prennent ainsi les parties du suivant.
    """
    coeurs = max(1, (os.cpu_count() or 1) - COEURS_LIBRES)
    ecriture = threading.Lock()

    def jouer_lot(executor: ProcessPoolExecutor, payload: dict) -> None:
        genomes = [np.array(w, dtype=np.float32) for w in payload["genomes"]]
        paires = [(int(i), int(seed)) for i, seed in payload["paires"]]
        # cartes : None pour les cartes d'entraînement, sinon {carte: poids} (validation par carte)
        try:
            scores = evaluer_paires(executor, genomes, paires, payload.get("cartes"))
        except Exception as exc:
            # Le maître écarte la machine et rend ses lots aux autres, sans attendre la limite de temps
            repondre({"id": payload["id"], "erreur": repr(exc)})
            raise
        repondre({"id": payload["id"], "scores": scores})

    def repondre(reponse: dict) -> None:
        with ecriture:
            sys.stdout.write(json.dumps(reponse) + "\n")
            sys.stdout.flush()

    # Un seul ProcessPoolExecutor réutilisé pour toutes les générations
    with ProcessPoolExecutor(max_workers=coeurs) as executor:
        sys.stdout.write(json.dumps({"coeurs": coeurs}) + "\n")
        sys.stdout.flush()
        # Les demandes sont lues sur une copie de l'entrée : le pool crée ses processus (fork) pendant
        # que cette lecture attend, et chaque processus créé ferme sys.stdin. Fermer sys.stdin alors que
        # sa lecture est en cours (verrou pris au moment du fork) bloquerait le processus pour toujours.
        entree = os.fdopen(os.dup(sys.stdin.fileno()), encoding="utf-8")
        for line in entree:
            line = line.strip()
            if not line:
                continue
            if line == "EXIT":
                break
            threading.Thread(target=jouer_lot, args=(executor, json.loads(line)), daemon=True).start()


if __name__ == "__main__":
    main()
