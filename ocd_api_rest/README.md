# API REST One Card Dungeon

Cette API REST gere les sauvegardes du jeu. Elle expose les ressources HTTP,
persiste les metadonnees des sauvegardes dans une base SQL et place le contenu
JSON des sauvegardes dans un stockage S3-compatible.

## Architecture

Le code utilise une separation en couches :

```text
src/ocd_api_rest/main.py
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

## Decision : pourquoi SeaweedFS

Le JSON des sauvegardes est stocke a part de la base : la base ne garde que le
chemin du fichier. C'est un choix de l'equipe, le sujet ne l'impose pas.

Le stockage doit respecter deux contraintes :

- **un seul port** : le composant de deploiement de la CI n'expose qu'un port
  par conteneur ;
- **configuration par variables d'environnement** : les cles viennent des
  variables GitLab, sans fichier de config ni commande a lancer apres le
  demarrage.

| Option | Un seul port | Cles par variables d'env | Client Python simple | Sans privileges | Adapte a une API |
| :--- | :---: | :---: | :---: | :---: | :---: |
| ProFTPD (FTP) | non | non | moyen | oui | non |
| WebDAV | oui | non (`htpasswd`) | oui | oui | moyen |
| SMB (Samba) | oui (TCP 445) | non (`smbpasswd`) | non | oui | non |
| NFS | oui (v4) | non | non | non | non |
| Garage (S3) | oui | non | oui (boto3) | oui | oui |
| Micro-service FastAPI | oui | oui | oui | oui | oui, mais a coder |
| **SeaweedFS (S3)** | **oui** | **oui** | **oui (boto3)** | **oui** | **oui** |

Options ecartees :

- **ProFTPD** : FTP ouvre une plage de ports passifs pour les transferts,
  impossible avec un seul port expose. Identifiants en clair sans FTPS.
- **WebDAV** : passerait cote ports (HTTP), mais les serveurs courants (Apache,
  nginx) demandent un fichier `htpasswd` a generer, et le module `dav` de nginx
  ne sait pas lister les fichiers. Protocole moins standard que S3.
- **SMB** : `smb.conf` et utilisateurs `smbpasswd`, client Python lourd
  (`smbprotocol`), fait pour partager des dossiers en reseau local. Exposer le
  port 445 est une mauvaise pratique.
- **NFS** : se monte au niveau du noyau, il faut des conteneurs privilegies
  (serveur et client). Authentification par IP/UID seulement, sauf Kerberos.
- **Garage** : S3 aussi, mais il demande un fichier de config et des commandes
  apres le demarrage (layout, creation des cles) que le deploiement CI ne sait
  pas lancer.
- **Micro-service FastAPI maison** : possible, mais il faudrait recoder et
  securiser a la main (cles du type `../`, ecritures atomiques, listing).
- **Alternatives Python** : `pyftpdlib` a le probleme de FTP, `WsgiDAV` celui
  de WebDAV, `moto` est un faux S3 pour les tests (donnees perdues au
  redemarrage).
- **Serveurs S3 plus legers** : `rclone serve s3` ou Versity Gateway
  marcheraient avec le meme code, pour un gain negligeable. MinIO est evite :
  son edition gratuite est en maintenance depuis 2025.
- **JSON dans Postgres (`JSONB`)** : le plus simple, mais ne respecte pas le
  choix de separer les fichiers de la base.

SeaweedFS remplit toutes les contraintes : un Dockerfile d'une ligne
(`weed server -dir=/data -s3`), les cles lues dans `AWS_ACCESS_KEY_ID` et
`AWS_SECRET_ACCESS_KEY`, un seul port HTTP (`8333`), et une API S3 standard
utilisee avec boto3. Changer de serveur S3 plus tard ne demanderait aucune
modification du code.

## Demarrage local

Depuis la racine du depot, creer un fichier `.env` (ignore par git) avec les
secrets locaux. `docker compose` le lit automatiquement et refuse de demarrer si
une cle S3 manque :

```bash
AUTH_SECRET_KEY=<cle-de-signature-des-tokens>
SEAWEEDFS3_ACCESS_KEY=<votre-cle-d-acces>
SEAWEEDFS3_SECRET_KEY=<votre-cle-secrete>
```

Puis lancer SeaweedFS :

```bash
docker compose up -d --build
# Sur les anciennes installations Docker : docker-compose up -d --build
```

SeaweedFS expose son API S3 sur `http://localhost:8333`. Le bucket
`one-card-dungeon` est cree par l'API a son demarrage s'il n'existe pas
(`S3Engine.ensure_bucket()`).

Depuis `ocd_api_rest`, installer les dependances :

```bash
cd /chemin/vers/one-card-dungeon
source .venv/bin/activate
python -m pip install -r ocd_api_rest/requirements.txt
```

Configurer ensuite les variables d'environnement. Les secrets se mettent dans
un fichier `.env` a la racine du depot (ignore par git), charge avec
`set -a; source .env; set +a` :

```bash
export DATABASE_URL="postgresql://ocd:ocd@localhost:5433/ocd"
export SEAWEEDFS3_ENDPOINT_URL="http://localhost:8333"
export SEAWEEDFS3_BUCKET="one-card-dungeon"
export SEAWEEDFS3_ACCESS_KEY="<votre-cle-d-acces>"
export SEAWEEDFS3_SECRET_KEY="<votre-cle-secrete>"
export AUTH_SECRET_KEY="<cle-de-signature-des-tokens>"
```

Puis lancer le serveur :

```bash
cd ocd_api_rest
source ../.venv/bin/activate
export PYTHONPATH="$PWD/src"
python -m uvicorn ocd_api_rest.main:app \
  --reload --host 0.0.0.0 --port 3000
```

La documentation interactive Swagger est disponible sur
`http://localhost:3000/docs` et ReDoc sur `http://localhost:3000/redoc`.

Dans VS Code, la configuration `API REST (debug)` de `.vscode/launch.json`
(fichier local, ignore par git) peut aussi lancer `.venv/bin/python`; ajouter
`"envFile": "${workspaceFolder}/.env"` pour qu'elle lise les secrets.

### Variables d'environnement

- `DATABASE_URL` : URL SQLAlchemy de la base PostgreSQL (driver `psycopg` 3).
  SQLite n'est pas pris en charge : les ids `BIGINT` n'y sont pas
  auto-incrementes.
- `SEAWEEDFS3_ENDPOINT_URL` : URL du serveur S3-compatible.
- `SEAWEEDFS3_BUCKET` : nom du bucket contenant les fichiers.
- `SEAWEEDFS3_ACCESS_KEY` : cle d'acces S3.
- `SEAWEEDFS3_SECRET_KEY` : cle secrete S3.
- `AUTH_SECRET_KEY` : cle de signature des tokens JWT (obligatoire pour `/auth`).

Ne pas committer les identifiants reels. En deploiement, la CI les fournit a
partir des variables GitLab `S3_ACCESS_KEY`, `S3_SECRET_KEY` et
`AUTH_SECRET_KEY`. Les anciens noms
`SEAWEEDFS3_LINK` et `SEAWEEDFS3_BUCKET_NAME` restent acceptes pour la
compatibilite, mais les noms ci-dessus sont recommandes.

### Utilisation de VDN

Pour le stockage des fichier s3, dans le cas où docker n'est pas accessible mais que vdn est présent (pc de l'iut),
il faut utiliser vdn pour contourner la restriction et executer le code dans un "back à sable".

Lancer la machine virtuel, puis la remettre a l'heure de l'hote : son horloge a
souvent une heure d'avance, et SeaweedFS refuse alors les requetes signees
(`403` / `RequestTimeTooSkewed`) :
```bash
vdn-start debian-1
vdn-ssh root@debian-1 "date -u -s '$(date -u +%Y-%m-%dT%H:%M:%S)'"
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
vdn-scp .env root@debian-1:/root/one-card-dungeon/.env
vdn-ssh root@debian-1 'cd /root/one-card-dungeon && docker-compose up -d --build'
```

Depuis l'hote, ouvrir le port forward avant d'utiliser l'API :

```bash
vdn-ssh -N -L 127.0.0.1:8333:127.0.0.1:8333 root@debian-1
```


## Base de donnees

### PostgreSQL local (postes de l'IUT, sans Docker)

Le serveur PostgreSQL 15 est installe sur les postes. Creation, une seule fois :

```bash
PG=/usr/lib/postgresql/15/bin
D=~/.local/share/ocd-postgres
echo ocd > /tmp/pw && $PG/initdb -D $D -U ocd --pwfile=/tmp/pw -A scram-sha-256 -E UTF8 && rm /tmp/pw
$PG/pg_ctl -D $D -l $D/server.log -o "-p 5433 -k /tmp -c listen_addresses=localhost" start
PGPASSWORD=ocd $PG/createdb -h localhost -p 5433 -U ocd ocd
```

Le port 5432 est deja pris sur les postes, d'ou le 5433. Apres un redemarrage
du poste, relancer seulement la ligne `pg_ctl ... start`; pour arreter :
`$PG/pg_ctl -D $D stop`. L'URL est alors
`postgresql://ocd:ocd@localhost:5433/ocd`.

Au demarrage de FastAPI, `SqlEngine.initialize_database()` importe les entites,
puis appelle `SQLModel.metadata.create_all()`. Les tables sont donc creees si
elles n'existent pas.

`DATABASE_URL` peut pointer vers SQLite, PostgreSQL ou une autre base prise en charge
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

## Authentification

Les joueurs sont stockes dans la table `player` (`id`, `username` unique,
`pwd_hash`, `is_admin`). `is_admin` vaut `false` par defaut : il n'existe pas
d'inscription publique d'administrateur. Le mot de passe est hashe en Argon2 (bibliotheque `pwdlib`)
par `AuthManager`, qui gere aussi les tokens.

Une connexion donne deux tokens :

- un **access token** : JWT signe (HS256) avec l'id du joueur dans `sub`,
  valable 15 min (`AuthManager.ACCESS_TOKEN_LIFETIME`). Il s'envoie avec chaque
  requete, dans l'en-tete `Authorization: Bearer <access_token>` ;
- un **refresh token** : valeur aleatoire valable 24 h
  (`REFRESH_TOKEN_LIFETIME`), qui ne sert qu'a `/auth/refresh` et
  `/auth/logout`. Seul son hash SHA-256 est stocke, dans la table
  `refreshtoken` (`id_player`, `token_hash`, `expires_at`).

Quand l'API repond `401` parce que l'access token a expire, le client appelle
`/auth/refresh` avec son refresh token, recoit de nouveaux tokens et renvoie sa
requete : la session dure tant qu'on joue. Chaque refresh token ne sert qu'une
fois (rotation) : il est supprime et remplace par un nouveau, donc une copie volee
cesse de marcher des que le joueur renouvelle ses tokens. Si le refresh token est
refuse (inconnu, deja utilise ou expire), c'est un vrai `401` : le jeu renvoie a
l'ecran de connexion avec « SESSION EXPIRED ».

Supprimer les lignes de refresh token termine les sessions renouvelables ;
l'access token reste valable jusqu'a son expiration, 15 min au plus.

| Methode | Route | Description |
|---|---|---|
| `POST` | `/auth/register` | Cree un joueur, renvoie `{id, username}` (`409` si le pseudo est pris) |
| `POST` | `/auth/token` | Renvoie les tokens et `is_admin` (`401` si identifiants faux) |
| `POST` | `/auth/refresh` | Corps `{refresh_token}` : renvoie de nouveaux tokens (`401` si refresh token refuse) |
| `POST` | `/auth/logout` | Corps `{refresh_token}` : termine la session (`204`) |

```bash
curl -X POST "http://localhost:3000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret"}'

curl -X POST "http://localhost:3000/auth/token" \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "secret"}'

curl -X POST "http://localhost:3000/auth/refresh" \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "<refresh_token>"}'
```

### Compte administrateur

Creer un compte normalement dans le jeu, puis promouvoir explicitement ce
compte en base (remplacer `alice` par son pseudo) :

```sql
UPDATE player SET is_admin = TRUE WHERE username = 'alice';
```

Il faut ensuite se reconnecter pour que l'application affiche « GERER LES
JOUEURS ». Depuis cet ecran, un admin peut aussi promouvoir un autre compte
ou lui retirer le role. Les changements de role sont appliques immediatement
par l'API ; l'interface du compte cible les reflete apres sa prochaine reconnexion.
Un admin ne peut pas modifier son propre role ni retirer les droits du dernier admin.
`create_all()` cree la colonne sur une base neuve mais ne met pas a
jour une table existante. Pour conserver une base existante, ajouter la colonne
avant de relancer l'API :

```sql
ALTER TABLE player ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE;
```

Toutes les routes de gestion verifient le role present en base. Elles permettent
de lister les comptes, definir un nouveau mot de passe (ce qui revoque les
refresh tokens du joueur ; les access tokens emis restent valides jusqu'a leur
expiration, 15 minutes au plus) et supprimer un compte. Une suppression retire aussi
toutes les sauvegardes associees, y compris les sauvegardes coop partagees, ainsi
que leurs fichiers S3. Un administrateur ne peut supprimer ni son propre compte
ni le dernier compte administrateur.

| Methode | Route | Description |
|---|---|---|
| `GET` | `/admin/users` | Liste des comptes (admin requis) |
| `PUT` | `/admin/users/{id}/password` | Corps `{password}` : definit un nouveau mot de passe (admin requis) |
| `PUT` | `/admin/users/{id}/role` | Corps `{is_admin: true/false}` : promeut ou retrograde le compte (admin requis) |
| `DELETE` | `/admin/users/{id}` | Supprime le compte et toutes ses sauvegardes (admin requis) |

## Ressources HTTP

Toutes les routes de sauvegarde sont prefixees par `/saves` et demandent
l'en-tete `Authorization: Bearer <token>` (bouton « Authorize » dans Swagger).
Un joueur ne voit que les saves ou il est `player1` ou `player2` (les autres
repondent `404`), et `player1` est toujours le joueur du token.

| Methode | Route | Description |
|---|---|---|
| `GET` | `/saves/{id}` | Lit une sauvegarde et son contenu |
| `POST` | `/saves/search` | Liste les sauvegardes filtrees et paginees (corps `FilterOption`; POST car un navigateur n'envoie pas de corps avec un GET) |
| `GET` | `/players/?username=` | Donne `{id, username}` d'un joueur, pour remplir `player2` |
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
Il n'est pas interprete par le serveur. Il est stocke dans le bucket sous
`saves/<pseudoJ1>_<pseudoJ2>_<id>.json` (`saves/<pseudoJ1>_<id>.json` sans
second joueur; le caractere `_` est donc interdit dans les pseudos),
et ce chemin est enregistre dans la colonne `path`. Si les joueurs changent lors
d'un `PUT`, le fichier est renomme. Un joueur inexistant produit une `400`.

### Sauvegardes de crash (autosave)

Le jeu tient a jour une copie de chaque partie, a chaque debut de tour, pour ne
pas la perdre si le jeu crashe : c'est une sauvegarde avec `"is_crash": true`,
stockee sous `saves/crash_<pseudoJ1>_<pseudoJ2>_<id>.json`. `id_base_save` est
la sauvegarde d'ou vient la partie (`null` pour une partie jamais sauvegardee) ;
elle doit appartenir au joueur (sinon `404`), et le lien est efface si elle est
supprimee. Une partie n'a qu'une copie : un `POST` de crash pour une sauvegarde
qui en a deja une remplace celle-ci.

Le jeu supprime la copie quand on fait « Save and exit » (la partie va dans sa
sauvegarde), « Exit » sans sauvegarder ou a la fin de la partie. Apres un crash,
elle reste, marquee `CRASH` dans Load Game ; la charger reprend la partie au
dernier debut de tour. En multijoueur, c'est le joueur 1 qui l'ecrit : le
serveur de jeu lui envoie la partie a chaque debut de tour (`TURN_STARTED`), et
la copie reste si l'un des deux joueurs crashe ou perd la connexion.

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
6. **Application** : enregistrer le routeur dans `src/ocd_api_rest/main.py`.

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

Puis enregistrer le routeur dans `src/ocd_api_rest/main.py` :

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
python -m uvicorn ocd_api_rest.main:app --reload --port 3000
python -m pytest
```
