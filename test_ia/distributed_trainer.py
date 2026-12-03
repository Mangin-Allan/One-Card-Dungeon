import contextlib
import json
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
from convertor import (
    DICE_VEC_SIZE,
    FEATURES_DUO,
    FEATURES_GENOME,
    GENOME_SIZE,
    REWARD_VEC_SIZE,
    SCHEMA_METADATA,
    split_genome,
)
from genetic_trainer import (
    GENS_AVANT_STAGNATION,
    NB_GENERATIONS,
    NB_PARTIES_EVAL,
    NB_SEEDS_RENOUVELEES,
    POPULATION_SIZE,
    affiner_finalistes,
    choisir_classe_lancement,
    classe_entrainement,
    creer_population_initiale,
    ecrire_meilleur_genome,
    evaluer_population,
    nouvelle_population,
    sigma_mutation,
    texte_cartes,
    valider_par_carte,
)

# PC des salles qui répondent en SSH : salle A10 (28 cœurs chacun) et salle C21 (16 cœurs chacun,
# tous listés). Une machine éteinte est ignorée au démarrage ; les workers tournent en priorité
# basse (nice) pour ne pas gêner les étudiants connectés.
HOSTS = [f"iutclinfa{n}l" for n in (
    1001, 1002, 1003, 1005, 1006, 1007, 1009, 1010, 1011, 1012, 1013, 1015, 1016, 1017, 1018,
)] + [f"iutclinfc21{n:02d}l" for n in range(1, 19)]
# Paquets de génomes par machine : petits, pour que les machines rapides en prennent plus.
PAQUETS_PAR_MACHINE = 3
SSH_KEY = os.path.expanduser("~/.ssh/session")
PROJECT_DIR = os.getcwd()
# python3.11 et non python : sur certains PC, "python" pointe vers le Python 3.13 du système,
# qui ne voit pas les bibliothèques du .venv (créé en 3.11).
PYTHON_BIN = os.path.join(PROJECT_DIR, ".venv/bin/python3.11")
# La salle C21 n'a que Python 3.13, sans ensurepip : son environnement est dans le scratch (hors
# quota du home), avec numpy et pydantic pour 3.13 et ocd_lib/src ajouté par un fichier .pth.
PYTHON_BIN_C21 = "/home/scratch/doledemaze/venv-ocd-c21/bin/python3.13"


def python_pour(host: str) -> str:
    return PYTHON_BIN_C21 if host.startswith("iutclinfc21") else PYTHON_BIN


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
        w_dices, w_action, w_reward = split_genome(genome)
        individus.append({
            "rank": rang,
            "fitness": float(score),
            "weights_dices": w_dices.tolist(),
            "weights_action": w_action.tolist(),
            "weights_reward": w_reward.tolist(),
            "weights": genome.tolist(),
        })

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

        probe = subprocess.run(
            base_ssh + ["-o", "BatchMode=yes", host, "echo OK"],
            check=False,
            text=True,
            capture_output=True,
            timeout=6,
        )

        env = os.environ.copy()
        if probe.returncode == 0:
            ssh_cmd = base_ssh + ["-o", "BatchMode=yes", host, cmd_distante]
        elif "Permission denied" in probe.stderr and env.get("MDP") and shutil.which("sshpass"):
            env["SSHPASS"] = env["MDP"]
            ssh_cmd = ["sshpass", "-e"] + base_ssh + [host, cmd_distante]
        else:
            print(f"[{host}] Indisponible ({probe.stderr.strip() or 'timeout'}) -> ignoré")
            return None

        return subprocess.Popen(
            ssh_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )

    def _connect_all(self, hosts: list[str]) -> None:
        with ThreadPoolExecutor(max_workers=max(1, len(hosts))) as pool:
            results = list(pool.map(self._start_worker, hosts))
        for host, proc in zip(hosts, results):
            if proc is not None:
                self.workers[host] = proc
        print(f"Workers SSH actifs ({len(self.workers)}) : {', '.join(self.workers.keys()) or 'aucun (mode local)'}")

    def evaluate(
        self, population: list[np.ndarray], seeds: list[int], cartes: dict[str, float] | None = None
    ) -> list[float]:
        active_hosts = list(self.workers.keys())
        if not active_hosts:
            return evaluer_population(self.local_pool, population, seeds, cartes)

        # File d'attente : chaque machine prend un paquet, puis le suivant dès qu'elle a fini.
        # Les machines chargées (autres utilisateurs) en font moins, sans faire attendre les autres.
        taille = max(1, len(population) // (len(active_hosts) * PAQUETS_PAR_MACHINE))
        file_paquets: queue.Queue[list[int]] = queue.Queue()
        for debut in range(0, len(population), taille):
            file_paquets.put(list(range(debut, min(debut + taille, len(population)))))
        fitnesses = [0.0] * len(population)

        def interroger(host: str, indices: list[int]) -> list[float]:
            proc = self.workers.get(host)
            assert proc is not None and proc.stdin is not None and proc.stdout is not None
            msg = json.dumps({"genomes": [population[i].tolist() for i in indices], "seeds": seeds, "cartes": cartes}) + "\n"
            proc.stdin.write(msg)
            proc.stdin.flush()
            resp = proc.stdout.readline()
            if not resp:
                raise RuntimeError("EOF reçu du worker")
            return json.loads(resp)

        def travailler(host: str) -> None:
            while True:
                try:
                    indices = file_paquets.get_nowait()
                except queue.Empty:
                    return
                try:
                    scores = interroger(host, indices)
                except (OSError, RuntimeError, ValueError) as exc:
                    print(f"[{host}] Déconnecté ({exc}) -> son paquet est rendu aux autres")
                    file_paquets.put(indices)
                    proc = self.workers.pop(host, None)
                    if proc is not None:
                        proc.kill()
                    return
                for i, score in zip(indices, scores):
                    fitnesses[i] = score

        with ThreadPoolExecutor(max_workers=len(active_hosts)) as pool:
            list(pool.map(travailler, active_hosts))

        # Paquets restants (toutes les machines sont tombées) : joués ici
        while not file_paquets.empty():
            indices = file_paquets.get_nowait()
            scores = evaluer_population(self.local_pool, [population[i] for i in indices], seeds, cartes)
            for i, score in zip(indices, scores):
                fitnesses[i] = score
        return fitnesses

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
    population = creer_population_initiale(POPULATION_SIZE, GENOME_SIZE)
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
            fitnesses = affiner_finalistes(cluster.evaluate, population, fitnesses, rng_seeds)

            classement = sorted(
                zip(fitnesses, population),
                key=lambda pair: pair[0],
                reverse=True,
            )
            best_score_gen, best_w_gen = classement[0]
            mean_score_gen = float(np.mean(fitnesses))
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