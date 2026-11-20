"""The possible answers to a login or a registration."""

from enum import Enum


class AuthResult(Enum):
    """The answer of the server to a login or a registration."""

    OK = "ok"
    WRONG_CREDENTIALS = "wrong_credentials"
    PSEUDO_TAKEN = "pseudo_taken"
    INVALID_PSEUDO = "invalid_pseudo"
    SERVER_UNREACHABLE = "server_unreachable"
