"""Name a game, so that each game has its own save file."""

from uuid import uuid4

# How many characters of the GUID are kept: enough to tell the games apart, short enough to read.
TOKEN_LENGTH = 8


def new_game_id(pseudos: list[str], token: str | None = None) -> str:
    """
    Build the identifier of a new game: "game", the pseudos of the players, then a piece of GUID.

    The save file of the game is named after it, so saving the same game again
    replaces its previous save instead of adding a new one.

    Args:
        pseudos (list[str]): The pseudos of the players, empty while there are none.
        token (str | None): The unique part of the identifier. A new piece of GUID by default.

    Returns:
        str: The identifier, for example "game_3f9a1c2e" or "game_Alice_Bob_3f9a1c2e".
    """
    if token is None:
        token = uuid4().hex[:TOKEN_LENGTH]

    parts = ["game"]
    for pseudo in pseudos:
        parts.append(pseudo)
    parts.append(token)
    return "_".join(parts)
