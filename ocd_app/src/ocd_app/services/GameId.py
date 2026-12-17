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
    parts.extend(pseudos)
    parts.append(token)
    return "_".join(parts)


# The players of a game with a bot partner in its identifier: its save is loaded again with its bot.
BOT_PLAYERS = "bot"


def new_bot_game_id(token: str | None = None) -> str:
    """
    Build the identifier of a new game of the player with a bot partner: "game_bot_" then a piece of GUID.

    Args:
        token (str | None): The unique part of the identifier. A new piece of GUID by default.

    Returns:
        str: The identifier, for example "game_bot_3f9a1c2e".
    """
    return new_game_id([BOT_PLAYERS], token)


def is_bot_game_id(game_id: str) -> bool:
    """
    Whether an identifier is the one of a game with a bot partner (new_bot_game_id).

    Args:
        game_id (str): The identifier of a game, the name of its save.

    Returns:
        bool: True for a game with a bot partner. A game of two players whose first one is called
            "bot" has the same start: the players of its save tell it apart.
    """
    return game_id.startswith(f"game_{BOT_PLAYERS}_")
