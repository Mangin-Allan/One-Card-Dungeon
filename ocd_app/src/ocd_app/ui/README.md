# Vues composées : nodes et Observable

Ce dossier contient un système pour construire les écrans du jeu **en décrivant leur
contenu** au lieu de le dessiner à la main.

Sans lui, chaque écran ferait tout lui-même : calculer les positions au pixel près, dessiner
chaque élément, regarder où est la souris et penser à rafraîchir l'écran.
Une vue composée (`ComposedView`) se contente de décrire un **arbre de nodes** (« un titre,
un message et trois boutons empilés, au centre »). Les nodes se placent, se dessinent, réagissent
à la souris et se mettent à jour toutes seules quand les données du view model changent.

> État actuel : tous les écrans du jeu utilisent ce système (menu principal, connexion,
> paramètres, classement, administration, nouvelle partie, chargement, partie, menu pause, fins
> de niveau et de partie).

## Sommaire

- [Vue d'ensemble](#vue-densemble)
- [Les Observable : des données qui préviennent](#les-observable--des-données-qui-préviennent)
- [Travail en arrière-plan : `MainThreadExecutor` et `Tasks`](#travail-en-arrière-plan--mainthreadexecutor-et-tasks)
- [Les nodes](#les-nodes)
  - [Cycle de vie](#cycle-de-vie-dune-node)
  - [Placement](#placement-layout)
  - [Dessin et zones à rafraîchir](#dessin-et-zones-à-rafraîchir)
  - [Événements](#événements-souris-et-clavier)
  - [Nodes disponibles](#nodes-disponibles)
  - [Popups, chargement, animations](#popups-chargement-animations)
  - [L'écran de la partie](#lécran-de-la-partie)
  - [Créer une node](#créer-une-node)
- [Les ComposedView](#les-composedview)
  - [Cycle de vie](#cycle-de-vie-dune-composedview)
  - [Créer une vue](#créer-une-composedview)
- [Les PopupView](#les-popupview)
- [Pièges à éviter](#pièges-à-éviter)
- [Tests](#tests)

---

## Vue d'ensemble

```mermaid
flowchart LR
    subgraph VM["View model"]
        O["Observable<br/>(ex : message)"]
        A["Actions<br/>(ex : resume())"]
    end

    subgraph V["ComposedView"]
        C["compose()<br/>décrit l'arbre une fois"]
        R["RootNode"]
        N1["Label"]
        N2["ButtonNode"]
        C --> R
        R --> N1
        R --> N2
    end

    NM["NavigationManager"] -- "handle_event / update<br/>resize / dispose" --> V
    O -- "prévient quand<br/>la valeur change" --> N1
    N2 -- "clic" --> A
    A -- "modifie .value" --> O
    R -- "zones à rafraîchir" --> S[("Écran<br/>pygame")]
```

Qui fait quoi :

| Élément | Rôle | Fichier |
|---|---|---|
| `Observable` | une donnée du view model qui prévient ses abonnés quand elle change | [Observable.py](Observable.py) |
| `Node` | une brique de l'écran : un rectangle qui se dessine, a des enfants et réagit aux événements | [Node.py](Node.py) |
| `RootNode` | le sommet de l'arbre : place les nodes, distribue les événements, note les zones à rafraîchir | [RootNode.py](RootNode.py) |
| `ComposedView` | la classe de base de chaque écran : relie l'arbre au reste de l'application (`NavigationManager`, affichage) | [../views/ComposedView.py](../views/ComposedView.py) |
| `PopupView` | un popup avec son propre view model, décrit comme une `ComposedView` | [../views/PopupView.py](../views/PopupView.py) |
| `PopupHost` | la node qui place une `PopupView` dans l'arbre d'un écran (sur l'écran assombri avec `veil=True`) | [controls/PopupHost.py](controls/PopupHost.py) |

---

## Les Observable : des données qui préviennent

Au lieu de vérifier régulièrement si une donnée a changé, on **s'abonne** à elle, comme à une
newsletter : on est prévenu à chaque changement.

```python
from ocd_app.ui.Observable import Observable

count = Observable(0)
subscription = count.subscribe(lambda n: print("nouvelle valeur :", n))

count.value = 1      # affiche « nouvelle valeur : 1 »
count.value = 1      # même valeur : personne n'est prévenu
subscription.cancel()
count.value = 2      # plus abonné : rien
```

```mermaid
classDiagram
    class Readable~T~ {
        <<abstract>>
        +value T
        +subscribe(callback) Subscription
        +map(transform) Readable~S~
        +subscriber_count int
    }
    class Observable~T~ {
        +value T  (lecture ET écriture)
    }
    class _Mapped~S,T~ {
        valeur calculée depuis une autre
    }
    class Subscription {
        +cancel()
    }
    Readable <|-- Observable
    Readable <|-- _Mapped
    Readable ..> Subscription : renvoie
```

- **`Observable`** : la valeur qu'on modifie dans le view model (`self.message.value = ...`).
  Remettre la **même** valeur (comparée avec `==`) ne prévient personne : un view model peut
  réécrire tout son état après chaque action, seul ce qui a vraiment changé sera redessiné.
  C'est ce que fait `GameScreen.refresh()` après chaque coup : il publie des valeurs
  immuables (les `dataclass(frozen=True)` de [`view_models/game/model`](../view_models/game/model/)),
  et chaque node ne se redessine que si la partie qu'elle suit (`.map`) a changé.
- **`Readable`** : ce qu'une node a besoin de connaître, une valeur qu'on peut lire et suivre
  mais pas modifier.
- **`.map(f)`** : une valeur calculée à partir d'une autre, et mise à jour avec elle.
  Exemple : `vm.message.map(self._message_text)` transforme un code d'erreur en texte traduit.
  Elle ne suit sa source que tant que quelqu'un l'écoute : une valeur calculée oubliée ne
  garde rien en vie.
- **`computed(f, *sources)`** : une valeur calculée à partir de **plusieurs** autres. `f` lit
  elle-même les `.value` ; on liste les sources à suivre :

  ```python
  self.can_delete = computed(
      lambda: self.selected_player is not None and not self.busy.value,
      self.players, self.selected_id, self.busy,
  )
  ```

  Comme `map`, elle ne prévient que si son résultat change, et ne suit ses sources que tant
  qu'elle est écoutée. Une valeur lue par `f` mais absente des sources n'est **pas** suivie.
- **`Subscription.cancel()`** : arrête l'abonnement. Les nodes le font automatiquement dans
  `dispose()`.

Un `Observable` n'a aucun verrou, mais ce n'est pas lui le danger : c'est ce qu'il déclenche. Changer
sa valeur appelle tout de suite ses abonnés, qui modifient des nodes et marquent des zones à
redessiner, pendant que la boucle du jeu est peut-être en train de dessiner. On ne modifie donc
depuis le thread de la boucle que les Observable **que l'écran affiche** (ceux des view models). Un
autre thread (une requête, le WebSocket) ne les touche jamais : il passe par `MainThreadExecutor` ou
`Tasks` (section suivante). Un Observable que personne n'affiche n'a pas ce problème.

---

## Travail en arrière-plan : `MainThreadExecutor` et `Tasks`

Une requête à l'API peut prendre du temps (le login vérifie le mot de passe avec Argon2) : elle
tourne dans un thread pour que le jeu ne gèle pas. Mais ce thread **ne doit toucher ni aux
Observable, ni aux nodes, ni à pygame** : la boucle du jeu est peut-être en train de dessiner. Sa
réponse doit être appliquée par le thread de la boucle.

### `MainThreadExecutor` : revenir sur le thread de la boucle

[`shared/MainThreadExecutor.py`](../shared/MainThreadExecutor.py) est une file partagée entre les
threads :

- **`MainThreadExecutor.call_soon(f)`**, depuis n'importe quel thread : dépose `f`.
- **`MainThreadExecutor.run_pending()`**, appelé par la boucle de [`app.py`](../app.py) une fois
  par image, **entre les événements et `update`** : exécute ce qui a été déposé. La vue pousse
  ensuite à l'écran ce que ces appels ont changé, dans la même image.

```mermaid
sequenceDiagram
    participant T as Thread de la requête
    participant Q as MainThreadExecutor
    participant L as Boucle du jeu
    participant VM as View model

    L->>VM: clic : submit()
    VM->>T: tasks.run(job, on_done)
    Note over L: le jeu continue :<br/>aucun sondage
    T->>T: job() (la requête)
    T->>Q: call_soon(on_done(résultat))
    L->>Q: run_pending() (image suivante)
    Q->>VM: on_done(résultat)
    Note over VM: modifie ses Observable,<br/>navigue…
    L->>L: view.update() : pousse ce qui a changé
```

On l'utilise rarement directement : c'est `Tasks` qui s'en sert. Exception : un service qui reçoit
des messages d'un thread (le lobby, via son WebSocket) y dépose leur traitement.

### `Tasks` : les tâches d'un view model

[`shared/Tasks.py`](../shared/Tasks.py) regroupe ce qu'un view model attend, pour tout annuler
quand l'écran disparaît :

| Méthode | En une phrase | Détails |
|---|---|---|
| `run(job, on_done, on_error=None)` | « fais cette requête sans geler le jeu, et donne-moi la réponse » | ci-dessous |
| `watch(source, callback, now=True)` | « préviens-moi quand cette valeur change, jusqu'à ce que mon écran disparaisse » | [`watch`](#watch--suivre-une-valeur-qui-ne-vous-appartient-pas) |
| `later(callback)` | « fais ça dès que l'écran est prêt, sauf s'il n'existe plus » | [`later`](#later--attendre-que-lécran-soit-construit) |
| `child()` | « un groupe qui meurt avec moi, mais que je peux aussi tuer avant » | [`child`](#child--les-tâches-dun-popup) |
| `cancel()` | tout s'arrête : réponses ignorées, `watch` arrêtés, `later` oubliés, sous-groupes annulés | |

`run(job, on_done, on_error)` : `job()` tourne dans un thread ; `on_done(résultat)` (ou
`on_error(exception)`) est appelé ensuite **sur le thread de la boucle**. Sans `on_error`,
l'exception est relevée dans la boucle : un bug ne passe pas inaperçu.

Le view model crée son groupe dans `self.tasks` ; **`ComposedView.dispose()` l'annule tout
seul** quand la vue est remplacée. Une réponse qui arrive après que le joueur a quitté l'écran ne
modifie donc rien et ne navigue pas.

```python
class ExampleViewModel:
    def __init__(self, service: Service, navigation_manager: NavigationManager | None = None) -> None:
        self.service = service
        self.navigation_manager = navigation_manager
        self.tasks = Tasks()                       # annulé par ComposedView.dispose()
        self.name = Observable("")
        self.sending = Observable(False)
        self.error = Observable(False)

    def submit(self) -> None:
        if self.sending.value:
            return                                 # une requête à la fois
        self.sending.value = True
        name = self.name.value                     # lu ici : le job ne lit pas les Observable
        self.tasks.run(lambda: self.service.send(name), self._on_answer, self._on_failure)

    def _on_answer(self, accepted: bool) -> None:  # thread de la boucle : tout est permis
        self.sending.value = False
        if accepted and self.navigation_manager is not None:
            from ocd_app.views.HomeView import HomeView
            self.navigation_manager.goto(HomeView)

    def _on_failure(self, error: Exception) -> None:
        self.sending.value = False
        self.error.value = True
```

La vue n'a rien de particulier à faire : `Loading(theme, message, visible=vm.sending)` couvre
l'écran pendant la requête, et il n'y a **pas de `Ticker`** à mettre pour attendre la réponse.

Règles :

- **Le `job` ne fait que calculer ou attendre.** Il lit ce dont il a besoin **avant** (variables
  locales capturées), et **renvoie** ce que `on_done` appliquera.
- **Tout ce qui change l'écran va dans `on_done` / `on_error`** : Observable, navigation.

#### `watch` : suivre une valeur qui ne vous appartient pas

**Le problème.** Un service partagé (le lobby) vit pendant toute l'application ; un écran, lui,
est créé puis jeté. Si le view model fait un `subscribe` direct sur un Observable du service :

```python
service.party_state.subscribe(self._on_party)   # à éviter dans un view model
```

le service garde une référence vers `self._on_party`, donc vers le view model. Après la fermeture
de l'écran, le view model reste en vie **et son callback est toujours appelé** : il peut naviguer
alors que le joueur est déjà ailleurs. Il faudrait garder chaque `Subscription` et penser à
l'annuler.

**Ce que fait `watch`.** C'est un `subscribe` dont l'abonnement est rangé dans le groupe :

```python
self.tasks.watch(service.party_state, self._on_party)
```

Quand l'écran disparaît, `ComposedView.dispose()` appelle `vm.tasks.cancel()` : tous les
abonnements sont annulés d'un coup, le service ne référence plus le view model.

Par défaut (`now=True`), le callback reçoit aussi **tout de suite** la valeur actuelle. Avec
`now=False`, il ne reçoit que les changements suivants : voir `later` juste après.

Utilisé par [`HomeViewModel`](../view_models/HomeViewModel.py) (groupe, partie prête, connexion),
[`NewGameViewModel`](../view_models/NewGameViewModel.py) et
[`LoadGameViewModel`](../view_models/LoadGameViewModel.py) (groupe, partie prête), et
[`ProfilePopupViewModel`](../view_models/ProfilePopupViewModel.py) (invitation, sortie du groupe).

#### `later` : attendre que l'écran soit construit

**Le problème.** Le view model est créé **pendant que le `NavigationManager` construit l'écran**
(`__init__` de la vue, puis `compose()`, placement, premier dessin). Or le lobby a peut-être
**déjà** quelque chose à dire : le chef a ouvert l'écran Nouvelle partie pendant que l'invité
était dans les paramètres, et l'invité doit l'y suivre dès son retour au menu. Appeler le
callback dans le `__init__` ferait un `goto` au milieu d'un autre `goto` : l'écran serait
remplacé avant même d'être fini.

C'est aussi pour cela que `watch(now=True)` ne convient pas quand le callback navigue.

**Ce que fait `later`.** Il dépose le callback dans `MainThreadExecutor` : la boucle l'exécute à
**l'image suivante**, quand l'écran est entièrement construit. Juste avant, il vérifie que le
groupe n'est pas annulé : si l'écran a été fermé entre-temps, rien ne se passe.

**`watch(now=False)` et `later` vont ensemble** :

| Ce qu'il faut traiter | Outil |
|---|---|
| ce que le service dira **plus tard** | `tasks.watch(source, callback, now=False)` |
| ce que le service dit **déjà** | `tasks.later(lambda: callback(source.value))`, une fois |

```python
# HomeViewModel.__init__
self.tasks.watch(service.party_state, self._on_party, now=False)
self.tasks.watch(service.game_ready, self._on_game_ready, now=False)
self.tasks.later(lambda: self._on_party(self.party_service.party))
```

Utilisé par [`HomeViewModel`](../view_models/HomeViewModel.py),
[`NewGameViewModel`](../view_models/NewGameViewModel.py) et
[`LoadGameViewModel`](../view_models/LoadGameViewModel.py).

`later` sert aussi pour **un callback appelé depuis un autre thread.** Le serveur de jeu annonce
un nouvel état depuis le thread de sa connexion (`set_on_state_updated`). `later` peut être appelé
depuis n'importe quel thread : l'état est appliqué à l'image suivante, sur le thread de la boucle,
et oublié si l'écran (ou le popup) a été fermé entre-temps.

```python
# GameViewModel.__init__ (et EndGameViewModel, le popup de la fin de la partie)
game_manager.set_on_state_updated(lambda: self.tasks.later(self.commands.on_network_update))
```

#### `child` : les tâches d'un popup

**Le problème.** Le popup de profil a son propre view model, qui fait lui aussi des `watch` sur le
lobby :

```python
self.tasks.watch(self.party_service.invite_state, self._on_invite_state, now=False)
```

Le lobby vit pendant toute l'application : tant que cet abonnement n'est pas annulé, il appelle
`_on_invite_state`. Un popup oublié réagirait donc encore aux messages du lobby (il modifierait
`session.partner`, rappellerait le menu par `on_closed`…) alors que le joueur est sur un autre
écran. Ses `watch` doivent s'arrêter dans deux cas :

- le popup **se ferme**, alors que le menu reste ouvert ;
- l'**écran entier** disparaît, alors que le popup est encore ouvert.

Avec `vm.tasks` directement, le premier cas échoue : on ne peut pas arrêter le popup sans arrêter
l'écran. Il faut donc un groupe à part pour le popup.

**Ce que fait `child`.** Il crée un groupe que le parent connaît : annuler le parent annule
l'enfant, mais l'enfant peut être annulé seul. C'est le parent qui le crée, parce qu'il le retient
dans sa liste pour l'annuler avec lui :

```python
def child(self) -> Tasks:
    child = Tasks()
    self._children.append(child)   # le parent retient l'enfant…
    return child

def cancel(self) -> None:
    ...
    for child in self._children:   # …pour l'annuler avec lui
        child.cancel()
```

```
vm.tasks (HomeViewModel)            ← annulé par dispose() de l'écran
 ├─ watch party_state, game_ready, connected
 └─ child (ProfilePopupViewModel)   ← annulé à la fermeture du popup, OU avec le parent
     └─ watch invite_state, leave_state
```

**Pourquoi le popup reçoit ses `tasks` en paramètre.** Le view model du popup ne connaît pas celui
de l'écran : il ne peut pas se rattacher tout seul à son groupe. Sans paramètre, il crée un
`Tasks()` indépendant, que personne d'autre ne connaît (`self.tasks = Tasks() if tasks is None
else tasks`). C'est donc l'écran qui crée le groupe enfant et le lui donne à l'ouverture :

```python
# HomeViewModel.activate_profile : ouverture du popup
ProfilePopupViewModel(..., tasks=self.tasks.child())
#   1. self.tasks.child() : le menu crée un groupe et le retient comme son enfant ;
#   2. le popup range ses watch sur le lobby dans ce groupe ;
#   3. quand le menu s'arrête, self.tasks.cancel() annule aussi ce groupe.

# ProfilePopupViewModel._close : fermeture
self.tasks.cancel()   # le popup ne suit plus le lobby ; le menu, si
```

**Et `PopupHost` ?** Le second cas (l'écran disparaît) est aussi couvert par la vue. Il y a donc deux
mécanismes, un de chaque côté :

```
Côté vue (PopupHost)                         Côté view model (child)
HomeView.dispose()                           HomeView.dispose()
 → root.dispose()   (tous les nodes)          → home_vm.tasks.cancel()
   → PopupHost.on_disposed()                    → annule ses enfants
     → ProfilePopupView.dispose()                 → popup_vm.tasks.cancel()  ✔
       → popup_vm.tasks.cancel()  ✔
```

- **Côté vue** : ça ne marche que si le popup est affiché par un `PopupHost` (voir
  [Les PopupView](#les-popupview)).
- **Côté view model** : la vue n'y est pour rien. C'est `HomeViewModel` qui a créé le groupe du
  popup, c'est lui qui l'arrête en s'arrêtant. La règle « quand le menu s'arrête, son popup aussi »
  est vraie dans le view model lui-même : même sans vue (les tests du view model annulent
  directement `vm.tasks`, il n'y a pas de `PopupHost`), ou si une vue affichait le popup autrement.

Dans le jeu, les deux s'appliquent : le second `cancel()` ne fait rien, le groupe est déjà annulé.
`child` est la ceinture en plus des bretelles, pour une dizaine de lignes.

### Un service partagé qui reçoit des messages : le lobby

Le lobby ([`IPartyService`](../shared/IPartyService.py)) vit plus longtemps que les écrans, et ses
messages arrivent dans le thread du WebSocket. Il y a donc deux cas :

| Dans le lobby | Outil |
|---|---|
| Un message du serveur (invitation reçue, groupe modifié, partie prête) | le service le confie à `MainThreadExecutor.call_soon`, puis met à jour **ses** Observable (`party_state`, `invites`, `game_ready`, `invite_state`, `leave_state`, `connected`) |
| Une action bloquante (`leave_party_and_wait`, `launch_game`) | `tasks.run(service.leave_party_and_wait, on_done)` : elle ne modifie pas l'état du service, elle peut tourner dans un thread |
| Le view model affiche l'état du lobby | `computed` / `.map` sur les Observable du service (`HomeViewModel.invite`) |
| Le view model réagit à un message (rejoindre la partie ouverte par le chef) | `tasks.watch(service.game_ready, callback, now=False)` |

Le service **garde** l'état : une invitation reçue pendant que le joueur est dans les paramètres
reste dans `service.invites`, et le menu l'affiche dès qu'il se lie à cette valeur.

Le view model suit donc le lobby avec `watch(now=False)` + `later`, et un popup reçoit
`tasks.child()` (voir [`later`](#later--attendre-que-lécran-soit-construit) et
[`child`](#child--les-tâches-dun-popup)).

Le code qui lit le lobby quand il en a besoin (sans s'abonner) garde les raccourcis `service.party`,
`service.game_ready_event`, `service.invite_status`, `service.leave_status` : ils lisent et
modifient la valeur des Observable (et préviennent donc ceux qui les suivent).

### Tester

`Tasks.start_thread` lance le thread : les tests le remplacent pour décider du moment où la
requête « répond », puis appellent `MainThreadExecutor.run_pending()` comme la boucle du jeu :

```python
@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], None]]:
    started: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(started.append))
    return started

def test_the_answer_opens_the_menu(jobs: list[Callable[[], None]]) -> None:
    vm.submit()
    assert vm.sending.value            # la requête attend
    jobs[0]()                          # l'API répond (le thread se termine)
    MainThreadExecutor.run_pending()   # la boucle du jeu applique la réponse
    assert not vm.sending.value
```

Le [`conftest.py`](../../../tests/conftest.py) des tests vide la file avant chaque test
(`MainThreadExecutor.clear()`) et remplace le lobby partagé par un `FakePartyService` : aucun test
n'ouvre de connexion. Pour simuler un message du lobby, on modifie directement ses Observable
(`lobby.party = {...}`, `lobby.receive_invite(...)`), comme le fait le service sur le thread de la
boucle.

---

## Les nodes

Toutes les briques héritent de [`Node`](Node.py). Un écran est un arbre de nodes, comme des
boîtes rangées dans d'autres boîtes. L'arbre de l'écran de la partie, menu pause ouvert :

```mermaid
flowchart TD
    Root["RootNode"] --> Screen["Decor<br/>(plein écran)"]
    Screen --> Game["Row<br/>la carte, les panneaux, les boutons"]
    Screen --> D["Dynamic<br/>← vm.pause_menu"]
    D --> H["PopupHost<br/>veil=True"]
    H --> HN["Node"]
    HN --> V["Veil<br/>jeu assombri"]
    HN --> Al["Align<br/>au centre"]
    Al --> Pop["Panel<br/>400×300"]
    Pop --> Col1["Column<br/>(haut)"]
    Pop --> Col2["Column<br/>(bas)"]
    Pop --> Sc["Shortcut<br/>Échap → resume"]
    Col1 --> T["Label<br/>« Pause »"]
    Col1 --> M["Label<br/>message ← vm.message"]
    Col2 --> Sp["Spacer"]
    Col2 --> B1["ButtonNode<br/>Reprendre"]
    Col2 --> B2["ButtonNode<br/>Sauver et quitter"]
    Col2 --> B3["ButtonNode<br/>Quitter"]
```

Les enfants sont dessinés **par-dessus** leur parent, dans l'ordre de la liste : ici le voile
passe au-dessus du jeu, et la popup au-dessus du voile.

### Cycle de vie d'une node

Dans cette liste, `self` est la node dont on parle.

1. **Construction** : `Node(children=[...], width=..., height=..., visible=...)`.
   - Les enfants sont rangés dans `self.children` (`add`).
   - `width` / `height` sont la taille **souhaitée** ; `None` veut dire « je prends la place
     qu'on me donne ».
   - `bind_prop(...)` abonne `self` aux données qu'elle affiche et applique tout de suite leur
     valeur actuelle.
   - À ce moment, `self` n'est pas encore dans une vue (`self.root` vaut `None`) :
     `invalidate()` et `invalidate_layout()` ne font rien.
2. **Attachement** : la vue met l'arbre sous un `RootNode` (`RootNode(compose())`).
   `root.attach` donne la racine à `self` et à tous ses descendants, et retient les nodes
   animées.
3. **Premier placement** : `root.arrange(rectangle de l'écran)` place tout l'arbre, de la racine
   vers les feuilles (voir [Placement](#placement-layout)). Tout l'écran sera dessiné.
4. **Pendant l'affichage**, selon ce qui arrive :
   - **une donnée suivie change** : le setter de `self` modifie son état puis appelle
     `self.invalidate()`. Sa zone sera renvoyée à l'écran ;
   - **`self.visible` change** : `self.invalidate_tree()` avant et après le changement (ce
     qu'elle dessinait, puis ce qu'elle dessine). Si le parent de `self` est une `Column` ou une
     `Row`, il replace ses enfants (`invalidate_layout`) ;
   - **un enfant est ajouté** (`self.add(child)`) : l'enfant est attaché à la racine et
     `self.invalidate_layout()` est appelé ;
   - **un événement arrive** : `self.handle_event(event)` (pour la souris, seulement si
     `self.interactive`) ; voir [Événements](#événements-souris-et-clavier) ;
   - **la souris entre ou sort** : `self.set_hovered(...)` puis `self.on_hover_changed()`
     (seulement si `self.interactive`) ;
   - **à chaque image** : `self.update(dt_ms)`, seulement si `self.animated` et visible ;
   - **la fenêtre change de forme** : `self.arrange(nouveau rectangle)` est rappelé. L'état de
     `self` (texte, survol…) est gardé.
5. **Retrait** (seulement par `Dynamic`, quand son contenu est reconstruit) :
   `self.invalidate_tree()` (sa zone sera effacée), `self.dispose()`, puis `root.detach(self)`.
   `self` n'est plus animée, survolée ni capturée.
6. **Fin** : quand la vue est remplacée, `ComposedView.dispose()` appelle `root.dispose()`.

Dans les deux cas, `dispose()` parcourt `self` et tous ses descendants : il annule les abonnements
de chaque node, puis appelle son `on_disposed()`. **`dispose()` n'est appelé que sur le haut du
sous-arbre** : une node qui doit libérer autre chose que ses abonnements remplace `on_disposed()`,
pas `dispose()` (`PopupHost` y libère sa `PopupView`).

#### Lier une propriété à une donnée : `Prop`, `bind`, `bind_prop`

Une propriété de node est un `Prop[T]` : **soit une valeur fixe, soit un `Readable` à suivre**.

```python
Label(theme, "Pause", ...)                                  # texte fixe
Label(theme, vm.message.map(self._message_text), ...)       # texte qui suit le view model
ButtonNode(theme, "OK", vm.confirm, visible=vm.confirming)  # visible tant que vm.confirming.value
```

`visible` est une `Prop[bool]` de toutes les nodes : on montre ou cache une partie de l'écran en
la liant au view model.

Dans la node, `bind_prop(prop, setter)` gère les deux cas :

```mermaid
flowchart LR
    P{"prop est un<br/>Readable ?"}
    P -- non --> F["setter(prop)<br/>une seule fois"]
    P -- oui --> B["bind(prop, setter)"]
    B --> S1["s'abonne :<br/>setter(nouvelle valeur)<br/>à chaque changement"]
    B --> S2["setter(prop.value)<br/>tout de suite"]
```

L'abonnement est gardé dans la node et annulé par `dispose()`.

### Placement (layout)

Le placement part de la racine et descend vers les feuilles. Voici le code de `Node`, du point
de vue de `self`, la node qu'on place :

```python
def arrange(self, rect: Rect) -> None:     # appelé par le parent de self
    self.rect = Rect(rect)                 # 1. self prend le rectangle qu'on lui donne
    self.on_arranged()                     # 2. « on vient de me placer » (rien par défaut)
    self.layout_children()                 # 3. self place ses enfants

def layout_children(self) -> None:         # par défaut :
    for child in self.children:
        child.arrange(self.rect)           # chaque enfant reçoit tout le rectangle de self,
                                           # et refait 1, 2, 3 à son tour
```

- Par défaut (`Node.layout_children`), **chaque enfant prend tout le rectangle de `self`** : ils
  sont empilés les uns sur les autres.
- Les conteneurs remplacent `layout_children` :
  - `Column` : de haut en bas. Un enfant avec une hauteur la garde ; ceux **sans** hauteur se
    partagent le reste (un `Spacer()` pousse donc les suivants vers le bas). Les enfants
    cachés ne prennent pas de place.
    `max_fill_height` limite la hauteur de ces enfants (les boutons du menu principal grandissent
    avec l'écran jusqu'à leur hauteur normale).
  - `Row` : la même chose de gauche à droite (les largeurs à la place des hauteurs).
  - `Align` : place son enfant au centre, sur un bord ou dans un coin (`anchor`).
- Un enfant n'est **jamais plus grand** que la place disponible dans les directions où le
  conteneur ne l'empile pas :
  - `Align` limite sa largeur et sa hauteur :
    `Align(Column(width=560), anchor="top", margin=Insets.all(32))` donne une colonne de
    560 pixels, ou moins sur un petit écran ;
  - `Column` limite sa largeur, `Row` sa hauteur ;
  - en revanche, une hauteur fixe dans une `Column` (ou une largeur fixe dans une `Row`) est
    gardée telle quelle : trop d'enfants débordent du conteneur.
- Les tailles ne dépendent **jamais** du contenu : un texte qui change ne fait jamais replacer
  quoi que ce soit.

#### Quand le placement est-il refait ?

**Pas à chaque rafraîchissement** : seulement quand la forme de l'écran change, ou quand une node
le demande pour **ses propres enfants**.

| Quand | Ce qui est replacé |
|---|---|
| ouverture de la vue | tout l'arbre (`root.arrange`) |
| la fenêtre change de forme (`ComposedView.resize`) | tout l'arbre |
| `self.invalidate_layout()` | seulement les enfants de `self` (`self.layout_children()`), juste avant le prochain envoi à l'écran |

`self.invalidate_layout()` est appelé tout seul :

- par `self.add(child)`, quand un enfant est ajouté pendant l'affichage ;
- sur une `Column` ou une `Row` quand un de ses enfants apparaît ou disparaît (`visible`) : les
  autres prennent ou rendent sa place (c'est l'attribut de classe `packs_children = True`). Sous
  un autre conteneur, cacher un enfant ne replace rien ;
- `Dynamic` ne demande rien à son parent : il place seulement son nouveau contenu dans son propre
  rectangle.

Plusieurs demandes pendant le même événement sont regroupées : chaque node concernée replace ses
enfants une seule fois (`RootNode.take_dirty`).

### Dessin et zones à rafraîchir

Une node **ne dessine jamais à l'écran d'elle-même**. Quand elle change, elle appelle
`invalidate()`, qui veut dire « ma zone (`bounds()`) doit être renvoyée à l'écran ».
La racine note ces zones, et la vue les envoie à l'écran après chaque événement et chaque image.

```mermaid
sequenceDiagram
    actor J as Joueur
    participant V as ComposedView
    participant R as RootNode
    participant B as ButtonNode
    participant VM as View model
    participant O as Observable
    participant L as Label
    participant E as Écran

    J->>V: clic
    V->>R: dispatch_event(event)
    R->>B: handle_event(event)
    B->>VM: on_click() → save_and_exit()
    VM->>O: message.value = SAVE_FAILED
    O->>L: set_text("Sauvegarde impossible")
    L->>R: invalidate() → add_dirty(zone)
    V->>R: take_dirty()
    R-->>V: [zone du Label]
    V->>E: refresh_rects([zone du Label])
```

- `render(surface)` dessine la node (`draw`) puis ses enfants, sauf si elle est cachée.
- `draw(surface)` est vide par défaut : c'est là qu'on met le code pygame.
- `bounds()` vaut `rect` par défaut. On ne l'agrandit que si la node dessine **volontairement**
  en dehors de son rectangle (le `MenuButton` pour ses épées). C'est à éviter : ce qui dépasse
  risque d'écraser une autre node ou d'être écrasé par elle, et n'est pas renvoyé à l'écran. Le
  `Label` et le `ButtonNode` coupent donc leur texte à leur bord (`surface.set_clip`) : un texte
  coupé signale un texte trop long ou un rectangle trop petit.
- `invalidate_tree()` invalide ce que dessinent la node et ses descendants visibles. Seules les
  nodes qui remplacent `draw` comptent : un `Align` plein écran ne dessine rien, il ne fait pas
  redessiner tout l'écran. C'est ce qu'on utilise quand une node apparaît ou disparaît.

> À savoir : quand des zones ont changé, tout l'arbre est **redessiné en mémoire** (`render`) ;
> seul l'envoi à l'écran (`pygame.display.update`) est limité à ces zones. Si rien n'a changé,
> rien n'est ni dessiné ni envoyé.
>
> Le **placement**, lui, n'est pas refait à chaque fois (voir
> [Quand le placement est-il refait ?](#quand-le-placement-est-il-refait-)) : redessiner, c'est
> seulement appeler les `draw` avec les rectangles déjà calculés.
>
> Ce que coûte une image (en ms, médianes ; deux nombres : menus / partie). Mesuré dans une vraie
> fenêtre X11, avec pygame-ce 2.5.8, sur un cœur rapide d'un Intel Raptor Lake, à 60 images par
> seconde comme le jeu, les étapes l'une après l'autre dans la même image :
>
> | fenêtre (canvas) | dessin de l'arbre | mise à l'échelle | un bouton change : envoi d'une zone 120x40 | total (`refresh_rects`) | toute la fenêtre : envoi | total (`refresh`) |
> |---|---|---|---|---|---|---|
> | 600x466 (600x466) | 0,35 / 0,75 | 0,2 | 0,09 | 0,67 / 1,03 | 0,18 | 0,76 / 1,15 |
> | 1200x932 (600x466) | 0,36 / 0,77 | 0,7 | 0,14 | 1,20 / 1,60 | 0,52 | 1,60 / 1,95 |
> | 1920x1011 (885x466) | 0,40 / 0,94 | 1,2 | 0,16 | 1,77 / 2,28 | 0,85 | 2,43 / 3,02 |
>
> - Le **dessin de l'arbre** (`view.draw()`) ne dépend presque pas de la fenêtre : le canvas
>   garde 466 pixels de haut, seule sa largeur suit la forme de la fenêtre.
> - La **mise à l'échelle** (`ResponsiveDisplay`) agrandit **tout** le canvas à la taille de la
>   fenêtre à chaque envoi, même pour une petite zone. C'est elle qui grossit avec la fenêtre :
>   dès 1200x932, c'est la plus grosse part. En petite fenêtre, c'est le dessin de l'arbre.
> - **Envoyer seulement les zones changées est rentable** : une zone coûte 0,1 à 0,16 ms, toute la
>   fenêtre jusqu'à 0,85 ms ; en 1920x1011, une image où un bouton change coûte 0,7 ms de moins.
> - Au pire, une image coûte environ 3 ms sur les 16,6 ms d'une image à 60 fps.
> - Les étapes coûtent un peu plus l'une après l'autre que mesurées seules : la mise à l'échelle
>   écrit toute la fenêtre, ce qui chasse du cache ce dont le dessin a besoin, et l'envoi lit des
>   pixels qui viennent d'être écrits. Mesurées ainsi, elles s'additionnent au total.
>
> Pourquoi ne pas redessiner seulement les zones changées ? Dessiner tout l'arbre prend moins de
> 0,5 ms pour les menus, et de 0,75 à 0,95 ms pour la partie (voir le tableau). Et limiter le
> dessin à une zone (`set_clip`) n'est pas fiable : avec pygame-ce 2.5.8, les contours
> (`draw.rect` avec une épaisseur) et les lignes lissées (`draw.aaline`) ne donnent pas les mêmes
> pixels avec et sans zone, ce qui laisse des défauts au bord des zones (voir
> `ComposedView.refresh_rects`). Si un écran devient lent à dessiner, on pourra ne dessiner que les
> nodes qui touchent une zone changée, sans `set_clip`.

**Si seule une partie de la node change**, ne réécrivez pas `invalidate()`. Découpez plutôt la
node en enfants (chaque partie qui change seule devient sa propre node, comme les panneaux de la
partie : voir [L'écran de la partie](#lécran-de-la-partie)), ou, en dernier recours,
indiquez la zone vous-même avec `self.root.add_dirty(zone)` : c'est ce que fait la carte de la
partie ([`GameMap`](game/GameMap.py)), qui ne renvoie que les cases d'une entité qui
bouge et celles dont le voile change.

Pour voir ce qui est redessiné : **F3** dans l'app (ou `OCD_DEBUG_REDRAW=1`).

### Événements (souris et clavier)

C'est `RootNode.dispatch_event` qui distribue les événements :

```mermaid
flowchart TD
    E["événement pygame"] --> T{"événement souris<br/>avec une position ?"}

    T -- "non (touche…)" --> K["dispatch(event)<br/>proposé à chaque node,<br/>de la plus haute à la plus basse"]
    K --> K2{"une node<br/>renvoie True ?"}
    K2 -- oui --> STOP1["consommé"]
    K2 -- non --> IGN["ignoré"]

    T -- oui --> H["si MOUSEMOTION :<br/>mise à jour du survol"]
    H --> CAP{"une node a<br/>capturé la souris ?"}
    CAP -- oui --> CN["captured.handle_event(event)"]
    CAP -- non --> HT["hit_test(position)<br/>node interactive la plus haute<br/>sous la souris"]
    HT --> HE{"node.handle_event(event)<br/>renvoie True ?"}
    HE -- oui --> STOP2["consommé"]
    HE -- non --> P["node = node.parent<br/>(l'événement remonte)"]
    P --> HE
```

- **`interactive = True`** : seules ces nodes sont trouvées par `hit_test`. Une node non
  interactive (un `Label`…) laisse passer la souris vers ce qu'il y a dessous.
- **La remontée vers le parent** : la node sous la souris n'est pas forcément celle qui veut
  l'événement. Par exemple, la molette sur un bouton dans une liste défilante : le bouton
  renvoie `False`, l'événement remonte jusqu'à la liste, qui défile.
- **La molette** : pygame-ce lui donne la position de la souris (`pos`, en pixels de la fenêtre,
  convertie vers le canvas par `ResponsiveDisplay.map_event` comme les autres événements souris).
  Sans `pos` (un événement créé à la main), la racine l'envoie là où la souris a été vue pour la
  dernière fois.
- **L'ordre des enfants** est aussi celui des touches : un événement sans position est proposé
  d'abord au **dernier** enfant. Un popup placé après le `Shortcut(Échap, quitter)` de l'écran
  reçoit donc Échap en premier.
- **Le survol** : la racine retient la node survolée et appelle `set_hovered(True/False)` quand
  la souris entre ou sort ; la node reçoit `on_hover_changed()`. Le survol est aussi recalculé
  après un nouveau placement, l'apparition d'un popup, et quand une node apparaît ou disparaît
  (`visible`), au cas où une node serait passée sous la souris (ou n'y serait plus).
- **La capture** (`root.capture(node)`) envoie tous les événements souris à une node, où que
  soit la souris : c'est fait pour le glisser-déposer (les dés de la partie,
  [`DiceLayer`](game/DiceLayer.py)). `root.capture(None)` pour arrêter.
- **Les animations** : `self.animated = True` pour recevoir `update(dt_ms)` à chaque image.
  Seules les nodes animées et visibles sont appelées.

### Nodes disponibles

**Pour ranger les autres** (dossier `ui/`) :

| Node | Rôle |
|---|---|
| [`Node`](Node.py) | le conteneur de base : chaque enfant prend tout son rectangle (ils sont superposés) ; sert aussi à cacher un groupe (`Node(children=[...], visible=vm.x)`) |
| [`Column`](Column.py) | empile ses enfants de haut en bas (`gap`, `padding`, `max_fill_height`) |
| [`Row`](Row.py) | range ses enfants de gauche à droite (`gap`, `padding`) |
| [`Align`](Align.py) | place un enfant au centre, sur un bord ou dans un coin (`anchor`, `margin`) |
| [`Spacer`](Spacer.py) | un espace vide ; sans hauteur dans une `Column` (ou sans largeur dans une `Row`), prend le reste |
| [`Insets`](Insets.py) | des marges (ce n'est pas une node, on le passe à `padding` / `margin`) |

**Visibles ou interactives** (dossier `ui/controls/`) :

| Node | Rôle | Props |
|---|---|---|
| [`Decor`](controls/Decor.py) | le fond des écrans plein écran (charbon et cadre décoré), sous son contenu | — |
| [`Label`](controls/Label.py) | une ligne de texte, centrée ou contre un bord (`align`) ; avec `min_size`, un texte trop large est écrit plus petit ; `antialias=True` lisse le texte | `text`, `color` |
| [`Paragraph`](controls/Paragraph.py) | un texte sur plusieurs lignes, coupé à la largeur, centré ou en haut (`valign`) | `text` |
| [`ButtonNode`](controls/ButtonNode.py) | un bouton, avec une `icon` éventuelle | `label`, `enabled`, `selected` |
| [`TextField`](controls/TextField.py) | un champ de saisie ; il prévient le view model (`on_type`, `on_erase`, `on_submit`, `on_focus`), qui décide du texte (longueur, mot de passe masqué) | `text`, `focused`, `placeholder` |
| [`ListBox`](controls/ListBox.py) | des lignes (des `Node` données par la vue, reconstruites quand `items` change) qui défilent à la molette ; chaque ligne gère son clic ; `row_height` fixe (autant de lignes que possible) ou `rows` fixe (lignes plus petites sur un écran court) | `items` |
| [`TextRow`](controls/TextRow.py) | une ligne de texte pour une `ListBox`, surlignée si `selected`, `on_click` au clic | — |
| [`ScrollBar`](controls/ScrollBar.py) | la barre de défilement de la `ListBox` qu'on lui donne (à placer à côté, dans une `Row`) : clic sur la piste, glisser de la poignée, molette ; rien n'est dessiné tant que tout tient | — (suit la position de la `ListBox`) |
| [`Panel`](controls/Panel.py) | un panneau au cadre `PixelFrame` (tableau, ligne des paramètres, popup) ; `blocks_mouse=True` pour que les clics ne passent pas dessous | `border` |
| [`Picture`](controls/Picture.py) | une image, non redimensionnée | `surface` |
| [`Veil`](controls/Veil.py) | un voile sombre sur l'écran, sous un popup (c'est celui de `PopupHost(view, veil=True)`) | `visible` |
| [`Shortcut`](controls/Shortcut.py) | une ou plusieurs touches liées à une action (invisible) | — |
| [`Loading`](controls/Loading.py) | le voile de chargement : un `Modal` fait de nodes (`Veil`, `Panel`, `Label`) qui assombrit l'écran et affiche un message ; tant qu'il est visible, rien en dessous ne reçoit d'événement | `message`, `visible` |
| [`Modal`](controls/Modal.py) | une couche invisible sous un popup, ou seule (`Modal(visible=...)`) : ce qui est dessous ne réagit plus | — |
| [`PopupHost`](controls/PopupHost.py) | place une [`PopupView`](#les-popupview) au centre, sur un `Modal` (et sur un `Veil` avec `veil=True`), et la libère quand elle quitte l'arbre | — |
| [`Dynamic`](controls/Dynamic.py) | un contenu reconstruit quand une valeur du view model change | la valeur |
| [`Ticker`](controls/Ticker.py) | appelle une fonction à chaque image (invisible) | — |

La plupart acceptent aussi `visible` ; ce n'est pas le cas d'`Align`, `Decor`, `Picture`,
`Shortcut`, `Ticker`, `Dynamic` et `PopupHost`. Pour cacher l'une d'elles selon le view model,
on la met dans une `Node(children=[...], visible=vm.x)`.

Les nodes propres à un écran sont dans un dossier à son nom, ici, et ses popups dans le même
dossier sous [`../views/`](../views/) :

| Écran | Ses nodes | Ses popups |
|---|---|---|
| menu principal | [`home/`](home/) : `MenuButton`, `PartyProfiles` et ses `ProfileBadge` / `ProfileIcon` | [`../views/home/`](../views/home/) : `ProfilePopupView`, `InvitePopupView` |
| chargement | [`load_game/`](load_game/) : `SaveRow` | [`../views/load_game/`](../views/load_game/) : `DeleteSavePopupView` |
| partie | [`game/`](game/) : la carte, les panneaux, les dés… (voir [L'écran de la partie](#lécran-de-la-partie)) | [`../views/game/`](../views/game/) : `PauseMenuPopupView`, `EndLevelPopupView`, `EndGamePopupView` |

### Popups, chargement, animations

L'arbre est construit une fois. Trois nodes couvrent ce qui change de forme ou dans le temps :

- **Un popup avec son propre view model** : c'est une [`PopupView`](#les-popupview). Le view
  model de l'écran expose `Readable[PopupViewModel | None]`, et la vue le confie à `Dynamic`, qui
  construit un `PopupHost` autour du popup. Quand la valeur change, l'ancien popup est libéré et le
  nouveau construit et placé ; seuls leurs pixels sont redessinés.

  ```python
  Dynamic(vm.profile_popup, lambda popup: None if popup is None else PopupHost(ProfilePopupView(theme, popup)))
  ```

  Pour une partie qui garde sa forme, `visible` suffit (les boutons de confirmation de
  `AdminUsersView`).
- **Une requête en cours** : `Loading(theme, message, visible=vm.sending)`, en **dernier** enfant.
- **Quelque chose qui dépend du temps** (des points d'attente animés, un délai dépassé) :
  `Ticker(vm.tick)`, qui reçoit `dt_ms` à chaque image. **Pas pour attendre une réponse** : une
  requête passe par `Tasks`, qui prévient le view model quand elle a fini (voir
  [Travail en arrière-plan](#travail-en-arrière-plan--mainthreadexecutor-et-tasks)).

### L'écran de la partie

[`GameView`](../views/GameView.py) est l'écran qui change le plus : à chaque clic, à chaque pas
d'un bot et à chaque état du serveur de jeu. Il suit les mêmes règles que les menus :

- **Le view model publie, les nodes comparent.** Après chaque changement,
  `GameScreen.refresh()` réécrit ce que l'écran montre (la carte, le monstre, le joueur, le
  partenaire, les boutons : [`view_models/game/model`](../view_models/game/model/)) ; seul ce qui a
  changé est redessiné.
- **Les panneaux** (le monstre, le joueur, le partenaire) sont découpés en petites nodes, pour
  qu'un changement ne renvoie à l'écran que ce qu'il touche. Le panneau ne dessine lui-même que ce
  qui ne change jamais (le fond, et pour chaque carte de stat, [`StatCard`](game/StatCard.py), son
  cadre et son icône) ; chaque valeur est un `Label` qui suit sa partie de la donnée publiée
  (`info.map(lambda player: str(player.total_stats[index]))`), et chaque case d'un dé sa propre
  node. Un nouveau tour ne renvoie que la ligne du tour, des dés donnés aux stats que le bas de
  leurs cartes.
- **La carte** ([`GameMap`](game/GameMap.py)) ne renvoie à l'écran que les cases qui
  changent (voir [Dessin et zones à rafraîchir](#dessin-et-zones-à-rafraîchir)), et cesse de
  suivre les entités de la partie quand l'écran disparaît (`GameView.dispose`).
- **Les dés** ([`DiceTrayViewModel`](../view_models/DiceTrayViewModel.py), sans pygame) roulent
  au rythme d'un `Ticker` ; [`DiceLayer`](game/DiceLayer.py) les dessine par-dessus les
  panneaux et les fait glisser avec `root.capture`.
- **Les bots** jouent aux tops d'un minuteur pygame, sans sondage : la node invisible
  [`BotTimer`](game/BotTimer.py) règle le minuteur sur `vm.bot_delay` (0 l'arrête, comme la
  fermeture de l'écran) et appelle `vm.on_bot_step` à chaque top. Elle est le **dernier** enfant de l'écran : un popup
  prend les événements de l'écran, mais pas les tops (le bot choisit sa récompense dans le popup
  de la fin du niveau). C'est `on_bot_step` qui ne fait rien pendant la pause ou la fin de la
  partie.
- **Les popups** (le menu pause, les récompenses de la fin du niveau, la fin de la partie) sont
  des [`PopupView`](#les-popupview) : `GamePopups` publie leur view model (`pause_menu`,
  `end_level`, `end_game`) et l'écran les montre avec `PopupHost(..., veil=True)`, par-dessus la
  partie assombrie, qui reste vivante dessous. Une récompense choisie ferme son popup, et l'écran
  passe au niveau suivant sans être recréé.
- **Les états du serveur** passent par `tasks.later` (voir
  [`later`](#later--attendre-que-lécran-soit-construit)).

### Créer une node

Ce qu'on remplace selon le besoin :

| Je veux… | Je fais |
|---|---|
| dessiner quelque chose | remplacer `draw(surface)` |
| suivre une donnée du view model | `bind_prop(prop, setter)` dans le constructeur ; le setter appelle `invalidate()` |
| réagir au clic | `interactive = True` et remplacer `handle_event(event)` (renvoyer `True` si consommé) |
| changer d'aspect au survol | remplacer `on_hover_changed()` et appeler `invalidate()` |
| ranger des enfants (conteneur) | remplacer `layout_children()` |
| savoir quand j'ai été placée | remplacer `on_arranged()` |
| être animée | `self.animated = True` et remplacer `update(dt_ms)` |
| dessiner hors de mon rectangle | remplacer `bounds()` |
| libérer autre chose que mes abonnements en quittant l'arbre | remplacer `on_disposed()` |

**Exemple : une barre de vie qui suit le view model**

```python
import pygame
from pygame.rect import Rect
from pygame.surface import Surface

from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop


class HealthBar(Node):
    def __init__(self, theme: Theme, hp: Prop[int], max_hp: int,
                 *, width: int | None = None, height: int = 12) -> None:
        super().__init__(width=width, height=height)   # 1. toujours en premier
        self._theme = theme                            # 2. les attributs utilisés par set_hp…
        self._max = max_hp
        self._hp = -1
        self.bind_prop(hp, self.set_hp)                # 3. …AVANT bind_prop (il appelle set_hp tout de suite)

    def set_hp(self, hp: int) -> None:
        if hp != self._hp:                             # rien à faire si rien n'a changé
            self._hp = hp
            self.invalidate()

    def draw(self, surface: Surface) -> None:          # dessiner uniquement dans self.rect
        pygame.draw.rect(surface, self._theme.FER_NOIR, self.rect)
        filled = Rect(self.rect)
        filled.width = self.rect.width * max(0, self._hp) // self._max
        pygame.draw.rect(surface, self._theme.ROUGE_HORREUR_CLAIR, filled)
```

`HealthBar(theme, vm.hp, 10)` suit les PV ; `HealthBar(theme, 7, 10)` affiche une valeur fixe.

**Exemple : un conteneur qui range ses enfants en ligne** (une version simplifiée de [`Row`](Row.py), à utiliser telle quelle)

```python
class Row(Node):
    def __init__(self, *, children=(), gap: int = 0, width=None, height=None) -> None:
        self.gap = gap                                 # avant super() : super() ajoute les enfants
        super().__init__(children=children, width=width, height=height)

    def layout_children(self) -> None:
        shown = [c for c in self.children if c.visible]
        if not shown:
            return
        fixed = sum(c.width for c in shown if c.width is not None)
        fillers = [c for c in shown if c.width is None]
        free = max(0, self.rect.width - fixed - self.gap * (len(shown) - 1))
        share = free // len(fillers) if fillers else 0
        left = self.rect.left
        for child in shown:
            w = child.width if child.width is not None else share
            h = self.rect.height if child.height is None else child.height
            child.arrange(Rect(left, self.rect.centery - h // 2, w, h))
            left += w + self.gap
```

Pour une node cliquable, prenez [`ButtonNode`](controls/ButtonNode.py) comme modèle.

---

## Les ComposedView

[`ComposedView`](../views/ComposedView.py) est la classe de base de tous les écrans : c'est elle
que le `NavigationManager` affiche. Une vue qui en hérite n'a qu'une méthode à écrire : **`compose()`**,
qui renvoie son arbre. Tout le reste (`draw`, `handle_event`, `update`, `resize`, `dispose`) est
déjà fait.

```mermaid
classDiagram
    class ComposedView {
        <<abstract>>
        +root RootNode
        +compose()* Node
        +handle_event(event)
        +update(dt_ms)
        +draw()
        +refresh()
        +refresh_rects(rects)
        +resize(screen)
        +dispose()
    }
    class GameView {
        +compose() Node
    }
    class HomeView {
        +compose() Node
    }
    class LoginView {
        +compose() Node
    }
    class RootNode
    ComposedView <|-- GameView
    ComposedView <|-- HomeView
    ComposedView <|-- LoginView
    ComposedView *-- RootNode
```

### Cycle de vie d'une ComposedView

```mermaid
sequenceDiagram
    participant NM as NavigationManager
    participant Old as Vue précédente
    participant V as Nouvelle vue
    participant R as RootNode

    NM->>Old: dispose()
    Note over Old: annule ses abonnements,<br/>ne dessine plus
    NM->>V: __init__(screen, nm, ...)
    Note over V: crée view model, thème…<br/>PUIS super().__init__()
    V->>V: compose()
    V->>R: RootNode(arbre)
    V->>R: arrange(screen.get_rect())
    V->>V: refresh() : premier dessin complet

    loop chaque événement / chaque image
        NM->>V: handle_event(event) / update(dt_ms)
        V->>R: dispatch_event / update
        V->>R: take_dirty()
        R-->>V: zones modifiées
        V->>V: refresh_rects(zones) si besoin
    end

    alt la fenêtre change de forme
        NM->>V: resize(screen)
        V->>R: arrange(nouvel écran)
    end
```

- **`resize(screen)`** : garde le même arbre et le replace sur le nouvel écran ; l'état des nodes
  (texte, survol…) est conservé.
- **`dispose()`** : appelé par le `NavigationManager` **avant** de créer la vue suivante (qui peut
  s'abonner au même view model). Après, la vue ne dessine plus rien, même si un clic de cet
  écran vient d'en ouvrir un autre. Les `tasks` du view model sont annulées : une réponse de
  l'API qui arrive ensuite est ignorée.

### Créer une ComposedView

Il faut trois choses : un view model avec des `Observable`, une vue avec `compose()`, et un
`goto` pour l'ouvrir.

```python
# view_models/CounterViewModel.py
from ocd_app.ui.Observable import Observable

class CounterViewModel:
    def __init__(self, navigation_manager, back_view) -> None:
        self.navigation_manager = navigation_manager
        self.back_view = back_view
        self.count: Observable[int] = Observable(0)    # donnée affichée → Observable

    def increment(self) -> None:
        self.count.value += 1                          # la vue est prévenue toute seule

    def back(self) -> None:
        self.navigation_manager.goto(self.back_view)
```

```python
# views/CounterView.py
import pygame
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.Node import Node
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.views.ComposedView import ComposedView


class CounterView(ComposedView):
    def __init__(self, screen, navigation_manager, view_model) -> None:
        self.theme = navigation_manager.theme          # tout ce dont compose() a besoin…
        self.view_model = view_model
        super().__init__(screen, navigation_manager)   # …AVANT super() (qui appelle compose)

    def compose(self) -> Node:
        theme, vm = self.theme, self.view_model
        return Node(children=[
            Align(
                Column(width=300, height=200, gap=theme.GRID, children=[
                    Label(theme, vm.count.map(lambda n: f"Compteur : {n}"),
                          size=32, color=theme.OS_CLAIR, height=48),
                    ButtonNode(theme, "+1", vm.increment, primary=True),
                    ButtonNode(theme, "Retour", vm.back),
                ]),
                anchor="center",
            ),
            Shortcut(pygame.K_ESCAPE, vm.back),
        ])
```

```python
vm = CounterViewModel(navigation_manager, current_view_factory)
navigation_manager.goto(lambda screen, manager: CounterView(screen, manager, vm))
```

Inutile d'écrire `draw`, `handle_event`, des calculs de position, la gestion du survol ou des
appels à `refresh`.

Si la vue doit faire une vérification avant que l'arbre traite l'événement, elle remplace
`handle_event` et appelle ensuite `super().handle_event(event)` (voir `AdminUsersView`, où un clic
hors du champ de mot de passe lui retire le clavier).

Le view model fait la navigation lui-même (`back()`, la réponse d'une requête qui ouvre l'écran
suivant…) : il
reçoit le `NavigationManager`, et importe les vues **dans** la méthode pour éviter les imports
circulaires. Les boutons appellent ses méthodes directement.

---

## Les PopupView

Un popup qui a son propre view model (le profil et l'invitation du menu principal, la
suppression d'une sauvegarde, le menu pause et les fins de niveau et de partie) est une
[`PopupView`](../views/PopupView.py) : elle se décrit comme une `ComposedView`, avec
**`compose()`** appelée une fois dans `__init__`, mais ce **n'est pas un écran**. Elle ne possède pas
l'affichage et le `NavigationManager` ne la connaît pas. C'est la node
[`PopupHost`](controls/PopupHost.py) qui la relie à l'arbre de l'écran qui l'affiche :

- elle place `view.content` (l'arbre renvoyé par `compose()`) au centre, à sa taille ;
- elle est un `Modal` : l'écran dessous ne reçoit plus rien, ni clic ni touche ;
- avec `veil=True`, elle assombrit l'écran dessous (un `Veil`), qui continue de se dessiner ;
- quand elle quitte l'arbre (le `Dynamic` change de contenu, ou l'écran disparaît), les abonnements
  du popup sont annulés avec l'arbre, puis `view.dispose()` annule les `tasks` de son view model.

```mermaid
classDiagram
    class PopupView~VM~ {
        <<abstract>>
        +theme Theme
        +view_model VM
        +content Node
        +compose()* Node
        +dispose()
    }
    class Modal
    class PopupHost {
        +view PopupView
        +on_disposed()
    }
    PopupView <|-- ProfilePopupView
    PopupView <|-- InvitePopupView
    PopupView <|-- DeleteSavePopupView
    PopupView <|-- PauseMenuPopupView
    PopupView <|-- EndLevelPopupView
    PopupView <|-- EndGamePopupView
    Modal <|-- PopupHost
    Modal <|-- Loading
    PopupHost o-- PopupView
```

```mermaid
flowchart LR
    VM["vm.profile_popup<br/>(ProfilePopupViewModel | None)"] --> D["Dynamic"]
    D -- "construit" --> H["PopupHost"]
    H --> V["ProfilePopupView<br/>compose() → Panel"]
```

Pour créer un popup :

1. son **view model** : son état en `Observable`, ses actions, et un `Tasks` s'il suit un service
   (`tasks.child()` du view model de l'écran, voir [`child`](#child--les-tâches-dun-popup)). Il
   prévient l'écran quand il se ferme (`on_closed`, `on_accepted`…) ;
2. le **view model de l'écran** l'expose dans un `Readable[... | None]` : un `Observable` qu'il
   remplit à l'ouverture (`HomeViewModel.profile_popup`), ou une valeur calculée depuis l'état d'un
   service (`HomeViewModel.invite_popup`, construit par `.map` depuis l'invitation reçue) ;
3. la **`PopupView`** : `compose()` renvoie le panneau du popup, avec sa largeur et sa hauteur ;
4. dans `compose()` de l'écran, un `Dynamic` qui construit le `PopupHost`, **après** le `Shortcut`
   de l'écran (le popup reçoit les touches en premier) ; `veil=True` pour assombrir l'écran.

```python
class ConfirmPopupView(PopupView[ConfirmPopupViewModel]):
    def __init__(self, theme: Theme, view_model: ConfirmPopupViewModel) -> None:
        self.i18n = InternationalisationService.getInstance()  # ce dont compose() a besoin…
        super().__init__(theme, view_model)                    # …AVANT super() (qui appelle compose)

    def compose(self) -> Node:
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        self.confirm_button = ButtonNode(theme, text("confirm"), vm.confirm, primary=True)
        return Panel(theme, blocks_mouse=True, decorative_corners=True, width=380, height=200, children=[
            Column(padding=Insets.all(2 * theme.GRID), children=[
                Label(theme, vm.question, size=2 * theme.GRID, color=theme.OS_CLAIR),
                Row(height=theme.BUTTON_HEIGHT, gap=2 * theme.GRID, children=[
                    self.confirm_button,
                    ButtonNode(theme, text("cancel"), vm.cancel),
                ]),
            ]),
            Shortcut(pygame.K_ESCAPE, vm.cancel),
        ])
```

```python
# compose() de l'écran
Shortcut(pygame.K_ESCAPE, vm.back),
Dynamic(vm.confirm_popup, lambda popup: None if popup is None else PopupHost(ConfirmPopupView(theme, popup))),
```

Les nodes à tester restent des attributs de la `PopupView` (`confirm_button`…) ; on retrouve le
popup affiché par son hôte : `[node.view for node in root.walk() if isinstance(node, PopupHost)]`.

---

## Pièges à éviter

| Piège | Conséquence | À faire |
|---|---|---|
| Initialiser des attributs **après** `super().__init__()` dans une vue ou une `PopupView` | `compose()` a déjà été appelée : `AttributeError` | tout préparer avant `super().__init__()` |
| Remplacer `dispose()` dans une node pour libérer quelque chose | jamais appelé quand la node est sous une autre : `dispose()` ne l'est que sur le haut du sous-arbre | remplacer `on_disposed()` |
| Appeler `bind_prop` avant d'initialiser les attributs utilisés par le setter | le setter est appelé tout de suite : `AttributeError` | `super().__init__()`, puis les attributs, puis `bind_prop` |
| Remplacer l'Observable : `self.count = 5` | les nodes écoutent l'ancien objet, plus rien ne bouge | toujours `self.count.value = 5` |
| Modifier une liste à l'intérieur : `obs.value.append(x)` | la valeur reste « égale » : personne n'est prévenu | affecter une nouvelle liste : `obs.value = [*obs.value, x]` |
| Appeler `invalidate()` même quand rien n'a changé | redessins inutiles | comparer avant (`if text != self._text`) |
| Lire la souris ou dessiner hors de `self.rect` dans une node | survol faux, traces à l'écran | passer par `handle_event` / `on_hover_changed`, remplacer `bounds()` si besoin |
| Ouvrir un popup comme un écran à part (`navigation_manager.goto`), sur une copie de l'écran (`screen.copy()`) | l'écran dessous est détruit : il faut le recréer à la fermeture, et la copie se fige (ou s'assombrit une 2ᵉ fois au redimensionnement) | une [`PopupView`](#les-popupview) dans un `PopupHost(..., veil=True)` : l'écran reste vivant dessous (voir `GameView`) |
| Un `Veil` sur un écran sans fond opaque | le voile se dessine sur l'image d'avant et s'assombrit à chaque dessin | un fond sous le voile (`Decor`), comme dans tous les écrans |
| Lire `.value` dans `compose()` pour une donnée qui change | la node garde la valeur du début | passer le `Readable` (`vm.x`, `vm.x.map(...)`) |
| Oublier une source de `computed` | la valeur ne suit pas ce changement | lister toutes les `Observable` lues par la fonction |
| Mettre un popup ou un `Loading` **avant** le `Shortcut` de l'écran | Échap quitte l'écran au lieu de fermer le popup | les placer après : le dernier enfant reçoit les touches en premier |
| Modifier un Observable dans le thread d'une requête | l'écran est modifié pendant qu'il se dessine | renvoyer le résultat et l'appliquer dans `on_done` (`Tasks.run`) |
| Un callback qu'un service appelle depuis son thread (le serveur de jeu) modifie l'écran | même problème | `lambda: self.tasks.later(self.on_update)` (voir `GameViewModel`) |
| Attendre une réponse avec un `Ticker` qui teste une variable | du code de sondage dans chaque view model | `Tasks.run(job, on_done)` |
| Une traduction qui suit la langue avec `text(key)` | le texte reste dans l'ancienne langue | `vm.language.map(lambda _: text(key))` (voir `SettingsView._translated`) |

---

## Tests

- [`tests/unit/ui/test_observable.py`](../../../tests/unit/ui/test_observable.py) : abonnements, `map`, désabonnement.
- [`tests/unit/ui/test_nodes.py`](../../../tests/unit/ui/test_nodes.py) : placement, événements, zones à rafraîchir.
- [`tests/unit/ui/test_controls.py`](../../../tests/unit/ui/test_controls.py) : `Row`, `TextField`, `ListBox`,
  `Loading`, `Modal`, `Dynamic`, `PopupHost`, `Ticker`…
- [`tests/unit/shared/test_tasks.py`](../../../tests/unit/shared/test_tasks.py) : `MainThreadExecutor` et `Tasks`.
- [`tests/unit/views/`](../../../tests/unit/views/) : un fichier par vue composée
  (`test_home_view.py`, `test_game_view.py`, `test_new_game_view.py`, `test_load_game_view.py`…)
  et par popup (`test_pause_menu_popup_view.py`, `test_end_game_popup_view.py`…, montrés sur un
  écran de test : [`fakes/PopupScreen.py`](../../../tests/fakes/PopupScreen.py)). `UpdateSpy`
  (dans `services/RedrawCheck.py`) enregistre les zones envoyées à l'écran, ce qui permet de
  vérifier qu'une action ne rafraîchit que ce qu'elle change.
  Pensez aussi à vérifier que `dispose()` remet `subscriber_count` à 0.
- [`tests/functional/`](../../../tests/functional/) : des scénarios d'écran en écran. Leur
  `AppDriver` vérifie les zones redessinées à chaque étape, et appelle
  `MainThreadExecutor.run_pending()` après chaque événement et à chaque image, comme la boucle du
  jeu (sinon un `tasks.later`, comme un état du serveur de jeu, n'arrive jamais).
