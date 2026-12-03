# Évolution de la stratégie de l'IA — simulation_006

**Checkpoints analysés :** générations 25, 50, 75, 100  
**Parties rejouées :** 30 par checkpoint, sur les mêmes seeds  
**Généré par :** `test_ia/evolution_strategie.py`

> **Comment lire ce rapport.** Les conclusions marquées *(parties)* viennent de parties réellement rejouées avec le meilleur génome : c'est ce que l'IA fait. Celles marquées *(poids)* viennent des poids du génome : elles indiquent une tendance, pas un comportement garanti, car un poids n'a de sens que comparé aux autres.

## 1. En bref

- **Stratégie finale (gén. 100) :** **Tank bagarreur**, l'IA monte surtout la défense, avec assez d'attaque pour finir les salles. *(parties)*
- **La stratégie a changé en cours de route :** Tank régénérant → Tank → Tank bagarreur *(parties)*
- **Victoires :** 47% à la gén. 25 → 83% à la gén. 100 *(parties)*
- **Étages franchis en moyenne :** 8.2 → 11.2 *(parties)*
- **Préférence de build à la gén. 100 :** Défense (+0.26) > Move (+0.07) > Attaque (+0.00) > Portée (-0.23) *(poids)*

## 2. Progression de l'entraînement

![Fitness](fitness.png)

| Génération | Meilleure fitness | Fitness moyenne |
| :---: | :---: | :---: |
| 25 | 3161 | 1391 |
| 50 | 3792 | 2439 |
| 75 | 4241 | 1993 |
| 100 | 4561 | 1748 |

La meilleure fitness d'une génération est le meilleur de plusieurs scores bruités : elle surestime le vrai niveau. Les parties rejouées (§ 3) donnent une mesure plus fiable.

## 3. Ce que l'IA fait vraiment *(parties)*

![Récompenses](recompenses.png)

| Génération | Stratégie | Soin | Move | Attaque | Défense | Portée | Victoires | Étages | Dégâts subis | Fitness |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 25 | Tank régénérant | 2.3 | 0.0 | 1.1 | 4.3 | 0.0 | 47% | 8.2 | 13.6 | 3194 ± 2078 |
| 50 | Tank | 1.1 | 0.0 | 0.9 | 7.6 | 0.0 | 77% | 10.4 | 8.2 | 4412 ± 1649 |
| 75 | Tank bagarreur | 1.2 | 0.0 | 2.3 | 6.6 | 0.0 | 73% | 10.8 | 8.7 | 4502 ± 1433 |
| 100 | Tank bagarreur | 1.8 | 0.0 | 2.6 | 6.0 | 0.0 | 83% | 11.2 | 9.8 | 4786 ± 1248 |

Les récompenses sont des moyennes par partie : une partie perdue tôt en prend moins.

### Quelle récompense à quel moment (génération 100)

![Récompenses par étage](recompenses_par_etage.png)

- Fin de l'étage 1 : **+1 Défense** dans 97% des cas (30 parties arrivées là)
- Fin de l'étage 2 : **+1 Défense** dans 93% des cas (29 parties arrivées là)
- Fin de l'étage 3 : **+1 Défense** dans 83% des cas (29 parties arrivées là)
- Fin de l'étage 4 : **+1 Attaque** dans 45% des cas (29 parties arrivées là)
- Fin de l'étage 5 : **+1 Défense** dans 100% des cas (29 parties arrivées là)
- Fin de l'étage 6 : **+1 Défense** dans 86% des cas (28 parties arrivées là)
- Fin de l'étage 7 : **+1 Défense** dans 75% des cas (28 parties arrivées là)
- Fin de l'étage 8 : **Soin (PV au max)** dans 50% des cas (28 parties arrivées là)
- Fin de l'étage 9 : **+1 Attaque** dans 82% des cas (28 parties arrivées là)
- Fin de l'étage 10 : **+1 Attaque** dans 71% des cas (28 parties arrivées là)
- Fin de l'étage 11 : **Soin (PV au max)** dans 35% des cas (26 parties arrivées là)

## 4. Ce que le génome privilégie *(poids)*

### Build : quelle stat améliorer en fin d'étage

![Poids du build](poids_build.png)

Seul l'**ordre** entre ces quatre poids compte : en fin d'étage, l'IA compare les plateaux obtenus avec chaque récompense, et la stat au poids le plus haut l'emporte (à autres features égales).

- Gén. 25 : Défense (+0.53) > Attaque (-0.28) > Move (-0.35) > Portée (-0.60)
- Gén. 50 : Défense (+0.55) > Move (-0.14) > Attaque (-0.34) > Portée (-0.44)
- Gén. 75 : Défense (+0.41) > Attaque (+0.03) > Move (-0.05) > Portée (-0.67)
- Gén. 100 : Défense (+0.26) > Move (+0.07) > Attaque (+0.00) > Portée (-0.23)

### Style de combat

![Poids du style](poids_style.png)

Chaque indicateur regroupe plusieurs poids, avec un signe choisi pour que **positif = l'IA recherche ce comportement**. Seuls les points pleins sont des traits nets : hors de la zone neutre, et les 10 meilleurs sont d'accord sur le signe.

**Génération 25**

- **Garde ses distances** : non, plutôt l'inverse (indicateur -0.26)
- **Se met à couvert** : oui (indicateur +0.42)
- **Fuit les monstres qui arrivent** : oui (indicateur +0.41)

**Génération 50**

- **Garde ses distances** : non, plutôt l'inverse (indicateur -0.25)
- **Se met à couvert** : oui (indicateur +0.35)

**Génération 75**

- **Kiting (tirer sans être touché)** : oui (indicateur +0.31)
- **Se met à couvert** : oui (indicateur +0.43)
- **Fuit les monstres qui arrivent** : oui (indicateur +0.30)

**Génération 100**

- **Se met à couvert** : oui (indicateur +0.36)

## 5. Limites

- Les poids « population » sont ceux des 10 meilleurs du checkpoint, pas de toute la population.
- Les poids des dés ne sont pas analysés : avec `PLANIFIER_DES = True`, ils ne servent pas.
- 30 parties par checkpoint : un écart de quelques points de pourcentage de victoires n'est pas significatif.
- Les seuils qui donnent les noms de stratégie (ex. défense ≥ 50 % des améliorations) sont des choix de lecture, définis dans `nommer_build`.
