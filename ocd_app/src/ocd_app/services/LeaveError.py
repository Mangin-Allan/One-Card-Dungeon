from enum import Enum


class LeaveError(Enum):
    """Why the last request to leave the party failed."""

    NONE = 0
    CONNECTION_LOST = 1  # the lobby cannot be reached, or did not answer in time
    NOT_IN_PARTY = 2
    SERVER_NEEDS_UPDATE = 3  # the server does not know how to leave a party yet
    OTHER = 4
