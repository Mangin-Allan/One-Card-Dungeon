from enum import Enum


class PartyStatus(Enum):
    IDLE = 0,
    PENDING = 1,
    ACCEPTED = 2,
    ERROR = 3