# API REST

## Filtrage et `getAll`

Les collections paginees sont interrogees avec `getAll(filters)`. Cette methode
renvoie un `ResponcePage` contenant les lignes de la page courante, le numero de
page demande et le nombre total de pages.

L'objet `FilterOption` peut contenir :

- `filters` : une condition ou un groupe logique optionnel ;
- `order` : un dictionnaire des colonnes et de leur direction ;
- `page` : le numero de page, commence a 1 ;
- `count` : le nombre maximal d'elements par page.

## Conditions simples

Une condition fixe l'egalite entre un champ autorise du modele et une valeur
textuelle.

```python
FilterCondition(field="player1", value="42")
```

Pour `Save`, `id`, `player1` et `player2` sont convertis en entiers. Les autres
champs de `Save` sont compares comme des textes.

## Groupes logiques

`FilterGroup` combine des conditions ou d'autres groupes avec `AND` ou `OR`.

```python
FilterGroup(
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
)
```

Cette structure represente :

```text
(player1 = 42 OR player2 = 42) AND name = "save-player-1"
```

Les groupes peuvent etre imbriques. Dans un groupe vide ou invalide, Pydantic
refuse la structure. Les champs inconnus ou les valeurs numeriques invalides
levent `ValueError` avant ou pendant la construction de la requete.

## Tri

`order` associe les champs autorises aux directions `ASC` ou `DEC`. Son ordre
d'insertion definit la priorite des tris.

```python
FilterOption(
    filters=None,
    order={"name": "ASC", "id": "DEC"},
    page=1,
    count=20,
)
```

Pour cet exemple, les resultats sont tries par `name` croissant, puis par `id`
decroissant.

## Pagination

Un filtre qui ne correspond a aucun resultat renvoie une liste vide avec
`total_page = 0`.

```python
page = await repository.getAll(
    FilterOption(
        filters=FilterCondition(field="player1", value="999999"),
        order={"name": "ASC"},
        page=1,
        count=10,
    )
)

print(page.data)
print(page.page)
print(page.total_page)
```

## Reutiliser la logique SQL

`SqlRepository` fournit la logique commune de filtrage, tri, comptage et
pagination. Il ne depend pas de `IRepo`, afin que `IRepo` puisse rester
independant de SQL.

Pour creer un repository SQL :

```python
from ocd_api_rest.repositorys.SqlRepository import SqlRepository
from ocd_api_rest.interfaces.IRepo import IRepo


class ExampleRepository(SqlRepository[Example], IRepo[Example, Example]):
    _FIELD_NAMES = {"id", "name"}

    @property
    def model(self) -> type[Example]:
        return Example

    def _convert_filter_value(
        self, key: str, value: str
    ) -> str | int:
        if key == "id":
            return int(value)
        return value
```

Le repository ne doit pas implementer la conversion de l'arbre logique :
`SqlRepository` reutilise automatiquement `FilterCondition` et `FilterGroup`.
Il ne doit definir que :

- `model`, la classe SQLModel concernee ;
- `_FIELD_NAMES`, les champs autorises pour les filtres et le tri ;
- `_convert_filter_value`, uniquement pour convertir les types specifiques ;
- les operations propres au repository, comme `get`, `create`, `update` ou
  `delete`.

Si `_FIELD_NAMES` ou `_convert_filter_value` ne sont pas adaptes, un champ
inconnu ou une valeur invalide leve `ValueError`.
