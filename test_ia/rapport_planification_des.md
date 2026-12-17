# Choisir les dés en planifiant le tour

**Branche :** `feat/ia/optiGenetique` | **Fichier :** `test_ia/genetic_trainer.py` | **Réglage :** `PLANIFIER_DES = True`

## En bref

L'IA choisit maintenant l'assignation de ses dés (Move / Attack / Defense) **en jouant le tour qu'elle permettrait**, au lieu de noter cette assignation avec une formule. Pour chaque assignation possible, elle planifie son tour avec le beam search, laisse les monstres riposter, puis garde l'assignation qui donne la meilleure situation.

Sur un même entraînement court, le meilleur génome passe de **677 à 1262 points** (moyenne sur 100 parties). Ce chiffre dépasse déjà le vrai niveau du record de `simulation_002`, qui vaut **992** sur 100 parties après 100 générations. En contrepartie, une génération est environ **8 fois plus longue**.

---

## 1. Le problème : un score linéaire ne sait pas choisir les dés

Le génome note un plateau par un produit scalaire `poids · features`. Pendant la phase de dés, l'IA testait les 6 assignations et gardait celle dont le plateau obtenait le meilleur score (`choisir_meilleure_action` avec le vecteur `S_dices`).

Ce calcul a deux défauts.

**1. La moitié des features ne servent à rien.** Comparer deux assignations revient à comparer deux scores. Une feature qui a la même valeur pour les 6 assignations s'annule dans la comparaison. Or 7 features sur 17 ne dépendent pas des dés : progression, PV, nombre de monstres, distance, stats du monstre. Leurs poids n'influencent aucun choix, et ils dérivent au hasard d'une génération à l'autre.

**2. Le contexte ne peut pas changer la préférence.** Avec un score linéaire, « un gros dé en défense » rapporte toujours le même bonus, quelle que soit la situation. L'IA ne peut pas apprendre « peu de PV et un Orc à côté, donc défense ; monstre loin, donc déplacement ». Les features d'interaction du vecteur v2 (« PV bas × défense », « distance × move ») n'étaient qu'un pansement : chaque situation utile demandait une feature écrite à la main.

Le fond du problème : **on essayait de deviner avec une formule ce qu'une assignation allait permettre, alors qu'on peut simplement le simuler**.

## 2. La solution : simuler le tour de chaque assignation

Le moteur de jeu et le beam search savent déjà jouer un tour. La fonction `choisir_des_par_planification` les réutilise :

```
pour chaque assignation des dés (6 au plus, sans doublon si deux dés sont égaux) :
    copier la partie
    appliquer l'assignation, passer en StatePlayer
    planifier le tour avec le beam search (planifier_tour_complet) et le jouer
    si la salle est vidée        -> score = 1 000 000 + PV restants
    sinon, riposte des monstres  -> score = évaluation après la riposte
                                    (-1 000 000 si le joueur meurt)
garder l'assignation au meilleur score
```

Les dés sont donc jugés sur leurs **conséquences réelles** : les cases atteintes, les coups portés, les dégâts encaissés une fois que les monstres ont bougé et frappé. C'est exactement l'information qui manquait au vecteur linéaire.

Le score qui compare les fins de tour reste celui du génome (`S_action`). L'entraînement apprend donc toujours à juger une position, mais il n'a plus à deviner l'effet des dés.

## 3. Les résultats

Comparaison faite sur une machine (28 cœurs), avec les deux modes dans les mêmes conditions :
- population de 40, 12 générations, 15 parties par individu ;
- même graine de départ ;
- le génome record de chaque mode est rejoué sur les **mêmes 100 parties**.

| Mode | Durée de l'entraînement | Record annoncé | Vrai niveau du record (100 parties) |
| :--- | :---: | :---: | :---: |
| Dés au vecteur linéaire | 1,1 min | 809 | 677 |
| **Dés planifiés** | 12,2 min | 1553 | **1262** |

- **Presque deux fois meilleur** après seulement 12 petites générations.
- **Meilleur que l'ancien record**, qui ne vaut que 992 ± 103 sur 100 parties (annoncé 1458 à cause du bruit, voir § 5), alors qu'il a profité de 100 générations de 90 individus.

Le record annoncé pendant l'entraînement est toujours plus haut que le vrai niveau, parce que c'est le meilleur de plusieurs scores bruités. C'est pour ça que la comparaison se fait sur 100 parties communes.

## 4. Le coût

| Mesure (1 génération, 90 individus x 15 parties, sur 1 machine) | Dés linéaires | Dés planifiés |
| :--- | :---: | :---: |
| Évaluation de la population | 5,6 s | 42,1 s |
| Réévaluation des 5 finalistes (60 parties) | 1,4 s | 9,1 s |

La phase de dés lance jusqu'à 6 plans de tour, chacun avec sa riposte, au lieu de 6 calculs de vecteur. Ce coût est rendu supportable par les caches de `acceleration.py` (Dijkstra et lignes de vue, environ ×4) et par la répartition sur les machines SSH : 5 machines de 28 cœurs, soit environ 140 cœurs de plus.

## 5. Les autres changements de la même série

La planification des dés est le changement qui rapporte le plus, mais elle s'appuie sur d'autres corrections :

| Changement | Pourquoi |
| :--- | :--- |
| Caches Dijkstra et ligne de vue (`acceleration.py`) | Les cartes 5x5 ne changent pas, donc les mêmes chemins étaient recalculés des milliers de fois. Environ ×4, sans changer aucun score. |
| Une tâche par partie (génome, seed) | Avec une tâche par génome, chaque machine ne recevait que 15 tâches pour 28 cœurs. |
| Dégâts subis mesurés au bon endroit | Ils valaient toujours 0, car les monstres frappent en *entrant* dans `StateMonster`. La pénalité de -3 par PV perdu ne s'appliquait jamais. |
| Réévaluation des 5 finalistes sur 60 parties | Sur 15 parties, le bruit des dés (écart-type d'environ 100) dépasse l'écart entre les bons individus. Le record de `simulation_002` était surtout de la chance. |
| Progrès compté contre le record | L'ancienne règle remettait le compteur de stagnation à zéro presque à chaque génération, donc l'exploration renforcée (sigma 0.30) ne se déclenchait jamais. |
| Normalisation des poids au lieu du clip à [-1, 1] | Le choix ne dépend que des proportions entre les poids. Le clip bloquait 15 % des poids sur les bornes. |
| Features de fin de niveau (dégâts par tour, tours pour vider la salle, part de la salle encaissable) | Elles rendent défense, attaque et soin comparables face au prochain étage, alors que l'IA prenait toujours attaque ou soin. |

## 6. Limites et suite

- **Une seule comparaison :** les deux modes n'ont été comparés que sur un tirage de 12 générations, avant la normalisation des poids. L'écart est assez grand pour être fiable, mais il faut le confirmer sur un entraînement complet.
- **Le vecteur des dés est encore dans le génome :** avec `PLANIFIER_DES = True`, ses 17 premiers poids ne servent plus à rien. Ils dérivent au hasard, donc il ne faut pas les interpréter dans les rapports de population. On peut les retirer du génome si le mode planifié est gardé.
- **La riposte est jouée une seule fois :** les monstres sont déterministes, mais les dés du tour suivant ne sont pas pris en compte.
- **Le mur reste l'étage 7 (deux Orcs),** où s'arrêtaient 43 % des parties avant ces changements. Il faudra vérifier si le nouveau mode le passe.

**Revenir à l'ancien mode :** mettre `PLANIFIER_DES = False` en haut de `test_ia/genetic_trainer.py`.
