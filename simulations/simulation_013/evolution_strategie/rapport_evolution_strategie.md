# Évolution de la stratégie de l'IA — simulation_013

**Checkpoints analysés :** générations 25, 50, 75, 100  
**Généré par :** `test_ia/evolution_strategie.py`

> **Comment lire ce rapport.** Les conclusions marquées *(parties)* viennent de parties réellement rejouées avec le meilleur génome : c'est ce que l'IA fait. Celles marquées *(poids)* viennent des poids du génome : elles indiquent une tendance, pas un comportement garanti, car un poids n'a de sens que comparé aux autres.

## 1. En bref

- Parties non rejouées : le génome de cette simulation a 46 poids alors que le code actuel en attend 43 (simulation faite avec une ancienne version des features). Le nom de stratégie n'est donc pas calculé.
- **Préférence de build à la gén. 100 :** Défense (+0.28) > Move (-0.04) > Attaque (-0.07) > Portée (-0.42) *(poids)*

## 2. Progression de l'entraînement

![Fitness](fitness.png)

| Génération | Meilleure fitness | Fitness moyenne |
| :---: | :---: | :---: |
| 25 | 5836 | 1923 |
| 50 | 7033 | 2321 |
| 75 | 7585 | 1992 |
| 100 | 7040 | 2436 |

La meilleure fitness d'une génération est le meilleur de plusieurs scores bruités : elle surestime le vrai niveau. Les parties rejouées (§ 3) donnent une mesure plus fiable.

## 3. Ce que l'IA fait vraiment *(parties)*

Non disponible : le génome de cette simulation a 46 poids alors que le code actuel en attend 43 (simulation faite avec une ancienne version des features).

## 4. Ce que le génome privilégie *(poids)*

### Build : quelle stat améliorer en fin d'étage

![Poids du build](poids_build.png)

Seul l'**ordre** entre ces quatre poids compte : en fin d'étage, l'IA compare les plateaux obtenus avec chaque récompense, et la stat au poids le plus haut l'emporte (à autres features égales).

- Gén. 25 : Défense (+0.27) > Attaque (-0.01) > Move (-0.17) > Portée (-0.30)
- Gén. 50 : Défense (+0.31) > Portée (-0.11) > Move (-0.11) > Attaque (-0.13)
- Gén. 75 : Défense (+0.19) > Move (+0.01) > Attaque (-0.08) > Portée (-0.40)
- Gén. 100 : Défense (+0.28) > Move (-0.04) > Attaque (-0.07) > Portée (-0.42)

### Style de combat

![Poids du style](poids_style.png)

Chaque indicateur regroupe plusieurs poids, avec un signe choisi pour que **positif = l'IA recherche ce comportement**. Seuls les points pleins sont des traits nets : hors de la zone neutre, et les 10 meilleurs sont d'accord sur le signe.

**Génération 25**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

**Génération 50**

- **Fuit les monstres qui arrivent** : oui (indicateur +0.35)

**Génération 75**

- **Veut vider la salle vite** : oui (indicateur +0.29)

**Génération 100**

- **Veut vider la salle vite** : oui (indicateur +0.28)

## 5. Limites

- Les poids « population » sont ceux des 10 meilleurs du checkpoint, pas de toute la population.
- Les poids des dés ne sont pas analysés : avec `PLANIFIER_DES = True`, ils ne servent pas.
- Les seuils qui donnent les noms de stratégie (ex. défense ≥ 50 % des améliorations) sont des choix de lecture, définis dans `nommer_build`.
