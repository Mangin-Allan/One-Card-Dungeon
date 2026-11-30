# Juger le record sur des parties fixes

**Branche :** `feat/ia/optiGenetique` | **Fichiers :** `test_ia/genetic_trainer.py`, `test_ia/distributed_trainer.py` | **Réglages :** `NB_PARTIES_VALIDATION = 60`, `GENS_AVANT_STAGNATION = 8`

## En bref

Dans `simulation_007`, la fitness moyenne de la population s'effondre à partir de la génération 47 (**3 111 → 1 117** en 6 générations). L'IA n'avait pas régressé. C'est le mode anti-stagnation qui s'est déclenché à tort, puis qui est resté actif. Il s'est déclenché parce que le record avait été fixé par un tirage de dés chanceux.

Deux changements :

1. **Le record est jugé sur 60 parties de validation**, toujours les mêmes, au lieu du « Max » bruité de la génération.
2. **Le mode stagnation ne dure qu'une génération**, au lieu de rester actif jusqu'au prochain record.

---

## 1. Le problème : un record bruité déclenche une fausse stagnation

### Une partie est très bruitée

Une victoire vaut environ 9 700 points, et une défaite vers l'étage 5 à 7 entre 2 000 et 4 000. Le score d'une partie a donc deux bosses, et son écart-type est énorme : **4 299 ± 3 398** pour le meilleur génome de la gén. 25 (30 parties rejouées).

Sur 60 parties (finalistes), la moyenne garde une erreur d'environ **± 440**. En plus, les seeds changent à chaque génération (8 seeds renouvelées, et de nouvelles seeds pour les finalistes). Deux générations ne sont donc jamais comparées sur les mêmes parties.

### Le record retenait le meilleur tirage

L'ancien record était le maximum, sur toutes les générations, du meilleur des 5 finalistes. Garder le maximum de valeurs bruitées revient à garder le tirage le plus chanceux. Une fois un tirage chanceux atteint, plus rien ne le bat, même si la population continue de progresser.

C'est ce qui s'est passé dans `simulation_007` :

| Génération | Max | Moyenne | Record | Ce qui se passe |
| :---: | :---: | :---: | :---: | :--- |
| 39 | 6 865 | 3 768 | 6 865 | record chanceux |
| 40 à 46 | 5 312 à 6 393 | 2 722 à 3 613 | 6 865 | rien ne bat le record : le compteur de stagnation monte |
| 47 | 6 071 | 2 946 | 6 865 | 8 générations sans record : mode stagnation |
| 48 à 52 | 5 546 à 6 382 | 2 043 → 1 117 | 6 865 | le mode reste actif, la population se dégrade |

### Le mode stagnation restait actif

Quand `gens_sans_progres >= 8`, la génération suivante est fabriquée avec :

- un sigma de mutation doublé (0.14 → 0.28) ;
- un quart de la population (22 génomes) remplacé par des génomes aléatoires.

Ce mode sert à sortir d'un vrai plateau. Mais le compteur ne repartait à 0 qu'avec un nouveau record. Avec un record chanceux, il ne repartait jamais à 0, et chaque génération était refaite avec ce mode destructeur. Seules les 3 élites tenaient le « Max » autour de 6 000 pendant que la moyenne s'écroulait.

## 2. La solution

### Des parties de validation fixes pour le record

À chaque génération, le meilleur génome (après affinage des finalistes) est rejoué sur `SEEDS_VALIDATION`. Ce sont 60 seeds tirées une fois pour toutes (`random.Random(1234)`), identiques d'une génération à l'autre et d'une simulation à l'autre.

- Le record, `best_genome.json` et le compteur de stagnation utilisent ce score de validation.
- Deux candidats sont comparés **sur les mêmes parties** : une grande part du hasard des dés est commune aux deux et s'annule dans la comparaison.
- Le record ne peut plus être fixé par un seul tirage chanceux. Il reste un léger biais vers le haut, puisqu'on garde le meilleur de plusieurs générations sur les mêmes 60 seeds. La vérification finale sur 100 parties reste donc la mesure de référence.

Le surcoût est d'un génome sur 60 parties par génération, soit environ +3 % de parties.

### Une seule génération d'exploration forte

Après la génération construite en mode stagnation, `gens_sans_progres` repart à 0. Si le plateau est réel, le mode se redéclenche 8 générations plus tard. Entre-temps, la population a le temps de profiter de ce que l'exploration a apporté, au lieu d'être cassée à chaque génération.

## 3. Ce qui change dans les sorties

- Le log affiche une colonne `Valid` (score de validation du meilleur génome de la génération).
- `training_history.json` contient un champ `validation_fitness`.
- `record_fitness` et la `fitness` de `best_genome.json` sont maintenant des scores de validation. Ils seront plus bas que les anciens records. Ce n'est pas une régression : c'est la fin du tirage chanceux.

## 4. Limites

- Les élites sont toujours choisies sur la fitness affinée (60 parties, seeds variables), donc encore avec du bruit. Seul le record est jugé sur la validation.
- 60 parties laissent une erreur d'environ ± 440 sur la moyenne. La comparaison est juste entre génomes, mais le chiffre absolu reste approximatif.
- La correction est vérifiée par un mini-entraînement de 3 générations. Son effet sur l'effondrement se verra à la prochaine simulation complète.
