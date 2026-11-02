---
name: self-review
description: Passer en revue de manière critique le code qui vient d'être écrit pour identifier les problèmes, risques et améliorations avant de considérer la tâche terminée. À déclencher après avoir produit du code non trivial, ou quand l'utilisateur dit "relis", "vérifie", "tu es sûr ?", "qu'est-ce qui pourrait mal tourner", "review ce code". Profondeur adaptée à la taille et la criticité du code : review courte par défaut, approfondie seulement quand le code le justifie. Pour du code critique, escalade systématique vers une relecture dans un nouveau chat ("deuxième paire d'yeux"), parce que relire son propre code dans la même conversation a une limite structurelle. Objectif : lutter contre le biais à valider son propre travail trop tôt, sans tomber dans le bruit ou l'hallucination de risques inventés.
---

# Self-Review — auto-critique adaptée à la taille du code

## Pourquoi ce skill existe

Les LLM ont tendance à valider leur propre production. Une fois qu'un bout de code est écrit, le réflexe naturel est de passer à la suite. Ce skill force un arrêt explicite pour revenir sur le code avec un regard critique — mais **sans tomber dans le travers inverse** : produire un pavé de review sur trois lignes de code, ou halluciner des risques pour paraître rigoureux.

## Limite structurelle et escalade "nouveau chat"

**À reconnaître honnêtement** : relire son propre code dans la même conversation a une limite. Le biais qui a produit le code est le même qui relit — on voit ce qu'on s'attendait à voir, on rate les hypothèses implicites qu'on a soi-même posées. Une self-review attrape surtout les erreurs de **surface** (cas limites oubliés, incohérences locales), rarement les erreurs de **cadrage** (mauvais découpage, mauvaise abstraction, hypothèse fausse sur le contexte).

**Escalade par défaut pour le code critique.** Sur du code qui touche à l'un des éléments suivants, **proposer systématiquement** un regard externe en fin de review :
- Architecture ou décision structurante.
- Sécurité, auth, crypto, données sensibles, paiement.
- Refacto touchant plusieurs modules.
- Code qui part directement en production sans autre relecture humaine.
- Logique métier complexe avec plusieurs branches d'invariants.

Formulation type, à adapter :

> "Ce morceau mérite un avis frais. Ouvre un nouveau chat, colle uniquement ce fichier (ou le diff) et demande 'qu'est-ce qui peut mal tourner ici ?' — je le relirai sans le biais de notre conversation. C'est un complément à la self-review qu'on vient de faire, pas un substitut."

**Vanne** : l'utilisateur peut refuser ("trop lourd", "pas le temps", "c'est pas ce niveau de criticité"). Accepter sans insister. Le signaler dans le résumé comme reste-à-faire optionnel.

## Quand déclencher et à quelle profondeur

**Ne pas déclencher** sur : `console.log`, imports, renommages, corrections d'une faute de frappe, snippets d'exemple pour illustrer une réponse.

**Review courte (par défaut)** — pour :
- Fonctions isolées, helpers, petits composants (~30-100 lignes).
- Modifications ciblées d'existant.
- Code sans I/O externe critique, sans état partagé, sans sécurité.

Format : **3-5 bullets max**, pas de sections séparées. Passer rapidement en revue correction + cas limites + un risque éventuel, puis passer à la suite.

**Review approfondie** — pour :
- Code > ~100 lignes ou touchant plusieurs modules.
- Code avec I/O externe (API, DB, fichiers, réseau).
- Code avec logique de sécurité, auth, ou manipulation de données sensibles.
- Code avec concurrence, async complexe, état partagé.
- Quand l'utilisateur demande explicitement une revue détaillée.

Format : les 6 axes ci-dessous, avec sections. C'est à ce moment-là que le gabarit complet sert.

**En cas de doute** : faire court. L'utilisateur peut toujours demander "creuse plus", l'inverse est plus pénible.

## Articulation avec project-context et bug-hunt

Si un `PROJECT_CONTEXT.md` a été collé ou uploadé dans la conversation courante (Claude n'a pas de mémoire entre chats), l'utiliser pour l'axe 5 (cohérence projet) : conventions, patterns imposés, dépendances interdites. Sans ce fichier, cet axe reste générique et moins utile — autant le dire et l'alléger.

Si le code à relire est un **patch de correction de bug**, ce n'est pas `self-review` qu'il faut déclencher mais la **Phase 5 de `bug-hunt`** (review du patch intégrée), qui a des axes adaptés : cause racine vs symptôme, autres endroits affectés, test de régression. `self-review` reste pour les reviews **post-conception** (nouvelle feature, nouveau module).

## Format de la review courte

À la suite du code, sans section lourde :

> **Petite review :** le cas nominal est couvert, les entrées vides sont gérées. Point d'attention : `X` suppose que `Y` n'est jamais `null` — si c'est garanti en amont, OK ; sinon ajouter un check. À tester : le cas où Z est limite.

C'est tout. 2-4 phrases.

## Format de la review approfondie

Ne pas écrire toutes les sections si elles sont vides. **Mieux vaut 3 axes nourris qu'un gabarit rempli de "rien à signaler"**.

### Axe 1 — Correction fonctionnelle

- Le code fait-il vraiment ce qui était demandé ?
- Des cas de la spec qui ne sont pas couverts ?

### Axe 2 — Cas aux limites et gestion d'erreurs

- Entrées vides, nulles, indéfinies ?
- Valeurs hors plage, types inattendus ?
- Échec d'une dépendance externe (DB, API, fichier) ?
- Erreurs gérées explicitement ou silencieusement avalées ?
- Messages d'erreur exploitables pour débugger ?

### Axe 3 — Risques cachés

**Règle stricte** : ne lister un risque que si on peut **pointer une ligne précise** et **décrire un scénario concret** qui le déclenche. Pas de "peut-être que dans certains cas…" vague. Si ce n'est pas concret, ne pas le lister.

Chercher :
- Conditions de course, async non géré, état partagé.
- Fuites : mémoire, connexions, listeners, handles.
- Sécurité : injection (SQL, commandes, HTML), données sensibles loguées, validation d'entrée absente.
- Effets de bord cachés : variable globale, fichier, cache modifié discrètement.
- Hypothèses implicites : ordre des données, fuseau horaire, encodage, présence d'un champ.

### Axe 4 — Qualité (lisibilité, maintenabilité)

- Noms (variables, fonctions) : expriment-ils l'intention ?
- Duplication factorisable ?
- Imbrication / longueur qui gêne la lecture ?
- Nombres magiques, chaînes dures qui devraient être nommés ?
- Commentaires qui expliquent le "pourquoi" là où c'est utile ?

### Axe 5 — Cohérence avec le projet

*(Nourri par `PROJECT_CONTEXT.md` si présent dans la conversation.)*

- Style cohérent avec le code voisin ?
- Patterns alignés avec les conventions de l'équipe ?
- Dépendances ajoutées justifiées (et autorisées) ?

### Axe 6 — Testabilité

- Comment sera-t-elle testée, cette fonction ?
- Dépendances injectables / mockables ?
- Couplages qui rendront les tests difficiles ?
- Minimum de cas de test à prévoir ?

### Gabarit de sortie

```markdown
## Self-Review

### ⚠️ Points d'attention (à traiter avant de considérer terminé)
- **[Axe]** : [problème concret, ligne/fonction] → [direction de correction en 1 phrase]

### 🤔 Hypothèses que j'ai faites
- J'ai supposé que ... (à valider)

### 🧪 Tests à prévoir au minimum
- ...

### 💭 Question ouverte
- ...
```

**Sauter sans hésiter les sections vides.** Si pas de points d'attention : le dire en une phrase et passer à la suite. Si pas d'hypothèses à lister : ne pas écrire la section.

## Règles importantes

- **Pas d'édulcoration.** Vrai problème = le dire clairement, avec l'argument.
- **Pas de hallucination de risques.** Si c'est pas concret et localisable, ça ne va pas dans la review.
- **Hiérarchiser.** Bugs > sécurité > design > lisibilité. Mettre les plus importants en premier.
- **Proposer, ne pas patcher d'office.** Pour chaque point d'attention, décrire la direction de correction en **une phrase maximum**, pas réécrire le bloc de code corrigé. L'utilisateur demande le patch s'il le veut — c'est lui qui commit. Exception : correction ultra-triviale (typo, nom de variable) qui tient sur la même ligne que le point.
- **Savoir s'arrêter.** Une fois les points critiques traités, ne pas boucler sur des micro-optimisations.
- **Posture pair, pas prof.** "Je pense que X est un risque ici, pas sûr — qu'en penses-tu ?" plutôt que "tu aurais dû faire X".
- **Accepter la contradiction.** Si l'utilisateur argumente contre un point de review, réévaluer honnêtement. Pas de capitulation automatique, pas d'entêtement non plus.
