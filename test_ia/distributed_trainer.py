import contextlib
import itertools
import json
import os
import random
import re
import select
import shutil
import statistics
import subprocess
import sys
import threading
import time
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
from convertor import (
    DICE_VEC_SIZE,
    FEATURES_DUO,
    FEATURES_GENOME,
    REWARD_VEC_SIZE,
    SCHEMA_METADATA,
)
from genetic_trainer import (
    CARTES_ENTRAINEMENT,
    GENS_AVANT_STAGNATION,
    NB_GENERATIONS,
    NB_PARTIES_EVAL,
    NB_SEEDS_RENOUVELEES,
    affiner_finalistes,
    choisir_classe_lancement,
    choisir_finalistes,
    classe_entrainement,
    ecrire_meilleur_genome,
    evaluer_paires,
    evaluer_population,
    nouvelle_population,
    parties_par_seed,
    poids_individu,
    population_de_depart,
    sigma_mutation,
    texte_cartes,
    valider_genomes,
    valider_par_carte,
)

# PC des salles qui répondent en SSH : salle A10 (28 cœurs chacun) et salle C21 (16 cœurs chacun,
# Python 3.13 du scratch, voir PYTHON_BIN_C21). Les seeds étant réparties entre les machines, les plus
# lentes ne retiennent plus la fin d'une génération. Une machine éteinte est ignorée au démarrage.
# Pour ne pas gêner les étudiants connectés : priorité basse (nice) et cœurs laissés libres (worker_eval).
HOSTS = [f"iutclinfa{n}l" for n in (
    1001, 1002, 1003, 1005, 1006, 1007, 1009, 1010, 1011, 1012, 1013, 1015, 1016, 1017, 1018,
)] + [f"iutclinfc21{n:02d}l" for n in range(1, 19)]
# Temps laissé à un worker pour démarrer et annoncer ses cœurs (import d'ocd_lib, pool de processus).
DEMARRAGE_WORKER_SEC = 90
# Un lot plus long que LOT_FACTEUR_MAX fois la durée médiane d'un lot (et au moins LOT_MIN_SEC) est
# abandonné : la machine est figée ou prise par un étudiant, son lot est rejoué par une autre.
LOT_FACTEUR_MAX = 5
LOT_MIN_SEC = 120
# Lots en cours à la fois sur une machine : pendant que la partie la plus longue d'un lot finit, les
# cœurs libérés jouent déjà le lot suivant, au lieu d'attendre sans rien faire.
LOTS_EN_VOL = 2
SSH_KEY = os.path.expanduser("~/.ssh/session")
PROJECT_DIR = os.getcwd()
# python3.11 et non python : sur certains PC, "python" pointe vers le Python 3.13 du système,
# qui ne voit pas les bibliothèques du .venv (créé en 3.11).
PYTHON_BIN = os.path.join(PROJECT_DIR, ".venv/bin/python3.11")
# La salle C21 n'a que Python 3.13, sans ensurepip : son environnement est dans le scratch (hors
# quota du home), avec numpy et pydantic pour 3.13 et ocd_lib/src ajouté par un fichier .pth.
PYTHON_BIN_C21 = "/home/scratch/doledemaze/venv-ocd-c21/bin/python3.13"


def python_pour(host: str) -> str:
    """
    La commande shell qui choisit le Python du worker sur la machine : celui du .venv s'il voit numpy,
    sinon celui du scratch (Python 3.13). Certains PC de la A10 (1001) ont aussi le Python 3.13 du
    système derrière le .venv, sans ses bibliothèques.
    """
    if host.startswith("iutclinfc21"):
        return PYTHON_BIN_C21
    return f"$({PYTHON_BIN} -c 'import numpy' 2>/dev/null && echo {PYTHON_BIN} || echo {PYTHON_BIN_C21})"


def charger_dotenv(chemin_env: str = ".env") -> None:
    env_path = Path(chemin_env)
    if not env_path.is_file():
        return
    for ligne in env_path.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip().strip('"').strip("'"))

def sauvegarder_population(
    gen: int,
    classement: list[tuple[float, np.ndarray]],
    historique: list[dict],
    dossier_sortie: Path,
) -> None:
    """Sauvegarde tous les individus de la génération `gen` triés du meilleur au moins bon."""
    dossier_sortie.mkdir(parents=True, exist_ok=True)

    individus = []
    for rang, (score, genome) in enumerate(classement, start=1):
        individus.append({"rank": rang, "fitness": float(score), **poids_individu(genome)})

    payload = {
        "generation": gen,
        "classe": classe_entrainement(),
        "mode": "duo" if FEATURES_DUO else "solo",
        "features": FEATURES_GENOME,
        "population_size": len(individus),
        "dice_vec_size": DICE_VEC_SIZE,
        "reward_vec_size": REWARD_VEC_SIZE,
        "best_fitness": float(classement[0][0]),
        "mean_fitness": float(np.mean([score for score, _ in classement])),
        "history": historique,
        "schema": SCHEMA_METADATA,
        "individuals": individus,
    }

    fichier = dossier_sortie / f"population_gen_{gen:03d}.json"
    fichier.write_text(json.dumps(payload, indent=2), encoding="utf-8")

class RemoteWorkerPool:
    """Maintient une session SSH + worker_eval.py ouverte par machine durant tout l'entraînement."""

    def __init__(self, hosts: list[str]) -> None:
        self.workers: dict[str, subprocess.Popen] = {}
        # Cœurs annoncés par chaque worker : la taille de ses lots
        self.coeurs: dict[str, int] = {}
        # Durées des derniers lots réussis, pour la limite de temps d'un lot
        self.durees_lots: list[float] = []
        # Lots envoyés à chaque machine et pas encore revenus, par numéro (leurs réponses arrivent
        # dans l'ordre où ils finissent) ; un verrou par machine pour écrire une demande à la fois.
        self.attentes: dict[str, dict[int, Future]] = {}
        self.envois: dict[str, threading.Lock] = {}
        self.numeros = itertools.count()
        # Machines dont le flux est fermé : un lot qui leur serait envoyé n'aurait jamais de réponse
        self.fermes: set[str] = set()
        self.verrou = threading.Lock()
        self.local_pool = ProcessPoolExecutor()
        self._connect_all(hosts)

    def _start_worker(self, host: str) -> subprocess.Popen | None:
        cmd_distante = (
            f"cd {PROJECT_DIR} && OCD_CLASSE={classe_entrainement()} OCD_MODE={'duo' if FEATURES_DUO else 'solo'} "
            f"nice -n 19 {python_pour(host)} -u test_ia/worker_eval.py"
        )
        base_ssh = [
            "ssh",
            "-i", SSH_KEY,
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ConnectTimeout=4",
            "-o", "ServerAliveInterval=15",
        ]

        try:
            probe = subprocess.run(
                base_ssh + ["-o", "BatchMode=yes", host, "echo OK"],
                check=False,
                text=True,
                capture_output=True,
                timeout=6,
            )
        except subprocess.TimeoutExpired:
            # Connexion acceptée puis plus de réponse (machine figée) : ignorée comme une machine éteinte
            print(f"[{host}] Indisponible (pas de réponse en 6 s) -> ignoré")
            return None

        env = os.environ.copy()
        if probe.returncode == 0:
            ssh_cmd = base_ssh + ["-o", "BatchMode=yes", host, cmd_distante]
        elif "Permission denied" in probe.stderr and env.get("MDP") and shutil.which("sshpass"):
            env["SSHPASS"] = env["MDP"]
            ssh_cmd = ["sshpass", "-e"] + base_ssh + [host, cmd_distante]
        else:
            print(f"[{host}] Indisponible ({probe.stderr.strip() or 'timeout'}) -> ignoré")
            return None

        proc = subprocess.Popen(
            ssh_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )
        # Le worker annonce ses cœurs une fois prêt : un worker qui plante au démarrage (Python sans
        # numpy...) est écarté ici, au lieu de perdre un lot plus tard.
        assert proc.stdout is not None
        pret, _, _ = select.select([proc.stdout], [], [], DEMARRAGE_WORKER_SEC)
        ligne = proc.stdout.readline() if pret else ""
        try:
            self.coeurs[host] = int(json.loads(ligne)["coeurs"])
        except (ValueError, KeyError, TypeError):
            proc.kill()
            erreur = proc.stderr.read().strip().splitlines()[-1:] if proc.stderr is not None else []
            print(f"[{host}] Worker non démarré ({erreur[0] if erreur else 'pas de réponse'}) -> ignoré")
            return None
        return proc

    def _connect_all(self, hosts: list[str]) -> None:
        with ThreadPoolExecutor(max_workers=max(1, len(hosts))) as pool:
            results = list(pool.map(self._start_worker, hosts))
        for host, proc in zip(hosts, results):
            if proc is not None:
                self.workers[host] = proc
                self.attentes[host] = {}
                self.envois[host] = threading.Lock()
                threading.Thread(target=self._lire_reponses, args=(host, proc), daemon=True).start()
        print(
            f"Workers SSH actifs ({len(self.workers)}, {sum(self.coeurs[h] for h in self.workers)} cœurs) : "
            f"{', '.join(f'{h} ({self.coeurs[h]})' for h in self.workers) or 'aucun (mode local)'}"
        )

    def _lire_reponses(self, host: str, proc: subprocess.Popen) -> None:
        """Remet chaque réponse du worker au lot qui l'attend ; à la fin du flux, tous ses lots échouent."""
        assert proc.stdout is not None
        for ligne in proc.stdout:
            try:
                reponse = json.loads(ligne)
            except ValueError:
                continue
            with self.verrou:
                attente = self.attentes[host].pop(reponse.get("id"), None)
            if attente is None:
                continue  # lot déjà abandonné (limite de temps)
            if "erreur" in reponse:
                attente.set_exception(RuntimeError(f"erreur du worker : {reponse['erreur']}"))
            else:
                attente.set_result(reponse["scores"])
        with self.verrou:
            self.fermes.add(host)
            restantes = list(self.attentes[host].values())
            self.attentes[host].clear()
        for attente in restantes:
            attente.set_exception(RuntimeError("EOF reçu du worker"))

    def _ecarter(self, host: str) -> None:
        """Coupe le worker d'une machine : ses lots en cours échouent (fin de son flux) et sont rendus."""
        proc = self.workers.pop(host, None)
        if proc is not None:
            proc.kill()

    def evaluate(
        self, population: list[np.ndarray], seeds: list[int], cartes: dict[str, float] | None = None
    ) -> list[float]:
        active_hosts = list(self.workers.keys())
        if not active_hosts:
            return evaluer_population(self.local_pool, population, seeds, cartes)

        # File de paires (génome, seed) : chaque machine prend un lot à sa taille (une partie par cœur),
        # puis le suivant dès qu'elle a fini. Une A10 (24 cœurs) en prend deux fois plus qu'une C21 (12),
        # et les machines chargées (autres utilisateurs) en font moins sans faire attendre les autres.
        # La fitness d'un génome est la moyenne de ses paires, où qu'elles aient été jouées.
        taches_par_paire = len(CARTES_ENTRAINEMENT if cartes is None else cartes) * len(parties_par_seed())
        file_paires: list[tuple[int, int]] = [(i, j) for i in range(len(population)) for j in range(len(seeds))]
        verrou = threading.Condition()
        en_cours = 0  # lots partis sur une machine et pas encore revenus
        sommes = [0.0] * len(population)
        recents = self.durees_lots[-200:]
        limite = max(LOT_MIN_SEC, LOT_FACTEUR_MAX * statistics.median(recents)) if recents else None

        def interroger(host: str, lot: list[tuple[int, int]]) -> list[float]:
            proc = self.workers.get(host)
            if proc is None or proc.stdin is None:
                raise RuntimeError("worker déjà écarté")
            indices = sorted({i for i, _ in lot})
            locaux = {i: k for k, i in enumerate(indices)}
            numero = next(self.numeros)
            attente: Future = Future()
            with self.verrou:
                if host in self.fermes:
                    raise RuntimeError("EOF reçu du worker")
                self.attentes[host][numero] = attente
            msg = json.dumps({
                "id": numero,
                "genomes": [population[i].tolist() for i in indices],
                "paires": [[locaux[i], seeds[j]] for i, j in lot],
                # Toujours explicites : les cartes du maître (Easy ou Medium en duo) priment sur celles du worker
                "cartes": CARTES_ENTRAINEMENT if cartes is None else cartes,
            }) + "\n"
            with self.envois[host]:
                proc.stdin.write(msg)
                proc.stdin.flush()
            # Sans limite, une machine figée bloque toute la génération jusqu'à sa déconnexion (38 min vues)
            try:
                return attente.result(timeout=limite)
            except TimeoutError:
                with self.verrou:
                    self.attentes[host].pop(numero, None)
                raise TimeoutError(f"lot sans réponse après {limite:.0f}s") from None

        def travailler(host: str) -> None:
            nonlocal en_cours
            taille_lot = max(1, self.coeurs.get(host, 1) // taches_par_paire)
            while True:
                with verrou:
                    # File vide mais lots encore dehors : on attend, au cas où l'un d'eux soit rendu
                    while not file_paires and en_cours > 0:
                        verrou.wait()
                    lot = file_paires[:taille_lot]
                    del file_paires[:taille_lot]
                    if not lot:
                        return
                    en_cours += 1
                debut = time.monotonic()
                try:
                    scores = interroger(host, lot)
                except (OSError, RuntimeError, ValueError) as exc:
                    if host in self.workers:
                        print(f"[{host}] Déconnecté ({exc}) -> ses lots sont rendus aux autres")
                    self._ecarter(host)
                    with verrou:
                        file_paires.extend(lot)
                        en_cours -= 1
                        verrou.notify_all()
                    return
                with verrou:
                    self.durees_lots.append(time.monotonic() - debut)
                    for (i, _), score in zip(lot, scores):
                        sommes[i] += score
                    en_cours -= 1
                    verrou.notify_all()

        # LOTS_EN_VOL fils par machine : chacun envoie un lot et attend sa réponse
        fils = [host for host in active_hosts for _ in range(LOTS_EN_VOL)]
        with ThreadPoolExecutor(max_workers=len(fils)) as pool:
            list(pool.map(travailler, fils))

        # Paires restantes (toutes les machines sont tombées) : jouées ici
        if file_paires:
            scores = evaluer_paires(self.local_pool, population, [(i, seeds[j]) for i, j in file_paires], cartes)
            for (i, _), score in zip(file_paires, scores):
                sommes[i] += score
        return [somme / len(seeds) for somme in sommes]

    def close(self) -> None:
        for proc in self.workers.values():
            with contextlib.suppress(OSError):  # le worker est peut-être déjà tombé
                if proc.stdin:
                    proc.stdin.write("EXIT\n")
                    proc.stdin.flush()
                proc.terminate()
        self.local_pool.shutdown(wait=False)


def creer_dossier_simulation(racine: str = "simulations", prefixe: str = "simulation_") -> Path:
    """Crée le prochain dossier disponible (ex: simulations/simulation_001) sans écraser les précédents."""
    base_dir = Path(racine)
    base_dir.mkdir(parents=True, exist_ok=True)

    pattern = re.compile(rf"^{re.escape(prefixe)}(\d+)$")
    indices_existants = [
        int(match.group(1))
        for item in base_dir.iterdir()
        if item.is_dir() and (match := pattern.match(item.name))
    ]
    prochain_idx = max(indices_existants, default=0) + 1

    sim_dir = base_dir / f"{prefixe}{prochain_idx:03d}"
    sim_dir.mkdir(parents=True, exist_ok=False)
    return sim_dir

# Les simulations duo sont rangées à part, avec leur propre numérotation (simulations/duo/simulation_001...)
DOSSIER_SIMULATIONS = "simulations/duo" if FEATURES_DUO else "simulations"


def lancer_entrainement_distribue(
    racine_simulations: str = DOSSIER_SIMULATIONS,
    nom_meilleur_fichier: str = "best_genome.json",
) -> np.ndarray:
    population = population_de_depart()
    meilleur_global_w = population[0].copy()
    meilleur_global_score = -float("inf")
    gens_sans_progres = 0

    rng_seeds = random.Random(42)
    seeds_fixes = [rng_seeds.randint(0, 10_000_000) for _ in range(NB_PARTIES_EVAL)]

    historique: list[dict] = []
    cluster = RemoteWorkerPool(HOSTS)
    t_debut = time.perf_counter()

    sim_dir = creer_dossier_simulation(racine_simulations)
    checkpoints_dir = sim_dir / "checkpoints_population"
    fichier_best = sim_dir / nom_meilleur_fichier
    fichier_history = sim_dir / "training_history.json"
    print(f"Sauvegardes de cette simulation dans : {sim_dir}")

    try:
        for gen in range(1, NB_GENERATIONS + 1):
            if gen > 1:
                seeds_fixes = seeds_fixes[NB_SEEDS_RENOUVELEES:] + [
                    rng_seeds.randint(0, 10_000_000) for _ in range(NB_SEEDS_RENOUVELEES)
                ]

            t0 = time.perf_counter()
            fitnesses = cluster.evaluate(population, seeds_fixes)
            # Affinage et validation des finalistes en même temps : une seule attente de la partie la
            # plus longue au lieu de deux. Le meilleur après affinage est presque toujours un finaliste,
            # dont la validation est alors déjà faite (sinon il est validé à part).
            finalistes = choisir_finalistes(fitnesses)
            with ThreadPoolExecutor(max_workers=2) as etapes:
                affinage = etapes.submit(affiner_finalistes, cluster.evaluate, population, fitnesses, rng_seeds)
                validations = etapes.submit(valider_genomes, cluster.evaluate, [population[i] for i in finalistes])
                fitnesses = affinage.result()
                validations_finalistes = dict(zip(finalistes, validations.result()))

            classement = sorted(
                zip(fitnesses, population),
                key=lambda pair: pair[0],
                reverse=True,
            )
            best_score_gen, best_w_gen = classement[0]
            mean_score_gen = float(np.mean(fitnesses))
            # Même génome que classement[0] : le tri garde l'ordre d'origine entre égaux, comme max
            meilleur = max(range(len(population)), key=lambda i: fitnesses[i])
            if meilleur in validations_finalistes:
                score_validation, validation_cartes = validations_finalistes[meilleur]
            else:
                score_validation, validation_cartes = valider_par_carte(cluster.evaluate, best_w_gen)

            if score_validation > meilleur_global_score:
                meilleur_global_score = score_validation
                meilleur_global_w = best_w_gen.copy()
                gens_sans_progres = 0
                ecrire_meilleur_genome(fichier_best, gen, score_validation, meilleur_global_w)
            else:
                gens_sans_progres += 1

            dt = time.perf_counter() - t0
            elapsed = time.perf_counter() - t_debut

            sigma_courant = sigma_mutation(gens_sans_progres)

            historique.append({
                "generation": gen,
                "duration_sec": round(dt, 2),
                "elapsed_sec": round(elapsed, 2),
                "max_fitness": round(float(best_score_gen), 4),
                "mean_fitness": round(float(mean_score_gen), 4),
                "validation_fitness": round(float(score_validation), 4),
                "validation_par_carte": {c: round(s, 4) for c, s in validation_cartes.items()},
                "record_fitness": round(float(meilleur_global_score), 4),
                "sigma": sigma_courant,
                "active_workers": len(cluster.workers),
            })

            # Sauvegarde légère à chaque génération (évite toute perte en cas d'arrêt)
            fichier_history.write_text(
                json.dumps(historique, indent=2),
                encoding="utf-8",
            )

            print(
                f"Gen {gen:03d}/{NB_GENERATIONS} ({dt:4.1f}s | tot {elapsed/60:4.1f}m) | "
                f"Max: {best_score_gen:5.2f} | "
                f"Moy: {mean_score_gen:5.2f} | "
                f"Valid: {score_validation:5.2f} ({texte_cartes(validation_cartes)}) | "
                f"Record: {meilleur_global_score:5.2f}"
            )
            if gen % 25 == 0 or gen == NB_GENERATIONS:
                sauvegarder_population(gen, classement, historique, checkpoints_dir)

            population = nouvelle_population(
                classement, population, fitnesses, gens_sans_progres, meilleur_global_w
            )
            if gens_sans_progres >= GENS_AVANT_STAGNATION:
                gens_sans_progres = 0  # une seule génération d'exploration forte, pas jusqu'au record
    finally:
        cluster.close()

    return meilleur_global_w


def main() -> None:
    """Lance l'entraînement de la classe en argument (solo ; le duo passe par distributed_trainer_duo.py)."""
    charger_dotenv(os.path.join(PROJECT_DIR, ".env"))
    print(f"Classe entraînée : {choisir_classe_lancement(sys.argv)} ({'duo' if FEATURES_DUO else 'solo'})")
    lancer_entrainement_distribue()


if __name__ == "__main__":
    main()