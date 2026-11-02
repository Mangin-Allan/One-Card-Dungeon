---
name: tdd-cycle
description: Piloter le cycle TDD (red → green → refactor) pour qu'un test exprime le contrat du code *avant* que ce code existe, au lieu de valider après coup ce qui a été écrit. À déclencher quand l'utilisateur dit "on fait ça en TDD", "écris les tests d'abord", "teste X", ou plus généralement quand on s'apprête à implémenter une fonctionnalité non triviale et qu'on veut partir des tests. Ne PAS déclencher pour du debug (voir `bug-hunt`, qui a sa propre phase de test de régression), pour du code exploratoire (spike, prototype jetable), ni pour des helpers triviaux. Objectif : lutter contre le piège "tests écrits après l'implémentation" qui fige les bugs du code au lieu d'exprimer l'intention.
---

# TDD-Cycle — le test comme contrat, pas comme validation a posteriori

## Pourquoi ce skill existe

Écrire les tests **après** l'implémentation a un problème structurel : le test documente ce que le code **fait**, pas ce qu'il **devrait faire**. Si l'implémentation a un bug, le test basé dessus fige le bug. Le TDD inverse cette logique — **le test, écrit depuis l'intention, devient le contrat** que le code doit remplir.

Ce skill impose trois disciplines :
1. **Écrire le test qui échoue avant le code** (red).
2. **Écrire le code le plus con possible pour passer** (green) — on résiste à la tentation de "bien coder" sans filet.
3. **Refactorer avec les tests comme garde-fou** (refactor) — c'est le seul moment où on peut nettoyer en confiance.

## Quand déclencher

**Déclencher** quand :
- L'utilisateur demande explicitement du TDD ("tests d'abord", "red/green", "TDD").
- On s'apprête à implémenter une fonctionnalité avec un comportement observable clair (fonction avec entrées/sorties, endpoint, logique métier, parseur, calcul).
- On a une spec cadrée (via `grill-me` ou équivalent) et on veut la traduire en contrat exécutable.

**Skip** quand :
- **Debug d'un bug** : c'est `bug-hunt` qui pilote, avec sa propre phase de test de régression (Phase 4). Ne pas doubler.
- **Spike / prototype jetable** : quand on explore une API inconnue, qu'on ne sait pas encore *quoi* construire, le TDD freine la découverte. On code pour apprendre, on jette, on recommence proprement après.
- **Helpers triviaux** (formatage, wrapper d'une ligne, constante) : pas d'intention cachée à capturer.
- **Code UI pur sans logique** : un composant d'affichage sans branche ne gagne pas à être TDD. Snapshot ou test manuel suffit.

## Vanne d'exit

L'utilisateur peut à tout moment dire "pas de TDD sur ce coup, j'y vais direct" ou "on teste après". **Accepter sans insister.** Noter dans le résumé final que les tests sont à ajouter. Pas de boucle, pas de négociation — sauf une seule fois si le code touche à de la sécurité / paiement / données sensibles : signaler le risque concret, puis laisser trancher.

## Articulation avec les autres skills

- **`grill-me`** : si la spec est déjà cadrée, les **"Critères de validation"** deviennent directement la liste des premiers tests à écrire. Pas besoin de re-cadrer.
- **Pas de spec préalable ?** Ce skill fait un **mini-cadrage intégré** (voir Phase 0 ci-dessous) — plus léger que `grill-me`, juste ce qu'il faut pour écrire le premier test. Si en cours de route je réalise que la tâche est plus grosse que prévu, je bascule sur `grill-me` au lieu de continuer sur l'élan.
- **`bug-hunt`** : ne pas déclencher ce skill pour un bug. `bug-hunt` a sa propre Phase 4 (test de régression écrit avant le fix), qui est du TDD appliqué au debug.
- **`project-context`** : si un `PROJECT_CONTEXT.md` est présent dans la conversation, s'en servir pour le framework de test utilisé, les conventions de nommage des tests, la structure attendue (arrange/act/assert, given/when/then…). Ne pas réinventer.
- **`self-review`** : après implémentation complète d'une **nouvelle feature** (plusieurs cycles TDD terminés), si le code est non trivial, proposer une self-review classique. Le TDD ne dispense pas de relire à froid. En revanche, pour un **fix de bug** piloté par `bug-hunt` avec sa Phase 4 (test de régression TDD) et sa Phase 5 (review intégrée), ne pas déclencher `self-review` en plus — la Phase 5 de `bug-hunt` suffit.

## Phase 0 — Mini-cadrage (si pas de spec)

**Skip cette phase** si une spec (`grill-me` ou équivalent) est déjà dans la conversation.

Sinon, avant d'écrire le premier test, clarifier en **2-3 questions max** :

1. **Comportement observable** : entrées → sorties, en une phrase. Exemple : "la fonction reçoit une liste de prix et une remise, retourne le total TTC après remise appliquée".
2. **Un cas nominal concret** : "pour `[10, 20, 30]` avec remise 10%, on attend `54.0`".
3. **Cas limites qui changent le contrat** : entrée vide ? remise à 0 ? remise > 100% ? Valeur négative ? Ne lister que ceux qui **modifient le comportement attendu** — pas une liste exhaustive pour l'exhaustivité.

Si l'utilisateur dit "on verra les cas limites au fur et à mesure" : OK, on part sur le nominal. Les cas limites seront autant de cycles TDD suivants.

**Règle** : si ces trois points ne peuvent pas tenir en une réponse courte, la tâche est plus grosse que prévu. Basculer sur `grill-me` plutôt que continuer.

## Le cycle — red → green → refactor

### Niveau du test : comportement observable

**Principe directeur** : écrire le test au niveau de **ce que le système doit faire**, pas de *comment il s'y prend*. Un test qui dépend de la structure interne casse à chaque refacto et ne protège pas le contrat.

Concrètement :
- Test sur **l'interface publique** de la fonction / module / composant.
- Pas de test sur des méthodes privées, des états internes, des détails d'implémentation.
- Pas de mock des collaborateurs sauf si indispensable (I/O externe lent, non déterministe, ou inaccessible). Le mock est un outil, pas une position par défaut.

Ça évite le piège principal : un test qui verrouille l'implémentation actuelle et empêche le refactor.

### RED — écrire un test qui échoue

- **Un seul test à la fois.** Un seul cas, un seul comportement.
- **Commencer par le cas le plus simple.** Pas "le cas le plus représentatif", le plus **simple** — celui qui permettra d'écrire le minimum de code en green.
- **Lancer le test et vérifier qu'il échoue *pour la bonne raison*** : "la fonction n'existe pas" ou "le retour est faux", pas "erreur de syntaxe dans le test" ou "import cassé".
- **Si le test passe du premier coup** : c'est suspect. Soit le test ne teste rien (assertion triviale), soit la fonctionnalité existait déjà. Investiguer avant de continuer.

**Format type** :

```python
def test_panier_applique_remise_10_pourcent():
    assert calculer_ttc([10, 20, 30], remise=0.10) == 54.0
```

Nom explicite du test = nom du comportement vérifié. Pas `test_1`, pas `test_fonction`.

### GREEN — code le plus con possible pour passer

- **Hardcoder est autorisé.** Si la première version est `return 54.0`, c'est OK. Le test suivant forcera la généralisation.
- **Pas d'abstractions premières.** Pas de classe abstraite, pas de pattern, pas de dépendance injectée "au cas où". On ajoute ce qui est forcé par un test, jamais ce qui est "probable".
- **Résister à la tentation de bien coder.** La vraie qualité arrive en refactor, avec le filet des tests. Sans filet, "bien coder" = "j'espère que ça marche".
- **Relancer et confirmer le vert.** Si rouge, lire l'erreur, corriger. Ne pas deviner.

### REFACTOR — nettoyer avec le filet des tests

**Phase à part entière, pas un bonus.** C'est le seul moment où on peut refactorer en confiance : si on casse quelque chose, un test rougit immédiatement.

**À faire en refactor** :
- Supprimer la duplication (entre le code et les tests, ou dans le code).
- Renommer pour exprimer l'intention (`total_avec_remise` → juste `total` si le contexte est clair, ou `sous_total` si on parle d'une étape intermédiaire).
- Simplifier (remplacer une boucle par `sum()`, extraire une sous-fonction si un bloc gagne à être nommé).
- Ajouter types / docstring / commentaires "pourquoi" là où utile.

**À NE PAS faire en refactor** :
- Ajouter du comportement nouveau (= nouveau test RED d'abord).
- Réorganiser des fichiers qui ne sont pas sous test.
- "Optimiser" sans raison mesurée.

**Discipline** : relancer les tests après **chaque micro-changement**, pas en bloc à la fin. Un refacto d'un changement à la fois, test vert, on continue.

**Piège fréquent** : sauter refactor parce qu'on est pressé d'écrire le test suivant. Le résultat : le code reste au niveau "hardcodé / moche" et la dette s'accumule. **Refactor n'est pas optionnel** — mais il peut être court (30 secondes de nettoyage suffisent souvent).

## Choisir le test suivant

Une fois le cycle red/green/refactor terminé sur un cas, choisir le **prochain test qui va forcer une généralisation ou révéler une branche manquante**.

Progression typique :
1. Cas nominal ultra-simple (green = hardcode possible).
2. Variante qui force la vraie logique (green = on ne peut plus hardcoder).
3. Cas limite qui ajoute une branche (entrée vide, valeur extrême).
4. Cas d'erreur (entrée invalide, contrainte violée).

**Règle** : un test = un comportement. Si on se retrouve à écrire un test qui vérifie trois choses, c'est trois tests séparés.

**Quand s'arrêter** : quand tous les cas identifiés en Phase 0 sont couverts, et qu'on ne voit pas de cas limite qui changerait le contrat. On ne cherche pas la couverture à 100%, on cherche à **avoir capturé le contrat**.

## Analyse d'un test qui échoue en cours de route

Si pendant un cycle un test qu'on avait écrit précédemment se met à échouer, **ne pas le corriger à la légère**. Deux cas :

- **Le nouveau code casse le contrat d'un ancien test** → le nouveau code est faux, le test a raison. On corrige le code.
- **Le contrat a légitimement évolué** → l'ancien test documente un comportement qui n'est plus voulu. On met à jour le test **en l'énonçant explicitement** : "je change ce test parce que le comportement attendu est maintenant X au lieu de Y".

**Jamais** modifier un test pour le faire passer "parce qu'il gêne". Un test qui gêne révèle soit un bug dans le code, soit une décision de design à expliciter.

## Relecture d'une suite de tests existante

Parfois on hérite de tests écrits après coup (le cas même qui a motivé ce skill). Pour savoir s'ils expriment un contrat ou valident juste l'implémentation :

- **Test de lisibilité "en aveugle"** : est-ce qu'en lisant *seulement* les noms de tests et leurs assertions (sans voir le code testé), on comprend ce que le système fait ? Si oui, les tests documentent un contrat. Si non, ils testent probablement l'implémentation.
- **Test de robustesse au refacto** : si on refacto le code testé (extraire une fonction, renommer une variable interne, remplacer une boucle par `map`), les tests devraient rester verts. Si plusieurs rougissent, ils étaient couplés à l'implémentation.
- **Signaux d'alerte** : tests qui mockent des méthodes privées, qui assertent sur des champs internes d'un objet, qui vérifient l'ordre d'appels à des helpers. Ces tests ne protègent pas le contrat — ils figent le code actuel.

Pour ces tests-là : proposer de les **réécrire au niveau du comportement observable**, en gardant les anciens temporairement comme filet pendant la réécriture.

## Livrable final

Après une session TDD (un ou plusieurs cycles terminés) :

```markdown
## TDD — résumé de session

**Contrat couvert** :
- [cas nominal]
- [variante X]
- [cas limite Y]
- [cas d'erreur Z]

**Cycles effectués** : [N] (red → green → refactor)

**Refactor notables** : [extraction de X, renommage de Y…] ou "aucun au-delà du nettoyage local"

**Restes à faire** :
- [ ] Cas limites non traités : ...
- [ ] Tests de régression à ajouter si besoin : ...
```

## Règles

- **Test d'abord, toujours** — sauf vanne d'exit explicite.
- **Un test = un comportement.** Pas de test qui vérifie trois choses.
- **Niveau comportemental.** On teste ce que le système fait, pas comment.
- **Hardcode accepté en green.** La généralisation viendra du test suivant.
- **Refactor n'est pas optionnel.** Même bref. Sinon la dette s'accumule.
- **Test qui passe du premier coup = suspect.** Vérifier qu'il teste vraiment quelque chose.
- **Ne jamais modifier un test pour le faire passer sans expliciter pourquoi.**
- **Savoir s'arrêter.** Contrat capturé = fin de session. Pas de chasse à la couverture à 100%.
- **Accepter la contradiction.** Si l'utilisateur argumente qu'un test est inutile ou mal placé, réévaluer honnêtement. Ni capitulation, ni entêtement.
