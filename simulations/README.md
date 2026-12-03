# Simulations de l'IA génétique

Chaque dossier `simulation_XXX` est un entraînement : `best_genome.json` (génome record), `training_history.json` (une ligne par génération), `checkpoints_population/` (population tous les 25 générations), et parfois `evolution_strategie/` (rapport de `test_ia/analyse/evolution_strategie.py`).

Les décisions de conception et leurs raisons sont dans [`test_ia/docs/decisions_ia.md`](../test_ia/docs/decisions_ia.md).

## Rejouer une simulation

Le vecteur de features a changé souvent : **seules les sims au vecteur actuel se rejouent avec le code actuel**. `party_simulator.py` et `evolution_strategie.py` refusent un génome dont les features diffèrent du code. Une ancienne sim se rejoue avec le code de son commit :

```
git worktree add ../ocd-<commit> <commit>
```

Le commit indiqué est celui dont le code a lancé l'entraînement : exact quand l'heure de lancement est connue (sims 019 et suivantes), approché sinon (≈ : commit qui a ajouté la sim).

## Nos simulations

| Sim | Classe | Poids (dés + action + récompense) | Ce qui change | Commit | Medium, 200 parties | Rôle |
| :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| 001, 002 | PlayerBase | 58 (17 + 41) | architecture duale : dés et actions | ≈ 3ab457d | – | historique |
| 004 à 006 | PlayerBase | 61 (17 + 44) | vecteur d'action enrichi | ≈ 3ab457d | – | historique |
| 007, 009, 010 | PlayerBase | 43 (6 + 19 + 18) | vecteur des récompenses, features de placement | ≈ 2290d03 | – | preuve ([record sur validation](../test_ia/docs/rapport_record_validation.md), 007) |
| **013** | PlayerBase | 46 (6 + 22 + 18) | menace relative | ≈ 3802e68 | **41 %** | **référence sans skill** (bot du jeu, classes sans génome) |
| 014 | PlayerBase | 43 (0 + 25 + 18) | prochain tour, dés choisis par simulation | ≈ 3802e68 | – | preuve |
| 019 | Barbarian | 44 (0 + 26 + 18) | skill de la classe | a5475c8 | 54 % | preuve (build tout défense, timeouts) |
| **020** | Barbarian | 45 (0 + 26 + 19) | durée pour tuer le monstre le plus défensif | 75eb821 | **72 %** | **référence Barbarian** (bot du jeu) |
| 021 | Barbarian | 45 (0 + 26 + 19) | durée moyenne pour vider les étages restants | 6ada5cc | 38 % | preuve (arrêtée à la gén. 45) |
| **022** | Witch | 45 | idem 021, sans réinjection | 6ada5cc | **70 %** | **référence Witch** (bot du jeu) |
| 023 | Barbarian | 45 | + réinjection du génome record | 57c2221 | 48,5 % | preuve (réinjection) |
| 024 | PlayerBase | 45 | idem 023 | 57c2221 | 41 % | preuve |
| 025 | Ranger | 45 | idem 023 | 57c2221 | 43,5 % | preuve |
| 026 | PlayerBase | 46 (0 + 26 + 20) | + dégâts moyens par tour des étages restants | 69b2375 | 38,5 % | preuve (sans gain) |
| 027 | Ranger | 46 | idem 026 | 69b2375 | 40,5 % | preuve (skill utilisé dans 3 % des étages) |
| **028** | Ranger | 47 (0 + 26 + 21) | + chance de dépasser la portée du monstre avec le skill | 92b5d6c | **46,5 %** | **référence Ranger** (bot du jeu ; skill dans 5 % des étages, avec des dés de 4 à 6) |

Les numéros 003, 008, 011, 012 et 015 à 018 ne sont pas gardés. `duel_005_006.csv` et `seeds_duel_005_006.json` : duel des sims 005 et 006 sur les mêmes seeds.

## Simulations d'Eliot (`eliot/`)

Entraînements de la branche `feat/ia/testGenetique`, avec leur propre numérotation (sans lien avec nos sims de même numéro). Les fitness ne sont pas comparables aux nôtres : le barème a changé depuis.

| Sim | Poids (dés + action + récompense) | Commit |
| :---: | :--- | :---: |
| 001, 002 | 49 (13 + 36) | 513faf3 |
| 003 | 43 (6 + 30 + 7) | de59051 |
| 004, 005 | 32 (6 + 17 + 9) | de59051 |
| 006, 007 | 39 (6 + 19 + 14) | 7c1cf14 |
| 009 | 39 (6 + 19 + 14) | 784d947 |

Ses rapports sont dans [`eliot/rapports/`](eliot/rapports/) : passage à l'architecture duale, architecture compacte à 48 poids et convergence, analyses de population.
