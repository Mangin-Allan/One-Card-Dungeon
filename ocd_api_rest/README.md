# API REST One Card Dungeon

Cette API REST gere les sauvegardes du jeu. Elle expose les ressources HTTP,
persiste les metadonnees des sauvegardes dans une base SQL et place le contenu
JSON des sauvegardes dans un stockage S3-compatible.

## Architecture

Le code utilise une separation en couches :

```text
src/main.py
  lance FastAPI et enregistre les routes

controllers/
  recoit les requetes HTTP et transforme les erreurs en reponses HTTP

services/
  gère la coordination entre less repository et fait le lien avec la parti publique (controller)

repositorys/
  implémente la logique métier

entitys/
  represente les objets metiers

dtos/
  definit les donnees entrees/sorties de l'API

interfaces/
  definit les contrats generiques controller, service et repository

shared/
  contient les options de filtrage, les pages et les moteurs partages
  (SqlEngine et S3Engine)
```

Le chemin normal d'une requete est :

```text
FastAPI -> Controller -> Service -> Repository -> SqlEngine / S3Engine
                                                   -> Base SQL / SeaweedFS
```

## Demarrage local

Depuis la racine du depot, lancer SeaweedFS :

```bash
docker compose up -d --build
# Sur les anciennes installations Docker : docker-compose up -d --build
```

SeaweedFS expose son API S3 sur `http://localhost:8333`. Le bucket
`one-card-dungeon` est cree automatiquement par `seaweedfs-init`.

Depuis `ocd_api_rest`, installer les dependances :

```bash
cd /chemin/vers/one-card-dungeon
source .venv/bin/activate
python -m pip install -r ocd_api_rest/requirements.txt
```

Configurer ensuite les variables d'environnement :

```bash
export BDDLINK="sqlite:///./database.sqlite3"
export SEAWEEDFS3_ENDPOINT_URL="http://localhost:8333"
export SEAWEEDFS3_BUCKET="one-card-dungeon"
export SEAWEEDFS3_ACCESS_KEY="<votre-cle-d-acces>"
export SEAWEEDFS3_SECRET_KEY="<votre-cle-secrete>"
```

Puis lancer le serveur :

```bash
cd ocd_api_rest
source ../.venv/bin/activate
export PYTHONPATH="$PWD/src"
python -m uvicorn main:app \
  --reload --host 0.0.0.0 --port 3000
```

La documentation interactive Swagger est disponible sur
`http://localhost:3000/docs` et ReDoc sur `http://localhost:3000/redoc`.

Dans VS Code, la configuration `API REST (debug)` peut aussi lancer
`.venv/bin/python` avec les memes variables d'environnement.

### Variables d'environnement

- `BDDLINK` : URL SQLAlchemy de la base. SQLite est utilise pour le developpement
  local, par exemple `sqlite:///./database.sqlite3`.
- `SEAWEEDFS3_ENDPOINT_URL` : URL du serveur S3-compatible.
- `SEAWEEDFS3_BUCKET` : nom du bucket contenant les fichiers.
- `SEAWEEDFS3_ACCESS_KEY` : cle d'acces S3.
- `SEAWEEDFS3_SECRET_KEY` : cle secrete S3.

Ne pas committer les identifiants reels. Les anciens noms
`SEAWEEDFS3_LINK` et `SEAWEEDFS3_BUCKET_NAME` restent acceptes pour la
compatibilite, mais les noms ci-dessus sont recommandes.

### Utilisation de VDN

Pour le stockage des fichier s3, dans le cas où docker n'est pas accessible mais que vdn est présent (pc de l'iut),
il faut utiliser vdn pour contourner la restriction et executer le code dans un "back à sable".

Lancer la machine virtuel :
```bash
vdn-start debian-1
```

Sur la VM `debian-1`, la version Docker utilise `docker-compose` plutot que
`docker compose`. Les fichiers peuvent etre copies avec `vdn-scp`, puis les
services demarres via `vdn-ssh` :
A noter que `vdn-ssh` fonctionne de la même magnère que `ssh` mais s'applique pour les machine virtuels.
De même pour `vdn-scp`.

```bash
vdn-ssh root@debian-1 'mkdir -p /root/one-card-dungeon/ocd_storage'
vdn-scp compose.yaml root@debian-1:/root/one-card-dungeon/compose.yaml
vdn-scp ocd_storage/Dockerfile root@debian-1:/root/one-card-dungeon/ocd_storage/Dockerfile
vdn-scp ocd_storage/s3.json root@debian-1:/root/one-card-dungeon/ocd_storage/s3.json
vdn-ssh root@debian-1 'cd /root/one-card-dungeon && docker-compose up -d --build'
```

Depuis l'hote, ouvrir le port forward avant d'utiliser l'API :

```bash
vdn-ssh -N -L 127.0.0.1:8333:127.0.0.1:8333 root@debian-1
```


## Base de donnees

Au demarrage de FastAPI, `SqlEngine.initialize_database()` importe les entites,
puis appelle `SQLModel.metadata.create_all()`. Les tables sont donc creees si
elles n'existent pas.

`BDDLINK` peut pointer vers SQLite, PostgreSQL ou une autre base prise en charge
par SQLAlchemy. Une URL SQLite peut etre absolue ou relative au dossier depuis
lequel Uvicorn est lance.

### S3Engine

`S3Engine` est un singleton qui centralise la configuration et le cycle de vie
de la connexion S3. La connexion est ouverte paresseusement au premier appel
de `get_client()`, puis le meme client est reutilise par tous les repositories.
Le bucket est egalement fourni par l'engine avec `get_bucket()`.

Il est aussi possible d'utiliser le context manager pour fermer explicitement
la connexion partagee :

```python
with S3Engine() as engine:
    file_repository = FileRepository(engine=engine)
    file = await file_repository.get("save.json")
```

Comme `S3Engine` est un singleton, sa configuration est determinee lors de sa
premiere instanciation. Les arguments explicites sont prioritaires sur les
variables d'environnement et un client peut etre injecte dans les tests avec
`s3_client`.

## Ressources HTTP

Toutes les routes de sauvegarde sont prefixees par `/saves`.

| Methode | Route | Description |
|---|---|---|
| `GET` | `/saves/{id}` | Lit une sauvegarde et son contenu |
| `GET` | `/saves/` | Liste les sauvegardes filtrees et paginees |
| `POST` | `/saves/` | Cree une sauvegarde |
| `PUT` | `/saves/{id}` | Remplace les metadonnees et le contenu |
| `DELETE` | `/saves/{id}` | Supprime les donnees puis les metadonnees |

### Creer une sauvegarde

```bash
curl -X POST "http://localhost:3000/saves/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Boss final",
    "player1": 1,
    "player2": 2,
    "data": "{\"level\":3,\"score\":1200}"
  }'
```

Le champ `data` est une chaine contenant directement le JSON de la sauvegarde.
Il n'est pas interprete par le serveur.

### Lire une sauvegarde

```bash
curl "http://localhost:3000/saves/7"
```

### Modifier une sauvegarde

```bash
curl -X PUT "http://localhost:3000/saves/7" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Boss final - reprise",
    "player1": 1,
    "player2": null,
    "data": "{\"level\":4,\"score\":1800}"
  }'
```

### Supprimer une sauvegarde

```bash
curl -X DELETE "http://localhost:3000/saves/7"
```

Une sauvegarde inexistante produit une reponse `404`. Une option invalide produit
une reponse `400`; une erreur interne produit une reponse `500`.

## DTO

L'entree utilise `SaveDTOIn` :

```python
class SaveDTOIn(BaseModel):
    name: str
    player1: int | None = None
    player2: int | None = None
    data: str
```

La sortie utilise `SaveDTOOut`. Lors d'une collection, `data` vaut `null` pour
eviter de telecharger tous les fichiers. Lors d'une lecture unique, il contient
le texte du fichier S3.

```python
class SaveDTOOut(BaseModel):
    id: int
    name: str
    player1: int | None
    player2: int | None
    data: str | None
```

## Filtrer, trier et paginer

Les collections utilisent `FilterOption` :

```python
FilterOption(
    filters=None,
    order={"name": "ASC", "id": "DEC"},
    page=1,
    count=20,
)
```

- `filters` : condition unique ou groupe logique, ou `None` ;
- `order` : dictionnaire ordonne champ -> `ASC` ou `DEC` ;
- `page` : numero de page commence a 1 ;
- `count` : nombre maximal d'elements par page.

`ResponcePage` contient toujours `data`, `page` et `total_page`.

### Exemple Python

```python
from ocd_api_rest.shared.FilterOption import (
    FilterCondition,
    FilterGroup,
    FilterOption,
)

filters = FilterOption(
    filters=FilterGroup(
        operator="AND",
        conditions=[
            FilterGroup(
                operator="OR",
                conditions=[
                    FilterCondition(field="player1", value="42"),
                    FilterCondition(field="player2", value="42"),
                ],
            ),
            FilterCondition(field="name", value="save-player-1"),
        ],
    ),
    order={"name": "ASC", "id": "DEC"},
    page=1,
    count=10,
)
```

Cette structure correspond a :

```text
(player1 = 42 OR player2 = 42)
AND name = "save-player-1"
```

Les conditions sont des egalites. Pour `Save`, `id`, `player1` et `player2`
sont convertis en entiers; les autres champs compares sont traites comme des
textes.

L'appel direct au repository suit le meme contrat :

```python
page = await save_repository.getAll(filters)
print(page.data)
print(page.page)
print(page.total_page)
```

## Creer une nouvelle fonctionnalite

Suivre les couches dans cet ordre :

1. **Entite** : ajouter la structure SQL ou objet metier dans `entitys/`.
2. **DTO** : definir les donnees publiques d'entree et de sortie dans `dtos/`.
3. **Repository** : implementer les operations metier SQL/S3 dans `repositorys/`;
   utiliser `SqlEngine` ou `S3Engine` pour la connexion et sa configuration.
4. **Service** : ajouter les regles metier dans `services/`.
5. **Controller** : declarer les routes dans `controllers/`.
6. **Application** : enregistrer le routeur dans `src/main.py`.

### Ajouter un repository SQL

```python
from sqlmodel import SQLModel

from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.repositorys.SqlRepository import SqlRepository


class Example(SQLModel, table=True):
    id: int | None = None
    name: str


class ExampleRepository(
    SqlRepository[Example],
    IRepo[Example, Example],
):
    _FIELD_NAMES = {"id", "name"}

    @property
    def model(self) -> type[Example]:
        return Example

    def _convert_filter_value(
        self,
        key: str,
        value: str,
    ) -> str | int:
        if key == "id":
            return int(value)
        return value

    async def get(self, id: int) -> Example | None:
        return None

    async def create(self, data: Example) -> Example:
        return data

    async def update(self, id: int, data: Example) -> Example:
        return data

    async def delete(self, id: int) -> bool:
        return True
```

`SqlRepository` fournit automatiquement `getAll()`, les conditions, le tri,
le comptage et la pagination. Le repository concret ne doit definir que :

- `model`, la classe SQLModel ;
- `_FIELD_NAMES`, les champs autorises ;
- `_convert_filter_value()`, pour les conversions de types ;
- les operations `get`, `create`, `update` et `delete`.

Si `_FIELD_NAMES` est incomplet ou si une conversion echoue, la requete leve
`ValueError` et le controller la transforme en reponse HTTP `400`.

### Ajouter un controller

Reutiliser `AbcController`, un `SaveService` similaire ou un nouveau service :

```python
from fastapi import APIRouter

from ocd_api_rest.interfaces.AbcController import AbcController


class ExampleController(AbcController[ExampleIn, ExampleOut]):
    router = APIRouter()

    @router.get("/{id}")
    @staticmethod
    async def get(id: int) -> ExampleOut:
        raise NotImplementedError

    # Ajouter getAll, create, update et delete avec les memes conventions.
```

Puis enregistrer le routeur dans `src/main.py` :

```python
app.include_router(ExampleController.router, prefix="/examples")
```

## Commandes utiles

Depuis la racine du depot :

```bash
docker compose up -d --build
docker compose down
docker compose logs -f seaweedfs
```

Depuis `ocd_api_rest` :

```bash
source ../.venv/bin/activate
export PYTHONPATH="$PWD/src"
python -m uvicorn main:app --reload --port 3000
python -m pytest
```
