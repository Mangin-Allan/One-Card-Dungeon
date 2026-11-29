from enum import Enum


class PartyError(Enum):
    OTHER = -1
    NONE = 0,
    INVITE_DECLINED = 1,
    PLAYER_OFFLINE = 2,
    CANNOT_INVITE_SELF = 3,
    PARTY_FULL = 4,